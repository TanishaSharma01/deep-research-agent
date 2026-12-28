"""Run the agent on one question, print each step as it finishes and save the report."""

import sys
import time
from pathlib import Path

from deep_research_agent.graph import graph

REPORT = Path("evals/results/latest_report.md")

question = " ".join(sys.argv[1:]) or "Do four-day work weeks actually improve productivity, or do the trials overstate the benefits?"
start = time.perf_counter()
branches = findings = 0

print(question)
for update in graph.stream({"question": question}, stream_mode="updates"):
    for node, changes in update.items():
        print(f"\n[{time.perf_counter() - start:.1f}s] {node}")
        if node == "plan":
            for q in changes["sub_questions"]:
                print(f"  - {q}")
        elif node == "reflect":
            gaps = changes["sub_questions"]
            print(f"  round {changes['round']} complete, {len(gaps)} gaps to research")
            for q in gaps:
                print(f"  - {q}")
        elif node == "write":
            print(f"\n{changes['report']}")
            REPORT.write_text(changes["report"] + "\n")
        elif node == "verify":
            print(f"  {changes['verdict']} {changes['metrics']}")
            for e in changes["errors"]:
                print(f"  - {e}")
            if "report" in changes:  # Problems remain, so the report now carries a warning.
                REPORT.write_text(changes["report"] + "\n")
        else:
            branches += 1
            findings += len(changes["findings"])
            for f in changes["findings"]:
                print(f"  - {f.claim}\n      {f.url}\n      \"{f.snippet}\"")

print(f"\n{branches} research branches, {findings} findings. Report saved to {REPORT}")
