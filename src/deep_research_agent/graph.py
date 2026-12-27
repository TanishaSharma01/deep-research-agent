"""The research graph. More nodes are added in the next steps."""

from langgraph.graph import END, START, StateGraph

from deep_research_agent.nodes import plan
from deep_research_agent.schemas import ResearchState

builder = StateGraph(ResearchState)
builder.add_node("plan", plan)
builder.add_edge(START, "plan")
builder.add_edge("plan", END)  # Step 5 replaces this with the parallel researchers.

graph = builder.compile()
