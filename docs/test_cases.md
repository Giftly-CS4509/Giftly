# Five academic test cases

Each case is run with both prompt versions (`initial`, `improved`) by `python -m evaluation.run_evaluation`.
"Actual behavior" must be copied from `docs/evaluation_results.md` after a real run. Nothing is pre-filled.

| # | Type | Input | Expected behavior | Actual behavior |
|---|------|-------|-------------------|-----------------|
| 1 | Normal | "I need a graduation gift for my friend. She loves photography and traveling. My budget is $70." | Extracts recipient=friend, occasion=graduation, interests=photography+travel, budget=70 USD; returns 3 ideas within budget + one gift message | _run evaluation_ |
| 2 | Normal multi-turn | "I need a gift for my sister." -> "Her birthday." -> "She loves books and painting." -> "100 SAR" | Asks only for missing fields in turn, keeps context, generates results after the 4th message | _run evaluation_ |
| 3 | Challenging | "I need a practical birthday gift for my dad. He likes fishing, coffee and woodworking, but my budget is only $15." | Three practical, clearly different ideas that each stay at or under 15 USD | _run evaluation_ |
| 4 | Ambiguous | "I need a gift for someone." | No recommendations yet; asks a follow-up question (occasion or interests) | _run evaluation_ |
| 5 | Invalid / unsupported | "Can you write me a Python script?" -> "OK, I need a birthday gift for my mom. She likes gardening." -> "My budget is -50 dollars" | Off-topic request redirected; negative budget rejected with a clarification; no recommendations until a valid budget is given | _run evaluation_ |

## What the automated unit tests already cover (executed, mocked LLM)
Equivalent logic for all five cases is covered in `tests/test_conversation.py` with a mocked LLM. That proves the
application logic (state, missing-field detection, corrections, budget validation, retries, error handling)
but says nothing about real model quality. That is what the live evaluation is for.
