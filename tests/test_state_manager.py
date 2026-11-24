from logic.state_manager import (
    STATE_KEY, apply_updates, collection_status, init_session_state,
    is_complete, missing_fields, new_state, reset_state,
)
from logic.validation import sanitize_extraction


def update(state, **fields):
    return apply_updates(state, sanitize_extraction(fields))


def test_new_state_has_expected_defaults():
    s = new_state()
    assert s["recipient"] is None and s["occasion"] is None
    assert s["interests"] == []
    assert s["budget"] == {"amount": None, "currency": None}
    assert s["status"] == "collecting"
    assert s["prompt_version"] == "improved"
    assert len(s["messages"]) == 1 and s["messages"][0]["role"] == "assistant"  # welcome message


def test_init_session_state_creates_once_and_reuses():
    session = {}
    first = init_session_state(session)
    first["recipient"] = "mother"
    second = init_session_state(session)  # simulates a Streamlit rerun
    assert second is first and second["recipient"] == "mother"
    assert len(second["messages"]) == 1  # no duplicate welcome message


def test_reset_clears_state_but_keeps_prompt_version():
    session = {}
    s = init_session_state(session, "initial")
    s["recipient"] = "mother"
    s["messages"].append({"role": "user", "content": "hi"})
    fresh = reset_state(session)
    assert fresh["recipient"] is None and len(fresh["messages"]) == 1
    assert fresh["prompt_version"] == "initial"


def test_missing_fields_on_empty_state_in_ask_order(state):
    assert missing_fields(state) == ["recipient", "occasion", "interests", "budget"]
    assert not is_complete(state)


def test_missing_fields_partial(state):
    update(state, recipient="sister", occasion="birthday")
    assert missing_fields(state) == ["interests", "budget"]
    assert collection_status(state) == {
        "recipient": True, "occasion": True, "interests": False, "budget": False}


def test_budget_without_currency_reports_currency_missing(state):
    update(state, recipient="friend", occasion="graduation", interests=["travel"], budget_amount=70)
    assert missing_fields(state) == ["currency"]
    assert not is_complete(state)


def test_complete_when_all_required_fields_present(full_state):
    assert missing_fields(full_state) == [] and is_complete(full_state)


def test_optional_preferences_not_required(full_state):
    assert full_state["preferences"] is None and is_complete(full_state)


def test_multiple_fields_in_one_message(state):
    update(state, recipient="my friend", occasion="graduation",
           interests=["photography", "traveling"], budget_amount=70, budget_currency="$")
    assert state["recipient"] == "friend"  # "my" stripped
    assert state["interests"] == ["photography", "traveling"]
    assert state["budget"] == {"amount": 70.0, "currency": "USD"}
    assert is_complete(state)


def test_correction_budget_updates_only_budget(full_state):
    changes = update(full_state, budget_amount=150)
    assert full_state["budget"] == {"amount": 150.0, "currency": "SAR"}
    assert full_state["recipient"] == "sister" and full_state["occasion"] == "birthday"
    assert [c[0] for c in changes] == ["budget"]


def test_correction_recipient_and_occasion(full_state):
    update(full_state, recipient="brother")
    update(full_state, occasion="anniversary")
    assert full_state["recipient"] == "brother" and full_state["occasion"] == "anniversary"
    assert full_state["interests"] == ["books", "painting"]


def test_interests_add_and_replace(full_state):
    update(full_state, interests=["technology"], interests_mode="add")
    assert full_state["interests"] == ["books", "painting", "technology"]
    update(full_state, interests=["gaming"], interests_mode="replace")
    assert full_state["interests"] == ["gaming"]


def test_interests_not_duplicated(full_state):
    changes = update(full_state, interests=["Books"])
    assert full_state["interests"] == ["books", "painting"] and changes == []


def test_currency_only_update_keeps_amount(state):
    update(state, budget_amount=50)
    update(state, budget_currency="sar")
    assert state["budget"] == {"amount": 50.0, "currency": "SAR"}


def test_preferences_are_appended(full_state):
    update(full_state, preferences="practical")
    update(full_state, preferences="minimalist")
    assert full_state["preferences"] == "practical; minimalist"


def test_state_key_constant():
    assert STATE_KEY == "giftly"
