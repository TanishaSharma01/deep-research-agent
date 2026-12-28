"""Offline tests for the citation verifier. The models are replaced with fakes."""

import pytest
from langgraph.graph import END

from deep_research_agent import verify as v
from deep_research_agent.schemas import Finding, SupportCheck, UncitedCheck

REPORT = """# Do cats sleep?

Cats sleep 12 hours a day [1]. Dogs sleep less [2].

## What we don't know

Nobody studied lions.

## Sources

- [1] Cats: <https://a.com>
- [2] Dogs: <https://b.com>"""


def make_state(report=REPORT, drafts=1):
    return {
        "question": "Do cats sleep?",
        "findings": [
            Finding(sub_question="q", claim="Cats sleep 12 hours", url="https://a.com", snippet="Cats sleep 12 hours a day"),
            Finding(sub_question="q", claim="Dogs sleep less", url="https://b.com", snippet="Dogs sleep less than cats"),
        ],
        "sources": {"https://a.com": "Cats", "https://b.com": "Dogs"},
        "report": report,
        "drafts": drafts,
    }


@pytest.fixture(autouse=True)
def fake_models(monkeypatch):
    """Judge a sentence unsupported if it says 20 hours; ask for a citation on any sentence with a digit."""

    class Fake:
        def __init__(self, schema):
            self.schema = schema

        def invoke(self, messages):
            blocks = messages[1][1].split("\n\n")
            return UncitedCheck(needs_citation=[i for i, b in enumerate(blocks, 1) if "%" in b])

        def batch(self, prompts, config):
            sentences = [p[1][1].split("Sentence to check:\n")[1] for p in prompts]
            return [SupportCheck(reason="r", supported="20 hours" not in s) for s in sentences]

    monkeypatch.setattr(v, "structured", Fake)


def test_good_report_passes():
    result = v.verify(make_state())
    assert result["verdict"] == "pass"
    assert result["metrics"] == {"citation_coverage": 1.0, "support_rate": 1.0}


def test_catches_a_source_that_does_not_exist():
    result = v.verify(make_state(REPORT.replace("less [2]", "less [9]")))
    assert result["verdict"] == "fail"
    assert "Source [9] does not exist" in result["errors"][0]


def test_catches_an_unsupported_sentence():
    result = v.verify(make_state(REPORT.replace("12 hours", "20 hours")))
    assert result["metrics"]["support_rate"] == 0.5
    assert "Not supported" in result["errors"][0]


def test_catches_a_missing_citation():
    result = v.verify(make_state(REPORT.replace("less [2].", "less [2]. Birds sleep 40% less.")))
    assert result["metrics"]["citation_coverage"] == 0.67
    assert "No citation" in result["errors"][0]


def test_rewrites_only_once():
    errors = {"errors": ["problem"]}
    assert v.after_verify({**errors, "drafts": 1}) == "write"
    assert v.after_verify({**errors, "drafts": 2}) == END
    assert v.after_verify({"errors": [], "drafts": 1}) == END


def test_remaining_problems_are_shown_to_the_reader():
    result = v.verify(make_state(REPORT.replace("less [2]", "less [9]"), drafts=2))
    assert "## Citation check" in result["report"]


def test_split_sentences():
    body = "Prices fell 1.4% vs. LFP in the U.S. market [1]. It rose. [2] Then stopped [3].\n\n| A | B |\n|---|---|\n| x [1] | y |"
    assert [s for s, _, _ in v.split_sentences(body)] == [
        "Prices fell 1.4% vs. LFP in the U.S. market [1].",
        "It rose [2].",
        "Then stopped [3].",
        "| x [1] | y |",
    ]
