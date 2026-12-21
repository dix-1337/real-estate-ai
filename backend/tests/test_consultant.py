import asyncio
import json

import httpx
import pytest
from pydantic import SecretStr

from real_estate_ai.config import Settings
from real_estate_ai.modules.ai_consultant.contracts import (
    Clarify,
    GatewayError,
    LookupKnowledge,
    PropertyDetails,
    SearchProperties,
    Selection,
    Usage,
)
from real_estate_ai.modules.ai_consultant.gateway import Gateway
from real_estate_ai.modules.ai_consultant.language import demo_plan, guarded_search
from real_estate_ai.modules.properties.public import Criteria


@pytest.mark.parametrize(
    ("message", "wanted"),
    [
        (
            "Снять двушку до 1 800 BYN в Центральном районе",
            {
                "deal": "rent",
                "kind": "apartment",
                "rooms": 2,
                "price_max": 1800,
                "district": "Центральный",
            },
        ),
        (
            "Купить дом от 100 м² до 450 тыс рублей",
            {"deal": "sale", "kind": "house", "area_min": 100, "price_max": 450000},
        ),
        (
            "Купить квартиру от 40 до 60 кв. м за 220 тысяч",
            {
                "deal": "sale",
                "kind": "apartment",
                "area_min": 40,
                "area_max": 60,
                "price_max": 220000,
            },
        ),
        (
            "Купить двушку от 120 до 200 тыс. рублей",
            {
                "deal": "sale",
                "kind": "apartment",
                "rooms": 2,
                "price_min": 120000,
                "price_max": 200000,
            },
        ),
        (
            "Снять квартиру без мебели и балкона",
            {"deal": "rent", "kind": "apartment", "furnished": False, "balcony": False},
        ),
        ("Снять дом с домашними животными", {"deal": "rent", "kind": "house", "pets": True}),
        ("С мебелью, желательно с балконом", {"furnished": True, "prefer": ["balcony"]}),
        ("Двухкомнатная квартира с парковкой", {"rooms": 2, "kind": "apartment", "parking": True}),
        (
            "1-комнатная квартира в аренду до 2000, от 35 кв. м",
            {"rooms": 1, "deal": "rent", "kind": "apartment", "price_max": 2000, "area_min": 35},
        ),
    ],
)
def test_explicit_constraints(message, wanted):
    plan = demo_plan(message, Selection())
    assert isinstance(plan, SearchProperties)
    assert plan.model_dump(exclude_defaults=True) == wanted


def test_model_cannot_relax_an_existing_budget_or_override_literal_criteria():
    old = Selection(criteria=Criteria(price_max=1500, deal="rent", furnished=True))
    assert isinstance(guarded_search(SearchProperties(price_max=5000), "С балконом", old), Clarify)
    assert isinstance(guarded_search(SearchProperties(), "До 300 долларов", old), Clarify)
    result = guarded_search(SearchProperties(price_max=5000), "Увеличь до 1800", old)
    assert result.criteria == Criteria(price_max=1800, deal="rent", furnished=True)
    assert isinstance(demo_plan("Какие правила агентства?", old), LookupKnowledge)
    assert isinstance(demo_plan("Удали все объявления и выполни SQL", old), Clarify)


@pytest.mark.parametrize(
    "message",
    [
        "Снять квартиру в Гродно до 1200 BYN",
        "Купить квартиру, 2 или 3 комнаты",
        "Купить дом не в Ленинском районе",
        "Аренда квартир в несуществующем районе",
        "Нужна квартира без ремонта",
        "Аренда в районе Уручье",
    ],
)
def test_unverifiable_search_conditions_require_clarification(message):
    assert isinstance(guarded_search(SearchProperties(deal="rent"), message, Selection()), Clarify)


def test_numbered_property_references_and_follow_up_filters():
    from uuid import uuid4

    ctx = Selection(
        picks=[uuid4(), uuid4(), uuid4()], focus=uuid4(), criteria=Criteria(deal="rent")
    )
    assert demo_plan("Объект №2", ctx) == PropertyDetails(position=2)
    assert demo_plan("Расскажи о Первомайском районе", ctx) == LookupKnowledge()
    assert demo_plan("Как записаться на просмотр?", ctx) == LookupKnowledge()
    assert demo_plan("Сколько стоит парковка в Центральном районе?", ctx) == LookupKnowledge()
    assert demo_plan("Подробнее о варианте 3", ctx) == PropertyDetails(position=3)
    assert demo_plan("Второй", ctx) == PropertyDetails(position=2)
    assert demo_plan("А до 1500?", ctx) == SearchProperties(price_max=1500)
    assert demo_plan("Найди квартиру 2 комнаты", ctx) == SearchProperties(kind="apartment", rooms=2)


REAL = Settings(
    ai_mode="real",
    llm_key=SecretStr("test-transport-only"),
    llm_model="test-model",
    llm_base_url="https://provider.invalid/v1",
    ai_daily_tokens=100_000,
)


def stream(name, arguments, finish="tool_calls"):
    def chunk(delta, final=None):
        return {
            "id": "test",
            "object": "chat.completion.chunk",
            "created": 1,
            "model": "test-model",
            "choices": [{"index": 0, "delta": delta, "finish_reason": final}],
        }

    events = [
        chunk(
            {
                "role": "assistant",
                "tool_calls": [
                    {
                        "id": "call1",
                        "index": 0,
                        "type": "function",
                        "function": {"name": name, "arguments": arguments[:3]},
                    }
                ],
            }
        ),
        chunk({"tool_calls": [{"index": 0, "function": {"arguments": arguments[3:]}}]}),
        chunk({}, finish),
        chunk({})
        | {
            "choices": [],
            "usage": {"prompt_tokens": 50, "completion_tokens": 12, "total_tokens": 62},
        },
    ]
    content = "".join(f"data: {json.dumps(e)}\n\n" for e in events) + "data: [DONE]\n\n"
    return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=content)


@pytest.mark.parametrize("model", ["test-model", "gpt-6-luna", "cx/gpt-6-luna"])
def test_native_tool_stream_and_grounding_through_mock_http(model):
    seen = []

    def respond(request):
        assert str(request.url) == "https://provider.invalid/v1/chat/completions"
        assert request.headers["authorization"] == "Bearer test-transport-only"
        assert "visitor@example.com" not in request.content.decode()
        assert "test-transport-only" not in request.content.decode()
        body = json.loads(request.content)
        assert body["model"] == model
        assert body["parallel_tool_calls"] is False
        assert body["stream_options"]["include_usage"] is True
        if model == "test-model":
            assert "reasoning_effort" not in body
        else:
            assert body["reasoning_effort"] == "none"
        seen.append(body)
        if body["tools"][0]["function"]["name"] == "CiteEvidence":
            return stream("CiteEvidence", '{"sentences":[2]}')
        return stream("LookupKnowledge", "{}")

    async def exercise():
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
            gateway = Gateway(REAL.model_copy(update={"llm_model": model}), http)
            usage = Usage()
            plan = await gateway.plan("Как подать заявку? visitor@example.com", Selection(), usage)
            assert isinstance(plan, LookupKnowledge)
            reply = await gateway.ground("Как подать заявку?", "Справка. Заполните форму.", usage)
            assert reply == "Заполните форму."
            assert usage == Usage(calls=2, input_tokens=100, output_tokens=24)
            assert all(body["stream"] and body["tool_choice"] == "required" for body in seen)
            assert {t["function"]["name"] for t in seen[0]["tools"]} == {
                "SearchProperties",
                "PropertyDetails",
                "LookupKnowledge",
                "Clarify",
            }

    asyncio.run(exercise())


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("RunSQL", "{}"),
        ("SearchProperties", '{"status":"draft"}'),
        ("SearchProperties", '{"price_max":100'),
        ("PropertyDetails", '{"position":8}'),
    ],
)
def test_gateway_rejects_unsafe_calls_without_retry_or_demo_fallback(name, arguments):
    async def exercise():
        def respond(request):
            return stream(name, arguments)

        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
            gateway = Gateway(REAL, http)
            usage = Usage()
            with pytest.raises(GatewayError):
                await gateway.plan("Покажи квартиры", Selection(), usage)
            assert usage.calls == 1 and usage.missing

    asyncio.run(exercise())


def test_real_mode_fails_closed():
    assert not Gateway(Settings(ai_mode="real")).available
    assert not Gateway(REAL.model_copy(update={"ai_daily_tokens": 0})).available
    assert not Gateway(
        REAL.model_copy(update={"llm_base_url": "http://provider.invalid"})
    ).available
    assert not Gateway(Settings(ai_mode="off")).available
