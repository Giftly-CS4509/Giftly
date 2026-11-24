# Giftly evaluation results

**STATUS: NOT YET EXECUTED.** No live Gemini API key was available when the project was built, so no
prompt-comparison or test-case results exist yet. This file contains no results on purpose, to avoid
presenting invented outputs as real ones.

To produce real results:

```bash
export GEMINI_API_KEY=your_key      # Windows PowerShell: $env:GEMINI_API_KEY="your_key"
python -m evaluation.run_evaluation
```

This runs all five test cases (see `docs/test_cases.md`) with both the `initial` and `improved` prompts,
then overwrites this file with the executed transcripts and PASS/FAIL checks, and also writes
`docs/evaluation_results.json`. Afterwards, read each transcript and fill in the "Observations" lines by hand.
