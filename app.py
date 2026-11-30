"""Giftly - AI Gift Recommendation Assistant (Streamlit entry point).

Run locally:  streamlit run app.py
"""
import base64
import os

import streamlit as st

try:  # local development: read GEMINI_API_KEY from a .env file if present
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from logic.conversation import handle_user_message
from logic.state_manager import init_session_state, reset_state
from prompts import AVAILABLE_VERSIONS, DEFAULT_PROMPT_VERSION
from services.llm_service import LLMService

st.set_page_config(page_title="Giftly", page_icon="🎁", layout="centered")

CSS = """
<style>
  .block-container {
    max-width: 820px;
    padding: 4.5rem 1rem 2rem 1rem;
  }
  #MainMenu, footer {visibility: hidden;}

  .giftly-header {
    display: flex;
    align-items: center;
    gap: 0.85rem;
  }
  .giftly-logo {
    width: clamp(48px, 8vw, 62px);
    height: auto;
    border-radius: 8px;
    flex-shrink: 0;
  }
  .giftly-title {
    font-size: clamp(1.55rem, 4vw, 2.1rem);
    font-weight: 700;
    margin: 0;
    color: #4B3BB5;
    line-height: 1.2;
  }
  .giftly-sub {
    color: #6B7280;
    margin: 0.15rem 0 0.25rem 0;
    font-size: clamp(0.9rem, 2.2vw, 1rem);
  }
  .gift-num {
    font-size: .75rem;
    font-weight: 700;
    letter-spacing: .08em;
    color: #7C5CFC;
  }
  .gift-price {
    display: inline-block;
    background: #F1EFFB;
    color: #4B3BB5;
    border-radius: 999px;
    padding: .15rem .7rem;
    font-size: .85rem;
    font-weight: 600;
    margin-bottom: .45rem;
    max-width: 100%;
    white-space: normal;
  }
  .gift-card-title {
    font-size: 1.05rem;
    font-weight: 650;
    margin: .15rem 0 .35rem 0;
    overflow-wrap: anywhere;
  }
  .gift-label {
    font-size: .8rem;
    font-weight: 600;
    color: #6B7280;
    margin-top: .5rem;
  }

  /* Ensure chat text and copyable gift message wrap cleanly on narrow screens */
  [data-testid="stChatMessage"] p,
  [data-testid="stCode"] pre {
    overflow-wrap: anywhere;
    word-break: break-word;
    white-space: pre-wrap;
  }

  /* Tablet & mobile: stack 3-column gift cards vertically inside chat bubbles */
  @media (max-width: 768px) {
    .block-container {
      padding: 4.25rem 0.75rem 1.5rem 0.75rem;
    }
    [data-testid="stChatMessage"] [data-testid="stHorizontalBlock"] {
      flex-direction: column !important;
      align-items: stretch !important;
      gap: 0.75rem !important;
    }
    [data-testid="stChatMessage"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
      width: 100% !important;
      flex: 0 0 auto !important;
      min-width: 100% !important;
    }
  }

  /* Mobile: stack header/Restart button cleanly and enlarge touch targets */
  @media (max-width: 640px) {
    .giftly-header {
      margin-bottom: 0.75rem;
    }
    [data-testid="stHorizontalBlock"] {
      flex-direction: column !important;
      align-items: stretch !important;
      gap: 0.75rem !important;
    }
    [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
      width: 100% !important;
      flex: 0 0 auto !important;
      min-width: 100% !important;
    }
    button[kind="secondary"] {
      min-height: 44px;
    }
  }
</style>
"""


def get_api_key():
    """Streamlit secrets (cloud) first, then environment variable (local). Never shown in the UI."""
    try:
        secrets = st.secrets
        if "GEMINI_API_KEY" in secrets:
            return secrets["GEMINI_API_KEY"]
        if "general" in secrets and "GEMINI_API_KEY" in secrets["general"]:
            return secrets["general"]["GEMINI_API_KEY"]
    except Exception:
        pass  # no secrets file configured
    return os.environ.get("GEMINI_API_KEY")


def selected_prompt_version():
    version = os.environ.get("GIFTLY_PROMPT_VERSION", DEFAULT_PROMPT_VERSION).strip().lower()
    return version if version in AVAILABLE_VERSIONS else DEFAULT_PROMPT_VERSION


def render_recommendations(result: dict):
    st.markdown("#### Your gift ideas")
    columns = st.columns(3)
    for number, (column, gift) in enumerate(zip(columns, result["gifts"]), start=1):
        price = gift["estimated_price"]
        price_text = f"{price:,.0f}" if float(price).is_integer() else f"{price:,.2f}"
        with column:
            with st.container(border=True):
                st.markdown(f"<div class='gift-num'>IDEA {number}</div>", unsafe_allow_html=True)
                st.markdown(f"<div class='gift-card-title'>{_escape(gift['name'])}</div>", unsafe_allow_html=True)
                st.markdown(
                    f"<span class='gift-price'>~{price_text} {_escape(gift['currency'])} (estimate)</span>",
                    unsafe_allow_html=True,
                )
                st.write(gift["description"])
                st.markdown("<div class='gift-label'>Why it suits them</div>", unsafe_allow_html=True)
                st.write(gift["why_suitable"])

    st.markdown("#### Your personalized gift message")
    st.code(result["gift_message"], language=None, wrap_lines=True)  # code blocks have a copy button
    st.caption(
        "AI-generated ideas. Prices are rough estimates, and availability is not checked. "
        "Please verify prices and stock before buying."
    )


def _escape(text: str) -> str:
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _logo_data_uri() -> str:
    logo_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "uqu_logo.png")
    try:
        with open(logo_path, "rb") as f:
            encoded = base64.b64encode(f.read()).decode("ascii")
        return f"data:image/png;base64,{encoded}"
    except OSError:
        return ""


def render_message(message: dict):
    with st.chat_message(message["role"], avatar="🎁" if message["role"] == "assistant" else None):
        if message.get("error"):
            st.error(message["content"])
        else:
            st.write(message["content"])
        if message.get("result"):
            render_recommendations(message["result"])


def main():
    st.markdown(CSS, unsafe_allow_html=True)
    state = init_session_state(st.session_state, selected_prompt_version())

    title_col, button_col = st.columns([4, 1], vertical_alignment="center")
    with title_col:
        logo_uri = _logo_data_uri()
        logo_html = (
            f"<img src='{logo_uri}' alt='Umm Al-Qura University' class='giftly-logo' />"
            if logo_uri
            else ""
        )
        st.markdown(
            f"<div class='giftly-header'>{logo_html}"
            "<div><p class='giftly-title'>🎁 Giftly</p>"
            "<p class='giftly-sub'>AI Gift Recommendation Assistant</p></div></div>",
            unsafe_allow_html=True,
        )
    with button_col:
        if st.button("Restart", help="Clear the conversation and start over", use_container_width=True):
            reset_state(st.session_state)
            st.rerun()
    st.caption("Chat with Giftly about who the gift is for, the occasion, their interests and your budget. "
               "Your conversation is kept only for this session.")

    for message in state["messages"]:
        render_message(message)

    prompt = st.chat_input("Type your message...", max_chars=600)
    if prompt:
        with st.chat_message("user"):
            st.write(prompt)  # shown immediately; the stored copy is rendered after the rerun
        llm = LLMService(api_key=get_api_key(), prompt_version=state["prompt_version"])
        with st.chat_message("assistant", avatar="🎁"):
            with st.spinner("Giftly is thinking..."):
                handle_user_message(state, prompt, llm)
        st.rerun()


main()
