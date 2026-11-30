import asyncio
import json
import logging
from uuid import UUID

import pytest
from fastapi import HTTPException
from pydantic import BaseModel, ValidationError

from real_estate_ai.config import Settings
from real_estate_ai.main import create_app


async def request(app, path, *, method="GET", body=b""):
    messages = []
    sent_body = False

    async def receive():
        nonlocal sent_body
        if not sent_body:
            sent_body = True
            return {"type": "http.request", "body": body, "more_body": False}
        await asyncio.Future()

    async def send(message):
        messages.append(message)

    await app(
        {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.4"},
            "http_version": "1.1",
            "method": method,
            "scheme": "http",
            "path": path,
            "query_string": b"token=synthetic-secret",
            "headers": [
                (b"authorization", b"Bearer synthetic-secret"),
                (b"content-type", b"application/json"),
                (b"x-trace-id", b"synthetic-secret"),
            ],
        },
        receive,
        send,
    )
    start, *chunks = messages
    return (
        start["status"],
        dict(start["headers"]),
        json.loads(b"".join(chunk.get("body", b"") for chunk in chunks)),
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


def test_liveness_and_readiness_follow_lifespan():
    async def scenario():
        app = create_app()
        live = "/api/v1/health/live"
        ready = "/api/v1/health/ready"
        assert (await request(app, live))[2] == {"status": "alive"}
        status, headers, body = await request(app, ready)
        assert status == 503
        assert headers[b"content-type"] == b"application/problem+json"
        assert body["code"] == "SERVICE_UNAVAILABLE"
        async with app.router.lifespan_context(app):
            hits = await asyncio.gather(request(app, live), request(app, ready))
            assert [(status, body) for status, _, body in hits] == [
                (200, {"status": "alive"}),
                (200, {"status": "ready"}),
            ]
            assert hits[0][1][b"x-trace-id"] != hits[1][1][b"x-trace-id"]
        assert (await request(app, ready))[0] == 503

    asyncio.run(scenario())


class Payload(BaseModel):
    value: int


def test_problem_responses_and_logs_are_safe(caplog):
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
    for path, method, data, expected, code in cases:
        status, headers, body = asyncio.run(request(app, path, method=method, body=data))
        assert status == body["status"] == expected
        assert headers[b"content-type"] == b"application/problem+json"
        assert body["type"] == "about:blank"
        assert body["code"] == code
        assert body["trace_id"] == headers[b"x-trace-id"].decode()
        assert UUID(hex=body["trace_id"]).version == 4
        assert "synthetic-secret" not in json.dumps(body)
        if expected == 405:
            assert headers[b"allow"] == b"GET"

    events = [json.loads(record.message) for record in caplog.records]
    assert len(events) == len(cases)
    assert all(set(event) == {"event", "status", "trace_id"} for event in events)
    assert events[2]["status"] == 500
    assert "synthetic-secret" not in caplog.text
