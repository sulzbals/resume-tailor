"""The LangGraph graph. Stages themselves know nothing about LangGraph."""

import operator
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send
from langsmith import tracing_context

from resume_tailor.domain.config import RunConfig
from resume_tailor.domain.content import (
    BulletKind,
    BulletPlan,
    GeneratedContent,
    GeneratedExperienceContent,
    GroundedText,
    SkillGroup,
)
from resume_tailor.domain.evidence import EvidenceMatch, FitReport, JobRequirement
from resume_tailor.domain.records import Achievement, CareerProfile, Experience
from resume_tailor.kb import KbSnapshot
from resume_tailor.llm.client import LlmClient
from resume_tailor.llm.stages import (
    DECOMPOSITION,
    HEADLINE,
    RANKING,
    SKILLS,
    SUMMARY,
    build_fit_report,
    decompose,
    rank,
    rank_education,
    write_experience,
    write_headline,
    write_skills,
    write_summary,
)
from resume_tailor.selection import order_experiences, select_achievements

EDUCATION_RANKING = "education_ranking"
EXPERIENCES = "experiences"


class State(TypedDict, total=False):
    requirements: list[JobRequirement]
    matches: Annotated[list[EvidenceMatch], operator.add]
    fit_report: FitReport
    # Only set when tailoring
    plans: list[BulletPlan]
    written: Annotated[list[GeneratedExperienceContent], operator.add]
    skill_groups: list[SkillGroup]
    summary: GroundedText
    headline: GroundedText


class ExperienceTask(TypedDict):
    job: Experience
    plans: list[BulletPlan]
    fit_report: FitReport


@dataclass
class Monitor:
    """Where a run reports its progress. Every part is filled as soon as it is known."""

    progress: Callable[[str], None]
    save_fit_report: Callable[[FitReport], None]
    stage_seconds: dict[str, float] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


def _add_fit_stages(
    graph: StateGraph,
    client: LlmClient,
    job_description: str,
    profile: CareerProfile,
    monitor: Monitor,
) -> None:
    """Stages 1 to 3, ending in the node "coverage"."""

    def decomposition(state: State) -> State:
        return {"requirements": decompose(client, job_description)}

    def fan_out(state: State) -> list[Send]:
        # Stage 2 is a pass-through for now: every achievement is a candidate.
        return [Send(RANKING, requirement) for requirement in state["requirements"]]

    def ranking(requirement: JobRequirement) -> State:
        return {"matches": rank(client, requirement, profile.achievements)}

    def education_ranking(state: State) -> State:
        return {"matches": rank_education(client, state["requirements"], profile.education)}

    def coverage(state: State) -> State:
        report = build_fit_report(state["requirements"], state.get("matches", []))
        monitor.save_fit_report(report)
        return {"fit_report": report}

    graph.add_node(DECOMPOSITION, decomposition)
    graph.add_node(RANKING, ranking)
    graph.add_node(EDUCATION_RANKING, education_ranking)
    graph.add_node("coverage", coverage)
    graph.add_edge(START, DECOMPOSITION)
    graph.add_conditional_edges(DECOMPOSITION, fan_out, [RANKING])
    graph.add_edge(DECOMPOSITION, EDUCATION_RANKING)
    graph.add_edge([RANKING, EDUCATION_RANKING], "coverage")


def _add_writing_stages(
    graph: StateGraph,
    client: LlmClient,
    snapshot: KbSnapshot,
    config: RunConfig,
    years: int,
    build: Callable[[GeneratedContent], None],
    monitor: Monitor,
) -> None:
    """Stages 4 to 7, then `build` for assembly, rendering and compilation."""
    achievements = snapshot.profile.achievements
    jobs = order_experiences(snapshot.profile.experiences)

    def selection(state: State) -> State:
        plans = select_achievements(state["fit_report"], jobs, achievements, config.bullets)
        if all(plan.kind == BulletKind.OVERALL for plan in plans):
            monitor.warnings.append(
                "No achievement is usable evidence for any requirement, so this resume is not "
                "tailored: every job has one general bullet."
            )
        return {"plans": plans}

    def fan_out(state: State) -> list[Send]:
        return [
            Send(
                EXPERIENCES,
                ExperienceTask(
                    job=job,
                    plans=[p for p in state["plans"] if p.experience_id == job.id],
                    fit_report=state["fit_report"],
                ),
            )
            for job in jobs
        ]

    def experiences(task: ExperienceTask) -> State:
        content, warnings = write_experience(
            client, task["job"], task["plans"], task["fit_report"], achievements
        )
        monitor.warnings.extend(warnings)
        return {"written": [content]}

    def skills(state: State) -> State:
        return {"skill_groups": write_skills(client, state["fit_report"], achievements)}

    def selected(state: State) -> list[Achievement]:
        """Achievements with their own bullet, or all that are cited if none has one."""
        targeted = {
            p.primary_achievement_id for p in state["plans"] if p.kind == BulletKind.TARGETED
        }
        cited = {
            id
            for p in state["plans"]
            for id in (p.primary_achievement_id, *p.supporting_achievement_ids)
        }
        return [a for a in achievements if a.id in (targeted or cited)]

    def titles(state: State) -> list[str]:
        shown = {item.experience_id: item.displayed_title for item in state["written"]}
        return list(dict.fromkeys(shown[job.id] for job in jobs))

    def summary(state: State) -> State:
        text = write_summary(client, state["fit_report"], selected(state), titles(state), years)
        return {"summary": text}

    def headline(state: State) -> State:
        text = write_headline(client, state["fit_report"], selected(state), titles(state))
        return {"headline": text}

    def building(state: State) -> State:
        written = {item.experience_id: item for item in state["written"]}
        build(
            GeneratedContent(
                kb_snapshot_id=snapshot.snapshot_id,
                headline=state["headline"],
                summary=state["summary"],
                skill_groups=state["skill_groups"],
                experiences=[written[job.id] for job in jobs],
            )
        )
        return {}

    # Nodes cannot have the name of a state field, hence the prefix.
    graph.add_node("selection", selection)
    graph.add_node(EXPERIENCES, experiences)
    graph.add_node(f"write_{SKILLS}", skills)
    graph.add_node(f"write_{SUMMARY}", summary)
    graph.add_node(f"write_{HEADLINE}", headline)
    graph.add_node("build", building)
    graph.add_edge("coverage", "selection")
    graph.add_conditional_edges("selection", fan_out, [EXPERIENCES])
    graph.add_edge(EXPERIENCES, f"write_{SKILLS}")
    graph.add_edge(f"write_{SKILLS}", f"write_{SUMMARY}")
    graph.add_edge(f"write_{SUMMARY}", f"write_{HEADLINE}")
    graph.add_edge(f"write_{HEADLINE}", "build")
    graph.add_edge("build", END)


def run_fit(
    client: LlmClient,
    job_description: str,
    snapshot: KbSnapshot,
    config: RunConfig,
    monitor: Monitor,
) -> None:
    """Run stages 1 to 3."""
    graph = StateGraph(State)
    _add_fit_stages(graph, client, job_description, snapshot.profile, monitor)
    graph.add_edge("coverage", END)
    _run(graph, config, len(snapshot.profile.experiences), monitor)


def run_tailor(
    client: LlmClient,
    job_description: str,
    snapshot: KbSnapshot,
    config: RunConfig,
    monitor: Monitor,
    years: int,
    build: Callable[[GeneratedContent], None],
) -> None:
    """Run all stages. `build` receives the written content and produces the resume."""
    graph = StateGraph(State)
    _add_fit_stages(graph, client, job_description, snapshot.profile, monitor)
    _add_writing_stages(graph, client, snapshot, config, years, build, monitor)
    _run(graph, config, len(snapshot.profile.experiences), monitor)


# Which entry of stage_seconds a node's time belongs to. Other nodes use no model.
_TIMED = {
    DECOMPOSITION: DECOMPOSITION,
    RANKING: RANKING,
    EDUCATION_RANKING: RANKING,
    EXPERIENCES: EXPERIENCES,
    f"write_{SKILLS}": SKILLS,
    f"write_{SUMMARY}": SUMMARY,
    f"write_{HEADLINE}": HEADLINE,
}


def _run(graph: StateGraph, config: RunConfig, jobs: int, monitor: Monitor) -> None:
    requirements = ranked = written = 0
    seconds: dict[str, float] = {}
    last = time.monotonic()
    monitor.progress("Reading the job description...")
    # Tracing would send career data to LangSmith if its variables are set on this machine.
    with tracing_context(enabled=False):
        for update in graph.compile().stream(
            {}, {"max_concurrency": config.llm.max_concurrency}, stream_mode="updates"
        ):
            now = time.monotonic()
            [node] = update
            if stage := _TIMED.get(node):
                seconds[stage] = seconds.get(stage, 0) + now - last
                monitor.stage_seconds[stage] = round(seconds[stage], 1)
            last = now

            if node == DECOMPOSITION:
                requirements = len(update[node]["requirements"])
                monitor.progress(
                    f"Found {requirements} requirements. Comparing them with your records..."
                )
            elif node == RANKING:
                ranked += 1
                monitor.progress(f"  {ranked} of {requirements}")
            elif node == "selection":
                monitor.progress("Writing the text for each job...")
            elif node == EXPERIENCES:
                written += 1
                monitor.progress(f"  {written} of {jobs}")
                if written == jobs:
                    monitor.progress("Writing the skills, summary and headline...")
            elif node == f"write_{HEADLINE}":
                monitor.progress("Building the PDF...")
