"""The deep-research-agent command."""

import argparse
import sys
import time

from deep_research_agent.agent import ResearchAgent, is_finished, new_thread_id
from deep_research_agent.config import missing_settings


def main() -> None:
    parser = argparse.ArgumentParser(description="Research a question and write a report with checked citations.")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("question", nargs="?", help="what to research")
    action.add_argument("--list", action="store_true", help="list saved runs")
    action.add_argument("--show", metavar="ID", help="show a saved run without running anything")
    action.add_argument("--resume", metavar="ID", help="continue an interrupted run")
    args = parser.parse_args()
    agent = ResearchAgent()

    if args.list:
        for thread_id, question, finished in agent.runs():
            print(f"{thread_id}  {'finished   ' if finished else 'interrupted'}  {question}")
    elif args.show:
        show(agent, args.show, parser)
    elif problem := missing_settings():
        sys.exit(problem)
    else:
        thread_id = args.resume or new_thread_id()
        if args.resume and not agent.get(thread_id):
            parser.error(f"no run with id {thread_id}")
        run(agent, args.question, thread_id)


def run(agent: ResearchAgent, question: str | None, thread_id: str) -> None:
    """Start or resume a run, printing progress as it happens."""
    print(f"Run {thread_id}")
    start = time.perf_counter()
    updates = agent.start(question, thread_id) if question else agent.resume(thread_id)
    try:
        for _, _, message in updates:
            print(f"[{time.perf_counter() - start:4.0f}s] {message}", flush=True)
    except (Exception, KeyboardInterrupt) as error:
        print(f"\nStopped. Continue with: uv run deep-research-agent --resume {thread_id}")
        if isinstance(error, KeyboardInterrupt):
            sys.exit(130)
        raise
    print(f"\n{agent.get(thread_id).values['report']}")
    print(f"\nSee this run again with: uv run deep-research-agent --show {thread_id}")


def show(agent: ResearchAgent, thread_id: str, parser: argparse.ArgumentParser) -> None:
    """Print a saved run: its steps, results and report."""
    snapshot = agent.get(thread_id)
    if not snapshot:
        parser.error(f"no run with id {thread_id}")
    state = snapshot.values
    print(f"Question: {state['question']}")
    print(f"Status:   {'finished' if is_finished(snapshot) else 'interrupted'}")
    print(f"Results:  {len(state.get('findings', []))} findings, {len(state.get('sources', {}))} sources, "
          f"verdict {state.get('verdict') or '-'}, {state.get('metrics', {})}")
    print("Steps:")
    for step in agent.history(thread_id):
        if step.next:
            print(f"  {step.created_at[11:19]} UTC  {', '.join(step.next)}")
    print(f"\n{state.get('report', 'No report yet.')}")


if __name__ == "__main__":
    main()
