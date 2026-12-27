"""The research graph. Nodes and edges are added in the next steps."""

from langgraph.graph import StateGraph

from deep_research_agent.schemas import ResearchState

builder = StateGraph(ResearchState)
