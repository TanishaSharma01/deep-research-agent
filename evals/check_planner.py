"""Run the planner on 5 questions and print each plan. An invalid plan raises an error."""

from concurrent.futures import ThreadPoolExecutor

from deep_research_agent.nodes import plan
from deep_research_agent.schemas import Plan

QUESTIONS = [
    "How are mid-size banks using AI agents in fraud operations?",
    "How much of the weight lost on GLP-1 drugs is muscle, and what reduces that loss?",
    "Are sodium-ion batteries cost-competitive with lithium iron phosphate for grid storage?",
    "What are the main risks of AI coding agents?",
    "Do four-day work weeks actually improve productivity, or do the trials overstate the benefits?",
]

# Calls only the planner, not the whole graph, and runs all 5 at once.
with ThreadPoolExecutor() as pool:
    results = list(pool.map(plan, [{"question": q} for q in QUESTIONS]))

for question, state in zip(QUESTIONS, results):
    checked = Plan(sub_questions=state["sub_questions"])
    assert len(checked.sub_questions) >= 3, f"Too few sub-questions for: {question}"
    print(f"\n{question}")
    for i, sub_question in enumerate(checked.sub_questions, 1):
        print(f"  {i}. {sub_question}")

print(f"\n{len(results)}/{len(QUESTIONS)} plans valid")
