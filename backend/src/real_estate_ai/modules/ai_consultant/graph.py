"""A bounded LangGraph for read-only recommendations and extractive RAG."""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import TypedDict
from uuid import UUID

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langsmith import tracing_context
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from real_estate_ai.modules.knowledge_base.public import Source, retrieve
from real_estate_ai.modules.properties.public import (
    CatalogQuery,
    Listing,
    active_by_ids,
    search,
)

from .composition import catalog_facts
from .contracts import (
    Clarify,
    GatewayError,
    LookupKnowledge,
    PropertyDetails,
    SearchProperties,
    Selection,
    Tool,
    Usage,
)
from .gateway import Gateway
from .language import guarded_search

NO_INFO = "В опубликованных материалах нет достаточных сведений для ответа на этот вопрос."
RESPONSES = {
    "welcome": "Помогу найти жильё в Минске, проверить объявление или узнать о районе. "
    "Что вас интересует — покупка или долгосрочная аренда?",
    "goal": "Вы хотите купить или снять жильё? Укажите тип жилья и бюджет в BYN.",
    "ambiguous": "Условия неоднозначны. Уточните один район, число комнат и границы бюджета. "
    "Чтобы начать с чистого листа, откройте новый диалог.",
    "unsupported": "Не могу проверить все условия по данным каталога. Могу отобрать жильё "
    "по сделке, типу, району, цене в BYN, числу комнат, площади и удобствам. "
    "Напишите уточнённый запрос.",
    "unrelated": "Я консультирую по жилью в Минске и правилам агентства. "
    "Могу подобрать объекты или рассказать, как записаться на просмотр.",
    "private": "У меня нет доступа к чужим заявкам, контактам и переписке.",
    "comparison": "Сравнение объектов в чате пока недоступно. "
    "Могу показать характеристики одного варианта по его номеру.",
}
FEATURES = {
    "balcony": "балкон",
    "parking": "парковка",
    "pets": "можно с животными",
    "furnished": "мебель",
}
KINDS = {"apartment": "квартира", "house": "дом", "room": "комната"}


class Answer(BaseModel):
    text: str
    listings: list[Listing] = Field(default_factory=list)
    sources: list[Source] = Field(default_factory=list)


class State(TypedDict, total=False):
    message: str
    selection: Selection
    tool: Tool
    answer: Answer
    total: int
    changes: list[str]


@dataclass
class Dependencies:
    sessions: async_sessionmaker[AsyncSession]
    gateway: Gateway
    usage: Usage


def filters_text(selection: Selection) -> str:
    criteria = selection.criteria
    parts = []
    if criteria.deal:
        parts.append("аренда" if criteria.deal == "rent" else "покупка")
    if criteria.kind:
        parts.append(KINDS[criteria.kind])
    if criteria.district:
        parts.append(f"{criteria.district} район")
    if criteria.rooms:
        parts.append(f"{criteria.rooms} комн.")
    for low, high, unit in [
        (criteria.price_min, criteria.price_max, "BYN"),
        (criteria.area_min, criteria.area_max, "м²"),
    ]:
        for bound, value in (("от", low), ("до", high)):
            if value is not None:
                parts.append(f"{bound} {str(value).removesuffix('.0')} {unit}")
    for key, label in FEATURES.items():
        value = getattr(criteria, key)
        if value is not None:
            parts.append(label if value else f"{label} — нет")
    text = ", ".join(parts)
    if selection.prefer:
        text += ". В приоритете " + ", ".join(FEATURES[key] for key in selection.prefer)
    return text


async def plan(state: State, runtime: Runtime[Dependencies]) -> State:
    deps = runtime.context
    selection = state["selection"]
    tool = await deps.gateway.plan(state["message"], selection, deps.usage)
    if isinstance(tool, SearchProperties):
        checked = guarded_search(tool, state["message"], selection)
        if isinstance(checked, Clarify):
            tool = checked
        else:
            selection = checked
            if not selection.criteria.deal:
                tool = Clarify(reason="goal")
    previous = state["selection"].criteria.model_dump(exclude_none=True)
    changes = [
        key
        for key, value in selection.criteria.model_dump(exclude_none=True).items()
        if previous and previous.get(key) != value
    ]
    return {"tool": tool, "selection": selection, "changes": changes}


def route(state: State) -> str:
    return type(state["tool"]).__name__


async def recommendations(state: State, runtime: Runtime[Dependencies]) -> State:
    selection = state["selection"]
    query = CatalogQuery(**selection.criteria.model_dump(), size=5, sort="price_asc")
    async with runtime.context.sessions() as db:
        page = await search(db, query, prefer=selection.prefer)
    terms = filters_text(selection)
    if not page.items:
        text = f"По условиям «{terms}» активных объявлений нет. Какие условия вы готовы изменить?"
    else:
        text = f"Подборка по условиям «{terms}». Найдено объектов — {page.total}."
        if page.total > len(page.items):
            text += f" Показываю первые {len(page.items)}."
        text += " Можно спросить подробнее о любом варианте по номеру."
    return {
        "selection": selection.model_copy(update={"picks": [p.id for p in page.items]}),
        "answer": Answer(text=text, listings=page.items),
        "total": page.total,
    }


def facts(item: Listing) -> str:
    price = f"{item.price:,}".replace(",", " ") + " BYN"
    if item.deal == "rent":
        price += " в месяц"
    lines = [
        f"{item.title}. Минск, {item.district} район, {item.address}.",
        f"Цена — {price}. Площадь — {item.area:g} м². Комнат — {item.rooms}.",
    ]
    if item.floor is not None:
        lines.append(f"Этаж — {item.floor}" + (f" из {item.floors}." if item.floors else "."))
    for key, label in FEATURES.items():
        value = getattr(item, key)
        if key == "pets" and item.deal != "rent":
            continue
        result = "нет данных" if value is None else "да" if value else "нет"
        lines.append(f"{label.capitalize()} — {result}.")
    lines.append(item.description)
    return " ".join(lines)


async def details(state: State, runtime: Runtime[Dependencies]) -> State:
    tool = state["tool"]
    assert isinstance(tool, PropertyDetails)
    context = state["selection"]
    property_id: UUID | None = context.focus
    if tool.position:
        index = tool.position - 1
        property_id = context.picks[index] if index < len(context.picks) else None
    elif property_id is None and len(context.picks) == 1:
        property_id = context.picks[0]
    if property_id is None:
        return {
            "answer": Answer(
                text="Уточните номер варианта в подборке или откройте чат из карточки."
            )
        }
    async with runtime.context.sessions() as db:
        item = (await active_by_ids(db, [property_id])).get(property_id)
    if item is None:
        return {
            "answer": Answer(text="Этот объект недоступен. Проверьте другие объявления в каталоге.")
        }
    return {
        "selection": context.model_copy(update={"focus": property_id}),
        "answer": Answer(text=facts(item), listings=[item]),
    }


async def knowledge(state: State, runtime: Runtime[Dependencies]) -> State:
    sources = await retrieve(runtime.context.sessions, state["message"])
    return {"answer": Answer(text=sources[0].body if sources else NO_INFO, sources=sources)}


def clarify(state: State) -> State:
    tool = state["tool"]
    assert isinstance(tool, Clarify)
    return {"answer": Answer(text=RESPONSES[tool.reason])}


async def generate(state: State, runtime: Runtime[Dependencies]) -> State:
    """Only this node releases a final answer. Preserve server-owned cards and citations."""
    deps = runtime.context
    gateway = deps.gateway
    answer, tool = state["answer"], state["tool"]
    if gateway.settings.ai_mode == "demo":
        return {"answer": answer}

    message, selection = state["message"], state["selection"]
    context = {
        "criteria": selection.criteria.model_dump(exclude_none=True),
        "prefer": selection.prefer,
        "changed": state["changes"],
    }
    try:
        if answer.sources:
            text = await gateway.ground(
                message, answer.sources[0].body, deps.usage, context=selection
            )
            if not text:
                return {"answer": Answer(text=NO_INFO)}
        elif answer.listings:
            mode = "detail" if isinstance(tool, PropertyDetails) else "search"
            values = catalog_facts(answer.listings, selection, state.get("total"))
            text = await gateway.compose(message, mode, values, context, deps.usage)
            if not text and mode == "detail":
                text = "В объявлении нет подтверждённых сведений по этому вопросу."
        elif isinstance(tool, SearchProperties) or (
            isinstance(tool, Clarify) and tool.reason in ("goal", "ambiguous")
        ):
            context["reason"] = tool.reason if isinstance(tool, Clarify) else "no_matches"
            text = await gateway.compose(message, "question", {}, context, deps.usage)
            if text and isinstance(tool, SearchProperties):
                text = f"По условиям «{filters_text(selection)}» активных объявлений нет. {text}"
        else:
            return {"answer": answer}
    except GatewayError:
        # A failed second call cannot trigger a retry or a new interpretation of the request.
        if answer.sources:
            return {
                "answer": Answer(
                    text="Не удалось проверить ответ по источнику. Попробуйте уточнить вопрос."
                )
            }
        text = "Не удалось подготовить развёрнутый ответ. " + answer.text
    return {"answer": answer.model_copy(update={"text": text or answer.text})}


def build_graph():
    graph = StateGraph(State, context_schema=Dependencies)
    graph.add_node("plan", plan)
    graph.add_edge(START, "plan")
    for tool, node in (
        (SearchProperties, recommendations),
        (PropertyDetails, details),
        (LookupKnowledge, knowledge),
        (Clarify, clarify),
    ):
        graph.add_node(tool.__name__, node)
        graph.add_edge(tool.__name__, "generate")
    graph.add_node("generate", generate)
    graph.add_edge("generate", END)
    graph.add_conditional_edges("plan", route)
    return graph.compile()


GRAPH = build_graph()
STEPS = {
    "SearchProperties": "Ищу в каталоге",
    "PropertyDetails": "Проверяю объявление",
    "LookupKnowledge": "Проверяю источники",
    "Clarify": "Уточняю запрос",
}


async def consult(
    deps: Dependencies, selection: Selection, message: str
) -> AsyncIterator[str | tuple[Selection, Answer]]:
    # No external tracing of private messages. The graph cannot mutate business resources.
    with tracing_context(enabled=False):
        async for part in GRAPH.astream(
            {"message": message, "selection": selection},
            config={"recursion_limit": 4},
            context=deps,
            stream_mode="updates",
        ):
            if "plan" in part:
                selection = part["plan"]["selection"]
                yield STEPS[type(part["plan"]["tool"]).__name__]
            elif "generate" in part:
                yield selection, part["generate"]["answer"]
            else:
                result = next(iter(part.values()))
                selection = result.get("selection", selection)
                if deps.gateway.settings.ai_mode == "real":
                    yield "Готовлю ответ"
