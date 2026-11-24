"""Controller tests with a mocked LLM (no API key, no network)."""
from logic.conversation import handle_user_message
from logic.state_manager import is_complete, missing_fields
from services.llm_service import LLMError
from tests.conftest import FakeLLM, extraction, make_result


# ----- Test case 1: everything in one message -----

def test_all_fields_in_one_message_generates_result(state):
    llm = FakeLLM(
        [extraction(recipient="friend", occasion="graduation", interests=["photography", "travel"],
                    budget_amount=70, budget_currency="USD")],
        [make_result((30, 50, 65))],
    )
    turn = handle_user_message(state, "graduation gift for my friend, photography and travel, $70", llm)
    assert turn.result and len(turn.result["gifts"]) == 3 and turn.result["gift_message"]
    assert state["status"] == "completed" and llm.recommend_calls == 1
    assert "graduation" in turn.reply and "70 USD" in turn.reply


# ----- Test case 2: multi-turn, context preserved -----

def test_multi_turn_collects_then_generates(state):
    llm = FakeLLM(
        [extraction(recipient="sister"), extraction(occasion="birthday"),
         extraction(interests=["books", "painting"]), extraction(budget_amount=100, budget_currency="SAR")],
        [make_result((40, 60, 90), "SAR")],
    )
    t1 = handle_user_message(state, "I need a gift for my sister.", llm)
    assert "occasion" in t1.reply and not t1.result
    t2 = handle_user_message(state, "Her birthday.", llm)
    assert "interests" in t2.reply
    t3 = handle_user_message(state, "She loves books and painting.", llm)
    assert "budget" in t3.reply.lower() and llm.recommend_calls == 0
    t4 = handle_user_message(state, "100 SAR", llm)
    assert t4.result and state["recipient"] == "sister" and state["interests"] == ["books", "painting"]


def test_never_asks_for_information_already_given(state):
    llm = FakeLLM([extraction(recipient="mother", occasion="birthday")])
    turn = handle_user_message(state, "birthday gift for my mother", llm)
    assert "interests" in turn.reply and "occasion" not in turn.reply.lower().split("interests")[0]
    assert missing_fields(state) == ["interests", "budget"]


# ----- Test case 4: ambiguous input -----

def test_ambiguous_input_asks_followup_not_recommendations(state):
    llm = FakeLLM([extraction()])
    turn = handle_user_message(state, "I need a gift for someone.", llm)
    assert not turn.result and llm.recommend_calls == 0
    assert "?" in turn.reply and state["status"] == "collecting"


def test_controller_not_llm_decides_completeness(state):
    """Even if the LLM says nothing is missing, code still requires all four fields."""
    llm = FakeLLM([extraction(recipient="friend", occasion="birthday")])
    turn = handle_user_message(state, "birthday gift for my friend", llm)
    assert not turn.result and llm.recommend_calls == 0


# ----- corrections -----

def test_budget_correction_after_completion_regenerates(full_state):
    full_state["status"] = "completed"
    llm = FakeLLM([extraction(budget_amount=150)], [make_result((60, 100, 140), "SAR")])
    turn = handle_user_message(full_state, "Actually, the budget is 150", llm)
    assert full_state["budget"]["amount"] == 150.0 and full_state["recipient"] == "sister"
    assert turn.result and "updated the budget to 150 SAR" in turn.reply


def test_correction_during_collection_does_not_reset(state):
    llm = FakeLLM([extraction(recipient="friend"), extraction(recipient="brother")])
    handle_user_message(state, "gift for my friend", llm)
    turn = handle_user_message(state, "I meant my brother, not my friend", llm)
    assert state["recipient"] == "brother" and "updated the recipient to brother" in turn.reply
    assert len(state["messages"]) == 5  # welcome + 2 user + 2 assistant, nothing wiped


def test_adding_interest_keeps_old_ones(full_state):
    full_state["status"] = "completed"
    llm = FakeLLM([extraction(interests=["technology"])], [make_result((40, 60, 90), "SAR")])
    handle_user_message(full_state, "She also likes technology", llm)
    assert full_state["interests"] == ["books", "painting", "technology"]


def test_no_change_after_completion_does_not_regenerate(full_state):
    full_state["status"] = "completed"
    llm = FakeLLM([extraction()])
    turn = handle_user_message(full_state, "thanks!", llm)
    assert not turn.result and llm.recommend_calls == 0


# ----- budget / currency -----

def test_budget_without_currency_asks_for_currency(state):
    llm = FakeLLM([extraction(recipient="friend", occasion="birthday", interests=["art"], budget_amount=70)])
    turn = handle_user_message(state, "birthday gift for a friend who likes art, budget 70", llm)
    assert "currency" in turn.reply.lower() and not turn.result
    assert state["awaiting"] == "currency"


def test_currency_reply_completes_budget(state):
    state.update(recipient="friend", occasion="birthday", interests=["art"], awaiting="currency")
    state["budget"]["amount"] = 70.0
    llm = FakeLLM([extraction()], [make_result((30, 50, 70), "SAR")])  # LLM missed it; fallback catches "SAR"
    turn = handle_user_message(state, "SAR", llm)
    assert state["budget"]["currency"] == "SAR" and turn.result


def test_invalid_negative_budget_is_rejected_with_clarification(state):
    state.update(recipient="mom", occasion="birthday", interests=["gardening"], awaiting="budget")
    llm = FakeLLM([extraction(budget_amount=-50, budget_currency="USD")])
    turn = handle_user_message(state, "my budget is -50 dollars", llm)
    assert state["budget"]["amount"] is None and not turn.result
    assert "positive" in turn.reply and "budget" in turn.reply.lower()


def test_unreadable_budget_answer_gets_clarification(state):
    state.update(recipient="mom", occasion="birthday", interests=["gardening"], awaiting="budget")
    llm = FakeLLM([extraction()])
    turn = handle_user_message(state, "a banana", llm)
    assert "couldn't read" in turn.reply and state["awaiting"] == "budget"


def test_over_budget_result_triggers_one_retry_then_succeeds(full_state):
    llm = FakeLLM([extraction(budget_amount=100, budget_currency="SAR")],
                  [make_result((50, 80, 400), "SAR"), make_result((50, 80, 95), "SAR")])
    turn = handle_user_message(full_state, "budget is 100 SAR", llm)
    assert turn.result and llm.recommend_calls == 2
    assert llm.feedback_seen[0] is None and "over the budget" in llm.feedback_seen[1]


def test_over_budget_twice_is_rejected_without_infinite_loop(full_state):
    bad = make_result((500, 600, 700), "SAR")
    llm = FakeLLM([extraction(budget_amount=100, budget_currency="SAR")], [bad, bad, bad])
    turn = handle_user_message(full_state, "budget is 100 SAR", llm)
    assert turn.error and not turn.result and llm.recommend_calls == 2
    assert full_state["result"] is None


def test_malformed_result_retries_once(full_state):
    llm = FakeLLM([extraction(budget_amount=100, budget_currency="SAR")],
                  [{"nonsense": True}, make_result((50, 80, 95), "SAR")])
    turn = handle_user_message(full_state, "budget is 100 SAR", llm)
    assert turn.result and llm.recommend_calls == 2 and "malformed" in llm.feedback_seen[1]


# ----- Test case 5: invalid / unsupported input -----

def test_off_topic_message_is_redirected(state):
    llm = FakeLLM([extraction(off_topic=True)])
    turn = handle_user_message(state, "write me a python script", llm)
    assert "gift" in turn.reply.lower() and "Who is the gift for" in turn.reply
    assert state["recipient"] is None and llm.recommend_calls == 0


def test_empty_and_too_long_messages_handled_without_llm(state):
    llm = FakeLLM()
    assert handle_user_message(state, "   ", llm).reply
    assert "long" in handle_user_message(state, "x" * 600, llm).reply
    assert llm.extract_calls == 0


# ----- API failures -----

def test_llm_error_on_extraction_keeps_user_message_and_shows_friendly_error(state):
    llm = FakeLLM([LLMError("The AI service is busy right now.", kind="rate_limit")])
    turn = handle_user_message(state, "gift for my sister", llm)
    assert turn.error and "busy" in turn.reply
    assert state["messages"][-2] == {"role": "user", "content": "gift for my sister"}
    assert state["messages"][-1]["error"] is True


def test_llm_error_on_generation_is_handled(full_state):
    llm = FakeLLM([extraction(budget_amount=100, budget_currency="SAR")],
                  [LLMError("The AI service is temporarily unavailable.", kind="unavailable")])
    turn = handle_user_message(full_state, "100 SAR", llm)
    assert turn.error and not turn.result and full_state["status"] != "completed"


def test_garbage_extraction_does_not_crash(state):
    llm = FakeLLM(["not a dict"])
    turn = handle_user_message(state, "hello", llm)
    assert not turn.error and "?" in turn.reply


def test_completion_condition(state):
    assert not is_complete(state)
    llm = FakeLLM([extraction(recipient="dad", occasion="eid", interests=["coffee"],
                              budget_amount=200, budget_currency="SAR")], [make_result((100, 150, 190), "SAR")])
    handle_user_message(state, "eid gift for dad, coffee lover, 200 SAR", llm)
    assert is_complete(state) and state["result"]
