"""Runs the real Streamlit script headlessly (AppTest) with a mocked LLM."""
import os
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from tests.conftest import extraction, make_result

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")


def test_welcome_message_shown_once_and_survives_reruns():
    at = AppTest.from_file(APP, default_timeout=20).run()
    assert not at.exception
    assert len(at.chat_message) == 1 and "Giftly" in at.chat_message[0].markdown[0].value
    at.run()  # rerun must not duplicate or reset
    assert len(at.chat_message) == 1


def test_full_conversation_renders_cards_and_message_and_restart_works():
    with patch("services.llm_service.LLMService.extract_info",
               return_value=extraction(recipient="friend", occasion="graduation", interests=["photography"],
                                       budget_amount=70, budget_currency="USD")), \
         patch("services.llm_service.LLMService.generate_recommendations",
               return_value=make_result((30, 50, 65))):
        at = AppTest.from_file(APP, default_timeout=20).run()
        at.chat_input[0].set_value("graduation gift for my friend, photography, $70").run()
        assert not at.exception
        assert at.session_state["giftly"]["status"] == "completed"
        assert any("Gift 1" in m.value for m in at.markdown)       # card content rendered
        assert any(c.value == "Happy day! Thinking of you." for c in at.code)  # gift message block
        at.button[0].click().run()
        assert at.session_state["giftly"]["status"] == "collecting"
        assert len(at.chat_message) == 1


def test_missing_api_key_shows_friendly_error_not_crash():
    env = {k: v for k, v in os.environ.items() if k != "GEMINI_API_KEY"}
    with patch.dict(os.environ, env, clear=True), patch("dotenv.load_dotenv", return_value=False):
        at = AppTest.from_file(APP, default_timeout=20).run()
        at.chat_input[0].set_value("gift for my sister").run()
        assert not at.exception
        assert len(at.error) == 1 and "API key" in at.error[0].value
        assert "Traceback" not in at.error[0].value
