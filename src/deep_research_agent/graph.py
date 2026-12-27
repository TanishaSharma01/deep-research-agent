"""The research graph. More nodes are added in the next steps."""

from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy

from deep_research_agent.nodes import fan_out, plan, research
from deep_research_agent.schemas import ResearchState

builder = StateGraph(ResearchState)
builder.add_node("plan", plan)
builder.add_node("research", research, retry_policy=RetryPolicy(max_attempts=3))
builder.add_edge(START, "plan")
builder.add_conditional_edges("plan", fan_out, ["research"])
builder.add_edge("research", END)  # Step 6 replaces this with the reflector.

graph = builder.compile()
