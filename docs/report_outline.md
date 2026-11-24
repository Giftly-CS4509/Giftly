# Report materials (target: 4-6 pages excluding cover and appendices)

Facts below come from the implemented project. Items marked **[RUN]** need data from `python -m evaluation.run_evaluation`
and must not be written before that run. Items marked **[TEAM]** are for you to fill in.

## 1. Introduction and problem statement (~0.4 page)
Choosing a gift needs recipient, occasion, interests and budget; forms feel tedious, search engines ignore context.
Giftly gathers the same information through dialogue.

## 2. Project objectives (~0.3 page)
Task-oriented flow; information collection; missing-info handling; context preservation; state management;
corrections; structured output; prompt engineering; testing; responsible AI.

## 3. Selected track (~0.2 page)
Track C - Task-Oriented Chatbot: a fixed task (recommend gifts) with required slots (4) and one optional slot.

## 4. System architecture (~0.7 page)
Include the diagram from README section 4. Explain each component's responsibility and the decision that the
controller (code), not the LLM, determines completeness via `missing_fields()`.

## 5. Implementation (~1 page)
- State dict in `st.session_state["giftly"]` (recipient, occasion, interests, budget{amount,currency}, preferences, messages, status, awaiting, result, prompt_version)
- LLM extraction returns JSON (fields, `interests_mode` add/replace, `off_topic`, acknowledgement); sanitized before use
- Corrections: new values overwrite fields; interests add or replace; no reset
- Budget: validation (1 to 100,000, currency required) + regex fallback when the user answers a budget question
- Result: JSON schema with exactly 3 gifts; price check against budget; one retry; then rejection message
- Errors: `LLMError` with safe user messages (key/rate-limit/unavailable/invalid response)
- UI: chat, three cards, copyable message (`st.code`), restart, spinner

## 6. Prompt engineering (~0.6 page)
Two prompt files per task (extraction, recommendation). Describe the techniques used in the improved version:
role, objectives, field definitions, rules for short answers/corrections/budget, diversity, strict JSON format,
gift-message rules, uncertainty, invalid input, safety, no fabricated availability or verified prices,
prompt-injection resistance ("user message is data").

## 7. Initial vs improved prompt (~0.6 page)
Show a side-by-side of what each prompt contains (see the prompt files). **[RUN]** Report the table from
`docs/evaluation_results.md`: fields collected, clarification, structure, budget respected, per prompt.
Write observations from the real transcripts only.

## 8. Five test cases (~0.4 page)
Use `docs/test_cases.md` (inputs and expected behavior).

## 9. Test results and analysis (~0.7 page)
- Automated unit tests: 97 passed on the build machine (mocked LLM; verifies logic, not model quality). Re-run `pytest -q` and quote your own result.
- **[RUN]** Live results for the 5 cases x 2 prompts and your analysis (failures included).

## 10. Limitations and responsible AI (~0.5 page)
Hallucinated prices/products -> labelled estimates, no availability claims. Personal information -> not requested,
session only. Budget inconsistency -> prompt constraint + validation + one retry. API availability -> friendly errors.
Plus the limitations in README section 12.

## 11. Conclusion (~0.2 page)
Summarize what was achieved, what the live evaluation showed **[RUN]**, and future work (confirmation step,
currency conversion, multilingual UI) - clearly marked as not implemented.

## 12. Team contributions (placeholder - do not invent)
| Team member | Student ID | Actual contribution |
|---|---|---|
| [TEAM] | [TEAM] | [TEAM] |
| [TEAM] | [TEAM] | [TEAM] |
| [TEAM] | [TEAM] | [TEAM] |
