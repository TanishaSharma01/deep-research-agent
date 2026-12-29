"""Offline tests for saving, streaming and resuming. See conftest.py for the fakes."""

import pytest

from deep_research_agent import config, nodes
from deep_research_agent.agent import ResearchAgent, open_database
from deep_research_agent.schemas import Finding

def test_streams_progress_and_reopens_after_a_restart(searches, tmp_path):
    path = tmp_path / "runs.sqlite"
    messages = [m for _, _, m in ResearchAgent(open_database(path)).start("Q?", "run1")]
    assert messages[0] == "Researching 3 sub-questions..."
    assert messages[-1] == "All citations passed"

    reopened = ResearchAgent(open_database(path))  # A new process would do the same.
    state = reopened.get("run1").values
    assert "Hello [1]." in state["report"]
    assert all(isinstance(f, Finding) for f in state["findings"]) and len(state["findings"]) == 3
    assert reopened.runs() == [("run1", "Q?", True)]


def test_resumes_without_repeating_finished_work(searches, tmp_path, monkeypatch):
    path = tmp_path / "runs.sqlite"
    working = nodes.strong_model

    def broken():
        raise RuntimeError("writer is down")

    monkeypatch.setattr(nodes, "strong_model", broken)
    agent = ResearchAgent(open_database(path))
    with pytest.raises(RuntimeError):
        list(agent.start("Q?", "run1"))
    assert agent.get("run1").next == ("write",)
    assert agent.runs() == [("run1", "Q?", False)]

    monkeypatch.setattr(nodes, "strong_model", working)
    resumed = [node for node, _, _ in ResearchAgent(open_database(path)).resume("run1")]
    assert resumed == ["write", "verify"]
    assert len(searches) == 3  # No searches were repeated.


def test_runs_do_not_mix(searches, tmp_path):
    agent = ResearchAgent(open_database(tmp_path / "runs.sqlite"))
    list(agent.start("First?", "run1"))
    list(agent.start("Second?", "run2"))
    assert len(agent.get("run2").values["findings"]) == 3
    with pytest.raises(ValueError):
        list(agent.start("Again?", "run1"))
    with pytest.raises(ValueError):
        list(agent.resume("missing"))


def test_a_run_stopped_just_after_research_is_not_finished(searches, tmp_path):
    agent = ResearchAgent(open_database(tmp_path / "runs.sqlite"))
    updates = agent.start("Q?", "run1")
    for _ in range(4):  # The plan and all three researchers.
        next(updates)
    updates.close()
    assert agent.runs() == [("run1", "Q?", False)]

    resumed = [node for node, _, _ in agent.resume("run1")]
    assert "__metadata__" not in resumed and resumed[-1] == "verify"
    assert agent.runs() == [("run1", "Q?", True)]
    assert len(searches) == 3


def test_missing_keys_are_named(monkeypatch):
    for name in config.REQUIRED:
        monkeypatch.setenv(name, "test")
    assert config.missing_settings() == ""
    monkeypatch.setenv("TAVILY_API_KEY", "")
    assert "TAVILY_API_KEY" in config.missing_settings()
