import asyncio
import json
from uuid import uuid4

from alembic import command
from pydantic import SecretStr
from sqlalchemy import text
from test_catalog import PhotoStore

from real_estate_ai.infrastructure.database import database_loop_factory
from real_estate_ai.main import create_app
from real_estate_ai.modules.ai_consultant.contracts import GatewayError
from real_estate_ai.modules.ai_management.public import RESERVATION
from real_estate_ai.modules.knowledge_base import public as knowledge
from real_estate_ai.modules.properties.demo import demo_id, seed_properties

MESSAGES = "assistant/messages"
HISTORY = "assistant/conversations"


def ask(question="Снять квартиру до 1800", **kwargs):
    return {"message": question, "request_id": str(uuid4()), **kwargs}


def events(response, body):
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert "no-store" in response.headers["cache-control"]
    chunks = [json.loads(line[6:]) for line in response.text.splitlines() if line]
    assert chunks[0]["type"] == "started"
    assert all(c["request_id"] == body["request_id"] for c in chunks)
    if chunks[-1]["type"] == "completed":
        parts = [c["text"] for c in chunks if c["type"] == "text_delta"]
        assert len(parts) > 1
        assert "".join(parts) == chunks[-1]["turn"]["answer"]["text"]
    else:
        assert chunks[-1]["type"] == "error"
        assert not any(c["type"] == "text_delta" for c in chunks)
    return chunks


def test_private_history_stream_and_guest_expiration(
    database, migration_config, business_client, monkeypatch
):
    command.upgrade(migration_config, "head")
    asyncio.run(
        exercise(create_app(database), business_client, monkeypatch),
        loop_factory=database_loop_factory,
    )


async def exercise(app, session, monkeypatch):
    async with (
        app.router.lifespan_context(app),
        session(app, "client") as client,
        session(app, "client") as other,
        session(app, "admin") as admin,
        session(app) as visitor,
    ):
        sessions = app.state.db_sessions
        await seed_properties(sessions, PhotoStore())
        cfg = await client.get("assistant/config")
        assert cfg.json() == {"mode": "demo", "available": True}
        body = ask()
        assert (
            await client.post(MESSAGES, json=body, headers={"X-CSRF-Token": "x"})
        ).status_code == 403
        assert (await client.post(MESSAGES, json=body | {"role": "admin"})).status_code == 422
        chunks = events(await client.post(MESSAGES, json=body), body)
        assert chunks[1]["type"] == "status"
        answer = chunks[-1]["turn"]["answer"]
        assert len(answer["listings"]) == 5
        assert all(p["price"] <= 1800 for p in answer["listings"])
        uid = chunks[0]["conversation_id"]
        url = f"{HISTORY}/{uid}"
        for stranger in (other, admin, visitor):
            assert (await stranger.get(url)).status_code == 404
            assert (await stranger.post(MESSAGES, json=ask(conversation_id=uid))).status_code == 404
            assert (await stranger.request("DELETE", url, json={})).status_code == 404
        assert (await other.get(HISTORY)).json() == []
        assert (await visitor.get(HISTORY)).status_code == 401
        assert (await admin.get(HISTORY)).status_code == 403
        assert (await client.get(HISTORY)).json()[0]["id"] == uid
        replay = events(await client.post(MESSAGES, json=body), body)
        assert replay[-1] == chunks[-1]
        conflict = await client.post(MESSAGES, json=body | {"message": "Купить дом"})
        assert conflict.status_code == 409 and conflict.json()["code"] == "IDEMPOTENCY_CONFLICT"
        async with sessions() as db:
            assert await db.scalar(text("SELECT count(*) FROM ai_usage")) == 1
        detail = ask("Подробнее о первом", conversation_id=uid)
        response = events(await client.post(MESSAGES, json=detail), detail)
        first = answer["listings"][0]
        assert response[-1]["turn"]["answer"]["listings"] == [first]
        async with sessions.begin() as db:
            await db.execute(
                text("UPDATE properties SET price=2400, updated_at=clock_timestamp() WHERE id=:id"),
                {"id": first["id"]},
            )
        updated = (await client.get(url)).json()["turns"]
        assert not updated[0]["answer"]["listings"]
        assert "изменились" in updated[0]["answer"]["text"]
        assert "2 400 BYN" in updated[1]["answer"]["text"]
        async with sessions.begin() as db:
            await db.execute(
                text("UPDATE properties SET status='inactive' WHERE id=:id"), {"id": first["id"]}
            )
        page = (await client.get(url)).json()
        assert len(page["turns"]) == 2 and page["turns"][1]["answer"]["listings"] == []
        assert first["title"] not in page["turns"][1]["answer"]["text"]
        before = await client.get(url, params={"before": detail["request_id"]})
        assert [t["request_id"] for t in before.json()["turns"]] == [body["request_id"]]
        assert (await client.request("DELETE", url, json={})).status_code == 204
        assert (await client.get(url)).status_code == 404
        assert (await client.post(MESSAGES, json=body)).status_code == 409
        async with sessions() as db:
            assert await db.scalar(text("SELECT count(*) FROM ai_usage")) == 2
            assert await db.scalar(text("SELECT count(*) FROM ai_turns")) == 0

        focused = ask("Расскажи об этом объекте", property_id=str(demo_id(0)))
        guest_events = events(await visitor.post(MESSAGES, json=focused), focused)
        assert guest_events[-1]["turn"]["answer"]["listings"][0]["id"] == focused["property_id"]
        guest_url = HISTORY + "/" + guest_events[0]["conversation_id"]
        assert (await visitor.get(guest_url)).status_code == 200
        assert (await client.get(guest_url)).status_code == 404
        async with sessions.begin() as db:
            await db.execute(text("UPDATE ai_conversations SET expires_at=now()-interval '1 hour'"))
        assert (await visitor.get(guest_url)).status_code == 404

        async def offline(*args, **kwargs):
            raise RuntimeError("sensitive exception")

        monkeypatch.setattr(knowledge, "embed", offline)
        failed = ask("Как записаться на просмотр?")
        result = await visitor.post(MESSAGES, json=failed)
        error = events(result, failed)
        assert error[-1]["code"] == "KNOWLEDGE_UNAVAILABLE"
        assert "sensitive" not in result.text
        assert (await visitor.post(MESSAGES, json=failed)).status_code == 409
        url = HISTORY + "/" + error[0]["conversation_id"]
        assert (await visitor.get(url)).json()["turns"][0]["status"] == "failed"
        for _ in range(6):
            assert (await visitor.post(MESSAGES, json=ask("Привет"))).status_code == 200
        exhausted = await visitor.post(MESSAGES, json=ask())
        assert exhausted.status_code == 429 and exhausted.json()["code"] == "AI_QUOTA_EXCEEDED"
        assert (await client.post(MESSAGES, json=ask("Привет"))).status_code == 200


def test_concurrent_budget_reservation_failure_and_revocation(
    database, migration_config, business_client, monkeypatch
):
    command.upgrade(migration_config, "head")
    asyncio.run(
        competing(database, business_client, monkeypatch),
        loop_factory=database_loop_factory,
    )


async def competing(settings, session, monkeypatch):
    disabled = create_app(settings.model_copy(update={"ai_mode": "real"}))
    async with disabled.router.lifespan_context(disabled), session(disabled, "client") as client:
        assert (await client.get("assistant/config")).json() == {"available": False, "mode": "real"}
        assert (await client.post(MESSAGES, json=ask())).status_code == 503

    app = create_app(
        settings.model_copy(
            update={
                "ai_mode": "real",
                "llm_key": SecretStr("test-transport-only"),
                "llm_model": "test-model",
                "llm_base_url": "https://provider.invalid/v1",
                "ai_daily_tokens": RESERVATION,
            }
        )
    )
    async with (
        app.router.lifespan_context(app),
        session(app, "client") as client,
        session(app, "client") as other,
    ):
        entered = asyncio.Event()
        unblock = asyncio.Event()

        async def hold(message, context, usage):
            usage.calls += 1
            entered.set()
            await unblock.wait()
            raise GatewayError

        monkeypatch.setattr(app.state.gateway, "plan", hold)
        body = ask()
        task = asyncio.create_task(client.post(MESSAGES, json=body))
        async with asyncio.timeout(12):
            await entered.wait()
            try:
                assert (await client.post(MESSAGES, json=body)).json()["code"] == "AI_BUSY"
                assert (await client.post(MESSAGES, json=ask())).json()["code"] == "AI_BUSY"
                assert (await other.post(MESSAGES, json=ask())).status_code == 429
                uid = (await client.get(HISTORY)).json()[0]["id"]
                assert (
                    await client.request("DELETE", HISTORY + "/" + uid, json={})
                ).status_code == 409
            finally:
                unblock.set()
            assert events(await task, body)[-1]["code"] == "AI_UNAVAILABLE"
        assert (await other.post(MESSAGES, json=ask())).status_code == 429
        async with app.state.db_sessions() as db:
            row = (await db.execute(text("SELECT * FROM ai_usage"))).one()
            assert row.charged_tokens == RESERVATION and row.status == "failed" and row.calls == 1

    app = create_app(settings)
    async with app.router.lifespan_context(app), session(app, "client") as client:
        original = app.state.gateway.plan

        async def revoke(*args):
            async with app.state.db_sessions.begin() as db:
                await db.execute(text("UPDATE auth_sessions SET revoked_at=clock_timestamp()"))
            return await original(*args)

        monkeypatch.setattr(app.state.gateway, "plan", revoke)
        body = ask()
        assert events(await client.post(MESSAGES, json=body), body)[-1]["code"] == "AUTH_REQUIRED"
        assert (await client.get(HISTORY)).status_code == 401
