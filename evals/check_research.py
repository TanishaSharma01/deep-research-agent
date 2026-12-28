"""Run the graph on one question and print each step as it finishes."""

import sys
import time

from deep_research_agent.graph import graph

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
        else:
            branches += 1
            findings += len(changes["findings"])
            for f in changes["findings"]:
                print(f"  - {f.claim}\n      {f.url}\n      \"{f.snippet}\"")

print(f"\n{branches} research branches, {findings} findings")
