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

## Step 2: ReAct loop with no framework

**File:** `src/deep_research_agent/react_scratch.py`

- **What it does:** Claude decides whether to search, my code runs the search, and Claude reads the result and decides again. It stops at a final answer or after 6 steps.
- **Main idea:** the model never runs anything. It asks for a tool, and my code runs it and sends the result back.
- **Memory:** the API remembers nothing between calls. The `messages` list, sent again each time, is the agent's whole memory.
- **Errors:** if a tool fails, the error goes back to the model so it can try something else.
- **Real run (28 Dec 2026):** asked for this week's biggest AI news. It made two searches in step 1 and answered in step 2, with links.
- **Weakness seen:** several items in the "this week" answer cite a roundup whose URL says 14–20 December, so they are probably from the week before. The sources were mostly roundups and blogs, which the answer admitted. Nothing in this loop checks claims against sources.

## Step 3: Graph state

**File:** `src/deep_research_agent/schemas.py`

- **What it does:** defines the shared fields that every node reads and writes.
- **Main idea:** reducers. `findings` is appended to and `sources` is merged, so parallel researchers don't overwrite each other. Without them, LangGraph raises `InvalidUpdateError`.
- **Decision:** `sources` also has a reducer, which the guide leaves out, because every researcher writes page titles to it.
- **Decision:** `ResearchState` is a plain `TypedDict`. `Finding` is a Pydantic model, so incomplete findings are rejected.

## Step 4: Planner

**Files:** `nodes.py` (`plan`), `prompts.py`, `config.py`. **Check:** `uv run python evals/check_planner.py`

- **What it does:** splits the question into 3–5 sub-questions. The last one looks for counter-evidence.
- **Main idea:** structured output. Claude must reply in the shape of `Plan`, so there is no text to parse.
- **Lesson:** a valid plan isn't always a good one. My first prompt passed the check, but the banking plan mixed counter-evidence into a question about results. I changed the prompt after reading the output.
- **Still imperfect:** sub-questions sometimes overlap.

## Step 5: Parallel researchers

**Files:** `nodes.py` (`fan_out`, `research`, `to_findings`), `tools.py`. **Check:** `uv run python evals/check_research.py "question"`

- **What it does:** starts one researcher per sub-question, all at once. Each searches, reads up to 5 pages and extracts up to 4 claims.
- **Main idea:** `Send` creates as many branches as the plan needs while the graph is running. Normal edges are fixed in advance.
- **Decision:** read about 10,000 characters of each page. Tavily's default excerpts were 500–1,500 characters, and reading more took about the same time.
- **Decision:** the model gives a source number and Python looks up the URL, so it can't invent links.
- **Decision:** code drops any claim whose quote isn't in the page it names. In a check of 30 claims, none was dropped.

## Step 6: Reflection loop

**Files:** `nodes.py` (`reflect`, `after_reflect`), `graph.py`

- **What it does:** reviews the findings and sends out new researchers for up to 3 gaps.
- **Hard stop:** 2 rounds in total, so one extra at most. `recursion_limit=15` is a second safety net. Both held in a test with a fake model that always wanted more.
- **Example:** for the battery question, round 1 found sodium-ion cell prices from $54 to $210 per kWh. Round 2 found BloombergNEF's survey figures: $80 for sodium-ion and $58 for LFP.
- **Behaviour so far:** all six broad questions I tried used the extra round. Two simple factual ones stopped after the first.
- **Cost:** about 30 seconds and 7–8 searches for a broad question, compared with about 15 seconds and 4 searches in step 5.
- **Bug fixed:** the planner crashed on simple questions because it had to return at least 3 sub-questions. It can now return 1 or 2.
- **Bug fixed:** a researcher returned 5 claims when the limit was 4, and the whole run crashed. Extra claims and gaps are now trimmed.
- **Lesson:** strict validation can turn a tiny model mistake into a total failure. Decide which limits deserve an error and which can be trimmed.

## Step 7: Report writer

**Files:** `nodes.py` (`write`, `number_sources`, `source_list`), `prompts.py`. **Check:** `uv run python evals/check_research.py "question"`

- **What it does:** turns the findings into a brief with `[n]` citations, ending with "What we don't know" and a source list.
- **Main idea:** Python numbers the sources and writes the source list. The model only chooses which number to put after each sentence.
- **Decision:** this is the only step that uses the stronger `LLM_MODEL`, because it is the call where quality matters most.
- **Decision:** the source list shows only sources the report cites, so its numbers can skip.
- **Decision:** if there are no findings, the report says so and the model is never called.
- **Bug fixed:** one article was found at two addresses and cited as `[1][16]`, which looked like two sources agreeing. Two addresses for the same page now share a number.
- **Measured (2 broad questions, one run each):** 844 and 892 words, 47 and 52 seconds, $0.07 and $0.09 in Claude tokens, no citation to a source that doesn't exist.

## Step 8: Citation verifier

**Files:** `verify.py`, `nodes.py` (`find_quote`), `prompts.py`. **Tests:** `uv run pytest`

- **What it does:** checks every citation, and sends the report back to the writer once with a list of problems.
- **Check 1, code only:** every `[n]` must be in the source list.
- **Check 2, cheap model:** every cited sentence must be backed up by the source passages it cites.
- **Check 3, cheap model:** uncited sentences that state a fact are flagged.
- **If problems remain after the rewrite:** the report gets a "Citation check" section listing them, so the reader is warned.
- **Logged on every run:** `citation_coverage` and `support_rate`, in the graph's state.
- **Decision:** check every cited sentence, not the 5 the guide suggests. The cheap model makes this affordable, and a sample would miss errors.
- **Decision:** a paragraph without a citation is not automatically an error. Many are lead-ins, conclusions or advice, so the model decides.
- **Problem fixed:** the first version had many false alarms. It judged comments about the evidence as facts, and it saw only a short quote. It now ignores such comments and sees 600 characters on each side of the quote.
- **Does it catch errors?** I corrupted correct sentences from three reports. It caught 38 of 38 changed numbers and 33 of 36 swapped sources. Some of the 3 misses may be fair, because several sources report the same fact.
- **Result on 3 broad questions, one run each:** all three first drafts had one problem, and all three passed after the rewrite. $0.15–0.17 and 75–97 seconds per report.
- **Limit:** "supported" means the source says it, not that it is true.

## Step 9: Saved runs and live progress

**Files:** `agent.py`, `cli.py`, `graph.py` (`build_graph`). **Run:** `uv run deep-research-agent "question"`

- **What it does:** saves the state after every step and prints progress as each node finishes. Runs can be listed, reopened and resumed.
- **Main idea:** a checkpointer saves the state, and the `thread_id` is the key for finding it again.
- **Streaming:** `stream_mode="updates"` sends out each node's changes as soon as it finishes. `describe` turns them into a line for people.
- **Decision:** save to a SQLite file (`data/runs.sqlite`), not memory as the guide suggests for development. Memory is lost when the command ends, so there would be nothing to reopen.
- **Decision:** one new `thread_id` per question. Reusing one would mix two questions' findings, because `findings` is appended to.
- **Real test:** I stopped a run with Ctrl+C during research and resumed it from a new process. It kept the saved research and finished the report.
- **Bug fixed:** a run stopped just after its researchers finished was listed as "finished". A run now counts as finished only once its last draft has been checked.
- **Bug fixed:** listing runs froze, because it read the database while already holding its lock. A test caught it.

## Step 10: Streamlit page

**File:** `ui/app.py`. **Run:** `uv run streamlit run ui/app.py`

- **What it does:** a question box, live progress with the plan, the report with its two scores, the sources with their quotes, a download button and past runs in the sidebar.
- **Main idea:** the page has no research logic. It uses the same `ResearchAgent` as the command line.
- **Streamlit reruns the whole script on every click.** So the agent is cached with `st.cache_resource`, and the page remembers only the `thread_id` and loads the report from the database.
- **Decision:** show the quotes next to each source, so a reader can check a claim without opening the page.
- **Decision:** the page is only reachable from my computer (`.streamlit/config.toml`). By default, anyone on the same Wi-Fi could open it and spend my API credit.
- **Problem avoided:** Streamlit reads `$80 ... $58` as a maths formula, so `$` and `~` are escaped.
- **Bug fixed:** the progress box closed itself and hid the plan. All tests passed; I only saw it in the browser.
- **Seen in a real run:** the battery report still had 2 citation problems after its rewrite (94% supported), and the page listed them.

## Step 11: Evaluation against the baseline

**Files:** `evals/questions.jsonl`, `evals/run_evals.py`, `evals/score.py`, `evals/rate.py`

- **What it does:** runs 15 questions (business, health, technology) through both agents, then scores every report the same way.
- **Result:** 98% of facts have a numbered citation (baseline 0%, or 55% counting sources named in words), and 96% are backed by the evidence (baseline 90%). The agent is about 8 times slower and 140 times more expensive.
- **How sure:** the 96% vs 90% gap could really be anywhere from 1 to 11 points, and the baseline won on 5 of 15 questions.
- **Decision:** a different model (Sonnet 5.6) does the judging. If the agent's own checker graded the agent, it would be marking its own homework.
- **Decision:** the judge sees only the evidence each agent had. So "supported" means "matches its sources", not "true".
- **Decision:** count both numbered citations and sources named in words. The baseline names sources but never numbers them, so its 0% alone would be unfair.
- **Problem fixed in the trial:** the judge first marked baseline sentences wrong for how they named a publisher. I changed the rule after seeing question 1, before scoring the rest.
- **The agent's own checker:** 2 of 15 first drafts passed, and 8 passed after the rewrite. The other 7 list their problems.
- **Bug fixed:** the scorer called a baseline link broken because the report had dropped its tracking code.
- **Problem hit:** Claude credit ran out halfway. Both scripts skip finished work, so nothing was lost.
- **My ratings:** the agent averaged 4.5 and the baseline 2.5, and the agent was higher on all 15.
- **Limit:** the rating is not fully blind. I am the only rater, I built the agent, and only its reports use numbered citations.

## Step 12: README and publishing

- **README:** the problem, a diagram, how to run it, the results, design decisions and limitations.
- **Demo GIF:** `docs/demo.gif`, made from my screen recording. The waiting is sped up, and the README says so.
- **Checked:** I followed the README in a fresh copy of the project. The tests passed without any keys, and a real question worked.
- **Bug fixed:** running without keys gave a long error. Now one line says what is missing from `.env`.
- **Before publishing:** searched the whole git history for API keys (none found), and removed a stranger's email address that a search result had put in a saved run.

## Known issues to handle later

- Reports run slightly over the 1,000-word limit (1,058–1,101 words in the last three).
- Two different sites repeating the same original source still look like two independent sources.
- Source quality is mixed: some peer-reviewed papers, but still many blogs.
- I haven't checked the findings against their original sources.
