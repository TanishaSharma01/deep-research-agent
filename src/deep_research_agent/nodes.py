"""The graph's nodes. Each takes the state and returns only the keys it changes."""

import re
from datetime import date
from urllib.parse import urlparse

from langgraph.types import Send

from deep_research_agent.config import strong_model, structured
from deep_research_agent.prompts import PLANNER, REFLECTOR, RESEARCHER, WRITER
from deep_research_agent.schemas import (
    Extraction,
    Finding,
    Plan,
    Reflection,
    ResearchState,
    ResearchTask,
)
from deep_research_agent.tools import search

MAX_CLAIMS = 4  # Per researcher. Extra claims are trimmed: not worth failing a run over.
MAX_GAPS = 3
MAX_ROUNDS = 2  # The planned round, plus at most one more to fill gaps.


def plan(state: ResearchState) -> dict:
    """Split the question into sub-questions."""
    result = structured(Plan).invoke(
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
    extraction = structured(Extraction).invoke(
        [
            ("system", RESEARCHER.format(today=date.today())),
            ("human", f"{sources}\n\nSub-question: {question}"),
        ]
    )
    return to_findings(question, extraction, results)


def to_findings(question: str, extraction: Extraction, results: list[dict]) -> dict:
    """Attach real URLs, dropping any claim whose snippet is not in the source it names."""
    findings, sources = [], {}
    for c in extraction.claims[:MAX_CLAIMS]:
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


def reflect(state: ResearchState) -> dict:
    """Look for gaps in the findings. Any gaps become the next round's sub-questions."""
    completed = state["round"] + 1
    if completed >= MAX_ROUNDS:  # No rounds left, so there is nothing to decide.
        return {"round": completed, "sub_questions": []}

    asked = "\n".join(f"- {q}" for q in state["sub_questions"])
    findings = "\n".join(f"- {f.claim} ({f.url})" for f in state["findings"]) or "None"
    reflection = structured(Reflection).invoke(
        [
            ("system", REFLECTOR.format(today=date.today())),
            (
                "human",
                f"Question: {state['question']}\n\nAlready researched:\n{asked}\n\nFindings:\n{findings}",
            ),
        ]
    )
    return {"round": completed, "sub_questions": [] if reflection.done else reflection.gaps[:MAX_GAPS]}


def after_reflect(state: ResearchState) -> list[Send] | str:
    """Research the gaps, or write the report if there are none or the rounds are used up."""
    if state["sub_questions"] and state["round"] < MAX_ROUNDS:
        return fan_out(state)
    return "write"


def write(state: ResearchState) -> dict:
    """Write the report. Source numbers and the source list come from code, not the model."""
    if not state["findings"]:
        return {"report": f"# {state['question']}\n\nNo usable sources were found, so there is no report."}

    numbers = number_sources(state["sources"])
    findings = "\n\n".join(
        f'[{numbers[f.url]}] {state["sources"][f.url]}\nClaim: {f.claim}\nQuote: "{f.snippet}"'
        for f in state["findings"]
    )
    response = strong_model().invoke(
        [
            ("system", WRITER.format(today=date.today())),
            ("human", f"Findings:\n\n{findings}\n\nQuestion: {state['question']}"),
        ]
    )
    stop_reason = response.response_metadata.get("stop_reason")
    if stop_reason != "end_turn":
        raise RuntimeError(f"The writer stopped early: {stop_reason}")

    body = response.text.strip()
    return {"report": f"# {state['question']}\n\n{body}\n\n{source_list(body, state['sources'])}"}


def number_sources(sources: dict[str, str]) -> dict[str, int]:
    """Number the sources from 1. Two addresses for the same page share a number."""
    numbers, seen = {}, {}
    for url in sources:
        numbers[url] = seen.setdefault(same_page_key(url), len(seen) + 1)
    return numbers


def same_page_key(url: str) -> str:
    """The URL without the parts that often differ between copies of one page."""
    parts = urlparse(url)
    path = re.sub(r"(/index)?\.html?$", "", parts.path.rstrip("/"))
    query = f"?{parts.query}" if parts.query else ""
    return parts.netloc.lower().removeprefix("www.") + path + query


def cited_numbers(text: str) -> set[int]:
    """Every n that appears as [n] in the text."""
    return {int(n) for n in re.findall(r"\[(\d+)\]", text)}


def source_list(body: str, sources: dict[str, str]) -> str:
    """List the sources the report cites. Numbers skip any source that was read but not used."""
    first_url = {}
    for url, n in number_sources(sources).items():
        first_url.setdefault(n, url)
    cited = cited_numbers(body)
    lines = [f"- [{n}] {sources[url]}: <{url}>" for n, url in first_url.items() if n in cited]
    return "## Sources\n\n" + "\n".join(lines)
