"""Input validation helpers: user messages, budgets, extraction output, result prices."""
import re

MAX_MESSAGE_LENGTH = 500
MIN_BUDGET = 1
MAX_BUDGET = 100_000
MAX_INTERESTS = 10

KNOWN_CURRENCIES = {"USD", "SAR", "EUR", "GBP", "AED"}
_CURRENCY_ALIASES = {
    "$": "USD", "usd": "USD", "dollar": "USD", "dollars": "USD", "bucks": "USD",
    "sar": "SAR", "sr": "SAR", "riyal": "SAR", "riyals": "SAR",
    "€": "EUR", "eur": "EUR", "euro": "EUR", "euros": "EUR",
    "£": "GBP", "gbp": "GBP", "pound": "GBP", "pounds": "GBP",
    "aed": "AED", "dirham": "AED", "dirhams": "AED",
}


# ---------- user messages ----------

def validate_message(text):
    """Return (cleaned_text, error). error is None when the message is usable."""
    if text is None or not str(text).strip():
        return "", "Please type a message so I can help."
    cleaned = " ".join(str(text).split())  # collapse whitespace/newlines
    if len(cleaned) > MAX_MESSAGE_LENGTH:
        return cleaned, (
            f"That message is a bit long ({len(cleaned)} characters). "
            f"Please keep it under {MAX_MESSAGE_LENGTH} characters."
        )
    return cleaned, None


# ---------- budget ----------

def normalize_currency(value):
    """Map '$', 'dollars', 'sar' ... to an ISO code. Return None if unknown."""
    if not value or not isinstance(value, str):
        return None
    key = value.strip().lower().rstrip(".")
    if key in _CURRENCY_ALIASES:
        return _CURRENCY_ALIASES[key]
    if key.upper() in KNOWN_CURRENCIES:
        return key.upper()
    return None


_BUDGET_PATTERN = re.compile(
    r"(?P<sym>[$€£])?\s*(?P<num>\d[\d,]*(?:\.\d+)?)\s*(?P<word>[A-Za-z]{2,10})?"
)


def parse_budget(text):
    """Find a budget like '$70', '100 SAR' or '50' in free text.

    Returns (amount, currency); either can be None. Returns (None, None)
    when no number is found. Used as a safety net when the LLM misses it.
    """
    if not text:
        return None, None
    match = _BUDGET_PATTERN.search(text)
    if not match:
        return None, None
    amount = float(match.group("num").replace(",", ""))
    currency = normalize_currency(match.group("sym")) or normalize_currency(match.group("word"))
    # A negative sign directly before the number means an invalid budget.
    start = match.start("num")
    if start > 0 and text[start - 1] == "-":
        amount = -amount
    return amount, currency


def validate_budget(amount, currency=None):
    """Return (ok, error_message)."""
    if amount is None:
        return False, "I couldn't find a budget amount."
    try:
        amount = float(amount)
    except (TypeError, ValueError):
        return False, "The budget needs to be a number, like 50 or 200."
    if amount < MIN_BUDGET:
        return False, "The budget needs to be a positive amount (at least 1)."
    if amount > MAX_BUDGET:
        return False, f"That budget looks unusually high. Please enter an amount up to {MAX_BUDGET:,}."
    if currency is not None and normalize_currency(currency) is None:
        return False, "I don't recognise that currency. Try USD, SAR, EUR, GBP or AED."
    return True, None


def format_budget(budget: dict) -> str:
    amount, currency = budget.get("amount"), budget.get("currency")
    if amount is None:
        return "not set"
    amount_text = f"{amount:,.0f}" if float(amount).is_integer() else f"{amount:,.2f}"
    return f"{amount_text} {currency}" if currency else amount_text


# ---------- LLM extraction output ----------

def _clean_text(value, max_len=80):
    if not isinstance(value, str):
        return None
    value = " ".join(value.split())
    return value[:max_len] if value else None


def _clean_recipient(value):
    text = _clean_text(value, 60)
    if not text:
        return None
    # "my sister" -> "sister"
    return re.sub(r"^(my|your|the|a|an)\s+", "", text, flags=re.IGNORECASE) or None


def sanitize_extraction(raw) -> dict:
    """Turn whatever the LLM returned into a safe, predictable dict."""
    raw = raw if isinstance(raw, dict) else {}

    interests = []
    if isinstance(raw.get("interests"), list):
        for item in raw["interests"][:MAX_INTERESTS]:
            text = _clean_text(item, 40)
            if text:
                interests.append(text)

    amount = raw.get("budget_amount")
    if isinstance(amount, bool) or not isinstance(amount, (int, float)):
        if isinstance(amount, str):
            parsed, _ = parse_budget(amount)
            amount = parsed
        else:
            amount = None

    mode = raw.get("interests_mode")
    return {
        "recipient": _clean_recipient(raw.get("recipient")),
        "occasion": _clean_text(raw.get("occasion"), 60),
        "interests": interests,
        "interests_mode": mode if mode in ("add", "replace") else "add",
        "budget_amount": float(amount) if amount is not None else None,
        "budget_currency": normalize_currency(raw.get("budget_currency")),
        "preferences": _clean_text(raw.get("preferences"), 150),
        "off_topic": raw.get("off_topic") is True,
        "acknowledgement": _clean_text(raw.get("acknowledgement"), 160) or "",
    }


# ---------- recommendation prices ----------

def check_result_budget(result, budget: dict) -> list:
    """Return a list of human-readable budget problems (empty list = OK)."""
    problems = []
    limit, currency = budget.get("amount"), budget.get("currency")
    if limit is None:
        return problems
    for gift in result.gifts:
        if currency and gift.currency.upper() != currency.upper():
            problems.append(
                f"'{gift.name}' is priced in {gift.currency}, but the budget is in {currency}."
            )
        elif gift.estimated_price > limit:
            problems.append(
                f"'{gift.name}' is estimated at {gift.estimated_price:g} {gift.currency}, "
                f"which is over the budget of {limit:g} {currency or ''}".strip() + "."
            )
    return problems
