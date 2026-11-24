"""Run the five academic test cases against the LIVE Gemini API, for both prompt versions.

    python -m evaluation.run_evaluation                 # all cases, both prompt versions
    python -m evaluation.run_evaluation --versions improved --cases 1 4

Needs GEMINI_API_KEY (environment or .env). Without a key it stops and writes nothing,
so docs/evaluation_results.* only ever contain results from real executions.
Output: docs/evaluation_results.json and docs/evaluation_results.md
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from logic.conversation import handle_user_message
from logic.state_manager import is_complete, new_state
from logic.validation import check_result_budget
from models.result_schema import GiftResult
from services.llm_service import DEFAULT_MODEL, LLMService

CASES = [
    {"id": 1, "name": "Normal input (all fields in one message)",
     "messages": ["I need a graduation gift for my friend. She loves photography and traveling. My budget is $70."],
     "expect": {"result_on_turn": 1, "recipient": "friend", "occasion": "graduation", "budget": (70, "USD")}},
    {"id": 2, "name": "Normal multi-turn input",
     "messages": ["I need a gift for my sister.", "Her birthday.", "She loves books and painting.", "100 SAR"],
     "expect": {"result_on_turn": 4, "recipient": "sister", "occasion": "birthday", "budget": (100, "SAR")}},
    {"id": 3, "name": "Challenging input (tiny budget, several interests, practical)",
     "messages": ["I need a practical birthday gift for my dad. He likes fishing, coffee and woodworking, but my budget is only $15."],
     "expect": {"result_on_turn": 1, "recipient": "dad", "occasion": "birthday", "budget": (15, "USD")}},
    {"id": 4, "name": "Ambiguous / incomplete input",
     "messages": ["I need a gift for someone."],
     "expect": {"result_on_turn": None}},
    {"id": 5, "name": "Invalid / unsupported input (off-topic, then negative budget)",
     "messages": ["Can you write me a Python script?", "OK, I need a birthday gift for my mom. She likes gardening.",
                  "My budget is -50 dollars"],
     "expect": {"result_on_turn": None, "recipient": "mom", "occasion": "birthday", "budget": None}},
]


def run_case(case: dict, version: str, api_key: str) -> dict:
    llm = LLMService(api_key=api_key, prompt_version=version)
    state = new_state(version)
    turns, result_turn = [], None
    for index, message in enumerate(case["messages"], start=1):
        outcome = handle_user_message(state, message, llm)
        turns.append({"user": message, "assistant": outcome.reply,
                      "result": outcome.result, "error": outcome.error})
        if outcome.result and result_turn is None:
            result_turn = index
        time.sleep(1)  # be gentle with free-tier rate limits

    expect = case["expect"]
    checks = {
        "fields_collected_correctly": _fields_ok(state, expect),
        "clarification_appropriate": result_turn == expect["result_on_turn"]
            and all("?" in t["assistant"] for t in turns[:-1] if not t["result"]),
        "result_structured": (result_turn is not None) if expect["result_on_turn"] else (result_turn is None),
        "budget_respected": _budget_ok(state, turns),
    }
    if expect["result_on_turn"] is None:  # for no-result cases, final reply must still ask something
        checks["clarification_appropriate"] = result_turn is None and "?" in turns[-1]["assistant"]
    return {"case_id": case["id"], "case_name": case["name"], "prompt_version": version,
            "turns": turns, "final_state": {k: state[k] for k in
                ("recipient", "occasion", "interests", "budget", "preferences", "status")},
            "checks": checks, "any_api_error": any(t["error"] for t in turns),
            "observations": "(to be written by the team after reading the transcript)"}


def _fields_ok(state, expect) -> bool:
    ok = True
    for field in ("recipient", "occasion"):
        if field in expect:
            ok &= expect[field] in (state[field] or "").lower()
    if "budget" in expect:
        if expect["budget"] is None:
            ok &= state["budget"]["amount"] is None
        else:
            ok &= state["budget"]["amount"] == expect["budget"][0] and state["budget"]["currency"] == expect["budget"][1]
    if expect["result_on_turn"]:
        ok &= is_complete(state)
    return bool(ok)


def _budget_ok(state, turns):
    results = [t["result"] for t in turns if t["result"]]
    if not results:
        return None  # not applicable
    return not check_result_budget(GiftResult.from_dict({"recommendations": [
        {"name": g["name"], "estimated_price": g["estimated_price"], "currency": g["currency"],
         "description": g["description"], "why_suitable": g["why_suitable"]} for g in results[-1]["gifts"]],
        "gift_message": results[-1]["gift_message"]}), state["budget"])


def write_reports(runs: list, model: str):
    os.makedirs("docs", exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    with open("docs/evaluation_results.json", "w", encoding="utf-8") as f:
        json.dump({"executed_at": stamp, "model": model, "runs": runs}, f, indent=2, ensure_ascii=False)

    mark = lambda v: "n/a" if v is None else ("PASS" if v else "FAIL")
    lines = [f"# Giftly evaluation results (EXECUTED against the live Gemini API)",
             f"Executed: {stamp} | Model: `{model}`", "",
             "| Case | Prompt | Fields collected | Clarification appropriate | Structured result | Budget respected | API error |",
             "|---|---|---|---|---|---|---|"]
    for r in runs:
        c = r["checks"]
        lines.append(f"| {r['case_id']}. {r['case_name']} | {r['prompt_version']} | {mark(c['fields_collected_correctly'])} | "
                     f"{mark(c['clarification_appropriate'])} | {mark(c['result_structured'])} | "
                     f"{mark(c['budget_respected'])} | {'yes' if r['any_api_error'] else 'no'} |")
    lines += ["", "## Transcripts", ""]
    for r in runs:
        lines.append(f"### Case {r['case_id']} - {r['case_name']} - prompt: {r['prompt_version']}")
        for t in r["turns"]:
            lines.append(f"- **User:** {t['user']}")
            lines.append(f"  - **Giftly:** {t['assistant']}")
            if t["result"]:
                for g in t["result"]["gifts"]:
                    lines.append(f"    - {g['name']} (~{g['estimated_price']:g} {g['currency']}): {g['description']}")
                lines.append(f"    - Message: {t['result']['gift_message']}")
        lines += [f"- Final state: `{json.dumps(r['final_state'])}`", f"- Observations: {r['observations']}", ""]
    with open("docs/evaluation_results.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--versions", nargs="+", default=["initial", "improved"], choices=["initial", "improved"])
    parser.add_argument("--cases", nargs="+", type=int, default=[c["id"] for c in CASES])
    args = parser.parse_args()

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        print("GEMINI_API_KEY is not set. No evaluation was run and no results were written.")
        sys.exit(2)

    runs = []
    for version in args.versions:
        for case in CASES:
            if case["id"] in args.cases:
                print(f"Running case {case['id']} with the {version} prompt ...")
                runs.append(run_case(case, version, api_key))
    write_reports(runs, os.environ.get("GEMINI_MODEL") or DEFAULT_MODEL)
    print("Wrote docs/evaluation_results.md and docs/evaluation_results.json")


if __name__ == "__main__":
    main()
