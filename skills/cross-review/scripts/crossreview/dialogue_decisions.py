"""Recording final host decisions and summarizing outcomes."""

from __future__ import annotations

from pathlib import Path

from crossreview.dialogue_report import DECISIONS_KEY, OUTCOME_KEY, format_transcript
from crossreview.dialogue_store import TRANSCRIPT_FILE, load_state, save_state
from crossreview.errors import ConfigError
from crossreview.panel_results import read_answer


def record_decision(
    run_dir: Path,
    decision_path: Path,
    assigned_ids: list[str] | None = None,
) -> dict:
    """Validate and store host decisions and refresh transcript.md."""
    target_dir, state = load_state(run_dir)
    target_ids = _validate_targets(state["topics"], assigned_ids)
    for decision in read_answer("decision", decision_path, target_ids)[DECISIONS_KEY]:
        state[DECISIONS_KEY][decision["id"]] = decision
    save_state(target_dir, state, format_transcript(state))
    return {
        "decisions_count": len(state[DECISIONS_KEY]),
        "counts": _count_outcomes(state[DECISIONS_KEY]),
        "transcript_path": str(target_dir / TRANSCRIPT_FILE),
    }


def _validate_targets(topics: dict, assigned_ids: list[str] | None) -> list[str]:
    if not topics:
        raise ConfigError("no topics registered in dialogue")
    target_ids = assigned_ids or list(topics)
    missing = [topic_id for topic_id in target_ids if topic_id not in topics]
    if missing:
        raise ConfigError(f"unknown topic id {missing[0]!r}")
    return target_ids


def _count_outcomes(decisions: dict) -> dict[str, int]:
    counts = {"accepted": 0, "dismissed": 0, "unresolved": 0}
    for decision in decisions.values():
        counts[decision[OUTCOME_KEY]] += 1
    return counts
