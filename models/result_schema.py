"""Structured result returned by the LLM: three gift ideas + one gift message.

The LLM answers with JSON. This module turns that JSON into plain Python
objects and rejects anything malformed (so a bad response can never crash the UI).
"""
from dataclasses import dataclass, field, asdict
import re

EXPECTED_GIFT_COUNT = 3


class ResultFormatError(ValueError):
    """Raised when the model output does not match the expected structure."""


@dataclass
class GiftIdea:
    name: str
    estimated_price: float
    currency: str
    description: str
    why_suitable: str


@dataclass
class GiftResult:
    gifts: list = field(default_factory=list)  # list[GiftIdea]
    gift_message: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data) -> "GiftResult":
        """Build a GiftResult from model JSON or raise ResultFormatError."""
        if not isinstance(data, dict):
            raise ResultFormatError("Result is not a JSON object.")

        raw_gifts = data.get("recommendations", data.get("gifts"))
        if not isinstance(raw_gifts, list):
            raise ResultFormatError("Missing 'recommendations' list.")
        if len(raw_gifts) != EXPECTED_GIFT_COUNT:
            raise ResultFormatError(
                f"Expected {EXPECTED_GIFT_COUNT} recommendations, got {len(raw_gifts)}."
            )

        gifts = [_parse_gift(item, index + 1) for index, item in enumerate(raw_gifts)]

        message = data.get("gift_message")
        if not isinstance(message, str) or not message.strip():
            raise ResultFormatError("Missing 'gift_message'.")

        return cls(gifts=gifts, gift_message=message.strip())


def _parse_gift(item, position: int) -> GiftIdea:
    if not isinstance(item, dict):
        raise ResultFormatError(f"Recommendation {position} is not an object.")

    name = _required_text(item, "name", position, max_len=120)
    description = _required_text(item, "description", position, max_len=500)
    why = _required_text(item, "why_suitable", position, max_len=500)
    currency = _required_text(item, "currency", position, max_len=10).upper()
    price = _to_number(item.get("estimated_price"))
    if price is None or price < 0:
        raise ResultFormatError(f"Recommendation {position} has an invalid price.")

    return GiftIdea(
        name=name,
        estimated_price=price,
        currency=currency,
        description=description,
        why_suitable=why,
    )


def _required_text(item: dict, key: str, position: int, max_len: int) -> str:
    value = item.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ResultFormatError(f"Recommendation {position} is missing '{key}'.")
    return value.strip()[:max_len]


def _to_number(value):
    """Accept 45, 45.5, or '45' / '$45' / '45 USD'. Return None if not numeric."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        match = re.search(r"\d[\d,]*(?:\.\d+)?", value)
        if match:
            return float(match.group().replace(",", ""))
    return None
