# Notes

## Step 1: What's wrong with the baseline

Based on reading `baseline/agent.py` and its five saved reports in `baseline/outputs/` (Claude Haiku 5.5, one run per question).

The baseline is two steps: one Tavily search, then one model call that writes the report.

### 1. It searches only once

- **In the code:** `search_web` sends the user's question to Tavily as written and keeps 5 results. It never splits the question or searches for the other side.
- **In the outputs:** q2 (a medical question) used five commercial or blog sites and no primary study. q1 found no named mid-size bank. Both reports say so themselves.
- **My fix:** a planner that splits the question into 3–5 sub-questions, one of them looking for counter-evidence, researched in parallel.

### 2. Nobody can check which source supports which claim

- **In the code:** the model sees only the first 500 characters of each result, never the full page. Nothing checks the report before it is returned.
- **In the outputs:** 0 inline `[n]` citations across all five reports, only a source list at the end. Every listed URL was a real search result, so the problem is traceability, not invented links.
- **My fix:** store each claim with its URL and supporting snippet, number sources in Python, and run a citation verifier that can reject the report.

### 3. It sees its own gaps but can't act on them

- **In the code:** the graph is a straight line, search → synthesize → end. There is no route back to search.
- **In the outputs:** q3 says its best source was cut off, so "specific $/kWh figures could not be verified". q1 and q3 end by suggesting further searches that the agent could have run.
- **My fix:** a reflection step that turns gaps into new sub-questions, with a hard stop after 2 rounds.

### Also noticed

- If the search fails or returns nothing, `search_web` passes on an empty list and the model is still asked to write a report. My version should stop or say so.

### What it does well

- It is fast and cheap: 8–13 seconds and about 1,500–2,600 output tokens per question. My agent will be slower and cost more, so the quality gain has to justify that.
- It is honest about weak sources, and q5 gave a balanced answer to a disputed question. That is partly luck: the single search happened to return critical articles.

### Limits of these notes

Five questions, one run each, and I haven't fact-checked the reports against their sources. The proper comparison is the 15-question evaluation in step 11.
