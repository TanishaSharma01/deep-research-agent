"""The research graph. More nodes are added in the next steps."""

from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy

from deep_research_agent.nodes import after_reflect, fan_out, plan, reflect, research, write
from deep_research_agent.schemas import ResearchState
from deep_research_agent.verify import after_verify, verify

builder = StateGraph(ResearchState)
builder.add_node("plan", plan)
builder.add_node("research", research, retry_policy=RetryPolicy(max_attempts=3))
builder.add_node("reflect", reflect)
builder.add_node("write", write)
builder.add_node("verify", verify)
builder.add_edge(START, "plan")
builder.add_conditional_edges("plan", fan_out, ["research"])
builder.add_edge("research", "reflect")  # Waits for every researcher in the round.
builder.add_conditional_edges("reflect", after_reflect, ["research", "write"])
builder.add_edge("write", "verify")
builder.add_conditional_edges("verify", after_verify, ["write", END])

# recursion_limit is a second safety net: LangGraph raises an error after this many steps.
graph = builder.compile().with_config(recursion_limit=15)
