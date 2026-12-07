"""Validate JSON answers for find, dialogue, and decision stages."""

from __future__ import annotations

from pathlib import Path

from crossreview import json_schema as js
from crossreview.errors import ConfigError
from crossreview.jsonio import extract_json
from crossreview.schema import check_schema, summary

SEVERITIES = ("critical", "major", "minor")
STANCES = ("agree", "challenge", "amend", "concede", "question")
OUTCOMES = ("accepted", "dismissed", "unresolved")
STAGE_FIND = "find"
STAGE_DIALOGUE = "dialogue"
STAGE_DECISION = "decision"
STAGES = (STAGE_FIND, STAGE_DIALOGUE, STAGE_DECISION)


def read_answer(stage: str, path: Path, assigned: list[str]) -> dict:
    """Parse one reviewer or host answer and validate schema and stage rules."""
    if stage not in STAGES:
        raise ConfigError(f"unsupported stage {stage!r}")
    answer = extract_json(path.read_text(encoding="utf-8-sig"))
    errors = check_schema(answer, _stage_schema(stage))
    if errors:
        raise ConfigError(summary(errors))
    if stage == STAGE_DIALOGUE:
        _check_assignment(answer["responses"], assigned)
        _check_dialogue(answer["responses"])
    elif stage == STAGE_DECISION:
        _check_assignment(answer["decisions"], assigned)
        _check_severity(answer["decisions"])
    return answer


def _find_schema() -> dict:
    finding = js.closed(
        title=js.string(),
        severity=js.enum(*SEVERITIES),
        path=js.string(),
        line=js.typed("integer", minimum=1),
        claim=js.string(),
        evidence=js.string(),
        impact=js.string(),
        fix=js.string(),
    )
    gaps = js.array(js.string())
    return js.closed(findings=js.array(finding), coverage_gaps=gaps)


def _stage_schema(stage: str) -> dict:
    if stage == STAGE_FIND:
        return _find_schema()
    if stage == STAGE_DIALOGUE:
        turn = js.closed(
            id=js.string(),
            stance=js.enum(*STANCES),
            severity=js.enum(*SEVERITIES, "none"),
            message=js.string(),
            evidence=js.string(),
            resolved=js.typed("boolean"),
        )
        return js.closed(responses=js.array(turn))
    decision = js.closed(
        id=js.string(),
        outcome=js.enum(*OUTCOMES),
        severity=js.enum(*SEVERITIES, "none"),
        reason=js.string(),
        evidence=js.string(),
    )
    return js.closed(decisions=js.array(decision))


def _check_assignment(replies: list[dict], assigned: list[str]) -> None:
    received = sorted(reply["id"] for reply in replies)
    if received != sorted(set(assigned)):
        raise ConfigError("answer must contain each assigned ID exactly once")


def _check_dialogue(responses: list[dict]) -> None:
    for reply in responses:
        if not reply["message"].strip():
            raise ConfigError(f"{reply['id']}: dialogue message must not be empty")
        if reply["stance"] == "question" and reply["resolved"]:
            raise ConfigError(f"{reply['id']}: a question cannot mark resolved=true")


def _check_severity(decisions: list[dict]) -> None:
    for decision in decisions:
        accepted = decision["outcome"] == "accepted"
        severe = decision["severity"] in SEVERITIES
        if accepted != severe:
            raise ConfigError(f"{decision['id']}: only accepted findings have a severity")
