import json
import logging
from uuid import UUID

import anyio
import pytest
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel, ValidationError

from real_estate_ai.config import Settings
from real_estate_ai.main import create_app


@pytest.fixture
def anyio_backend():
    return "asyncio"


def make_client(app):
    return AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False),
        base_url="http://test",
        headers={
            "authorization": "Bearer synthetic-secret",
            "content-type": "application/json",
            "x-trace-id": "synthetic-secret",
        },
        params={"token": "synthetic-secret"},
    )


def test_settings(monkeypatch):
    monkeypatch.delenv("REA_BACKEND_LOG_LEVEL", raising=False)
    assert Settings.from_environment().log_level == "INFO"
    monkeypatch.setenv("REA_BACKEND_LOG_LEVEL", "ERROR")
    assert Settings.from_environment().log_level == "ERROR"
    monkeypatch.setenv("REA_BACKEND_LOG_LEVEL", "synthetic-secret")
    with pytest.raises(ValidationError) as error:
        Settings.from_environment()
    assert "synthetic-secret" not in str(error.value)


@pytest.mark.anyio
async def test_liveness_and_readiness_follow_lifespan():
    app = create_app()
    live = "/api/v1/health/live"
    ready = "/api/v1/health/ready"

    async with make_client(app) as client:
        assert (await client.get(live)).json() == {"status": "alive"}
        response = await client.get(ready)
        assert response.status_code == 503
        assert response.headers["content-type"] == "application/problem+json"
        assert response.json()["code"] == "SERVICE_UNAVAILABLE"

        async with app.router.lifespan_context(app):
            hits = {}

            async def get(path):
                hits[path] = await client.get(path)

            async with anyio.create_task_group() as tasks:
                tasks.start_soon(get, live)
                tasks.start_soon(get, ready)

            assert hits[live].status_code == hits[ready].status_code == 200
            assert hits[live].json() == {"status": "alive"}
            assert hits[ready].json() == {"status": "ready"}
            assert hits[live].headers["x-trace-id"] != hits[ready].headers["x-trace-id"]

        assert (await client.get(ready)).status_code == 503


class Payload(BaseModel):
    value: int


@pytest.mark.anyio
async def test_problem_responses_and_logs_are_safe(caplog):
    app = create_app()
    caplog.set_level(logging.INFO, logger="real_estate_ai")

    @app.get("/synthetic-secret")
    async def broken():
        raise RuntimeError("synthetic-secret")

    @app.get("/forbidden")
    async def forbidden():
        raise HTTPException(403, detail="synthetic-secret")

    @app.post("/validate")
    async def validate(payload: Payload):
        return payload

    cases = [
        ("/missing", "GET", b"", 404, "RESOURCE_NOT_FOUND"),
        ("/api/v1/health/live", "POST", b"", 405, "METHOD_NOT_ALLOWED"),
        ("/synthetic-secret", "GET", b"", 500, "INTERNAL_ERROR"),
        ("/forbidden", "GET", b"", 403, "HTTP_ERROR"),
        ("/validate", "POST", b'{"value":"synthetic-secret"}', 422, "VALIDATION_ERROR"),
        ("/validate", "POST", b'{"value":"synthetic-secret"', 400, "BAD_REQUEST"),
    ]
    async with make_client(app) as client:
        for path, method, data, expected, code in cases:
            response = await client.request(method, path, content=data)
            body = response.json()
            assert response.status_code == body["status"] == expected
            assert response.headers["content-type"] == "application/problem+json"
            assert body["type"] == "about:blank"
            assert body["code"] == code
            assert body["trace_id"] == response.headers["x-trace-id"]
            assert UUID(hex=body["trace_id"]).version == 4
            assert "synthetic-secret" not in json.dumps(body)
            if expected == 405:
                assert response.headers["allow"] == "GET"

    events = [json.loads(record.message) for record in caplog.records]
    assert len(events) == len(cases)
    assert all(set(event) == {"event", "status", "trace_id"} for event in events)
    assert events[2]["status"] == 500
    assert "synthetic-secret" not in caplog.text
