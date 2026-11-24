import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

from logic.state_manager import new_state
from services.llm_service import LLMError


def make_gift(name="Gift", price=20, currency="USD"):
    return {
        "name": name,
        "estimated_price": price,
        "currency": currency,
        "description": f"A nice {name}.",
        "why_suitable": f"{name} fits the recipient.",
    }


def make_result(prices=(20, 30, 40), currency="USD"):
    return {
        "recommendations": [make_gift(f"Gift {i + 1}", p, currency) for i, p in enumerate(prices)],
        "gift_message": "Happy day! Thinking of you.",
    }


def extraction(**fields):
    """Build a fake LLM extraction answer; unspecified fields are empty."""
    base = {
        "recipient": None, "occasion": None, "interests": [], "interests_mode": "add",
        "budget_amount": None, "budget_currency": None, "preferences": None,
        "off_topic": False, "acknowledgement": "Nice!",
    }
    base.update(fields)
    return base


class FakeLLM:
    """Mocked Gemini: returns queued answers, never touches the network."""

    def __init__(self, extractions=(), recommendations=()):
        self.extractions = list(extractions)
        self.recommendations = list(recommendations)
        self.extract_calls = 0
        self.recommend_calls = 0
        self.feedback_seen = []

    def extract_info(self, state, message):
        self.extract_calls += 1
        item = self.extractions.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    def generate_recommendations(self, state, feedback=None):
        self.recommend_calls += 1
        self.feedback_seen.append(feedback)
        item = self.recommendations.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


@pytest.fixture
def state():
    return new_state()


@pytest.fixture
def full_state():
    s = new_state()
    s.update(recipient="sister", occasion="birthday", interests=["books", "painting"], awaiting=None)
    s["budget"] = {"amount": 100.0, "currency": "SAR"}
    return s
