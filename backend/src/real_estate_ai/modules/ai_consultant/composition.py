"""Bind a model-authored reply to one search page, one listing or one published passage."""

import re
from typing import Literal

from real_estate_ai.modules.properties.public import Listing

from .contracts import GatewayError, Selection

type Mode = Literal["search", "detail", "question", "knowledge"]
SLOT = re.compile(r"(?<!\w)\{\{([a-z0-9.]+)\}\}(?!\w)")
# Factual nouns, attributes, amounts, polarity and identifiers must come from slots.
# The remaining text is conversational language, never arbitrary provider prose.
CONNECTORS = set(
    """
    а в во вы вам вас ваши вашего вашим ваших для и из к ко на о об по при от у что это этом
    здесь вот тут ещё также уже мы я если как раз когда затем сначала дальше после теперь тогда
    потом учитывая учётом с со уточнения уточнений запрос запросу условиям условия условиями
    критериям критериев параметрам фильтрам выбор подборку подборке подборки нашёл нашла
    нашлось нашлись подобрал подобрала осталось остались подходит подходят получилось нашел
    подобрались показываю покажу посмотрите взгляните присмотритесь обратите внимание показаны
    доступны доступен доступно вижу можно указано указаны рекомендую советую предложу предлагаю
    начать начните начала рассмотреть например них среди всего варианту вариант вариантов
    карточки карточках бюджета бюджет бюджете лимита пределах рамках новым нового новому обновлённым
    этого такой давайте подробнее важно учтите имейте виду удобно так следующий шаг насчёт
    поводу отдельно дополнительно заодно кроме того чтобы записи просмотр просмотра заявку
    подать оставить записаться пожалуйста плане именно же сразу отмечу объявлении присмотреться
    взглянуть вашему этим новых уточнённым выбранным найдено остаётся стоимости этому сейчас
    предложить обратить
""".split()
)
QUESTIONS = CONNECTORS | set(
    """
    какой какая какие какого какую каком каких сколько где чем ли или бы хотели хотите важнее
    удобнее удобен интересно интересует интересуют нравится выбрать выберем рассмотрим показать
    посмотреть остановиться сузить уточнить подскажите скажите уточните уточним поиск поиска
    изменить скорректировать расширить готовы увеличить поднять снизить поменять другой другую
    другие предпочтения предпочтительнее предпочитаете ориентироваться думаете расскажу
    рассказать подобрать подберём разобрать сравнить продолжить перейти обсудить проверим
    узнать район районе районы району района расположение место цену цены цене стоимость сумму
    предел ориентир комнат комнаты число количество площадь метраж тип жильё жилья купить снять
    покупка аренда покупку аренду аренды покупки квартиру дом комнату карточку объявления
    объявление объект объекте номер интереснее балкон парковка мебель животными питомцами
    согласовать время оформить варианте варианты вариантах следующем детали интересны важны
    важен важна удобны интересен интересна подойдёт подойдут нужны нужна нужен объекту квартиры
    следующим смотреть этих подробности конкретный параметр обсуждать стоит поближе запроса
    уточнять лучше нужно основной ваш этот каким параметры предпочтений комнатам
    бюджету менять
""".split()
)


def quantity(n: int, forms: tuple[str, str, str]) -> str:
    end = n % 10 if n % 100 not in range(11, 15) else 0
    return f"{n} {forms[0 if end == 1 else 1 if 2 <= end <= 4 else 2]}"


def amount(price: int, rent: bool) -> str:
    return f"{price:,} BYN".replace(",", " ") + (" в месяц" if rent else "")


FEATURE_FACTS = {
    "furnished": ("есть мебель", "без мебели", "о мебели данных нет"),
    "balcony": ("есть балкон", "балкона нет", "о балконе данных нет"),
    "parking": ("есть парковка", "парковки нет", "о парковке данных нет"),
    "pets": ("можно с животными", "с животными нельзя", "про животных нет данных"),
}
UNKNOWN_LABELS = {
    "furnished": "мебели",
    "balcony": "балкону",
    "parking": "парковке",
    "pets": "животным",
}


def catalog_facts(
    listings: list[Listing], selection: Selection, total: int | None
) -> dict[str, str]:
    facts = {}
    if total is not None:
        facts["total"] = quantity(total, ("вариант", "варианта", "вариантов"))
        if total > len(listings):
            facts["shown"] = f"первые {len(listings)}"
        if limit := selection.criteria.price_max:
            facts["budget"] = "до " + amount(limit, selection.criteria.deal == "rent")
    # Cards stay on the server. Give the writer just the two leading candidates.
    for pos, item in enumerate(listings[:2], 1):
        key = f"p{pos}"
        name = (
            f"вариант №{pos}"
            if total is not None
            else {"apartment": "квартира", "house": "дом", "room": "комната"}[item.kind]
        )
        facts[key] = f"{name} в {item.district[:-2]}ом районе"
        facts[f"{key}.price"] = amount(item.price, item.deal == "rent")
        facts[f"{key}.area"] = f"{item.area:g} м²".replace(".", ",")
        facts[f"{key}.rooms"] = quantity(item.rooms, ("комната", "комнаты", "комнат"))
        if total is None:
            facts[f"{key}.floor"] = (
                f"этаж {item.floor}" + (f" из {item.floors}" if item.floors else "")
                if item.floor
                else "этаж не указан"
            )
        for attr, (yes, no, unknown) in FEATURE_FACTS.items():
            value = getattr(item, attr)
            if attr == "pets" and item.deal != "rent":
                continue
            if total is None or value is True:
                facts[f"{key}.{attr}"] = unknown if value is None else yes if value else no
    return facts


def remove_echoes(text: str, facts: dict[str, str]) -> str:
    """Some providers repeat the start of a passage immediately before its placeholder."""
    pieces = []
    start = 0
    for match in SLOT.finditer(text):
        prefix = text[start : match.start()]
        value = facts[match[1]]
        # Drop only a verbatim leading fragment. All other prose is still validated.
        for word in re.finditer(r"(?<!\w)\w+", prefix):
            echoed = prefix[word.start() :].strip().lower()
            passage = value.lower() + " "
            if passage.startswith(echoed + " ") or (
                " " in echoed and " " + echoed + " " in passage
            ):
                prefix = prefix[: word.start()]
                break
        pieces.append(prefix + match[0])
        start = match.end()
    return "".join(pieces) + text[start:]


def ground_references(text: str, facts: dict[str, str], sentences: list[int]) -> str:
    """Map verbatim citations to the same references as explicitly marked passages."""
    expected = [f"s{i}" for i in sentences]
    if not expected or not set(expected) <= facts.keys():
        raise GatewayError
    for key in expected:
        if key not in SLOT.findall(text):
            # Only a complete cited sentence can substitute for a missing reference.
            # In particular, do not accept partial quotes that could strip a negation.
            text = re.sub(
                r"(?<!\w)" + re.escape(facts[key]) + r"(?!\w)",
                "{{" + key + "}}",
                text,
                count=1,
                flags=re.I,
            )
    if SLOT.findall(text) != expected:
        raise GatewayError
    return text


def render(text: str, facts: dict[str, str], mode: Mode) -> str:
    """Reject the entire draft before interpolation if even one sentence is ungrounded."""
    text = " ".join(text.split()).replace(": ", " — ")
    if mode == "detail":
        # Permit a paraphrase of an unknown field only if SQL actually returned NULL.
        for field, label in UNKNOWN_LABELS.items():
            if facts.get(f"p1.{field}") == FEATURE_FACTS[field][2]:
                text = re.sub(
                    rf"\bпо {label} (?:данных нет|нет данных)\b",
                    "{{p1." + field + "}}",
                    text,
                    flags=re.I,
                )

    keys = SLOT.findall(text)
    if not text or len(set(keys)) != len(keys) or not set(keys) <= facts.keys():
        raise GatewayError
    if mode == "search" and "total" not in keys:
        raise GatewayError
    if mode == "detail" and not any(k.startswith("p1.") for k in keys):
        raise GatewayError
    if mode == "question" and (keys or not text.endswith("?")):
        raise GatewayError
    if mode == "knowledge":
        # A standalone yes/no can reverse a claim depending on the user's wording.
        text = re.sub(r"^(?:да|нет),\s+(?=\{\{s)", "", text, flags=re.I)
        text = remove_echoes(text, facts)

    # Ignore dots within references such as {{p1.price}} when finding sentence boundaries.
    parts = re.split(r"(?<=[.!?])\s+", text)
    if len(parts) > 6:
        raise GatewayError
    for i, part in enumerate(parts):
        question = part.endswith("?")
        refs = SLOT.findall(part)
        # Labels are only legal immediately before a matching value.
        neutral = re.sub(
            r"\b(?:площадь|площадью)\s*[—–-]?\s*(?=\{\{p\d+\.area\}\})"
            r"|\b(?:цена|стоимость|стоит)\s*[—–-]?\s*(?=\{\{p\d+\.price\}\})",
            "",
            part,
            flags=re.I,
        )
        plain = SLOT.sub(" ", neutral[:-1] if neutral[-1] in ".!?" else neutral)
        if not re.fullmatch(r"[а-яёА-ЯЁ ,—–-]+", plain):
            raise GatewayError
        words = re.findall(r"[а-яё]+", plain.lower())
        if question:
            if refs or i != len(parts) - 1 or len(words) < 3 or not set(words) <= QUESTIONS:
                raise GatewayError
        elif not refs or not set(words) <= CONNECTORS:
            raise GatewayError
        if mode == "search":
            offers = [k for k in refs if k.startswith("p")]
            # Grouping by sentence prevents a price or feature migrating to another card.
            if offers and ("budget" in refs or any(k.split(".")[0] != offers[0] for k in offers)):
                raise GatewayError

    def substitute(match: re.Match[str]) -> str:
        value = facts[match[1]]
        if not text[: match.start()].strip() or text[: match.start()].rstrip()[-1] in ".!?":
            return value[:1].upper() + value[1:]
        return value

    result = SLOT.sub(substitute, text)
    if mode in ("detail", "search"):
        result = re.sub(
            r"\b([Ее]сть (?:балкон|парковка|мебель))(?: и |[.,] )"
            r"[Ее]сть (балкон|парковка|мебель)\b",
            r"\1 и \2",
            result,
        )
    if len(result) > 3000:
        raise GatewayError
    return result
