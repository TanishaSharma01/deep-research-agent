"""The web page. Run from the project root: uv run streamlit run ui/app.py"""

import re

import streamlit as st

from deep_research_agent.agent import ResearchAgent, is_finished, new_thread_id
from deep_research_agent.config import missing_settings
from deep_research_agent.nodes import cited_numbers, number_sources


@st.cache_resource
def get_agent() -> ResearchAgent:
    """One agent, shared by every visitor and kept between page refreshes."""
    return ResearchAgent()


def plain(text: str) -> str:
    """Stop Streamlit reading "$80 ... $58" as maths and "~5 ... ~6" as strikethrough."""
    return re.sub(r"([$~])", r"\\\1", text)


def run(updates) -> None:
    """Show progress while the agent works."""
    with st.status("Planning...", expanded=True) as status:
        try:
            for node, changes, message in updates:
                status.update(label=plain(message), expanded=True)  # It collapses without expanded.
                st.write(plain(message))
                if node in ("plan", "reflect"):  # Show what is about to be researched.
                    st.markdown(plain("\n".join(f"- {q}" for q in changes["sub_questions"])))
        except Exception as error:
            status.update(label="Stopped", state="error")
            st.error(f"{type(error).__name__}: {error}")
            st.info("The work so far is saved. Pick this run in the sidebar to continue it.")
            st.stop()
        status.update(label="Done", state="complete", expanded=False)


def show_report(thread_id: str, state: dict) -> None:
    """Show a finished report, its checks and its sources."""
    report = state["report"]
    text, _, rest = report.partition("\n## Sources\n")
    problems = [line for line in rest.partition("\n## Citation check\n")[2].splitlines() if line.startswith("- ")]

    if metrics := state["metrics"]:
        columns = st.columns(3)
        columns[0].metric("Facts with a citation", f"{metrics['citation_coverage']:.0%}")
        columns[1].metric("Citations backed by the source", f"{metrics['support_rate']:.0%}")
        columns[2].metric("Sources cited", len(cited_numbers(text)))
    if problems:
        with st.expander(f"⚠️ Citation problems left after the rewrite ({len(problems)})"):
            st.markdown(plain("\n".join(problems)))

    st.markdown(plain(text))
    show_sources(text, state)
    st.download_button(
        "Download .md", report, file_name=f"report-{thread_id}.md", mime="text/markdown", on_click="ignore"
    )


def show_sources(text: str, state: dict) -> None:
    """List each cited source with the quotes the agent took from it."""
    numbers = number_sources(state["sources"])
    cited = sorted(cited_numbers(text) & set(numbers.values()))
    with st.expander(f"Sources ({len(cited)})"):
        for n in cited:
            urls = [url for url, number in numbers.items() if number == n]
            title = re.sub(r"[\[\]]", "", state["sources"][urls[0]])
            st.markdown(f"**[{n}]** [{plain(title)}](<{urls[0]}>)")
            for quote in dict.fromkeys(f.snippet for f in state["findings"] if f.url in urls):
                st.caption(plain(f"“{' '.join(quote.split())}”"))


st.set_page_config(page_title="Deep Research Agent", page_icon="🔎")
if problem := missing_settings():
    st.error(problem)
    st.stop()
agent = get_agent()

st.title("Deep Research Agent")
st.caption("Plans, searches in parallel, fills its own gaps and checks every citation.")

with st.form("ask"):
    question = st.text_input("Research question", placeholder="Is remote work better for productivity?").strip()
    asked = st.form_submit_button("Research", type="primary")

progress = st.container()
result = st.empty()  # Holds one report at a time.
result.empty()  # Without this, the previous report stays on screen during a new run.

if asked and question:
    st.session_state.thread_id = new_thread_id()
    with progress:
        run(agent.start(question, st.session_state.thread_id))
elif asked:
    progress.warning("Type a question first.")

if thread_id := st.session_state.get("thread_id"):
    snapshot = agent.get(thread_id)
    if snapshot and not is_finished(snapshot):
        with progress:
            st.subheader(plain(snapshot.values["question"]))
            st.info("This run was interrupted. Finished steps are saved and will not be repeated.")
            if st.button("Continue this run"):
                run(agent.resume(thread_id))
                snapshot = agent.get(thread_id)
    if snapshot and is_finished(snapshot):
        with result.container():
            show_report(thread_id, snapshot.values)

# Last, so a run that has just finished is included.
with st.sidebar:
    st.header("Past runs")
    for run_id, past_question, finished in agent.runs():
        label = plain(past_question) if finished else f"⏸ {plain(past_question)}"
        if st.button(label, key=run_id, width="stretch"):
            st.session_state.thread_id = run_id
            st.rerun()
