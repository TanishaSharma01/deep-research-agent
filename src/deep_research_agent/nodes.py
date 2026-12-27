"""The graph's nodes. Each takes the state and returns only the keys it changes."""

from datetime import date

from deep_research_agent.config import fast_model
from deep_research_agent.prompts import PLANNER
from deep_research_agent.schemas import Plan, ResearchState


def plan(state: ResearchState) -> dict:
    """Split the question into sub-questions."""
    planner = fast_model().with_structured_output(Plan, method="json_schema")
    result = planner.invoke(
        [("system", PLANNER.format(today=date.today())), ("human", state["question"])]
    )
    return {"sub_questions": result.sub_questions, "round": 0}
