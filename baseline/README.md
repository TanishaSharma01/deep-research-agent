# Baseline ("before") agent

Adapted from [01-web-research-agent](https://github.com/ashishpatel26/500-AI-Agents-Projects/tree/main/agents/01-web-research-agent) (MIT, see `LICENSE`).
This is not the unmodified original: it runs on Claude instead of GPT-4o-mini.

**Unchanged:** the prompt, the search → synthesize graph, one Tavily search with 5 results, 500 characters kept per result.

**Changed**
- Model: `gpt-4o-mini` → `FAST_MODEL` from `.env` (Claude Haiku 5.5).
- `temperature=0` removed, because Haiku 5.5 rejects it. Answers will vary a little between runs.
- Haiku 5.5 thinks before answering by default; GPT-4o-mini did not.
- Dependencies: the original pins can't be installed (`langchain-tavily==0.1.0` is not on PyPI, and `langgraph==0.2.0` conflicts with `langchain-core==0.3.0`), so these are later releases from the same 0.3 / 0.2 series.
- Added `--save`, which writes the report and run data (latency, tokens, search results), and an error if the model stops early.

## Run

From the project root, with keys in `.env`:

    uv venv --python 3.12 baseline/.venv
    uv pip install --python baseline/.venv -r baseline/requirements.txt
    baseline/.venv/bin/python baseline/agent.py --query "your question" --save baseline/outputs/name
