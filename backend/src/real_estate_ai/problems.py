from http import HTTPStatus

from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel


class ApplicationError(Exception):
    def __init__(self, status: HTTPStatus, code: str, *, retry_after: int | None = None):
        super().__init__(code)
        self.status = status
        self.code = code
        self.retry_after = retry_after


class Problem(BaseModel):
    type: str = "about:blank"
    title: str
    status: int
    code: str
    trace_id: str


def problem_response(
    request: Request,
    status: HTTPStatus,
    code: str,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    problem = Problem(
        title=status.phrase, status=status, code=code, trace_id=request.state.trace_id
    )
    return JSONResponse(
        problem.model_dump(),
        status_code=status,
        headers=headers,
        media_type="application/problem+json",
    )
