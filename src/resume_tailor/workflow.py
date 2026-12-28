"""The LangGraph graph. Stages themselves know nothing about LangGraph."""

import operator
import time
from collections.abc import Callable
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send
from langsmith import tracing_context

from resume_tailor.domain.evidence import EvidenceMatch, FitReport, JobRequirement
from resume_tailor.domain.records import Achievement, Education
from resume_tailor.llm.client import LlmClient
from resume_tailor.llm.stages import (
    DECOMPOSITION,
    RANKING,
    build_fit_report,
    decompose,
    rank,
    rank_education,
)

EDUCATION_RANKING = "education_ranking"


class FitState(TypedDict, total=False):
    job_description: str
    achievements: list[Achievement]
    education: list[Education]
    requirements: list[JobRequirement]
    matches: Annotated[list[EvidenceMatch], operator.add]
    fit_report: FitReport


class RankingTask(TypedDict):
    requirement: JobRequirement
    achievements: list[Achievement]


def _fit_graph(client: LlmClient):
    def decomposition(state: FitState) -> FitState:
        return {"requirements": decompose(client, state["job_description"])}

    def fan_out(state: FitState) -> list[Send]:
        # Stage 2 is a pass-through for now: every achievement is a candidate.
        return [
            Send(RANKING, RankingTask(requirement=r, achievements=state["achievements"]))
            for r in state["requirements"]
        ]

    def ranking(task: RankingTask) -> FitState:
        return {"matches": rank(client, task["requirement"], task["achievements"])}

    def education_ranking(state: FitState) -> FitState:
        return {"matches": rank_education(client, state["requirements"], state["education"])}

    def coverage(state: FitState) -> FitState:
        return {"fit_report": build_fit_report(state["requirements"], state.get("matches", []))}

    graph = StateGraph(FitState)
    graph.add_node(DECOMPOSITION, decomposition)
    graph.add_node(RANKING, ranking)
    graph.add_node(EDUCATION_RANKING, education_ranking)
    graph.add_node("coverage", coverage)
    graph.add_edge(START, DECOMPOSITION)
    graph.add_conditional_edges(DECOMPOSITION, fan_out, [RANKING])
    graph.add_edge(DECOMPOSITION, EDUCATION_RANKING)
    graph.add_edge([RANKING, EDUCATION_RANKING], "coverage")
    graph.add_edge("coverage", END)
    return graph.compile()


def run_fit(
    client: LlmClient,
    job_description: str,
    achievements: list[Achievement],
    education: list[Education],
    max_concurrency: int,
    stage_seconds: dict[str, float],
    progress: Callable[[str], None],
) -> FitReport:
    """Run stages 1 to 3. `stage_seconds` is filled as stages finish, also if a later one fails."""
    state: FitState = {
        "job_description": job_description,
        "achievements": achievements,
        "education": education,
    }
    total = ranked = 0
    report = None
    started = time.monotonic()
    progress("Reading the job description...")
    # Tracing would send career data to LangSmith if its variables are set on this machine.
    with tracing_context(enabled=False):
        for update in _fit_graph(client).stream(
            state, {"max_concurrency": max_concurrency}, stream_mode="updates"
        ):
            now = time.monotonic()
            if DECOMPOSITION in update:
                stage_seconds[DECOMPOSITION] = round(now - started, 1)
                started = now
                total = len(update[DECOMPOSITION]["requirements"])
                progress(f"Found {total} requirements. Comparing them with your records...")
            elif RANKING in update:
                ranked += 1
                stage_seconds[RANKING] = round(now - started, 1)
                progress(f"  {ranked} of {total}")
            elif EDUCATION_RANKING in update:
                stage_seconds[RANKING] = round(now - started, 1)
            elif "coverage" in update:
                report = update["coverage"]["fit_report"]
    assert report is not None  # the graph always ends with coverage
    return report
