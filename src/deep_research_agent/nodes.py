"""The graph's nodes. Each takes the state and returns only the keys it changes."""

import re
from datetime import date

from langgraph.types import Send

from deep_research_agent.config import fast_model
from deep_research_agent.prompts import PLANNER, RESEARCHER
from deep_research_agent.schemas import Extraction, Finding, Plan, ResearchState, ResearchTask
from deep_research_agent.tools import search


def plan(state: ResearchState) -> dict:
    """Split the question into sub-questions."""
    planner = fast_model().with_structured_output(Plan, method="json_schema")
    result = planner.invoke(
        [("system", PLANNER.format(today=date.today())), ("human", state["question"])]
    )
    return {"sub_questions": result.sub_questions, "round": 0}


def fan_out(state: ResearchState) -> list[Send]:
    """Start one researcher per sub-question, all in parallel."""
    return [Send("research", {"sub_question": q}) for q in state["sub_questions"]]


def research(task: ResearchTask) -> dict:
    """Search for one sub-question and extract claims, each tied to its source."""
    question = task["sub_question"]
    results = search(question)
    if not results:
        return {"findings": [], "sources": {}}

    sources = "\n\n".join(
        f'<source number="{i}" title="{r["title"]}">\n{r["text"]}\n</source>'
        for i, r in enumerate(results, 1)
    )
    extractor = fast_model().with_structured_output(Extraction, method="json_schema")
    extraction = extractor.invoke(
        [
            ("system", RESEARCHER.format(today=date.today())),
            ("human", f"{sources}\n\nSub-question: {question}"),
        ]
    )
    return to_findings(question, extraction, results)


def to_findings(question: str, extraction: Extraction, results: list[dict]) -> dict:
    """Attach real URLs, dropping any claim whose snippet is not in the source it names."""
    findings, sources = [], {}
    for c in extraction.claims:
        if not 1 <= c.source <= len(results):
            continue
        source = results[c.source - 1]
        if not quoted_in(c.snippet, source["text"]):
            continue
        findings.append(
            Finding(sub_question=question, claim=c.claim, url=source["url"], snippet=c.snippet)
        )
        sources[source["url"]] = source["title"]
    return {"findings": findings, "sources": sources}


def quoted_in(snippet: str, text: str) -> bool:
    """True if the snippet appears in the text, ignoring case, spacing, punctuation and markdown."""
    words = lambda s: " ".join(re.findall(r"\w+", s.lower()))  # noqa: E731
    return bool(words(snippet)) and f" {words(snippet)} " in f" {words(text)} "
