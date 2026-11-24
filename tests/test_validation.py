import pytest

from logic.validation import (
    MAX_MESSAGE_LENGTH, check_result_budget, format_budget, normalize_currency,
    parse_budget, sanitize_extraction, validate_budget, validate_message,
)
from models.result_schema import GiftResult, ResultFormatError
from tests.conftest import make_result


@pytest.mark.parametrize("text", ["", "   ", None, "\n\t"])
def test_empty_messages_rejected(text):
    cleaned, error = validate_message(text)
    assert error and cleaned == ""


def test_long_message_rejected():
    _, error = validate_message("a" * (MAX_MESSAGE_LENGTH + 1))
    assert error and "500" in error


def test_normal_message_cleaned():
    cleaned, error = validate_message("  I need   a gift \n now ")
    assert error is None and cleaned == "I need a gift now"


@pytest.mark.parametrize("text,amount,currency", [
    ("My budget is $70", 70, "USD"),
    ("about 100 SAR", 100, "SAR"),
    ("500 sar please", 500, "SAR"),
    ("around 1,200 dollars", 1200, "USD"),
    ("€45.50", 45.5, "EUR"),
    ("maybe 50", 50, None),
    ("-50 dollars", -50, "USD"),
])
def test_parse_budget(text, amount, currency):
    assert parse_budget(text) == (amount, currency)


def test_parse_budget_no_number():
    assert parse_budget("banana dollars") == (None, None)
    assert parse_budget("") == (None, None)


@pytest.mark.parametrize("amount", [0, -5, 0.5, 10**7, "abc", None])
def test_invalid_budgets_rejected(amount):
    ok, error = validate_budget(amount, "USD")
    assert not ok and error


def test_valid_budget_and_unknown_currency():
    assert validate_budget(50, "USD") == (True, None)
    assert validate_budget(50, None) == (True, None)
    ok, _ = validate_budget(50, "zorkmids")
    assert not ok


def test_normalize_currency():
    assert normalize_currency("$") == "USD" and normalize_currency("Riyals") == "SAR"
    assert normalize_currency("eur") == "EUR" and normalize_currency("xyz") is None
    assert normalize_currency(None) is None


def test_format_budget():
    assert format_budget({"amount": 100.0, "currency": "SAR"}) == "100 SAR"
    assert format_budget({"amount": 45.5, "currency": "USD"}) == "45.50 USD"
    assert format_budget({"amount": None, "currency": None}) == "not set"


def test_sanitize_extraction_handles_garbage():
    for garbage in (None, "text", [], 42):
        clean = sanitize_extraction(garbage)
        assert clean["recipient"] is None and clean["interests"] == [] and clean["off_topic"] is False


def test_sanitize_extraction_cleans_values():
    clean = sanitize_extraction({
        "recipient": "  my  Sister ", "interests": ["Books", "", 7, "art"], "budget_amount": "$70",
        "budget_currency": "dollars", "off_topic": "yes", "interests_mode": "weird",
    })
    assert clean["recipient"] == "Sister"
    assert clean["interests"] == ["Books", "art"]
    assert clean["budget_amount"] == 70.0 and clean["budget_currency"] == "USD"
    assert clean["off_topic"] is False and clean["interests_mode"] == "add"


# ----- result schema and budget check -----

def test_result_parses_three_gifts():
    result = GiftResult.from_dict(make_result())
    assert len(result.gifts) == 3 and result.gift_message


@pytest.mark.parametrize("bad", [
    None, {}, {"recommendations": "x"},
    {"recommendations": [], "gift_message": "hi"},
    {"recommendations": make_result()["recommendations"][:2], "gift_message": "hi"},
    {"recommendations": make_result()["recommendations"]},  # no message
])
def test_malformed_results_rejected(bad):
    with pytest.raises(ResultFormatError):
        GiftResult.from_dict(bad)


def test_result_rejects_bad_price_and_missing_field():
    data = make_result()
    data["recommendations"][0]["estimated_price"] = "free-ish"
    with pytest.raises(ResultFormatError):
        GiftResult.from_dict(data)
    data = make_result()
    del data["recommendations"][1]["why_suitable"]
    with pytest.raises(ResultFormatError):
        GiftResult.from_dict(data)


def test_numeric_string_price_accepted():
    data = make_result()
    data["recommendations"][0]["estimated_price"] = "$25"
    assert GiftResult.from_dict(data).gifts[0].estimated_price == 25.0


def test_budget_check_passes_and_fails():
    budget = {"amount": 50.0, "currency": "USD"}
    assert check_result_budget(GiftResult.from_dict(make_result((20, 30, 50))), budget) == []
    problems = check_result_budget(GiftResult.from_dict(make_result((20, 30, 80))), budget)
    assert len(problems) == 1 and "over the budget" in problems[0]


def test_budget_check_flags_wrong_currency():
    problems = check_result_budget(
        GiftResult.from_dict(make_result((20, 30, 40), currency="SAR")),
        {"amount": 50.0, "currency": "USD"})
    assert len(problems) == 3
