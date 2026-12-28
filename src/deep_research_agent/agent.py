"""Run the graph with saved state and live progress. The command line and the UI both use this."""

import sqlite3
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END

from deep_research_agent.graph import build_graph
from deep_research_agent.verify import after_verify

DATABASE = Path("data/runs.sqlite")


class ResearchAgent:
    """Each run has a thread_id, which is the key for reopening or resuming it."""

    def __init__(self, checkpointer=None):
        self.checkpointer = checkpointer or open_database()
        self.graph = build_graph(self.checkpointer)

    def start(self, question: str, thread_id: str) -> Iterator[tuple[str, dict, str]]:
        """Research a question. Yields (node, changes, message) as each node finishes."""
        if self.get(thread_id):  # Reusing an id would mix two questions' findings.
            raise ValueError(f"Run {thread_id} already exists")
        yield from self._stream({"question": question}, thread_id)

    def resume(self, thread_id: str) -> Iterator[tuple[str, dict, str]]:
        """Continue an interrupted run from its last saved step."""
        if not self.get(thread_id):
            raise ValueError(f"No run with id {thread_id}")
        yield from self._stream(None, thread_id)  # None means "carry on", not "start again".

    def get(self, thread_id: str):
        """The saved state of a run, or None. `.values` is the state."""
        snapshot = self.graph.get_state(config_for(thread_id))
        return snapshot if snapshot.values else None

    def history(self, thread_id: str) -> list:
        """Every saved step of a run, oldest first."""
        return list(self.graph.get_state_history(config_for(thread_id)))[::-1]

    def runs(self) -> list[tuple[str, str, bool]]:
        """(thread_id, question, finished) for every saved run, newest first."""
        # list() first: the saver holds its lock while iterating, so get() inside the loop would hang.
        starts = list(self.checkpointer.list(None, filter={"source": "input"}))
        found = []
        for checkpoint in starts:
            thread_id = checkpoint.config["configurable"]["thread_id"]
            if snapshot := self.get(thread_id):
                found.append((thread_id, snapshot.values["question"], is_finished(snapshot)))
        return found

    def _stream(self, graph_input, thread_id):
        for update in self.graph.stream(graph_input, config_for(thread_id), stream_mode="updates"):
            for node, changes in update.items():
                if node.startswith("__"):  # LangGraph's own notes, such as "this result was saved earlier".
                    continue
                yield node, changes, describe(node, changes)


def is_finished(snapshot) -> bool:
    """True once the last draft has been checked.

    snapshot.next is not enough: it is also empty if a run stops just after its researchers finish.
    """
    state = snapshot.values
    return not snapshot.next and bool(state.get("verdict")) and after_verify(state) == END


def new_thread_id() -> str:
    return uuid4().hex[:8]


def config_for(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}


def open_database(path: Path = DATABASE) -> SqliteSaver:
    path.parent.mkdir(exist_ok=True)
    connection = sqlite3.connect(path, check_same_thread=False)  # SqliteSaver does its own locking.
    # Our own class has to be named here, or it will not be loaded back.
    serde = JsonPlusSerializer(allowed_msgpack_modules=[("deep_research_agent.schemas", "Finding")])
    return SqliteSaver(connection, serde=serde)


def describe(node: str, changes: dict) -> str:
    """One line of progress for a person to read."""
    match node:
        case "plan":
            return f"Researching {count(len(changes['sub_questions']), 'sub-question')}..."
        case "research":
            found = changes["findings"]
            topic = f": {found[0].sub_question}" if found else ""
            return f"Found {count(len(found), 'fact')}{topic}"
        case "reflect":
            gaps = len(changes["sub_questions"])
            return f"Found {count(gaps, 'gap')}, searching again..." if gaps else "Research complete, writing the report..."
        case "write":
            return f"Draft {changes['drafts']} written, checking citations..."
        case "verify":
            if changes["verdict"] == "pass":
                return "All citations passed"
            problems = count(len(changes["errors"]), "citation problem")
            if "report" in changes:
                return f"{problems} left, listed in the report"
            return f"Found {problems}, rewriting..."
    return node


def count(n: int, noun: str) -> str:
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"
