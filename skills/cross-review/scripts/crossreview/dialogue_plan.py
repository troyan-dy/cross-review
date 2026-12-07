"""Pending-turn planning and per-speaker opponent message slicing."""

from __future__ import annotations

from crossreview.dialogue_report import STATUS_AGREED, STATUS_DISMISSED, STATUS_NEEDS_DECISION, STATUS_OPEN
from crossreview.dialogue_store import SESSION_KEY

ID_KEY = "id"
ROUND_KEY = "round"
SPEAKERS_KEY = "next_speakers"
REVIEWER_KEY = "reviewer_id"
TOPICS_KEY = "topics"


def compute_plan(state: dict) -> dict:
    """Group open topics by due speaker and summarize overall topic statuses."""
    buckets = _empty_buckets()
    batches: dict[str, list[dict]] = {}
    for topic in state[TOPICS_KEY].values():
        bucket = buckets.get(topic["status"])
        if bucket is not None:
            bucket.append(topic[ID_KEY])
        if topic["status"] == STATUS_OPEN:
            _collect_topic_batches(topic, batches)
    return {
        "done": not buckets[STATUS_OPEN],
        "open_ids": buckets[STATUS_OPEN],
        "agreed_ids": buckets[STATUS_AGREED],
        "dismissed_ids": buckets[STATUS_DISMISSED],
        "needs_decision": buckets[STATUS_NEEDS_DECISION],
        "turns": _build_turn_batches(state["reviewers"], batches),
    }


def _empty_buckets() -> dict[str, list[str]]:
    return {
        STATUS_OPEN: [],
        STATUS_AGREED: [],
        STATUS_DISMISSED: [],
        STATUS_NEEDS_DECISION: [],
    }


def _collect_topic_batches(topic: dict, batches: dict[str, list[dict]]) -> None:
    for speaker in topic[SPEAKERS_KEY]:
        if speaker not in batches:
            batches[speaker] = []
        batches[speaker].append(_topic_prompt_context(topic, speaker))


def _build_turn_batches(reviewers: dict, batches: dict[str, list[dict]]) -> list[dict]:
    turns: list[dict] = []
    for rev_id, rev in reviewers.items():
        if rev_id not in batches:
            continue
        turns.append({
            REVIEWER_KEY: rev_id,
            "provider": rev["provider"],
            "model": rev["model"],
            "runner_model": rev["runner_model"],
            "effort": rev["effort"],
            SESSION_KEY: rev[SESSION_KEY],
            TOPICS_KEY: batches[rev_id],
        })
    return turns


def _topic_prompt_context(topic: dict, speaker: str) -> dict:
    messages = topic["messages"]
    last_own_idx = max(
        (idx for idx, entry in enumerate(messages) if entry[REVIEWER_KEY] == speaker),
        default=-1,
    )
    opponent_messages = [
        entry for entry in messages[last_own_idx + 1:]
        if entry[REVIEWER_KEY] != speaker
    ]
    return {
        ID_KEY: topic[ID_KEY],
        ROUND_KEY: topic[ROUND_KEY],
        "authors": topic["authors"],
        "finding": topic["finding"],
        "history": messages,
        "opponent_messages": opponent_messages,
    }
