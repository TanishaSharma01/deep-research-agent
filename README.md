# Deep Research Agent

## Results

15 questions across business, health and technology, each answered once by the baseline (one search, one model call) and once by this agent.

<!-- results:start -->
Questions answered by both: 15

| | Baseline | This agent |
|---|---|---|
| Factual sentences with a numbered citation or link | 0% | 98% |
| Factual sentences that name their source in any way | 55% | 99% |
| Factual sentences backed by the evidence | 90% | 96% |
| Broken citations | 0% | 0% |
| Factual sentences per report | 13 | 27 |
| Sources per report | 5.0 | 14.1 |
| Median time | 10 s | 83 s |
| Tokens per report | 3,313 | 314,915 |
| Claude cost per report | $0.001 | $0.160 |
| Searches per report | 1.0 | 6.5 |
| Quality rating (1-5, order shuffled) | 2.5 | 4.5 |
<!-- results:end -->

- **Traceability is the clear gain.** Almost every fact can be followed to a numbered source. The baseline names a source for about half of its facts, and never numbers them.
- **Its reports were rated higher on all 15 questions,** 4.5 against 2.5 on average. I rated them myself with the order shuffled and the names hidden. But I built the agent, and only its reports have numbered citations, so this was not fully blind.
- **The accuracy gain is smaller.** The 6-point gap has a 95% interval of about 1 to 11 points, and the baseline scored higher on 5 of the 15 questions.
- **It costs far more:** about 8 times slower and 140 times more expensive per report. Part of that is the model: the baseline uses only Claude Haiku 5.5, while the agent also uses Claude Opus 5.6. So this compares two complete systems, not just two designs.
- **Checking is not perfect.** 7 of the 15 agent reports still had a citation problem after the rewrite. Each one is listed in the report.

"Backed by the evidence" was judged by Claude Sonnet 5.6, which wrote neither report. It means the sentence matches the sources that agent retrieved, not that it is true. In a hand check, some of the judge's rejections were too strict, for both agents.

Reproduce with `uv run python evals/run_evals.py`, then `uv run python evals/score.py`.
