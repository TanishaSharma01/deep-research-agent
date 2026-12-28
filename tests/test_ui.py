"""Offline tests for the web page."""

from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from deep_research_agent import nodes

APP = str(Path(__file__).parent.parent / "ui" / "app.py")


@pytest.fixture
def page(searches, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # Keeps test runs out of the real database.
    st.cache_resource.clear()
    return AppTest.from_file(APP, default_timeout=15).run()


def ask(page, question):
    page.text_input[0].set_value(question)
    return page.button[0].click().run()


def test_shows_the_plan_report_and_sources(page):
    ask(page, "Does it cost $5 or $6?")
    assert not page.exception
    shown = [m.value for m in page.markdown]
    assert "- a\n- b\n- c" in shown
    assert any("Hello [1]." in m and r"\$5 or \$6" in m for m in shown)
    assert page.expander[0].label == "Sources (1)"
    assert page.sidebar.button[0].label == r"Does it cost \$5 or \$6?"


def test_an_empty_question_does_nothing(page, searches):
    ask(page, "   ")
    assert page.warning[0].value == "Type a question first."
    assert searches == []


def test_a_failed_run_can_be_continued(page, searches, monkeypatch):
    working = nodes.strong_model

    def broken():
        raise RuntimeError("writer is down")

    monkeypatch.setattr(nodes, "strong_model", broken)
    ask(page, "Q?")
    assert "writer is down" in page.error[0].value

    monkeypatch.setattr(nodes, "strong_model", working)
    page.run()
    next(b for b in page.button if b.label == "Continue this run").click().run()
    assert any("Hello [1]." in m.value for m in page.markdown)
    assert len(searches) == 3


def test_remaining_citation_problems_are_shown(page, monkeypatch):
    reply = nodes.strong_model().invoke(None)
    reply.text = "Hello [9]."  # A source that does not exist, in both drafts.
    ask(page, "Q?")
    assert page.expander[0].label == "⚠️ Citation problems left after the rewrite (1)"
    assert "Source [9] does not exist" in page.expander[0].markdown[0].value
