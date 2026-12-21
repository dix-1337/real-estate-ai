"""POST + SSE, with a durable request ID and no automatic retries."""

import asyncio
import json
import logging
import re
from collections.abc import AsyncIterator
from contextlib import aclosing
from typing import Annotated, Literal
from uuid import UUID

from anyio import move_on_after
from fastapi import Depends, Query, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from real_estate_ai.modules.ai_management.public import RESERVATION
from real_estate_ai.modules.identity.access import Access, access, business_router, guest_limit
from real_estate_ai.modules.knowledge_base.public import RetrievalUnavailable
from real_estate_ai.problems import ApplicationError

from .contracts import GatewayError, Usage
from .gateway import Gateway
from .graph import Dependencies, consult
from .history import Ask, Dialog, Summary, Work, begin, complete, fail, forget, history, summaries

router = business_router("/assistant")
Authorized = Annotated[Access, Depends(access)]
logger = logging.getLogger("real_estate_ai")


class Configuration(BaseModel):
    mode: Literal["off", "demo", "real"]
    available: bool


@router.get("/config")
async def configuration(request: Request) -> Configuration:
    settings = request.app.state.settings
    available = request.app.state.gateway.available and (
        settings.ai_mode == "demo" or settings.ai_daily_tokens >= RESERVATION
    )
    return Configuration(mode=settings.ai_mode, available=available)


@router.get("/conversations")
async def conversations(
    auth: Authorized, page: Annotated[int, Query(ge=1, le=10000)] = 1
) -> list[Summary]:
    return await summaries(auth, page)


@router.get("/conversations/{conversation_id}")
async def conversation(
    auth: Authorized, conversation_id: UUID, before: UUID | None = None
) -> Dialog:
    return await history(auth, conversation_id, before)


@router.delete("/conversations/{conversation_id}", status_code=204)
async def delete_conversation(auth: Authorized, conversation_id: UUID) -> Response:
    await forget(auth, conversation_id)
    return Response(status_code=204)


async def stream(auth: Access, gateway: Gateway, body: Ask, work: Work) -> AsyncIterator[str]:
    def event(kind: str, **data) -> str:
        value = {"type": kind, "request_id": str(body.request_id), **data}
        return "data: " + json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n\n"

    turn = work.replay
    usage = Usage()
    try:
        yield event("started", conversation_id=str(work.conversation))
        if turn is None:
            deps = Dependencies(auth.sessions, gateway, usage)
            async with (
                asyncio.timeout(55),
                aclosing(consult(deps, work.selection, body.message)) as graph,
            ):
                async for part in graph:
                    if isinstance(part, str):
                        yield event("status", message=part)
                    else:
                        selection, answer = part
                        turn = await complete(auth, work, selection, answer, usage)

        if turn is None or turn.answer is None:
            raise GatewayError
        # Untrusted model output must not leak via token deltas. Only stream verified data.
        for fragment in re.findall(r"(?:\S+\s*){1,5}", turn.answer.text):
            yield event("text_delta", text=fragment)
            await asyncio.sleep(0)
        yield event("completed", turn=turn.model_dump(mode="json"))
    except ApplicationError as error:
        yield event("error", code=error.code)
    except RetrievalUnavailable:
        yield event("error", code="KNOWLEDGE_UNAVAILABLE")
    except GatewayError, TimeoutError:
        yield event("error", code="AI_UNAVAILABLE")
    except Exception:
        logger.error("assistant_request_failed trace_id=%s", auth.trace_id)
        yield event("error", code="AI_REQUEST_FAILED")
    finally:
        if turn is None:
            # Starlette cancels the writer on disconnect. Keep the reservation conservative
            # even if finalization cannot run (e.g. database or process outage).
            with move_on_after(4, shield=True):
                try:
                    await fail(auth, work, usage)
                except Exception:
                    logger.error("assistant_finalize_failed trace_id=%s", auth.trace_id)


@router.post(
    "/messages",
    response_class=StreamingResponse,
    responses={
        200: {
            "description": "JSON SSE events: started, status, text_delta, completed or error",
            "content": {"text/event-stream": {"schema": {"type": "string"}}},
        },
    },
)
async def messages(request: Request, auth: Authorized, body: Ask) -> StreamingResponse:
    await guest_limit(request, auth.actor, "guest.ai.peer", 80, 3600)
    work = await begin(auth, request.app.state.settings, body)
    return StreamingResponse(
        stream(auth, request.app.state.gateway, body, work),
        media_type="text/event-stream",
        headers={"X-Accel-Buffering": "no", "Cache-Control": "private, no-store"},
    )
