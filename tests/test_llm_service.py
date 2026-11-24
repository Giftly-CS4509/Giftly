"""LLM service tests using a fake Gemini client (no key, no network)."""
import pytest

from prompts import get_prompts
from services.llm_service import LLMError, LLMService, parse_json_response
from tests.conftest import extraction


class FakeResponse:
    def __init__(self, text):
        self.text = text


class FakeModels:
    def __init__(self, outcome):
        self.outcome, self.calls = outcome, []

    def generate_content(self, **kwargs):
        self.calls.append(kwargs)
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return FakeResponse(self.outcome)


class FakeClient:
    def __init__(self, outcome):
        self.models = FakeModels(outcome)


class ApiError(Exception):
    def __init__(self, code, message="secret-key-abc123 failure"):
        super().__init__(message)
        self.code = code


def test_parse_plain_fenced_and_wrapped_json():
    assert parse_json_response('{"a": 1}') == {"a": 1}
    assert parse_json_response('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json_response('Sure! {"a": 1} Hope it helps') == {"a": 1}


@pytest.mark.parametrize("bad", [None, "", "no json", "[1, 2]", '{"a": '])
def test_parse_invalid_json_raises_friendly_error(bad):
    with pytest.raises(LLMError) as err:
        parse_json_response(bad)
    assert err.value.kind == "invalid_response"


def test_extract_info_returns_parsed_dict(state):
    client = FakeClient('{"recipient": "sister"}')
    service = LLMService(client=client, model="test-model")
    assert service.extract_info(state, "gift for my sister") == {"recipient": "sister"}
    call = client.models.calls[0]
    assert call["model"] == "test-model" and "sister" in call["contents"]


def test_missing_api_key_gives_config_error(state):
    with pytest.raises(LLMError) as err:
        LLMService(api_key=None).extract_info(state, "hi")
    assert err.value.kind == "config"


@pytest.mark.parametrize("code,kind", [(401, "auth"), (403, "auth"), (429, "rate_limit"),
                                       (503, "unavailable"), (404, "config"), (400, "unknown")])
def test_api_errors_are_translated_and_never_leak_details(state, code, kind):
    service = LLMService(client=FakeClient(ApiError(code)))
    with pytest.raises(LLMError) as err:
        service.generate_recommendations(state)
    assert err.value.kind == kind
    assert "secret-key-abc123" not in err.value.user_message


def test_network_exception_is_friendly(state):
    service = LLMService(client=FakeClient(ConnectionError("dns failure at 10.0.0.1")))
    with pytest.raises(LLMError) as err:
        service.extract_info(state, "hi")
    assert "10.0.0.1" not in err.value.user_message


def test_prompt_versions_are_separate_and_improved_is_default():
    initial, improved = get_prompts("initial"), get_prompts("improved")
    assert initial.VERSION == "initial" and improved.VERSION == "improved"
    assert get_prompts("nonsense").VERSION == "improved"
    assert LLMService(client=FakeClient("{}")).prompts.VERSION == "improved"
    assert len(improved.RECOMMENDATION_SYSTEM) > 2 * len(initial.RECOMMENDATION_SYSTEM)
    for keyword in ("budget", "availability", "diversity", "SAFETY"):
        assert keyword.lower() in improved.RECOMMENDATION_SYSTEM.lower()
    assert "correction" in improved.EXTRACTION_SYSTEM.lower()


def test_prompt_version_selects_prompt_text(state):
    client = FakeClient('{"x": 1}')
    LLMService(client=client, prompt_version="initial").extract_info(state, "hi")
    assert client.models.calls[0]["config"].system_instruction.startswith("You are a gift recommendation assistant")
