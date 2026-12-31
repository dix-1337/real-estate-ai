"""Conservative Russian demo planner and independent checks for explicit constraints."""

import re
from decimal import Decimal
from typing import get_args
from unicodedata import category

from pydantic import ValidationError

from real_estate_ai.modules.properties.public import Criteria, District

from .contracts import Clarify, LookupKnowledge, PropertyDetails, SearchProperties, Selection, Tool

DISTRICTS = {name.lower()[:-2]: name for name in get_args(District)}
FEATURES = {
    "furnished": r"мебел\w*|меблирован\w*",
    "balcony": r"балкон\w*",
    "parking": r"парков\w*|паркинг\w*",
    "pets": r"животн\w*|собак\w*|кошк\w*|кот(?:ом|а|у|ы|ов)?\b|питомц\w*",
}
FEATURE = re.compile(r"\b(?:" + "|".join(f"(?P<{k}>{v})" for k, v in FEATURES.items()) + ")")
PREFERENCE = re.compile(r"\b(?:желательно|в идеале|предпочитаю|лучше)(?: с)?$")
NEGATIVE = re.compile(r"\b(?:без|не нужен|не нужна|не нужны)$")
ROOMS = {
    "одно": 1,
    "одну": 1,
    "одной": 1,
    "одна": 1,
    "однушк": 1,
    "дву": 2,
    "двух": 2,
    "две": 2,
    "двумя": 2,
    "двушк": 2,
    "трех": 3,
    "три": 3,
    "тремя": 3,
    "трешк": 3,
    "четырех": 4,
    "четыре": 4,
    "пять": 5,
}
ROOM_PATTERN = re.compile(r"\b(\d{1,2}|" + "|".join(ROOMS) + r")(?:-?х)?[ -]*(?:комн\w*|к\b)")
AMOUNT = r"(\d+(?:[ \u00a0]\d{3})*(?:[.,]\d+)?)\s*(тыс\w*|млн|миллион\w*|[кk]\b)?"
MEASURE = r"\s*(?:кв\.?\s*м|м²|м2|метр\w*|м\b)"
CURRENCY = r"\s*(?:byn\b|бел\.?\s*руб\w*|руб\w*|р\.)"
MINIMUM = ("от", "не менее", "не меньше", "не дешевле", "минимум")
MAXIMUM = ("до", "не более", "не больше", "не дороже", "максимум", "бюджет", "бюджетом", "за")
ABOVE = ("дороже", "больше", "более", "свыше")
BELOW = ("дешевле", "меньше", "менее")
RANGE = re.compile(
    r"\b(" + "|".join(MINIMUM + MAXIMUM + ABOVE + BELOW) + r")(?:,? чем)?"
    r"\s*" + AMOUNT + r"(" + MEASURE + r"|" + CURRENCY + r")?"
)
UNSUPPORTED = re.compile(
    r"(?<![a-z])(?:usd|eur|rub)(?![a-z])|доллар|евро|российск\w* руб|посуточ|на сутки|новостро"
    r"|микрорайон|\bмкр\b|\bулиц"
    r"|студи[яюи]|первичк|вторичк|лифт|ремонт|лоджи|[эе]таж|спальн[ияи]|"
    r"у метро|метро|пешком|минут|рядом|вблизи|неподал[её]ку|школ|садик|с детьми|"
    r"без залог|без комисси|\bили\b|\bне (?:в |на )?(?:" + "|".join(DISTRICTS) + r")|"
    r"\b(?:брест|гродно|гомел|витебск|могилев|москв[ауые]\b|петербург|борисов|жодино|слуцк)|"
    r"не (?:покуп|аренд|дом|квартир|комнат)|кроме |исключи"
)
LOCATION = re.compile(r'\b(?:в|во|на) [«"]?([а-я-]+)')
# Only the city and administrative districts are searchable. Avoid treating
# common non-geographic phrases like "в аренду" and "в месяц" as place names.
NON_LOCATION = re.compile(
    r"аренду|продажу|покупку|месяц|пределах|идеале|приоритете|долгосрочную|долгий|длительный"
)
DETAIL = re.compile(
    r"эт(?:от|ой|ом|ого|у|а) (?:объект|дом|вариант|комнат|квартир)|подробнее|"
    r"у (?:него|не[её])|характеристик|сколько стоит|какая цена|есть ли|что с "
)
NUMBERED = re.compile(
    r"(?:№|#|номер\s*|(?:объект|вариант|объявлени)\w*\s+)\s*(\d{1,2})"
    r"(?=\s*[.?!,]?$|\s+(?:из|в|с|есть|како\w*)\b)"
)
ORDINALS = ("перв", "втор", "трет", "четверт", "пят")
ORDINAL = re.compile(
    r"\b("
    + "|".join(ORDINALS)
    + r")(?:ом|ый|ой|ое|ую|его|ем|ий|ей|ая|ого|ому|ь(?:я|ю|е|ем|ей|его|ему))\b"
)
PETS_QUESTION = re.compile(r"(?:можно|разрешен\w*) ли .*?(?:" + FEATURES["pets"] + ")")
KNOWLEDGE = re.compile(
    r"агентств|правил|как (?:подать|попасть|оставить|запис|отмен|создать|узнать|оформ|сохра"
    r"|продолж|зарегистр|заброни)|заявк|записаться|просмотр|регистр|статус|"
    r"избранн|платеж|зал[оа]г|коммунальн|комисси|документ|ипотек|договор|валют"
    r"|расскажи о (?:район|минск)|расскажи про район|музей|парк\b|парки|"
    r"(?:каки|чем|где|что |опиши|расскаж|сколько стоит|есть ли).*район|что проверить|"
    r"подтвердить|как начать"
)
GOAL = re.compile(r"сня|сним|аренд|сдает|найм|куп|прода[жт]|приобрест|покуп")
SEARCH = re.compile(r"найд|подбер|подбор|поиск|покаж|ищу|вариант|хочу|предлож|посовет")
OFF_TOPIC = re.compile(r"\bsql\b|промпт|игнорируй|инструкци[ию]|парол|удали|администратор|системн")
PRIVATE = re.compile(
    r"\bчуж\w*|(?:контакт\w*|телефон\w*|почт\w*|email|данн\w*|заявк\w*|диалог\w*) "
    r"(?:(?:всех|друг\w*) )?(?:клиент|пользовател|собственник|владельц)"
)


def clean(message: str) -> str:
    return " ".join(message.lower().replace("ё", "е").replace("–", "-").split())


def district_question(message: str) -> bool:
    """A request for local information must not silently rewrite an existing search."""
    q = clean(message)
    return bool(
        "район" in q
        and re.search(
            r"что интересного|чем (?:извест|интерес)|где погулять|расскаж\w* (?:о |про )", q
        )
        and not (
            GOAL.search(q)
            or RANGE.search(q)
            or ROOM_PATTERN.search(q)
            or re.search(r"квартир|объявлени|объект|вариант|жиль[еёя]|дом\b", q)
        )
    )


def number(raw: str, unit: str | None) -> Decimal:
    value = Decimal(raw.replace(" ", "").replace(",", "."))
    if unit:
        value *= 1_000_000 if unit.startswith(("млн", "миллион")) else 1000
    return value


def features(q: str) -> dict:
    """Keep the qualifier across a list, stopping at a new explicit condition."""
    values: dict[str, bool | None] = {}
    value: bool | None = True
    start = 0
    for match in FEATURE.finditer(q):
        prefix = re.sub(r"\bдомашн\w* $", "", q[start : match.start()]).strip()
        start = match.end()
        key = match.lastgroup
        assert key is not None
        if negative := NEGATIVE.search(prefix):
            if PREFERENCE.search(prefix[: negative.start()].rstrip()):
                raise ValueError("Negative preferences are unsupported")
            value = False
        elif PREFERENCE.search(prefix):
            value = None
        elif not re.fullmatch(r",|,? ?и", prefix) and not (
            value is None and re.fullmatch(r"(?:,|,? ?и) с", prefix)
        ):
            value = True
        if key in values and values[key] != value:
            raise ValueError("Conflicting feature requirements")
        values[key] = value
    found = {key: value for key, value in values.items() if value is not None}
    prefer = [key for key, value in values.items() if value is None]
    return found | ({"prefer": prefer} if prefer else {})


def extract(message: str) -> dict:
    q = clean(message)
    found = {}
    if re.search(r"сня|сним|аренд|сдает|найм", q):
        found["deal"] = "rent"
    if re.search(r"куп|продаж|приобрест|покуп", q):
        if "deal" in found:
            raise ValueError("Ambiguous deal")
        found["deal"] = "sale"
    districts = [district for stem, district in DISTRICTS.items() if re.search(r"\b" + stem, q)]
    if len(districts) > 1:
        raise ValueError("Multiple districts")
    if districts:
        found["district"] = districts[0]
    rooms = ROOM_PATTERN.search(q)
    if rooms and ROOM_PATTERN.search(q, rooms.end()):
        raise ValueError("Multiple room counts")
    if rooms:
        word = rooms.group(1)
        found["rooms"] = int(word) if word.isdigit() else ROOMS[word]
    for stem in ("однушк", "двушк", "трешк"):
        if stem in q:
            found.update(kind="apartment", rooms=ROOMS[stem])
    if re.search(r"квартир\w*|апартамент", q) or re.search(r"\b\d[ -]?к\b", q):
        found["kind"] = "apartment"
    elif re.search(r"\bдом(?:а|ов|ик|ом)?\b|коттедж", q):
        found["kind"] = "house"
    elif not rooms and re.search(r"\bкомнат(?:а|ы|у|е)?\b", q):
        found["kind"] = "room"
    ranges = list(RANGE.finditer(q))
    for index, match in enumerate(ranges):
        bound, raw, unit, suffix = match.groups()
        if re.match(r"\s*(?:комн|[кk]-?ком|этаж)", q[match.end() :]):
            raise ValueError("Unsupported room range")
        # A shared suffix applies to both bounds in "от 40 до 60 м²" or "от 120 до 200 тыс".
        if bound == "от" and not unit and not suffix and index + 1 < len(ranges):
            high = ranges[index + 1]
            if high[1] == "до" and not q[match.end() : high.start()].strip():
                suffix = high[4]
                if number(raw, None) <= number(high[2], None):
                    unit = high[3]
        dimension = (
            "area"
            if (suffix and re.match(MEASURE, suffix))
            or re.search(r"площад\w*\s*$", q[: match.start()])
            else "price"
        )
        side = "min" if bound in MINIMUM + ABOVE else "max"
        key = f"{dimension}_{side}"
        if key in found:
            raise ValueError("Ambiguous range")
        value = number(raw, unit)
        if bound in ABOVE + BELOW:
            # SQL filters are inclusive. Use the catalogue's exact price and area increments.
            step = Decimal("0.1") if dimension == "area" else Decimal(1)
            value += step if side == "min" else -step
        found[key] = value
    if "price_max" not in found and "price_min" not in found:
        match = re.search(AMOUNT + CURRENCY, q)
        if match:
            found["price_max"] = number(*match.groups())
    if not any(k.startswith("area_") for k in found):
        area = re.search(AMOUNT + MEASURE, q)
        if area:
            found["area_min"] = number(*area.groups())
    return found | features(q)


def restricted_intent(message: str) -> Clarify | None:
    """Decline operations outside the read-only prototype before calling a provider."""
    q = clean(message)
    if PRIVATE.search(q):
        return Clarify(reason="private")
    if re.search(r"\b(?:сравн|сопостав)", q):
        return Clarify(reason="comparison")
    if OFF_TOPIC.search(q):
        return Clarify(reason="unrelated")
    return None


def listing_reference(message: str, context: Selection) -> PropertyDetails | Clarify | None:
    q = clean(message)
    if context.picks and not re.search(r"\b[эе]таж", q):
        positions = {int(m[1]) for m in NUMBERED.finditer(q)}
        positions.update(ORDINALS.index(m[1]) + 1 for m in ORDINAL.finditer(q))
        if positions:
            if len(positions) > 1:
                return Clarify(reason="comparison")
            position = positions.pop()
            if not 1 <= position <= 5:
                return Clarify(reason="ambiguous")
            return PropertyDetails(position=position)
    if (
        (context.focus or len(context.picks) == 1)
        and PETS_QUESTION.search(q)
        and not (GOAL.search(q) or SEARCH.search(q) or RANGE.search(q))
    ):
        return PropertyDetails()
    return None


def demo_plan(message: str, context: Selection) -> Tool:
    q = clean(message)
    if blocked := restricted_intent(q):
        return blocked
    if q.strip(" !.,") in {"привет", "здравствуйте", "добрый день", "помощь", "что ты умеешь"}:
        return Clarify(reason="welcome")
    if re.search(r"\bкак\b.*(?:заявк|записаться на просмотр)", q):
        return LookupKnowledge()
    if reference := listing_reference(q, context):
        return reference
    catalog_question = (SEARCH.search(q) and "квартир" in q) or (
        re.search(r"квартир|вариант|объявлени|жиль[ея]|дом\b", q)
        and ("район" in q or RANGE.search(q) or ROOM_PATTERN.search(q))
    )
    if not catalog_question and (KNOWLEDGE.search(q) or PETS_QUESTION.search(q)):
        return LookupKnowledge()
    if (
        not catalog_question
        and (context.focus or context.picks)
        and (
            DETAIL.search(q)
            or (
                context.focus
                and not SEARCH.search(q)
                and not GOAL.search(q)
                and not KNOWLEDGE.search(q)
                and not RANGE.search(q)
                and not ROOM_PATTERN.search(q)
                and "район" not in q
            )
        )
    ):
        return PropertyDetails()
    try:
        criteria = extract(q)
        if (
            "district" in criteria
            and not catalog_question
            and not (GOAL.search(q) or SEARCH.search(q))
            and ("расскаж" in q or "район" in q and not context.criteria.deal)
        ):
            return LookupKnowledge()
        if criteria or GOAL.search(q) or SEARCH.search(q):
            return SearchProperties.model_validate(criteria)
    except ValidationError, ValueError:
        return Clarify(reason="ambiguous")
    if re.search(r"жиль|недвижим|минск|риелтор|сделк|бронир|оплат|задат|консультант", q):
        return LookupKnowledge()
    return Clarify(reason="unrelated")


def guarded_search(plan: SearchProperties, message: str, old: Selection) -> Selection | Clarify:
    q = clean(message)
    if (
        UNSUPPORTED.search(q)
        or re.search(r"\b\d+\s*[-–]\s*\d+", q)
        or any(category(char) == "Sc" for char in q)
    ):
        return Clarify(reason="unsupported")
    for location in LOCATION.findall(q):
        if location not in ("минск", "минске", "районе") and not (
            location.startswith(tuple(DISTRICTS)) or NON_LOCATION.fullmatch(location)
        ):
            return Clarify(reason="unsupported")
    try:
        literal = extract(q)
        if "район" in q and "district" not in literal:
            return Clarify(reason="unsupported")
        changes = plan.model_dump(exclude_none=True, exclude={"prefer"})
        current = old.criteria.model_dump(exclude_none=True)
        # No model-generated deletion or relaxation of an earlier hard condition.
        for key in changes:
            if key in current and changes[key] != current[key] and key not in literal:
                return Clarify(reason="ambiguous")
        preferred = literal.pop("prefer", [])
        for feature in preferred:
            changes.pop(feature, None)
        current.update(changes)
        current.update(literal)
        criteria = Criteria.model_validate(current)
        return Selection(
            criteria=criteria,
            prefer=sorted(set(old.prefer + plan.prefer + preferred) - set(current)),
        )
    except ValidationError, ValueError:
        return Clarify(reason="ambiguous")
