"""Checks the evaluation runner's own logic with a mocked LLM (these are NOT evaluation results)."""
from unittest.mock import patch

from evaluation import run_evaluation as ev
from tests.conftest import FakeLLM, extraction, make_result


def run(case_id, llm):
    case = next(c for c in ev.CASES if c["id"] == case_id)
    with patch.object(ev, "LLMService", return_value=llm), patch.object(ev.time, "sleep"):
        return ev.run_case(case, "improved", "dummy-key")


def test_case1_checks_pass_with_good_mock():
    llm = FakeLLM([extraction(recipient="friend", occasion="graduation", interests=["photography"],
                              budget_amount=70, budget_currency="USD")], [make_result((30, 50, 65))])
    checks = run(1, llm)["checks"]
    assert all(v is True for v in checks.values())


def test_case4_expects_no_result_and_a_question():
    checks = run(4, FakeLLM([extraction()]))["checks"]
    assert checks["clarification_appropriate"] and checks["result_structured"]


def test_case5_negative_budget_not_stored():
    llm = FakeLLM([extraction(off_topic=True),
                   extraction(recipient="mom", occasion="birthday", interests=["gardening"]),
                   extraction(budget_amount=-50, budget_currency="USD")])
    run_result = run(5, llm)
    assert run_result["checks"]["fields_collected_correctly"] and run_result["checks"]["clarification_appropriate"]
