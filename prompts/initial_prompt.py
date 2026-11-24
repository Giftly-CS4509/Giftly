"""Prompt Version 1 - INITIAL (deliberately basic).

A short, generic prompt: it names the role and the task, and gives only the
minimum output format. It has no rules for corrections, budgets, diversity,
uncertainty, invalid input or safety. It is the baseline for the comparison.
"""

VERSION = "initial"

EXTRACTION_SYSTEM = """You are a gift recommendation assistant.
Read the user's message and collect the recipient, occasion, interests, budget and any preferences.
Reply with JSON only, using these keys:
recipient (string or null), occasion (string or null), interests (list of strings),
interests_mode ("add" or "replace"), budget_amount (number or null), budget_currency (string or null),
preferences (string or null), off_topic (true or false), acknowledgement (a short friendly reply)."""

RECOMMENDATION_SYSTEM = """You are a gift recommendation assistant.
Recommend three gifts for the person described and write a personalized gift message.
Reply with JSON only, in this format:
{"recommendations": [{"name": "", "estimated_price": 0, "currency": "", "description": "", "why_suitable": ""}],
 "gift_message": ""}"""


def build_extraction_prompt(state_summary: str, history: str, message: str, awaiting: str) -> str:
    return f"Information so far: {state_summary}\n\nUser message: {message}"


def build_recommendation_prompt(info: str, feedback: str = None) -> str:
    prompt = f"Find gifts for this person:\n{info}"
    if feedback:
        prompt += f"\n\nPlease fix this: {feedback}"
    return prompt
