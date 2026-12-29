"""
Web Research Agent using LangGraph + Tavily Search.

Searches the web for a given topic, synthesizes findings, and returns
a structured research report.

Adapted from agents/01-web-research-agent in
https://github.com/ashishpatel26/500-AI-Agents-Projects to run on Claude.
Prompt, graph and search are unchanged. See README.md in this folder.

Usage:
    python agent.py
    python agent.py --query "latest advances in quantum computing"
"""

import argparse
import json
import os
import time
from pathlib import Path
from typing import Annotated, TypedDict

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_anthropic import ChatAnthropic
from langchain_tavily import TavilySearch
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages

load_dotenv()


def model_name() -> str:
    return os.environ["FAST_MODEL"].removeprefix("anthropic:")


class ResearchState(TypedDict):
    messages: Annotated[list, add_messages]
    query: str
    search_results: list[dict]
    report: str


def search_web(state: ResearchState) -> ResearchState:
    tool = TavilySearch(max_results=5)
    raw_results = tool.invoke(state["query"])
    if isinstance(raw_results, dict):
        results = raw_results.get("results", [])
    elif isinstance(raw_results, list):
        results = raw_results
    else:
        results = []
    return {"search_results": results}


def synthesize_report(state: ResearchState) -> ResearchState:
    # No temperature: Claude Haiku 5.5 rejects non-default sampling values.
    llm = ChatAnthropic(model=model_name(), max_tokens=16000)

    results_text = "\n\n".join(
        f"Source: {r.get('url', 'N/A')}\nTitle: {r.get('title', 'N/A')}\nContent: {r.get('content', '')[:500]}"
        for r in state["search_results"]
    )

    messages = [
        SystemMessage(content="You are a research analyst. Synthesize the search results into a clear, structured report with: Summary, Key Findings (bullet points), and Sources."),
        HumanMessage(content=f"Research query: {state['query']}\n\nSearch results:\n{results_text}"),
    ]

    response = llm.invoke(messages)
    stop_reason = response.response_metadata.get("stop_reason")
    if stop_reason != "end_turn":
        raise RuntimeError(f"Model stopped early: {stop_reason}")
    # .text() skips thinking blocks, which Claude returns alongside the report.
    return {"report": response.text(), "messages": [response]}


def build_graph() -> StateGraph:
    graph = StateGraph(ResearchState)
    graph.add_node("search", search_web)
    graph.add_node("synthesize", synthesize_report)
    graph.set_entry_point("search")
    graph.add_edge("search", "synthesize")
    graph.add_edge("synthesize", END)
    return graph.compile()


def main():
    parser = argparse.ArgumentParser(description="Web Research Agent")
    parser.add_argument("--query", default="latest advances in AI agents 2024", help="Research query")
    parser.add_argument("--save", type=Path, help="Also save the report (.md) and run data (.json) to this path stem")
    args = parser.parse_args()

    print(f"\n🔍 Researching: {args.query}\n")

    agent = build_graph()
    start = time.perf_counter()
    result = agent.invoke({"query": args.query, "messages": [], "search_results": [], "report": ""})

    latency = time.perf_counter() - start

    print("=" * 60)
    print("📄 RESEARCH REPORT")
    print("=" * 60)
    print(result["report"])

    if args.save:
        usage = result["messages"][-1].usage_metadata
        run = {
            "query": args.query,
            "model": model_name(),
            "latency_s": round(latency, 1),
            "input_tokens": usage["input_tokens"],
            "output_tokens": usage["output_tokens"],
            "search_results": [
                {"url": r.get("url"), "title": r.get("title"), "content": (r.get("content") or "")[:500]}
                for r in result["search_results"]
            ],
        }
        args.save.parent.mkdir(parents=True, exist_ok=True)
        args.save.with_suffix(".md").write_text(f"# {args.query}\n\n{result['report']}\n")
        args.save.with_suffix(".json").write_text(json.dumps(run, indent=2) + "\n")


if __name__ == "__main__":
    main()
