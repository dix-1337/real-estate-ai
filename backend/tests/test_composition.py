import pytest

from real_estate_ai.modules.ai_consultant.composition import ground_references, render
from real_estate_ai.modules.ai_consultant.contracts import GatewayError

FACTS = {
    "total": "6 вариантов",
    "budget": "до 1 450 BYN в месяц",
    "p1": "вариант №1 в Ленинском районе",
    "p1.price": "1 270 BYN в месяц",
    "p1.pets": "про животных нет данных",
    "p2": "вариант №2 в Советском районе",
    "p2.price": "1 400 BYN в месяц",
}


def test_only_bound_facts_are_expanded_in_model_prose():
    text = (
        "После уточнения осталось {{total}}. Посмотрите на {{p1}} — {{p1.price}}. "
        "Какой район вам удобнее?"
    )
    assert render(text, FACTS, "search") == (
        "После уточнения осталось 6 вариантов. Посмотрите на вариант №1 в Ленинском районе "
        "— 1 270 BYN в месяц. Какой район вам удобнее?"
    )
    assert render("{{p1.pets}}.", FACTS, "detail") == "Про животных нет данных."


@pytest.mark.parametrize(
    "reply",
    [
        "Нашлось {{total}}. Посмотрите на {{p6}} — {{p6.price}}.",
        "Нашлось {{total}}. Посмотрите на {{p1}} — {{p2.price}}.",
        "Нашлось {{total}}. {{p1}} и {{p2}} — {{p1.price}}.",
        "Нашлось {{total}}. Посмотрите на {{p1}} — 500 BYN.",
        "Нашлось {{total}}. {{p1}} с бассейном и сауной.",
        "Нашлось {{total}}. Рядом есть метро.",
        "Нашлось {{total}}. Район — Центральный.",
        "Нашлось {{total}}. {{p1}} — не {{p1.price}}.",
        "Нашлось {{total}}. {{p1}} — {{budget}}.",
        "Нашлось {{total}}. {{p1}} — {{p1.price}} за сутки.",
        "Нашлось {{total}}. {{p1}} — пятьсот рублей.",
        "Нашлось {{total}}. Есть лифт?",
        "Нашлось {{total}}. Комиссия нулевая.",
        "Нашлось {{total}}. Подробности https://example.com.",
        "Нашлось {{total}}. {{s1}}.",
        "Нашлось {{total}}. <img src=x>",
        "Нашлось {{total}}. {{p1.price}}.",
        "Нашлось {{total}}. Ваша заявка принята.",
        "Нашлось {{total}} или {{total}}.",
        "Мне нравится эта квартира.",
        "{{total}}а",
    ],
)
def test_unsupported_claims_do_not_reach_the_user(reply):
    with pytest.raises(GatewayError):
        render(reply, FACTS, "search")


def test_missing_feature_is_checked_against_the_current_listing():
    reply = "Стоимость {{p1.price}}. По животным данных нет."
    assert render(reply, FACTS, "detail") == "Стоимость 1 270 BYN в месяц. Про животных нет данных."
    for known in ("можно с животными", "с животными нельзя"):
        with pytest.raises(GatewayError):
            render(reply, FACTS | {"p1.pets": known}, "detail")
    with pytest.raises(GatewayError):
        render("Площадь {{p1.price}}.", FACTS, "detail")


def test_repeated_rag_subject_is_inserted_once_and_negation_stays_intact():
    facts = {"s1": "время согласует сотрудник", "s2": "сама заявка не бронирует жильё"}
    draft = "Время {{s1}}, а сама заявка {{s2}}."
    assert render(draft, facts, "knowledge") == (
        "Время согласует сотрудник, а сама заявка не бронирует жильё."
    )
    with pytest.raises(GatewayError):
        render("Время гарантировано {{s1}}.", facts, "knowledge")


def test_clarification_cannot_claim_a_result_or_make_an_offer():
    question = "Вы хотите снять или купить жильё?"
    assert render(question, {}, "question") == question
    for unsafe in ("Вы уже купили жильё.", "Нужен бассейн?", "Что важнее? Рядом метро."):
        with pytest.raises(GatewayError):
            render(unsafe, {}, "question")


def test_verbatim_citation_must_match_the_whole_declared_sentence():
    facts = {"s1": "откройте объявление", "s2": "заявка не бронирует жильё"}
    text = "Сначала откройте объявление. Учтите, что заявка не бронирует жильё."
    anchored = ground_references(text, facts, [1, 2])
    assert render(anchored, facts, "knowledge") == text
    with pytest.raises(GatewayError):
        ground_references(text.replace("не ", ""), facts, [1, 2])
    with pytest.raises(GatewayError):
        ground_references(text, facts, [2, 1])


def test_cannot_relabel_a_negative_or_missing_feature_as_present():
    values = {"p1.balcony": "есть балкон", "p1.parking": "есть парковка"}
    text = "{{p1.balcony}}. {{p1.parking}}."
    assert render(text, values, "detail") == "Есть балкон и парковка."
    for info in ("парковки нет", "о парковке данных нет"):
        assert render(text, values | {"p1.parking": info}, "detail") == (
            "Есть балкон. " + info.capitalize() + "."
        )
