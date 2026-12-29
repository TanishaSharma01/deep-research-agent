"""Fakes shared by the tests, so they are free, fast and offline."""

from types import SimpleNamespace

import pytest

from deep_research_agent import nodes, verify
from deep_research_agent.config import REQUIRED
from deep_research_agent.schemas import Claim, Extraction, Plan, Reflection, SupportCheck, UncitedCheck

ANSWERS = {
    Plan: Plan(sub_questions=["a", "b", "c"]),
    Extraction: Extraction(claims=[Claim(source=1, claim="Hello", snippet="hello world")]),
    Reflection: Reflection(gaps=[], done=True),
    UncitedCheck: UncitedCheck(needs_citation=[]),
}


@pytest.fixture
def searches(monkeypatch):
    """Fake every outside call. Returns the list of searches made."""
    made = []
    for name in REQUIRED:
        monkeypatch.setenv(name, "test")

    def structured(schema):
        return SimpleNamespace(
            invoke=lambda _: ANSWERS[schema],
            batch=lambda prompts, config: [SupportCheck(reason="", supported=True) for _ in prompts],
        )

    def search(query):
        made.append(query)
        return [{"url": f"https://{query}.com", "title": query, "text": "hello world"}]

    reply = SimpleNamespace(text="Hello [1].", response_metadata={"stop_reason": "end_turn"})
    monkeypatch.setattr(nodes, "structured", structured)
    monkeypatch.setattr(verify, "structured", structured)
    monkeypatch.setattr(nodes, "search", search)
    monkeypatch.setattr(nodes, "strong_model", lambda: SimpleNamespace(invoke=lambda _: reply))
    return made
