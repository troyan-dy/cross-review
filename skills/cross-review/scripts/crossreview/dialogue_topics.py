"""Topic registration and cross-vendor validation for interactive dialogue."""

from __future__ import annotations

import json
from pathlib import Path

from crossreview import json_schema as js
from crossreview.dialogue_plan import compute_plan
from crossreview.dialogue_report import STATUS_OPEN, format_transcript
from crossreview.dialogue_store import TRANSCRIPT_FILE, load_state, save_state
from crossreview.errors import ConfigError
from crossreview.panel_profile import MIN_VENDORS
from crossreview.panel_results import SEVERITIES
from crossreview.schema import check_schema, summary


def open_topics(run_dir: Path, topics_path: Path) -> dict:
    """Register cross-vendor topics and compute the first round's speaking turns."""
    target_dir, state = load_state(run_dir)
    payload = _read_topics_payload(topics_path)
    topics = _collect_topics(payload["topics"], state["reviewers"])
    state["topics"] = topics
    state["decisions"] = {}
    save_state(target_dir, state, format_transcript(state))
    plan = compute_plan(state)
    return {
        "topics_count": len(topics),
        "open_ids": plan["open_ids"],
        "next_turns": plan["turns"],
        "transcript_path": str(target_dir / TRANSCRIPT_FILE),
    }


def _read_topics_payload(topics_path: Path) -> dict:
    try:
        payload = json.loads(topics_path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise ConfigError(f"cannot read topics file {topics_path}: {error}") from None
    errors = check_schema(payload, _topics_schema(), str(topics_path))
    if errors:
        raise ConfigError(summary(errors))
    return payload


def _collect_topics(raw_topics: list[dict], reviewers: dict) -> dict[str, dict]:
    seen_ids: set[str] = set()
    topics: dict[str, dict] = {}
    for raw in raw_topics:
        topic = _build_topic(raw, reviewers, seen_ids)
        topics[topic["id"]] = topic
    return topics


def _topics_schema() -> dict:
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
    return js.closed(topics=js.array(js.closed(
        id=js.string(),
        authors=js.array(js.string()),
        participants=js.array(js.string()),
        finding=finding,
    )))


def _build_topic(raw: dict, reviewers: dict, seen_ids: set[str]) -> dict:
    topic_id = raw["id"].strip()
    if not topic_id or topic_id in seen_ids:
        raise ConfigError(f"invalid or duplicate topic id {topic_id!r}")
    seen_ids.add(topic_id)

    authors = _validate_members(raw["authors"], reviewers, f"{topic_id}.authors")
    participants = _validate_members(raw["participants"], reviewers, f"{topic_id}.participants")
    if not set(authors).issubset(participants):
        raise ConfigError(f"{topic_id}: authors must be included in participants")
    if len({reviewers[member]["provider"] for member in participants}) < MIN_VENDORS:
        raise ConfigError(f"{topic_id}: dialogue requires participants from at least two providers")

    return {
        "id": topic_id,
        "authors": authors,
        "participants": participants,
        "finding": raw["finding"],
        "status": STATUS_OPEN,
        "final_severity": None,
        "round": 1,
        "next_speakers": _initial_speakers(authors, participants, reviewers),
        "messages": [],
    }


def _initial_speakers(authors: list[str], participants: list[str], reviewers: dict) -> list[str]:
    non_authors = [member for member in participants if member not in authors]
    if non_authors:
        return non_authors
    lead_provider = reviewers[authors[0]]["provider"]
    return [member for member in participants if reviewers[member]["provider"] != lead_provider]


def _validate_members(members: list[str], reviewers: dict, label: str) -> list[str]:
    if not members:
        raise ConfigError(f"{label} must not be empty")
    seen: set[str] = set()
    ordered: list[str] = []
    for member in members:
        if member not in reviewers:
            raise ConfigError(f"{label}: unknown reviewer id {member!r}")
        if member not in seen:
            seen.add(member)
            ordered.append(member)
    return ordered
