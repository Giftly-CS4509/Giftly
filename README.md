# 🎁 Giftly - AI Gift Recommendation Assistant

**Course:** CS4509 - LLM Applications | **Track C:** Task-Oriented Chatbot

## 1. Project overview
Giftly is a conversational assistant that helps you choose a gift. Instead of a long form, you chat naturally.
Giftly collects the recipient, occasion, interests and budget, asks follow-up questions for anything missing,
accepts corrections, and finishes with **three gift ideas** and a **personalized gift message**.
It is an academic prototype: the ideas are AI-generated suggestions, not verified products.

## 2. Objectives
Demonstrate conversational information gathering, multi-turn context, state management, missing-information
detection, clarification questions, user corrections, structured final output, prompt engineering
(initial vs improved), automated testing and responsible-AI practices.

## 3. Features
- Multi-turn chat; several fields can be given in one message
- **Explicit** required-field check in code (the LLM never decides completeness)
- Corrections ("Actually the budget is $100", "I meant my brother") update the state without a reset
- Budget validation (positive number, currency required) and a check that suggested prices fit the budget, with **one** retry
- Three-card result view + separate copyable gift message
- Restart button, loading spinner, friendly error messages (no keys or stack traces shown)
- Two prompt versions (`initial`, `improved`) selectable with an environment variable

## 4. Architecture
```
User -> Streamlit chat UI (app.py)
     -> Conversation controller (logic/conversation.py)
     -> State manager (logic/state_manager.py, Streamlit Session State)
     -> LLM service + prompts (services/llm_service.py, prompts/)
     -> Gemini API
     -> Response processing & validation (models/result_schema.py, logic/validation.py)
     -> Streamlit UI
```
Per message: validate text -> LLM extracts what the message adds/changes (JSON) -> validate budget -> update state ->
`missing_fields()` decides -> ask the next question **or** generate recommendations -> validate JSON structure and
prices against the budget (retry once) -> show result.
Design decision: follow-up questions are chosen by code (never asks for known info); the LLM supplies the short
friendly acknowledgement and does the extraction and recommendations.

## 5. Technology stack
Python 3.11+ (tested on 3.12), Streamlit, `google-genai` (official Google SDK), Streamlit Session State,
built-in `json`, pytest, `python-dotenv` (local `.env` only), Git/GitHub.

## 6. Project structure
```
Giftly/
├── app.py                     # Streamlit UI and entry point
├── logic/
│   ├── conversation.py        # controller: the task-oriented flow
│   ├── state_manager.py       # state dict, missing fields, corrections
│   └── validation.py          # message, budget, extraction, price checks
├── services/llm_service.py    # Gemini calls, JSON parsing, error translation
├── prompts/
│   ├── initial_prompt.py      # Prompt version 1 (basic)
│   ├── improved_prompt.py     # Prompt version 2 (default)
│   └── __init__.py            # version selection
├── models/result_schema.py    # structured result + validation
├── tests/                     # pytest suite (mocked LLM, no API key needed)
├── evaluation/run_evaluation.py   # live 5-case, 2-prompt evaluation
├── docs/                      # report outline, presentation outline, test cases, results
├── .streamlit/config.toml     # theme; secrets.toml.example for the API key
├── .env.example  .gitignore  requirements.txt  README.md
```

## 7. Prerequisites
Python 3.11+, Git, and a free Gemini API key.

## 8. Get and configure a Gemini API key
1. Open <https://aistudio.google.com/apikey> and sign in with a Google account.
2. Click **Create API key** and copy it.
3. Local: copy `.env.example` to `.env` and set `GEMINI_API_KEY=your_key`. (Never commit `.env`; it is git-ignored.)
4. Model: the default is `gemini-3.5-flash`. Google changes model availability and free-tier access over time;
   if you see "model not available", set `GEMINI_MODEL` in `.env` to a current model from
   <https://ai.google.dev/gemini-api/docs/models>.

## 9. Install and run locally
```bash
git clone <your-repo-url> && cd Giftly
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # then edit .env and add your key
streamlit run app.py
```
Choose the prompt version: `GIFTLY_PROMPT_VERSION=initial streamlit run app.py` (default is `improved`;
on Windows PowerShell: `$env:GIFTLY_PROMPT_VERSION="initial"`).

## 10. Testing
```bash
pytest -q                          # 97 tests, mocked LLM, no API key required
python -m evaluation.run_evaluation   # LIVE: 5 test cases x 2 prompts (needs GEMINI_API_KEY)
```
The live run writes `docs/evaluation_results.md/json`. Until you run it, that file says "NOT YET EXECUTED".

## 11. Deploy free on Streamlit Community Cloud
1. **Create a GitHub repo** (public is simplest) named e.g. `giftly`.
2. **Upload the project:** `git remote add origin https://github.com/<you>/giftly.git && git push -u origin main`.
   Check that `.env` and `.streamlit/secrets.toml` are NOT in the repo.
3. **Connect:** go to <https://share.streamlit.io>, sign in with GitHub and authorize access to the repo.
4. **Create app:** click *Create app* -> choose the repo, branch `main`, and main file path `app.py`.
5. **Secrets:** in *Advanced settings -> Secrets* (or later *App settings -> Secrets*) paste:
   ```toml
   GEMINI_API_KEY = "your_actual_api_key"
   ```
   (A `[general]` table also works; the app reads either form. Top-level secrets are also exposed as environment variables, so you can optionally add `GEMINI_MODEL = "..."` or `GIFTLY_PROMPT_VERSION = "initial"` the same way.)
6. **Deploy** and wait for the build.
7. **Test:** open the URL and run the five cases in `docs/test_cases.md`; also try *Restart*.

Deployment status: **not deployed** (this must be done from your own GitHub/Streamlit accounts).

## 12. Limitations
- Prices and gift ideas are AI estimates; availability is never checked and no shopping APIs are used.
- State lives only in the browser session (lost on refresh, restart or session expiry); nothing is stored.
- Budget check compares prices only when the budget currency matches; no currency conversion.
- Extraction quality depends on the model; unusual phrasing can be misread (a clarification question follows).
- English only. Free-tier Gemini quotas can cause temporary "busy" errors.
- Prompt-comparison results exist only after you run the live evaluation.

## 13. Responsible AI
Prices labelled as estimates; no availability claims; no sensitive data requested or persisted; budget violations
trigger one retry then a clear rejection; API errors are translated into friendly messages without keys or stack traces.
