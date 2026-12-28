"""The data that flows through the research graph."""

import operator
from typing import Annotated, TypedDict

from pydantic import BaseModel, Field


class Finding(BaseModel):
    """One factual claim, tied to the exact source that supports it."""

    sub_question: str = Field(description="The sub-question this claim helps answer")
    claim: str = Field(description="One factual statement")
    url: str = Field(description="The exact URL the claim came from")
    snippet: str = Field(description="Text from the source that supports the claim")
    context: str = Field(default="", description="The snippet with the source text around it, for the verifier")


class ResearchState(TypedDict):
    """Shared by every node. A node returns only the keys it wants to change.

    Plain keys are overwritten. Annotated keys are merged by their reducer, so
    parallel researchers can all write to them in the same step.
    """

    question: str
    sub_questions: list[str]  # Overwritten: each round researches only the new gaps.
    findings: Annotated[list[Finding], operator.add]  # Appended across branches and rounds.
    sources: Annotated[dict[str, str], operator.or_]  # url -> title, merged the same way.
    round: int  # Research rounds completed; the reflection loop stops on this.
    report: str
    drafts: int  # Reports written so far; the rewrite loop stops on this.
    verdict: str  # The citation verifier's result: "pass" or "fail".
    errors: list[str]  # What the verifier found wrong, for the writer to fix.
    metrics: dict[str, float]  # citation_coverage and support_rate, logged on every run.


class Plan(BaseModel):
    """The planner's output."""

    sub_questions: list[str] = Field(
        min_length=1,
        max_length=5,
        description="3 to 5 independently searchable questions, the last looking for counter-evidence; "
        "1 or 2 for a simple factual question",
    )


class ResearchTask(TypedDict):
    """What each parallel researcher receives: its own sub-question, not the whole state."""

    sub_question: str


class Claim(BaseModel):
    """One claim as the model extracts it. Code turns the source number into a URL."""

    source: int = Field(description="The number of the source")
    claim: str = Field(description="One factual statement")
    snippet: str = Field(description="Supporting text copied word for word from the source")


class Extraction(BaseModel):
    """The researcher's output."""

    claims: list[Claim] = Field(description="2 to 4 claims, best first; fewer if the sources lack evidence")


class Reflection(BaseModel):
    """The reflector's output."""

    gaps: list[str] = Field(description="1 to 3 searchable questions, most important first; empty if done")
    done: bool = Field(description="True if the findings are enough to answer the question well")


class SupportCheck(BaseModel):
    """Whether a source backs up one sentence."""

    reason: str = Field(description="One short sentence. If unsupported, say what exactly the quotes do not back up")
    supported: bool


class UncitedCheck(BaseModel):
    """Which uncited sentences should have had a citation."""

    needs_citation: list[int] = Field(description="Numbers of the sentences that need a citation; empty if none do")
