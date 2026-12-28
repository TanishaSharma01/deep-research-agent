"""The citation verifier: checks every citation in the report before anyone reads it."""

import logging
import re

from langgraph.graph import END

from deep_research_agent.config import structured
from deep_research_agent.nodes import cited_numbers, number_sources
from deep_research_agent.prompts import SUPPORT_CHECKER, UNCITED_CHECKER
from deep_research_agent.schemas import ResearchState, SupportCheck, UncitedCheck

MAX_DRAFTS = 2  # The first draft, plus one rewrite.
ABBREVIATIONS = r"(?<!\bvs\.)(?<!\be\.g\.)(?<!\bi\.e\.)(?<!\bU\.S\.)(?<!\bU\.K\.)(?<!\bDr\.)(?<!\bal\.)(?<!\bInc\.)"

logger = logging.getLogger(__name__)


def verify(state: ResearchState) -> dict:
    """Check the report's citations. Any errors send it back to the writer once."""
    if not state["findings"]:
        return {"verdict": "pass", "errors": [], "metrics": {}}

    body = report_body(state["report"])
    sentences = split_sentences(body)
    cited = [(s, p) for s, p, _ in sentences if cited_numbers(s)]
    # The closing section is about missing evidence, so it does not need citations.
    uncited = [(s, p) for s, p, closing in sentences if not cited_numbers(s) and not closing]

    errors = invalid_citations(cited, state)
    missing = check_uncited(uncited)
    unsupported = check_support(cited, state)
    errors += [f'No citation: "{s}"' for s in missing]
    errors += [f'Not supported by its source: "{s}" Reason: {reason}' for s, reason in unsupported]

    metrics = {
        "citation_coverage": ratio(len(cited), len(cited) + len(missing)),
        "support_rate": ratio(len(cited) - len(unsupported), len(cited)),
    }
    verdict = "fail" if errors else "pass"
    logger.info("draft %s: %s %s", state["drafts"], verdict, metrics)

    update = {"verdict": verdict, "errors": errors, "metrics": metrics}
    if errors and state["drafts"] >= MAX_DRAFTS:  # No rewrites left: tell the reader instead.
        update["report"] = state["report"] + "\n\n" + warning(errors)
    return update


def after_verify(state: ResearchState) -> str:
    """Rewrite once if there are errors, otherwise finish."""
    return "write" if state["errors"] and state["drafts"] < MAX_DRAFTS else END


def invalid_citations(cited: list[tuple[str, str]], state: ResearchState) -> list[str]:
    """Find every [n] that is not in the source list. No model needed."""
    valid = set(number_sources(state["sources"]).values())
    return [
        f'Source [{n}] does not exist: "{sentence}"'
        for sentence, _ in cited
        for n in sorted(cited_numbers(sentence) - valid)
    ]


def check_uncited(uncited: list[tuple[str, str]]) -> list[str]:
    """Return the uncited sentences that state a fact and so should have a citation."""
    if not uncited:
        return []
    listing = "\n\n".join(f"{i}. {s}\n   Paragraph: {p}" for i, (s, p) in enumerate(uncited, 1))
    result = structured(UncitedCheck).invoke([("system", UNCITED_CHECKER), ("human", listing)])
    return [uncited[i - 1][0] for i in sorted(set(result.needs_citation)) if 1 <= i <= len(uncited)]


def check_support(cited: list[tuple[str, str]], state: ResearchState) -> list[tuple[str, str]]:
    """Return (sentence, reason) for each cited sentence its sources do not back up."""
    numbers = number_sources(state["sources"])
    prompts, checked = [], []
    for sentence, paragraph in cited:
        wanted = cited_numbers(sentence)
        passages = "\n\n".join(
            f'[{numbers[f.url]}] {state["sources"][f.url]}\n"{f.context or f.snippet}"\n(Note: {f.claim})'
            for f in state["findings"]
            if numbers[f.url] in wanted
        )
        if not passages:  # Only invalid numbers, which are already reported.
            continue
        checked.append(sentence)
        prompts.append(
            [
                ("system", SUPPORT_CHECKER),
                ("human", f"Passages:\n{passages}\n\nParagraph:\n{paragraph}\n\nSentence to check:\n{sentence}"),
            ]
        )
    results = structured(SupportCheck).batch(prompts, config={"max_concurrency": 10})
    return [(s, r.reason) for s, r in zip(checked, results) if not r.supported]


def report_body(report: str) -> str:
    """The report without its title and source list."""
    return report.split("\n", 1)[1].rsplit("\n## Sources", 1)[0].strip()


def split_sentences(body: str) -> list[tuple[str, str, bool]]:
    """Split markdown into (sentence, paragraph, is in the closing section)."""
    sentences, closing = [], False
    lines = [line.strip() for line in body.splitlines()]
    for i, line in enumerate(lines):
        if line.startswith("#"):
            closing = "what we don" in line.lower()
        elif line.startswith("|"):  # A table row is one unit. Skip the header and divider.
            next_line = lines[i + 1] if i + 1 < len(lines) else ""
            if not is_divider(line) and not is_divider(next_line):
                sentences.append((line, line, closing))
        elif line:
            # Move "fact. [3]" to "fact [3]." so the citation stays with its sentence.
            text = re.sub(r"([.!?])((?:\s*\[\d+\])+)", r"\2\1", line)
            parts = re.split(rf"(?<=[.!?]){ABBREVIATIONS}\s+(?=[A-Z0-9*\"“(])", text)
            sentences += [(part, line, closing) for part in parts if re.search(r"[a-zA-Z]", part)]
    return sentences


def is_divider(line: str) -> bool:
    return bool(re.fullmatch(r"\|[\s:|-]+", line))


def ratio(part: int, whole: int) -> float:
    return round(part / whole, 2) if whole else 1.0


def warning(errors: list[str]) -> str:
    """A note for the reader when problems remain after the rewrite."""
    return "## Citation check\n\nThese problems remain after one rewrite:\n\n" + "\n".join(f"- {e}" for e in errors)
