"""Conversation controller: the "brain" of the task-oriented flow.

For every user message it:
  1. validates the text
  2. asks the LLM what the message adds/changes (extraction)
  3. validates the result (budget) and updates the state (corrections included)
  4. decides with EXPLICIT code whether required fields are missing
  5. asks the next follow-up question, or requests recommendations,
     checks them against the budget (one retry at most) and returns them.

The LLM never decides whether the conversation is complete - missing_fields() does.
`llm` is any object with extract_info() and generate_recommendations(), so tests
can pass a fake.
"""
from dataclasses import dataclass

from logic.state_manager import add_message, apply_updates, missing_fields
from logic.validation import (
    check_result_budget,
    format_budget,
    normalize_currency,
    parse_budget,
    sanitize_extraction,
    validate_budget,
    validate_message,
)
from models.result_schema import GiftResult, ResultFormatError
from services.llm_service import LLMError

MAX_GENERATION_ATTEMPTS = 2  # first try + exactly one retry (no infinite loops)

FIELD_LABELS = {
    "recipient": "recipient",
    "occasion": "occasion",
    "interests": "interests",
    "budget": "budget",
    "preferences": "preferences",
}


@dataclass
class TurnResult:
    """What the UI needs after one user message."""
    reply: str = ""
    result: dict = None   # recommendations dict when generated
    error: bool = False   # True when the reply is an error message


def handle_user_message(state: dict, text: str, llm) -> TurnResult:
    cleaned, problem = validate_message(text)
    if problem:
        # Not stored as a user turn, but the user always gets an explanation.
        add_message(state, "assistant", problem)
        return TurnResult(reply=problem)

    # 1) Extraction (before the message is added so history has no duplicate)
    try:
        extracted = sanitize_extraction(llm.extract_info(state, cleaned))
    except LLMError as exc:
        return _error_turn(state, cleaned, exc.user_message)

    add_message(state, "user", cleaned)

    # 2) Budget safety net and validation
    notes = []
    extracted, budget_note = _check_budget_input(state, cleaned, extracted)
    if budget_note:
        notes.append(budget_note)

    # 3) Update state (this is also how corrections work)
    was_completed = state["status"] == "completed"
    changes = apply_updates(state, extracted)

    # 4) Off-topic message with nothing useful in it
    if extracted["off_topic"] and not changes:
        reply = "I can only help with choosing gifts, so let's get back to that. " + _next_prompt(state)
        return _reply_turn(state, reply)

    # 5) Missing information -> follow-up question
    missing = missing_fields(state)
    if missing:
        state["status"] = "collecting"
        reply = _build_followup(state, extracted, changes, notes, missing[0])
        return _reply_turn(state, reply)

    # 6) Nothing new after a finished recommendation
    if was_completed and not changes:
        reply = (
            "I've already put together ideas for you. Tell me what to change "
            "(for example a new budget or another interest), or restart to begin a new gift."
        )
        return _reply_turn(state, reply)

    # 7) All required info present -> generate recommendations
    return _generate_turn(state, llm, changes, notes)


# ---------- generation with budget validation ----------

def _generate_turn(state: dict, llm, changes: list, notes: list) -> TurnResult:
    feedback = None
    last_problem = "The suggestions didn't fit your budget."
    for _attempt in range(MAX_GENERATION_ATTEMPTS):
        try:
            raw = llm.generate_recommendations(state, feedback=feedback)
            result = GiftResult.from_dict(raw)
        except LLMError as exc:
            return _error_turn(state, None, exc.user_message)
        except ResultFormatError as exc:
            feedback = f"The JSON was malformed: {exc} Return exactly 3 complete recommendations and a gift_message."
            last_problem = "I got a malformed answer from the AI."
            continue

        problems = check_result_budget(result, state["budget"])
        if not problems:
            state["status"] = "completed"
            state["awaiting"] = None
            state["result"] = result.to_dict()
            intro = _summary_sentence(state, changes, notes)
            add_message(state, "assistant", intro, result=state["result"])
            return TurnResult(reply=intro, result=state["result"])
        feedback = "Budget problems: " + " ".join(problems)
        last_problem = "The ideas I came up with went over your budget."

    message = (
        f"{last_problem} I tried twice and couldn't produce a reliable result. "
        "Please try again, or adjust the budget or interests."
    )
    state["status"] = "collecting" if missing_fields(state) else state["status"]
    return _error_turn(state, None, message, store_user=False)


# ---------- budget handling ----------

def _check_budget_input(state: dict, text: str, extracted: dict):
    """Validate any budget in the extraction; use a regex fallback when we asked about it."""
    awaiting = state.get("awaiting")
    note = None

    if extracted["budget_amount"] is None and not extracted["budget_currency"]:
        if awaiting in ("budget", "currency") and not extracted["off_topic"]:
            amount, currency = parse_budget(text)
            if amount is None and awaiting == "currency":
                currency = normalize_currency(text.strip())  # user just typed "SAR"
            if amount is not None:
                extracted["budget_amount"] = amount
            if currency:
                extracted["budget_currency"] = currency
            if amount is None and not currency:
                note = "I couldn't read that as a budget. Please give a number with a currency, like 50 USD or 200 SAR."

    if extracted["budget_amount"] is not None:
        ok, error = validate_budget(extracted["budget_amount"], extracted["budget_currency"])
        if not ok:
            extracted["budget_amount"] = None
            extracted["budget_currency"] = None
            note = error + " Please give me a budget like 50 USD or 200 SAR."

    # A currency alone only makes sense if we already know the amount.
    if extracted["budget_currency"] and extracted["budget_amount"] is None \
            and state["budget"]["amount"] is None:
        extracted["budget_currency"] = None

    return extracted, note


# ---------- wording ----------

def _build_followup(state, extracted, changes, notes, next_field) -> str:
    parts = []
    corrections = _correction_text(changes)
    if corrections:
        parts.append(corrections)
    elif extracted.get("acknowledgement") and not notes:
        parts.append(extracted["acknowledgement"])
    parts.extend(notes)
    state["awaiting"] = next_field
    parts.append(_question_for(state, next_field))
    return " ".join(parts)


def _next_prompt(state: dict) -> str:
    missing = missing_fields(state)
    if missing:
        state["awaiting"] = missing[0]
        return _question_for(state, missing[0])
    return "Tell me if you'd like to change anything about the gift you're planning."


def _question_for(state: dict, field: str) -> str:
    who = f"your {state['recipient']}" if state.get("recipient") else "them"
    if field == "recipient":
        return "Who is the gift for? (for example your sister, a friend, or a colleague)"
    if field == "occasion":
        return f"What's the occasion for {who}?"
    if field == "interests":
        return f"What are {who}'s interests or hobbies?"
    if field == "budget":
        return "What's your budget? Please include the currency, for example 50 USD or 200 SAR."
    amount = format_budget({"amount": state["budget"]["amount"], "currency": None})
    return f"Which currency is that {amount} in (for example USD or SAR)?"


def _correction_text(changes: list) -> str:
    """Tell the user what was updated when a stored value was replaced."""
    updates = []
    for field, old, new in changes:
        if field == "budget":
            if old.get("amount") is None:
                continue
            updates.append(f"budget to {format_budget(new)}")
        elif field == "interests":
            if not old:
                continue
            updates.append("interests to " + ", ".join(new))
        elif field in ("recipient", "occasion"):
            if not old:
                continue
            updates.append(f"{field} to {new}")
    return ("Got it, I've updated the " + " and ".join(updates) + ".") if updates else ""


def _summary_sentence(state: dict, changes: list, notes: list) -> str:
    corrections = _correction_text(changes)
    details = (
        f"a {state['occasion']} gift for your {state['recipient']}, who enjoys "
        f"{', '.join(state['interests'])}, with a budget of {format_budget(state['budget'])}"
    )
    if state.get("preferences"):
        details += f" (preferences: {state['preferences']})"
    prefix = corrections + " " if corrections else ""
    return f"{prefix}Here are three gift ideas for {details}."


# ---------- turn helpers ----------

def _reply_turn(state: dict, reply: str) -> TurnResult:
    add_message(state, "assistant", reply)
    return TurnResult(reply=reply)


def _error_turn(state: dict, user_text, message: str, store_user: bool = True) -> TurnResult:
    """Record an error. If the user's text was not stored yet, store it so it isn't lost."""
    if user_text is not None and store_user:
        add_message(state, "user", user_text)
        message += " (Your message wasn't processed, so please send it again.)"
    add_message(state, "assistant", message, error=True)
    return TurnResult(reply=message, error=True)
