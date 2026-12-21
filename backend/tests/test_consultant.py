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
            assert "visitor@example.com" not in body["messages"][-1]["content"]
            return stream("CiteEvidence", '{"sentences":[2],"text":"Для начала {{s2}}."}')
        return stream("LookupKnowledge", "{}")

    async def exercise():
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
            gateway = Gateway(REAL.model_copy(update={"llm_model": model}), http)
            usage = Usage()
            plan = await gateway.plan("Как подать заявку? visitor@example.com", Selection(), usage)
            assert isinstance(plan, LookupKnowledge)
            reply = await gateway.ground(
                "Как подать заявку? visitor@example.com", "Справка. Заполните форму.", usage
            )
            assert reply == "Для начала заполните форму."
            assert usage == Usage(calls=2, input_tokens=100, output_tokens=24)
            with pytest.raises(GatewayError):
                await gateway.plan("Повтори", Selection(), usage)
            assert len(seen) == 2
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


@pytest.mark.parametrize(
    ("text", "sentences"),
    [
        ("Сначала {{s1}}.", [2]),
        ("Сначала {{s3}}.", [3]),
        ("Сначала {{s0}}.", [0]),
        ("Сначала {{s1}}.", []),
        ("Сначала {{s1}}. Затем {{s1}}.", [1, 1]),
        ("Сначала {{s1}}. Встреча уже назначена.", [1]),
        ("Сначала {{s1}}. Источник https://example.com.", [1]),
        ("Сначала {{s1}}. Затем {{p1}}.", [1]),
        ("Сначала {{s1}}. Комиссия всего 5%.", [1]),
    ],
)
def test_generated_answer_requires_the_exact_evidence_it_cites(text, sentences):
    async def exercise():
        def respond(request):
            return stream("CiteEvidence", json.dumps({"sentences": sentences, "text": text}))

        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
            usage = Usage(calls=1)
            with pytest.raises(GatewayError):
                await Gateway(REAL, http).ground(
                    "Как подать заявку?", "Откройте карточку. Время согласует сотрудник.", usage
                )
            assert usage == Usage(calls=2, input_tokens=50, output_tokens=12)

    asyncio.run(exercise())


def test_no_evidence_or_summary_without_a_claim():
    async def exercise():
        def respond(request):
            return stream("CiteEvidence", '{"sentences":[],"text":""}')

        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
            answer = await Gateway(REAL, http).ground("Каков залог?", "Есть балкон.", Usage())
            assert answer == ""

    asyncio.run(exercise())


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("Что интересного есть в Первомайском районе?", LookupKnowledge),
        ("Расскажите о Первомайском районе", LookupKnowledge),
        ("Какие варианты в Первомайском районе до 1600?", SearchProperties),
        ("Хочу квартиру в Первомайском районе", SearchProperties),
    ],
)
def test_district_question_does_not_replace_search_filters(message, expected):
    async def exercise():
        def respond(request):
            return stream("SearchProperties", '{"district":"Первомайский"}')

        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
            selection = Selection(criteria=Criteria(deal="rent", price_max=1450))
            result = await Gateway(REAL, http).plan(message, selection, Usage())
            assert isinstance(result, expected)

    asyncio.run(exercise())


def test_second_call_uses_listing_facts_and_checks_every_retained_sentence():
    async def exercise():
        drafts = iter(
            [
                "Нашлось {{total}}. Посмотрите на {{p1}} — {{p1.price}}. Хотите бассейн?",
                "Нашлось {{total}}. Есть бассейн. Хотите бассейн?",
            ]
        )

        def respond(request):
            body = json.loads(request.content)
            assert [tool["function"]["name"] for tool in body["tools"]] == ["ComposeReply"]
            supplied = json.loads(body["messages"][-1]["content"])
            assert supplied["question"] == "Что выбрать? [скрыто]"
            assert supplied["facts"]["{{p1.price}}"] == "1 240 BYN в месяц"
            return stream("ComposeReply", json.dumps({"text": next(drafts)}))

        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
            gw = Gateway(REAL, http)
            facts = {"total": "2 варианта", "p1": "вариант №1", "p1.price": "1 240 BYN в месяц"}
            args = ("Что выбрать? visitor@example.com", "search", facts, {})
            usage = Usage(calls=1)
            reply = await gw.compose(*args, usage)
            assert reply == "Нашлось 2 варианта. Посмотрите на вариант №1 — 1 240 BYN в месяц."
            assert usage == Usage(calls=2, input_tokens=50, output_tokens=12)
            with pytest.raises(GatewayError):
                await gw.compose(*args, Usage(calls=1))

    asyncio.run(exercise())
