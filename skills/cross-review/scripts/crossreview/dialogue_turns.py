"""Recording dialogue turns and retrieving pending batches."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from crossreview.dialogue_converge import evaluate_topic
from crossreview.dialogue_plan import ID_KEY, REVIEWER_KEY, ROUND_KEY, SPEAKERS_KEY, TOPICS_KEY, compute_plan
from crossreview.dialogue_report import STATUS_OPEN, format_transcript
from crossreview.dialogue_store import (
    SESSION_ID_KEY,
    SESSION_KEY,
    TRANSCRIPT_FILE,
    SessionRef,
    get_reviewer,
    load_state,
    save_state,
    touch_session,
)
from crossreview.errors import ConfigError
from crossreview.jsonio import now
from crossreview.panel_results import read_answer


@dataclass(frozen=True)
class TurnOptions:
    """Optional turn round override and session update metadata."""

    round_num: int | None = None
    transport: str | None = None
    session_id: str | None = None


def record_turn(
    run_dir: Path,
    reviewer_id: str,
    answer_path: Path,
    assigned_ids: list[str],
    options: TurnOptions | None = None,
) -> dict:
    """Validate one reviewer's dialogue turn, update convergence, and save transcript."""
    if not assigned_ids:
        raise ConfigError("record-turn requires at least one assigned topic ID")
    target_dir, state = load_state(run_dir)
    reviewer = get_reviewer(state, reviewer_id)
    responses = read_answer("dialogue", answer_path, assigned_ids)["responses"]
    for topic_id in assigned_ids:
        _validate_single_topic(state[TOPICS_KEY], topic_id, reviewer_id)
    return _finalize_turn(target_dir, state, reviewer, responses, options or TurnOptions())


def next_turns(run_dir: Path) -> dict:
    """Return pending interactive turns per reviewer for all open topics."""
    target_dir, state = load_state(run_dir)
    plan = compute_plan(state)
    return {**plan, "transcript_path": str(target_dir / TRANSCRIPT_FILE)}


def _finalize_turn(
    target_dir: Path,
    state: dict,
    reviewer: dict,
    responses: list[dict],
    opts: TurnOptions,
) -> dict:
    touch_session(reviewer, SessionRef(transport=opts.transport, session_id=opts.session_id))
    statuses = _apply_responses(state, reviewer, responses, opts.round_num)
    save_state(target_dir, state, format_transcript(state))
    plan = compute_plan(state)
    return {
        REVIEWER_KEY: reviewer[ID_KEY],
        "recorded_ids": [reply[ID_KEY] for reply in responses],
        "topic_statuses": statuses,
        **plan,
        "next_turns": plan["turns"],
        "transcript_path": str(target_dir / TRANSCRIPT_FILE),
    }


def _apply_responses(
    state: dict,
    reviewer: dict,
    responses: list[dict],
    round_num: int | None,
) -> dict[str, str]:
    statuses: dict[str, str] = {}
    rev_id = reviewer[ID_KEY]
    for response in responses:
        topic = state[TOPICS_KEY][response[ID_KEY]]
        turn_round = topic[ROUND_KEY] if round_num is None else round_num
        _append_message(topic, reviewer, response, turn_round)
        if rev_id in topic[SPEAKERS_KEY]:
            topic[SPEAKERS_KEY].remove(rev_id)
        if not topic[SPEAKERS_KEY]:
            evaluate_topic(topic, state["max_rounds"])
        statuses[topic[ID_KEY]] = topic["status"]
    return statuses


def _validate_single_topic(topics: dict, topic_id: str, reviewer_id: str) -> None:
    topic = topics.get(topic_id)
    if topic is None:
        raise ConfigError(f"unknown topic id {topic_id!r}")
    if topic["status"] != STATUS_OPEN:
        raise ConfigError(f"{topic_id}: topic is already {topic['status']}")
    due = topic[SPEAKERS_KEY]
    if reviewer_id not in topic["participants"] or (due and reviewer_id not in due):
        raise ConfigError(f"{topic_id}: reviewer {reviewer_id!r} cannot speak now")


def _append_message(topic: dict, reviewer: dict, response: dict, turn_round: int) -> None:
    session_id = (reviewer[SESSION_KEY] or {}).get(SESSION_ID_KEY)
    messages = topic["messages"]
    messages.append({
        "seq": len(messages) + 1,
        ROUND_KEY: turn_round,
        REVIEWER_KEY: reviewer[ID_KEY],
        "provider": reviewer["provider"],
        "model": reviewer["runner_model"],
        SESSION_ID_KEY: session_id,
        "stance": response["stance"],
        "severity": response["severity"],
        "message": response["message"].strip(),
        "evidence": response["evidence"].strip(),
        "resolved": response["resolved"],
        "timestamp": now(),
    })
