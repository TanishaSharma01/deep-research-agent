# Deep Research Agent

Ask a research question and get a report with numbered sources, where the agent has checked its own citations. In a 15-question test, 98% of its facts had a citation, compared with 0% for a simple baseline.

![The agent plans, researches, fills gaps and writes a cited report](docs/demo.gif)

*The waiting is sped up. This run took about 75 seconds.*

## The problem

A simple research bot searches once and asks a model to summarize the results. The report reads well, but you can't tell which source backs which sentence, and the bot can't fill the gaps it notices.

This agent splits the question up, looks for evidence on both sides, searches again for what is missing, and checks its own citations before you see the report.

## How it works

```mermaid
flowchart TD
    Q([Question]) --> P["Plan<br/>1-5 sub-questions"]
    P --> R1["Research"]
    P --> R2["Research"]
    P --> R3["Research"]
    R1 --> F{"Reflect<br/>any gaps?"}
    R2 --> F
    R3 --> F
    F -->|"yes, one more round"| P2["Research the gaps<br/>in parallel"]
    P2 --> W["Write<br/>cited report"]
    F -->|no| W
    W --> V{"Verify<br/>every citation"}
    V -->|"problems, one rewrite"| W
    V -->|"pass, or rewrite used"| O([Report])
```

| Step | What it does | Model |
|---|---|---|
| Plan | Splits the question into sub-questions, including one that looks for counter-evidence | Claude Haiku 5.5 |
| Research | Searches the web with Tavily and pulls out claims, each with an exact quote and its URL | Claude Haiku 5.5 |
| Reflect | Looks for gaps and starts at most one more round | Claude Haiku 5.5 |
| Write | Writes the report using only the collected claims | Claude Opus 5.6 |
| Verify | Checks that each citation exists and supports its sentence, and sends problems back once | Claude Haiku 5.5 and plain code |

Built with LangGraph, LangChain, Tavily and Streamlit.

## Run it

You need [uv](https://docs.astral.sh/uv/), an [Anthropic API key](https://platform.claude.com) and a [Tavily API key](https://tavily.com). A typical report costs about $0.16 in Claude usage and 6 or 7 Tavily searches.

```bash
git clone https://github.com/TanishaSharma01/deep-research-agent.git
cd deep-research-agent
uv sync
cp .env.example .env
```

Add your two keys to `.env`, then open the web page:

```bash
uv run streamlit run ui/app.py
```

Or use the command line:

```bash
uv run deep-research-agent "Is remote work better for productivity?"
uv run deep-research-agent --list          # past runs
uv run deep-research-agent --resume ID     # continue an interrupted run
```

Run the tests, which need no keys:

```bash
uv run pytest
```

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

To reproduce this, set up the baseline using [its README](baseline/README.md), then run `uv run python evals/run_evals.py` and `uv run python evals/score.py`. Finished answers are saved and skipped, so clear `evals/results/runs/` and `evals/results/scores/` first for a fresh run.

## Design decisions

- **Code handles the citations, not the model.** Each claim must come with a quote, and code drops the claim if the quote isn't in the page. Code also numbers the sources and builds the source list, so the model can't invent a URL.
- **Every loop has a limit.** At most two research rounds and one rewrite, so a run can't go on forever or run up a large bill.
- **Problems are shown, not hidden.** If the rewrite doesn't fix a citation, the report lists it.
- **Cheap model for most steps, strong model for writing.** Haiku handles planning, extraction and checking. Opus is used only for the report.
- **Every step is saved.** Runs are stored in SQLite, so an interrupted run continues without repeating finished steps.

## Limitations

- **A checked citation is not a checked fact.** The agent confirms that a source says something, not that the source is right.
- **It depends on search results.** Paywalled papers are often missing, and blogs often rank above primary studies.
- **Repeated claims can look independent.** Two sites quoting the same study count as two sources.
- **The checker makes mistakes.** It is a model too, so it can miss a problem or flag a good sentence.
- **The evaluation is small:** 15 questions, one run each, one human rater.

## Project layout

| Path | Contents |
|---|---|
| `src/deep_research_agent/` | The agent: graph, steps, prompts and verifier |
| `ui/app.py` | The web page |
| `evals/` | Questions, scoring scripts and all saved results |
| `baseline/` | The simple agent it is compared with |
| `tests/` | Offline tests |
| `NOTES.md` | Build notes: decisions and bugs, step by step |

The baseline is adapted from [500-AI-Agents-Projects](https://github.com/ashishpatel26/500-AI-Agents-Projects) by ashishpatel26 (MIT license, see `baseline/LICENSE`).
