"""Conversation state: a plain dict stored in Streamlit Session State.

All functions work on ordinary dicts, so they are easy to unit test without
Streamlit. `init_session_state` accepts anything dict-like (st.session_state).
"""
from prompts import DEFAULT_PROMPT_VERSION

STATE_KEY = "giftly"

WELCOME_MESSAGE = (
    "Hi! I'm Giftly, your personal gift assistant. I'll help you find thoughtful "
    "gift ideas based on the recipient, occasion, interests, and your budget. "
    "Let's find the perfect gift!\n\n"
    "Who are you shopping for?"
)

REQUIRED_FIELDS = ("recipient", "occasion", "interests", "budget")


def new_state(prompt_version: str = DEFAULT_PROMPT_VERSION) -> dict:
    return {
        "recipient": None,
        "occasion": None,
        "interests": [],
        "budget": {"amount": None, "currency": None},
        "preferences": None,
        "messages": [{"role": "assistant", "content": WELCOME_MESSAGE}],
        "status": "collecting",  # "collecting" -> "completed"
        "awaiting": "recipient",  # field Giftly asked about last
        "result": None,          # latest recommendations (dict) or None
        "prompt_version": prompt_version,
    }


def init_session_state(session_state, prompt_version: str = DEFAULT_PROMPT_VERSION) -> dict:
    """Create the state once; later Streamlit reruns reuse it (no resets, no duplicates)."""
    if STATE_KEY not in session_state:
        session_state[STATE_KEY] = new_state(prompt_version)
    return session_state[STATE_KEY]


def reset_state(session_state, prompt_version: str = None) -> dict:
    """Restart the conversation. Keeps the selected prompt version."""
    old = session_state.get(STATE_KEY)
    version = prompt_version or (old or {}).get("prompt_version") or DEFAULT_PROMPT_VERSION
    session_state[STATE_KEY] = new_state(version)
    return session_state[STATE_KEY]


# ---------- required-field checks (explicit application logic, not the LLM) ----------

def missing_fields(state: dict) -> list:
    """Return the missing required fields in the order they should be asked.

    A budget amount without a currency is reported as 'currency'.
    """
    missing = []
    if not state.get("recipient"):
        missing.append("recipient")
    if not state.get("occasion"):
        missing.append("occasion")
    if not state.get("interests"):
        missing.append("interests")
    budget = state.get("budget") or {}
    if budget.get("amount") is None:
        missing.append("budget")
    elif not budget.get("currency"):
        missing.append("currency")
    return missing


def is_complete(state: dict) -> bool:
    return not missing_fields(state)


def collection_status(state: dict) -> dict:
    """Which required fields are collected? e.g. {'recipient': True, ...}"""
    missing = missing_fields(state)
    return {
        "recipient": "recipient" not in missing,
        "occasion": "occasion" not in missing,
        "interests": "interests" not in missing,
        "budget": "budget" not in missing and "currency" not in missing,
    }


# ---------- updates and corrections ----------

def apply_updates(state: dict, extracted: dict) -> list:
    """Merge sanitized extraction results into the state.

    Returns a list of (field, old_value, new_value) for every field that changed,
    so the controller can tell the user what was updated (corrections).
    """
    changes = []

    for field in ("recipient", "occasion"):
        new = extracted.get(field)
        if new and new.lower() != (state.get(field) or "").lower():
            changes.append((field, state.get(field), new))
            state[field] = new

    new_interests = extracted.get("interests") or []
    if new_interests:
        old_interests = list(state.get("interests", []))
        if extracted.get("interests_mode") == "replace":
            merged = _dedupe(new_interests)
        else:
            merged = _dedupe(old_interests + new_interests)
        if [i.lower() for i in merged] != [i.lower() for i in old_interests]:
            changes.append(("interests", old_interests, merged))
            state["interests"] = merged

    budget = state["budget"]
    new_amount = extracted.get("budget_amount")
    new_currency = extracted.get("budget_currency")
    if new_amount is not None or new_currency:
        old_budget = dict(budget)
        if new_amount is not None:
            budget["amount"] = new_amount
        if new_currency:
            budget["currency"] = new_currency
        if budget != old_budget:
            changes.append(("budget", old_budget, dict(budget)))

    new_pref = extracted.get("preferences")
    if new_pref:
        old_pref = state.get("preferences")
        if not old_pref:
            state["preferences"] = new_pref
        elif new_pref.lower() not in old_pref.lower():
            state["preferences"] = f"{old_pref}; {new_pref}"
        if state["preferences"] != old_pref:
            changes.append(("preferences", old_pref, state["preferences"]))

    return changes


def _dedupe(items: list) -> list:
    seen, result = set(), []
    for item in items:
        key = item.lower()
        if key not in seen:
            seen.add(key)
            result.append(item)
    return result[:10]


def add_message(state: dict, role: str, content: str, **extra) -> None:
    message = {"role": role, "content": content}
    message.update(extra)
    state["messages"].append(message)
