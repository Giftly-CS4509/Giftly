# Presentation outline (8-10 minutes, ~9 slides)

| # | Section | Time | Content |
|---|---------|------|---------|
| 1 | Introduction | 0:45 | Giftly, team, course, Track C |
| 2 | Problem and motivation | 1:00 | Gift choice depends on four facts; forms are tedious; chat is natural |
| 3 | Giftly overview | 1:00 | Slots: recipient, occasion, interests, budget (+ optional preferences); output: 3 ideas + message |
| 4 | Architecture | 1:15 | UI -> controller -> state -> LLM service -> Gemini -> validation; "code decides completeness" |
| 5 | Demonstration | 2:30 | Live: (a) multi-turn flow, (b) correction "Actually the budget is $100", (c) "I need a gift for someone", (d) off-topic or negative budget, (e) copy message, Restart. Prepare a backup screen recording in case of network/API issues |
| 6 | Prompt engineering | 1:15 | Initial vs improved: what was added and why (budget rule, correction rule, diversity, no fabricated availability) |
| 7 | Testing and evaluation | 1:15 | 97 mocked unit tests (state, validation, corrections, retries, errors); 5 live cases x 2 prompts **[RUN: show your real table]** |
| 8 | Limitations and responsible AI | 0:45 | Estimated prices, no availability, session-only data, one retry, free-tier limits |
| 9 | Conclusion | 0:30 | Achievements, future work, Q&A |

Do not show any result in slide 7 that you have not produced with `python -m evaluation.run_evaluation`.
