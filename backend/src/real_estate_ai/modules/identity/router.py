from collections.abc import Callable, Coroutine
from http import HTTPStatus
from typing import Any

from fastapi import APIRouter, Request, Response
from fastapi.routing import APIRoute
from pydantic import ValidationError
from sqlalchemy.exc import DBAPIError
from sqlalchemy.exc import TimeoutError as DatabaseTimeout
from starlette.requests import ClientDisconnect

from real_estate_ai.problems import ApplicationError, Problem, problem_response

from .profile import Profile
from .public import IdentityError
from .recovery import PasswordRecovery
from .registration import Registration
from .schemas import (
    Accepted,
    AccountProfile,
    ChangeEmailBody,
    ChangePasswordBody,
    ConfirmEmailBody,
    EmptyBody,
    ForgotPasswordBody,
    LoginBody,
    ProfilePatch,
    RegisterBody,
    ResendVerificationBody,
    ResetPasswordBody,
    SessionContext,
    VerifyEmailBody,
)
from .security import KdfBusy, canonical_email
from .services import Cookies, Identity

MAX_BODY = 16 * 1024
MUTATIONS = {"POST", "PUT", "PATCH", "DELETE"}


class IdentityRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def route(request: Request) -> Response:
            try:
                if request.method in MUTATIONS:
                    request = await checked_json(request, empty_only=self.body_field is None)
                return await handler(request)
            except ApplicationError as error:
                headers = (
                    {"Retry-After": str(error.retry_after)}
                    if error.retry_after is not None
                    else None
                )
                return problem_response(request, error.status, error.code, headers)
            except DBAPIError, DatabaseTimeout, KdfBusy:
                return problem_response(
                    request, HTTPStatus.SERVICE_UNAVAILABLE, "SERVICE_UNAVAILABLE"
                )

        return route


async def checked_json(request: Request, *, empty_only: bool) -> Request:
    settings = request.app.state.settings
    if request.headers.getlist("origin") != [settings.identity_origin]:
        raise IdentityError(HTTPStatus.FORBIDDEN, "CSRF_FAILED")
    content_type = request.headers.getlist("content-type")
    if (
        len(content_type) != 1
        or content_type[0].split(";", 1)[0].strip().lower() != "application/json"
    ):
        raise IdentityError(HTTPStatus.BAD_REQUEST, "BAD_REQUEST")
    body = bytearray()
    try:
        async for chunk in request.stream():
            if len(body) + len(chunk) > MAX_BODY:
                raise IdentityError(HTTPStatus.CONTENT_TOO_LARGE, "BAD_REQUEST")
            body.extend(chunk)
    except ClientDisconnect as error:
        raise IdentityError(HTTPStatus.BAD_REQUEST, "BAD_REQUEST") from error

    # FastAPI does not parse a body when the action has no request model.
    # Accept both the absent body and the empty object sent by the browser.
    if empty_only and body:
        try:
            EmptyBody.model_validate_json(body)
        except ValidationError as error:
            if any(item["type"] == "json_invalid" for item in error.errors(include_input=False)):
                raise IdentityError(HTTPStatus.BAD_REQUEST, "BAD_REQUEST") from error
            raise IdentityError(HTTPStatus.UNPROCESSABLE_CONTENT, "VALIDATION_ERROR") from error

    delivered = False

    async def receive():
        nonlocal delivered
        if delivered:
            return await request.receive()
        delivered = True
        return {"type": "http.request", "body": bytes(body), "more_body": False}

    return Request(request.scope, receive)


def cookie_names(request: Request) -> tuple[str, str]:
    if request.app.state.settings.identity_secure:
        return "__Host-session", "__Host-guest"
    return "rea_session", "rea_guest"


def cookies(request: Request) -> Cookies:
    auth, guest = cookie_names(request)
    return Cookies(request.cookies.get(auth), request.cookies.get(guest))


def cookie_options(request: Request):
    return {
        "httponly": True,
        "secure": request.app.state.settings.identity_secure,
        "samesite": "lax",
        "path": "/",
    }


def peer(request: Request) -> str:
    # Uvicorn's proxy-header handling is disabled. Next is the peer in Compose.
    return request.client.host if request.client is not None else "unknown"


def csrf_header(request: Request) -> str | None:
    values = request.headers.getlist("x-csrf-token")
    return values[0] if len(values) == 1 else None


def identity(request: Request) -> Identity:
    return request.app.state.identity


def registration(request: Request) -> Registration:
    return request.app.state.registration


def password_recovery(request: Request) -> PasswordRecovery:
    return request.app.state.password_recovery


def profile(request: Request) -> Profile:
    return request.app.state.profile


def validated_email(email: str) -> str:
    try:
        return canonical_email(email)
    except ValueError as error:
        raise IdentityError(HTTPStatus.UNPROCESSABLE_CONTENT, "VALIDATION_ERROR") from error


error_responses = {
    code.value: {
        "description": code.phrase,
        "content": {"application/problem+json": {"schema": Problem.model_json_schema()}},
    }
    for code in (
        HTTPStatus.BAD_REQUEST,
        HTTPStatus.UNAUTHORIZED,
        HTTPStatus.FORBIDDEN,
        HTTPStatus.CONTENT_TOO_LARGE,
        HTTPStatus.UNPROCESSABLE_CONTENT,
        HTTPStatus.TOO_MANY_REQUESTS,
        HTTPStatus.SERVICE_UNAVAILABLE,
    )
}
router = APIRouter(prefix="/api/v1/auth", route_class=IdentityRoute, responses=error_responses)
account_router = APIRouter(
    prefix="/api/v1/account",
    route_class=IdentityRoute,
    responses={
        **error_responses,
        409: {
            "description": "Conflict",
            "content": {"application/problem+json": {"schema": Problem.model_json_schema()}},
        },
    },
)


@router.post("/bootstrap")
async def bootstrap(request: Request, response: Response, body: EmptyBody) -> SessionContext:
    result = await identity(request).bootstrap(cookies(request), peer(request))
    _, guest = cookie_names(request)
    if result.token is not None:
        response.set_cookie(guest, result.token, max_age=result.max_age, **cookie_options(request))
    # A delayed bootstrap response must never overwrite an auth cookie issued by login.
    return result.session.context()


@router.post("/login")
async def login(request: Request, response: Response, body: LoginBody) -> SessionContext:
    result = await identity(request).login(
        cookies(request),
        peer(request),
        validated_email(body.email),
        body.password.get_secret_value(),
        csrf_header(request),
        request.state.trace_id,
    )
    auth, guest = cookie_names(request)
    assert result.token is not None
    response.set_cookie(auth, result.token, max_age=result.max_age, **cookie_options(request))
    response.delete_cookie(guest, **cookie_options(request))
    return result.session.context()


@router.post("/logout", status_code=204)
async def logout(request: Request, body: EmptyBody) -> Response:
    await identity(request).logout(cookies(request), peer(request), csrf_header(request))
    auth, guest = cookie_names(request)
    response = Response(status_code=204)
    response.delete_cookie(auth, **cookie_options(request))
    # Clear a stray guest cookie as well; logout never restores an earlier guest.
    response.delete_cookie(guest, **cookie_options(request))
    return response


@router.get("/me")
async def me(request: Request) -> AccountProfile:
    return await identity(request).me(cookies(request), peer(request))


@router.post("/register", status_code=202)
async def register(request: Request, body: RegisterBody) -> Accepted:
    await registration(request).register(
        cookies(request),
        csrf_header(request),
        peer(request),
        validated_email(body.email),
        body.password.get_secret_value(),
        body.consent_version,
        request.state.trace_id,
    )
    return Accepted()


@router.post("/resend-verification", status_code=202)
async def resend_verification(request: Request, body: ResendVerificationBody) -> Accepted:
    await registration(request).resend(
        cookies(request), csrf_header(request), peer(request), validated_email(body.email)
    )
    return Accepted()


@router.post("/verify-email", status_code=204)
async def verify_email(request: Request, body: VerifyEmailBody) -> Response:
    await registration(request).verify(
        cookies(request),
        csrf_header(request),
        peer(request),
        body.token.get_secret_value(),
        body.password.get_secret_value(),
        request.state.trace_id,
    )
    return Response(status_code=204)


@router.post("/forgot-password", status_code=202)
async def forgot_password(request: Request, body: ForgotPasswordBody) -> Accepted:
    await password_recovery(request).request(
        cookies(request),
        csrf_header(request),
        peer(request),
        validated_email(body.email),
        request.state.trace_id,
    )
    return Accepted()


@router.post("/reset-password", status_code=204)
async def reset_password(request: Request, body: ResetPasswordBody) -> Response:
    await password_recovery(request).reset(
        cookies(request),
        csrf_header(request),
        peer(request),
        body.token.get_secret_value(),
        body.new_password.get_secret_value(),
        request.state.trace_id,
    )
    return Response(status_code=204)


@account_router.patch("/profile")
async def update_profile(request: Request, body: ProfilePatch) -> AccountProfile:
    return await profile(request).patch(cookies(request), csrf_header(request), peer(request), body)


def clear_account_cookie(request: Request) -> Response:
    response = Response(status_code=204)
    auth, _ = cookie_names(request)
    response.delete_cookie(auth, **cookie_options(request))
    return response


@account_router.post("/change-password", status_code=204)
async def change_password(request: Request, body: ChangePasswordBody) -> Response:
    await profile(request).change_password(
        cookies(request),
        csrf_header(request),
        peer(request),
        body.current_password.get_secret_value(),
        body.new_password.get_secret_value(),
        request.state.trace_id,
    )
    return clear_account_cookie(request)


@account_router.post("/change-email", status_code=202)
async def change_email(request: Request, body: ChangeEmailBody) -> Accepted:
    await profile(request).request_email(
        cookies(request),
        csrf_header(request),
        peer(request),
        body.current_password.get_secret_value(),
        validated_email(body.new_email),
    )
    return Accepted()


@account_router.post("/confirm-email", status_code=204)
async def confirm_email(request: Request, body: ConfirmEmailBody) -> Response:
    await profile(request).confirm_email(
        cookies(request),
        csrf_header(request),
        peer(request),
        body.token.get_secret_value(),
        request.state.trace_id,
    )
    return clear_account_cookie(request)
