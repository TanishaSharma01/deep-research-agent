"""Run the baseline and the agent on every question. Saved answers are skipped, so it can be restarted.

uv run python evals/run_evals.py [question ids...]
"""

import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from langchain_core.callbacks import get_usage_metadata_callback

from deep_research_agent.graph import graph
from deep_research_agent.nodes import cited_numbers, number_sources
from deep_research_agent.verify import report_body

QUESTIONS = [json.loads(line) for line in Path("evals/questions.jsonl").read_text().splitlines()]
RUNS = Path("evals/results/runs")
PARALLEL = 4  # Low enough not to slow the runs down, since latency is measured.
PRICES = {"claude-opus-5-6": (4, 20), "claude-haiku-5-5": (0.10, 0.50)}  # $ per million tokens in, out.


def run_baseline(question: str, stem: Path) -> dict:
    """The baseline needs its own old packages, so it runs as a separate program."""
    command = ["baseline/.venv/bin/python", "baseline/agent.py", "--query", question, "--save", str(stem)]
    subprocess.run(command, check=True, capture_output=True, text=True)
    raw_path, report_path = stem.with_suffix(".json"), stem.with_suffix(".md")
    raw, report = json.loads(raw_path.read_text()), report_path.read_text()
    raw_path.unlink(), report_path.unlink()
    usage = {raw["model"]: {"input_tokens": raw["input_tokens"], "output_tokens": raw["output_tokens"]}}
    return {
        "report": report,
        "latency_s": raw["latency_s"],
        "usage": usage,
        "searches": 1,
        "evidence": [{"url": r["url"], "title": r["title"], "text": r["content"]} for r in raw["search_results"]],
    }


def run_agent(question: str) -> dict:
    start = time.perf_counter()
    searches, first_metrics, state = 0, None, {}
    with get_usage_metadata_callback() as usage:
        for mode, update in graph.stream({"question": question}, stream_mode=["updates", "values"]):
            if mode == "values":
                state = update
                continue
            searches += "research" in update
            if "verify" in update and first_metrics is None:
                first_metrics = update["verify"]["metrics"]
    numbers = number_sources(state["sources"])
    cited = cited_numbers(report_body(state["report"]))
    return {
        "report": state["report"],
        "latency_s": round(time.perf_counter() - start, 1),
        "usage": {m: {k: u[k] for k in ("input_tokens", "output_tokens")} for m, u in usage.usage_metadata.items()},
        "searches": searches,
        "evidence": [
            {"url": f.url, "title": state["sources"][f.url], "text": f.context} for f in state["findings"]
        ],
        "drafts": state["drafts"],
        "verdict": state["verdict"],
        "metrics": state["metrics"],
        "first_draft_metrics": first_metrics,
        "cited": len(cited),
        "broken_citations": sorted(cited - set(numbers.values())),
    }


def cost(usage: dict) -> float:
    total = 0
    for model, tokens in usage.items():
        price_in, price_out = next(p for name, p in PRICES.items() if model.startswith(name))
        total += (tokens["input_tokens"] * price_in + tokens["output_tokens"] * price_out) / 1e6
    return round(total, 4)


def run(job: tuple[dict, str]) -> None:
    item, system = job
    path = RUNS / f"{item['id']}_{system}.json"
    if path.exists():
        return
    try:
        if system == "agent":
            result = run_agent(item["question"])
        else:
            result = run_baseline(item["question"], RUNS / f"{item['id']}_tmp")
    except Exception as error:
        print(f"{path.stem} FAILED {type(error).__name__}: {str(error)[:300]}", flush=True)
        return
    result = {**item, "system": system, **result, "cost": cost(result["usage"])}
    path.write_text(json.dumps(result, indent=2) + "\n")
    print(f"{path.stem} {result['latency_s']}s ${result['cost']}", flush=True)


if __name__ == "__main__":
    RUNS.mkdir(parents=True, exist_ok=True)
    wanted = [q for q in QUESTIONS if not sys.argv[1:] or q["id"] in sys.argv[1:]]
    with ThreadPoolExecutor(PARALLEL) as pool:
        list(pool.map(run, [(q, system) for q in wanted for system in ("baseline", "agent")]))
    saved = len(list(RUNS.glob("*.json")))
    print(f"{saved}/{len(QUESTIONS) * 2} answers saved")
    if saved < len(QUESTIONS) * 2:
        print("Run this again to fill in the missing ones.")
