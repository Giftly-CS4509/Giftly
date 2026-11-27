"""Gemini integration. Knows nothing about Streamlit or the UI.

Two jobs:
  extract_info()             -> what did the user's message add/change?
  generate_recommendations() -> three gift ideas + gift message (as a dict)

All failures are converted to LLMError with a friendly message; API keys and
stack traces are never put into messages shown to users.
"""
import json
import os
import re
import time

from prompts import DEFAULT_PROMPT_VERSION, get_prompts
from logic.validation import format_budget

DEFAULT_MODEL = "gemini-3.5-flash"  # override with the GEMINI_MODEL environment variable
REQUEST_TIMEOUT_MS = 45_000
RETRY_DELAYS = (1.0, 2.0)  # backoff seconds for transient 429/5xx/network errors


class LLMError(Exception):
    """An LLM problem with a message that is safe to show to the user."""

    def __init__(self, user_message: str, kind: str = "unknown"):
        super().__init__(user_message)
        self.user_message = user_message
        self.kind = kind  # config | auth | rate_limit | unavailable | invalid_response | unknown


class LLMService:
    def __init__(
        self,
        api_key=None,
        prompt_version=DEFAULT_PROMPT_VERSION,
        model=None,
        client=None,
        retry_delays=RETRY_DELAYS,
    ):
        self._api_key = api_key
        self._client = client  # injectable for tests
        self.model = model or os.environ.get("GEMINI_MODEL") or DEFAULT_MODEL
        self.prompt_version = prompt_version
        self.prompts = get_prompts(prompt_version)
        self.retry_delays = tuple(retry_delays)

    # ----- public API used by the controller -----

    def extract_info(self, state: dict, message: str) -> dict:
        prompt = self.prompts.build_extraction_prompt(
            state_summary=describe_state(state),
            history=format_history(state.get("messages", [])),
            message=message,
            awaiting=state.get("awaiting"),
        )
        return self._generate_json(self.prompts.EXTRACTION_SYSTEM, prompt, temperature=0.1)

    def generate_recommendations(self, state: dict, feedback: str = None) -> dict:
        prompt = self.prompts.build_recommendation_prompt(describe_state(state), feedback)
        return self._generate_json(self.prompts.RECOMMENDATION_SYSTEM, prompt, temperature=0.7)

    # ----- internals -----

    def _get_client(self):
        if self._client is None:
            if not self._api_key:
                raise LLMError(
                    "Giftly isn't connected to the AI service yet (no API key configured).",
                    kind="config",
                )
            from google import genai
            from google.genai import types

            self._client = genai.Client(
                api_key=self._api_key,
                http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MS),
            )
        return self._client

    def _generate_json(self, system: str, prompt: str, temperature: float) -> dict:
        client = self._get_client()
        from google.genai import types

        config = types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            temperature=temperature,
        )
        for attempt in range(len(self.retry_delays) + 1):
            try:
                response = client.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=config,
                )
                text = response.text
                break
            except LLMError:
                raise
            except Exception as exc:  # network, quota, auth ... never leak details
                translated = _translate_exception(exc)
                if attempt < len(self.retry_delays) and _is_retryable(exc, translated):
                    time.sleep(self.retry_delays[attempt])
                    continue
                raise translated from None
        return parse_json_response(text)


# ---------- helpers (module-level so they can be tested directly) ----------

def parse_json_response(text) -> dict:
    """Parse model output as JSON. Tolerates ```json fences and surrounding text."""
    if not isinstance(text, str) or not text.strip():
        raise LLMError("The AI service returned an empty answer. Please try again.", kind="invalid_response")
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.IGNORECASE)
    for candidate in (cleaned, _outer_braces(cleaned)):
        if candidate:
            try:
                data = json.loads(candidate)
            except json.JSONDecodeError:
                continue
            if isinstance(data, dict):
                return data
    raise LLMError(
        "I got an answer I couldn't understand. Please try again.", kind="invalid_response"
    )


def _outer_braces(text: str):
    start, end = text.find("{"), text.rfind("}")
    return text[start:end + 1] if start != -1 and end > start else None


def _is_retryable(exc: Exception, translated: LLMError) -> bool:
    """Retry only transient rate-limit, server-unavailable, or connection/timeout errors."""
    return translated.kind in ("rate_limit", "unavailable") or isinstance(exc, (ConnectionError, TimeoutError))


def _translate_exception(exc: Exception) -> LLMError:
    code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    if code in (401, 403) or "api key" in str(exc).lower():
        return LLMError("The AI service rejected the API key. Please check the configuration.", kind="auth")
    if code == 429:
        return LLMError("The AI service is busy right now (rate limit). Please wait a moment and try again.", kind="rate_limit")
    if isinstance(code, int) and code >= 500:
        return LLMError("The AI service is temporarily unavailable. Please try again shortly.", kind="unavailable")
    if code == 404:
        return LLMError("The configured AI model is not available. Please check the model setting.", kind="config")
    return LLMError("I couldn't reach the AI service. Please check your connection and try again.", kind="unknown")


def describe_state(state: dict) -> str:
    """Plain-text summary of collected information for prompts."""
    interests = ", ".join(state.get("interests") or []) or "not provided"
    return (
        f"- Recipient: {state.get('recipient') or 'not provided'}\n"
        f"- Occasion: {state.get('occasion') or 'not provided'}\n"
        f"- Interests: {interests}\n"
        f"- Budget: {format_budget(state.get('budget') or {})}\n"
        f"- Preferences: {state.get('preferences') or 'none'}"
    )


def format_history(messages: list, limit: int = 6) -> str:
    lines = []
    for m in messages[-limit:]:
        if m.get("error"):
            continue
        who = "User" if m["role"] == "user" else "Giftly"
        lines.append(f"{who}: {m['content'][:300]}")
    return "\n".join(lines)
