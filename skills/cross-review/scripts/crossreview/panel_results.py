"""Validate the answers exchanged by the reviewers and the host."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType

from crossreview import json_schema as js
from crossreview.errors import ConfigError
from crossreview.jsonio import extract_json
from crossreview.schema import check_schema, summary

SEVERITIES = ("critical", "major", "minor")
SCHEMAS = MappingProxyType({
    "find": js.closed(findings=js.array(js.closed(
        title=js.string(),
        severity=js.enum(*SEVERITIES),
        path=js.string(),
        line=js.typed("integer", minimum=1),
        claim=js.string(),
        evidence=js.string(),
        impact=js.string(),
        fix=js.string(),
    )), coverage_gaps=js.array(js.string())),
    "check": js.closed(checks=js.array(js.closed(
        id=js.string(),
        verdict=js.enum("confirmed", "refuted", "needs_evidence"),
        reason=js.string(),
        evidence=js.string(),
    ))),
    "reply": js.closed(replies=js.array(js.closed(
        id=js.string(),
        position=js.enum("concede", "amend", "defend"),
        reason=js.string(),
        evidence=js.string(),
    ))),
    "decision": js.closed(decisions=js.array(js.closed(
        id=js.string(),
        outcome=js.enum("accepted", "dismissed", "unresolved"),
        severity=js.enum(*SEVERITIES, "none"),
        reason=js.string(),
        evidence=js.string(),
    ))),
})
RESULT_KEYS = MappingProxyType({"check": "checks", "reply": "replies", "decision": "decisions"})


def read_answer(stage: str, path: Path, assigned: list[str]) -> dict:
    """Parse one answer and verify both the structure and its assignment."""
    answer = extract_json(path.read_text(encoding="utf-8-sig"))
    errors = check_schema(answer, SCHEMAS[stage])
    if errors:
        raise ConfigError(summary(errors))
    if stage != "find":
        _check_assignment(answer[RESULT_KEYS[stage]], assigned)
    if stage == "decision":
        _check_severity(answer["decisions"])
    return answer


def _check_assignment(replies: list[dict], assigned: list[str]) -> None:
    received = sorted(reply["id"] for reply in replies)
    if received != sorted(set(assigned)):
        raise ConfigError("answer must contain each assigned ID exactly once")


def _check_severity(decisions: list[dict]) -> None:
    for decision in decisions:
        accepted = decision["outcome"] == "accepted"
        severe = decision["severity"] in SEVERITIES
        if accepted != severe:
            raise ConfigError(f"{decision['id']}: only accepted findings have a severity")
