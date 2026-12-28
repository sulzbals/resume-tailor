"""A stand-in for the model: prepared replies, and a record of every request."""

import json
import re
from collections.abc import Callable
from threading import Lock
from typing import Any

from resume_tailor.llm.client import ChatRequest

Reply = dict[str, Any] | str | Exception


class FakeLlm:
    """Answers each stage from a list of replies, or with a function of the request."""

    def __init__(self, **replies: list[Reply] | Callable[[ChatRequest], Reply]) -> None:
        self.replies = replies
        self.requests: list[ChatRequest] = []
        self._lock = Lock()

    def send(self, request: ChatRequest) -> str:
        with self._lock:
            self.requests.append(request)
            source = self.replies[request.stage]
            reply = source(request) if callable(source) else source.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply if isinstance(reply, str) else json.dumps(reply)

    def sent_to(self, stage: str) -> list[ChatRequest]:
        return [r for r in self.requests if r.stage == stage]

    @property
    def everything_sent(self) -> str:
        return json.dumps([r.messages for r in self.requests], ensure_ascii=False)


def requirement(description: str, **changes) -> dict[str, Any]:
    return {
        "posting_text": description,
        "description": description,
        "category": "must_have",
        "importance": "high",
        "technologies": [],
        "expected_depth": "",
    } | changes


def match(achievement_id: str, **changes) -> dict[str, Any]:
    return {
        "achievement_id": achievement_id,
        "evidence_type": "direct",
        "relevance_score": 0.9,
        "rationale": "Shows it.",
    } | changes


def education_match(requirement_id: str, education_id: str, **changes) -> dict[str, Any]:
    ids = {"requirement_id": requirement_id, "education_id": education_id}
    evidence = {k: v for k, v in match("").items() if k != "achievement_id"}
    return ids | evidence | changes


def is_about_education(request: ChatRequest) -> bool:
    return "<education>" in request.messages[1]["content"]


def offered_ids(request: ChatRequest) -> list[str]:
    """The achievement IDs listed in a ranking request."""
    return re.findall(r"^- id: (\S+)$", request.messages[1]["content"], re.M)
