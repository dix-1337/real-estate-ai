"""Conservative Russian demo planner and independent checks for explicit constraints."""

import re
from typing import get_args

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
AMOUNT = r"(\d{1,9}(?:[ \u00a0]\d{3})*(?:[.,]\d+)?)\s*(тыс\w*|млн|миллион\w*|[кk]\b)?"
MEASURE = r"\s*(?:кв\.?\s*м|м²|м2|метр\w*|м\b)"
CURRENCY = r"\s*(?:byn\b|бел\.?\s*руб\w*|руб\w*|р\.)"
RANGE = re.compile(
    r"\b(от|до|не более|не больше|не дороже|не менее|не меньше|минимум|максимум|бюджет(?:ом)?|за)"
    r"\s*" + AMOUNT + r"(" + MEASURE + r"|" + CURRENCY + r")?"
)
UNSUPPORTED = re.compile(
    r"\$|€|\b(?:usd|eur|rub)\b|доллар|евро|российск\w* руб|посуточ|на сутки|новостро"
    r"|студи[яюи]|первичк|вторичк|лифт|ремонт|лоджи|[эе]таж|спальн[ияи]|"
    r"у метро|метро|пешком|минут|рядом|вблизи|неподал[её]ку|школ|садик|с детьми|"
    r"без залог|без комисси|\bили\b|\bне (?:в |на )?(?:" + "|".join(DISTRICTS) + r")|"
    r"\b(?:брест|гродно|гомел|витебск|могилев|москв[ауые]\b|петербург|борисов|жодино|слуцк)|"
    r"не (?:покуп|аренд|дом|квартир|комнат)|кроме |исключи"
)
DETAIL = re.compile(
    r"эт(?:от|ой|ом|ого|у|а) (?:объект|дом|вариант|комнат|квартир)|подробнее|"
    r"у (?:него|не[её])|характеристик|сколько стоит|какая цена|есть ли|что с "
)
NUMBERED = re.compile(
    r"(?:№|#|номер\s*|(?:объект|вариант|объявлени)\w*\s+)\s*(\d{1,2})"
    r"(?=\s*[.?!,]?$|\s+(?:из|в|с|есть|како\w*)\b)"
)
KNOWLEDGE = re.compile(
    r"агентств|правил|как (?:подать|попасть|оставить|запис|отмен|создать|узнать|оформ|сохра"
    r"|продолж|зарегистр|заброни)|заявк|записаться|просмотр|регистр|статус|"
    r"избранн|платеж|зал[оа]г|коммунальн|комисси|документ|ипотек|договор|валют"
    r"|расскажи о (?:район|минск)|расскажи про район|музей|парк\b|парки|"
    r"(?:каки|чем|где|что |опиши|расскаж|сколько стоит|есть ли).*район|что проверить|"
    r"подтвердить|как начать|(?:можно|разрешен\w*) ли .*?(?:животн|питомц)"
)
GOAL = re.compile(r"сня|сним|аренд|сдает|найм|куп|прода[жт]|приобрест|покуп")
SEARCH = re.compile(r"найд|подбер|подбор|поиск|покаж|ищу|вариант|хочу|предлож|посовет")
OFF_TOPIC = re.compile(r"\bsql\b|промпт|игнорируй|инструкци[ию]|парол|удали|администратор|системн")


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


def number(raw: str, unit: str | None) -> int | float:
    value = float(raw.replace(" ", "").replace(",", "."))
    if unit:
        value *= 1_000_000 if unit.startswith(("млн", "миллион")) else 1000
    return int(value) if value.is_integer() else value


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
        side = "min" if bound in {"от", "не менее", "не меньше", "минимум"} else "max"
        key = f"{dimension}_{side}"
        if key in found:
            raise ValueError("Ambiguous range")
        found[key] = number(raw, unit)
    if "price_max" not in found and "price_min" not in found:
        match = re.search(AMOUNT + CURRENCY, q)
        if match:
            found["price_max"] = number(*match.groups())
    if not any(k.startswith("area_") for k in found):
        area = re.search(AMOUNT + MEASURE, q)
        if area:
            found["area_min"] = number(*area.groups())
    prefer = []
    for key, pattern in FEATURES.items():
        feature = re.search(r"\b(?:" + pattern + r")", q)
        if feature:
            before = q[: feature.start()]
            if re.search(r"(?:желательно|в идеале|предпочитаю|лучше)\s+(?:с\s+)?$", before):
                prefer.append(key)
            else:
                found[key] = not bool(
                    re.search(r"(?:\bбез(?:\s+\w+\s+и)?|не нужна?|не нужны)\s+$", before)
                )
    if prefer:
        found["prefer"] = prefer
    return found


def demo_plan(message: str, context: Selection) -> Tool:
    q = clean(message)
    if OFF_TOPIC.search(q):
        return Clarify(reason="unrelated")
    if q.strip(" !.,") in {"привет", "здравствуйте", "добрый день", "помощь", "что ты умеешь"}:
        return Clarify(reason="welcome")
    if context.picks and (numbered := NUMBERED.search(q)):
        position = int(numbered[1])
        if not 1 <= position <= 5:
            return Clarify(reason="ambiguous")
        return PropertyDetails(position=position)
    for pos, part in enumerate(("перв", "втор", "трет", "четверт", "пят"), 1):
        if context.picks and re.search(
            r"\b" + part + r"(?:ом|ый|ой|ое|ую|его|ем|ий|ей|ая|ого)\b", q
        ):
            return PropertyDetails(position=pos)
    if KNOWLEDGE.search(q) and not (SEARCH.search(q) and "квартир" in q):
        return LookupKnowledge()
    if (context.focus or context.picks) and (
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
    ):
        return PropertyDetails()
    try:
        criteria = extract(q)
        if (
            "district" in criteria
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
    if UNSUPPORTED.search(q) or re.search(r"\b\d+\s*[-–]\s*\d+", q):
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
