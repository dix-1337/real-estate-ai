import json
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager, closing
from http import HTTPStatus
from typing import Literal
from uuid import uuid4

import httpx
import uvicorn
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import async_sessionmaker
from starlette.exceptions import HTTPException

from real_estate_ai.config import Settings
from real_estate_ai.infrastructure.database import create_database_engine
from real_estate_ai.infrastructure.queue import create_queue
from real_estate_ai.infrastructure.storage import S3Storage
from real_estate_ai.modules.ai_consultant.gateway import Gateway
from real_estate_ai.modules.ai_consultant.router import router as assistant_router
from real_estate_ai.modules.clients.favorites import router as favorites_router
from real_estate_ai.modules.identity.profile import Profile
from real_estate_ai.modules.identity.recovery import PasswordRecovery
from real_estate_ai.modules.identity.registration import Registration
from real_estate_ai.modules.identity.router import account_router
from real_estate_ai.modules.identity.router import router as identity_router
from real_estate_ai.modules.identity.security import PasswordVerifier
from real_estate_ai.modules.identity.services import Identity
from real_estate_ai.modules.identity.verification_mail import (
    register_email_change_mail,
    register_email_change_notice,
    register_recovery_mail,
    register_verification_mail,
)
from real_estate_ai.modules.properties.admin import router as property_admin_router
from real_estate_ai.modules.properties.router import router as properties_router
from real_estate_ai.modules.requests.viewings import router as viewings_router
from real_estate_ai.problems import Problem, problem_response

logger = logging.getLogger("real_estate_ai")
http_error_codes = {
    400: "BAD_REQUEST",
    404: "RESOURCE_NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
}
forwarded_error_headers = {"allow", "retry-after", "www-authenticate"}


class Health(BaseModel):
    status: Literal["alive", "ready"]


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    engine = create_database_engine(app.state.settings)
    app.state.db_sessions = async_sessionmaker(engine, expire_on_commit=False)
    app.state.queue = create_queue(app.state.settings)
    try:
        with closing(S3Storage(app.state.settings)) as storage:
            app.state.storage = storage
            passwords = PasswordVerifier()
            await passwords.start()
            app.state.identity = Identity(
                app.state.db_sessions,
                passwords,
                app.state.settings.identity_rate_key.get_secret_value(),
            )
            app.state.registration = Registration(
                app.state.identity,
                register_verification_mail(app.state.queue, app.state.settings),
                app.state.settings.security_marker_dir,
            )
            app.state.password_recovery = PasswordRecovery(
                app.state.identity,
                register_recovery_mail(app.state.queue, app.state.settings),
                app.state.settings.security_marker_dir,
            )
            app.state.profile = Profile(
                app.state.identity,
                register_email_change_mail(app.state.queue, app.state.settings),
                register_email_change_notice(app.state.queue, app.state.settings),
                app.state.settings.security_marker_dir,
            )
            async with httpx.AsyncClient(
                follow_redirects=False, trust_env=False, timeout=18
            ) as client:
                app.state.gateway = Gateway(app.state.settings, client)
                app.state.ready = True
                yield
    finally:
        app.state.ready = False
        await engine.dispose()


def create_app(settings: Settings | None = None) -> FastAPI:
    app = FastAPI(title="Real Estate AI", version="0.1.0", lifespan=lifespan)
    app.state.settings = Settings.from_environment() if settings is None else settings
    app.state.ready = False

    @app.middleware("http")
    async def trace_request(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        trace_id = uuid4().hex
        request.state.trace_id = trace_id
        try:
            response = await call_next(request)
        except Exception:
            # Logs and responses only contain fields chosen by the application.
            response = problem_response(request, HTTPStatus.INTERNAL_SERVER_ERROR, "INTERNAL_ERROR")
        if request.url.path.startswith(
            (
                "/api/v1/auth/",
                "/api/v1/account/",
                "/api/v1/admin/",
                "/api/v1/assistant",
                "/api/v1/requests",
            )
        ):
            response.headers["Cache-Control"] = "private, no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["Referrer-Policy"] = "no-referrer"
            response.headers["X-Robots-Tag"] = "noindex"
        response.headers["X-Trace-ID"] = trace_id
        level = logging.ERROR if response.status_code >= 500 else logging.INFO
        logger.log(
            level,
            json.dumps(
                {
                    "event": "http_request_completed",
                    "trace_id": trace_id,
                    "status": response.status_code,
                }
            ),
        )
        return response

    @app.exception_handler(HTTPException)
    async def handle_http_error(request: Request, error: HTTPException) -> Response:
        status = HTTPStatus(error.status_code)
        headers = {
            name: value
            for name, value in (error.headers or {}).items()
            if name.lower() in forwarded_error_headers
        }
        code = http_error_codes.get(status, "HTTP_ERROR")
        if status >= 500:
            code = "INTERNAL_ERROR"
        return problem_response(request, status, code, headers)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, error: RequestValidationError) -> Response:
        if any(item["type"] == "json_invalid" for item in error.errors()):
            return problem_response(request, HTTPStatus.BAD_REQUEST, "BAD_REQUEST")
        return problem_response(request, HTTPStatus.UNPROCESSABLE_CONTENT, "VALIDATION_ERROR")

    @app.get("/api/v1/health/live")
    async def live() -> Health:
        return Health(status="alive")

    @app.get(
        "/api/v1/health/ready",
        response_model=Health,
        responses={
            503: {
                "description": "Application startup has not completed.",
                "content": {"application/problem+json": {"schema": Problem.model_json_schema()}},
            }
        },
    )
    async def ready(request: Request) -> Health | Response:
        if not request.app.state.ready:
            return problem_response(request, HTTPStatus.SERVICE_UNAVAILABLE, "SERVICE_UNAVAILABLE")
        return Health(status="ready")

    app.include_router(identity_router)
    app.include_router(account_router)
    app.include_router(properties_router)
    app.include_router(property_admin_router)
    app.include_router(favorites_router)
    app.include_router(viewings_router)
    app.include_router(assistant_router)
    return app


def main() -> None:
    settings = Settings.from_environment()
    logging.basicConfig(level=settings.log_level, format="%(message)s")
    logging.getLogger("botocore").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    uvicorn.run(
        create_app(settings),
        host="0.0.0.0",
        port=8000,
        loop="real_estate_ai.infrastructure.database:database_loop_factory",
        access_log=False,
        proxy_headers=False,
        server_header=False,
    )


if __name__ == "__main__":
    main()
