"""Rate each pair of reports from 1 to 5 without being told which agent wrote which.

uv run streamlit run evals/rate.py
"""

import json
import random
import re
from pathlib import Path

import streamlit as st

RUNS, RATINGS = Path("evals/results/runs"), Path("evals/results/ratings.json")


def load(question_id: str, system: str) -> dict:
    return json.loads((RUNS / f"{question_id}_{system}.json").read_text())


def show(report: str) -> None:
    body = report.split("\n", 1)[1]  # The title is the same question for both.
    st.markdown(re.sub(r"([$~])", r"\\\1", re.sub(r"^#+ ", "#### ", body, flags=re.M)))


st.set_page_config(page_title="Blind rating", layout="wide")
ratings = json.loads(RATINGS.read_text()) if RATINGS.exists() else {}
ids = sorted(p.stem.split("_")[0] for p in RUNS.glob("*_agent.json"))
ids = [i for i in ids if (RUNS / f"{i}_baseline.json").exists()]
left = [i for i in ids if i not in ratings]

st.progress(len(ratings) / len(ids), f"{len(ratings)} of {len(ids)} rated")
if not left:
    st.success("All rated. Now run: uv run python evals/score.py")
    st.stop()

current = left[0]
systems = ["agent", "baseline"]
random.Random(f"order-{current}").shuffle(systems)  # Fixed per question, so a refresh keeps the order.
st.title(load(current, "agent")["question"])

with st.form(current):
    st.caption("1 = useless, 3 = decent, 5 = I would send this to my boss. Judge usefulness, balance and trust.")
    scores = {}
    for column, system, name in zip(st.columns(2), systems, "AB"):
        with column:
            st.header(f"Report {name}")
            scores[system] = st.radio(f"Report {name}", [1, 2, 3, 4, 5], index=None, horizontal=True)
            show(load(current, system)["report"])
    if st.form_submit_button("Save and continue", type="primary"):
        if None in scores.values():
            st.error("Rate both reports first.")
        else:
            RATINGS.write_text(json.dumps({**ratings, current: scores}, indent=2) + "\n")
            st.rerun()
