"""Convergence evaluation and speaker routing after each dialogue wave."""

from __future__ import annotations

from crossreview.dialogue_report import STATUS_AGREED, STATUS_DISMISSED, STATUS_NEEDS_DECISION

SEVERITY_KEY = "severity"
ROUND_KEY = "round"
AUTHORS_KEY = "authors"
MESSAGES_KEY = "messages"


def evaluate_topic(topic: dict, max_rounds: int) -> None:
    """Evaluate topic convergence after a wave of speakers finishes."""
    if not topic[MESSAGES_KEY]:
        return
    current_round = topic[ROUND_KEY]
    non_authors = _non_authors(topic)
    latest = {msg["reviewer_id"]: msg for msg in topic[MESSAGES_KEY]}

    if current_round == 1 and _round1_agreed(topic, latest, non_authors):
        _close_topic(topic, STATUS_AGREED, topic["finding"][SEVERITY_KEY])
        return

    authors_wave = _is_authors_wave(topic, non_authors)
    if _try_converge_wave(topic, latest, non_authors, authors_wave):
        return
    if current_round >= max_rounds:
        _close_topic(topic, STATUS_NEEDS_DECISION, None)
        return
    topic[ROUND_KEY] = current_round + 1
    topic["next_speakers"] = list(non_authors if authors_wave else topic[AUTHORS_KEY])


def _is_authors_wave(topic: dict, non_authors: list[str]) -> bool:
    current_round = topic[ROUND_KEY]
    spoke_now = set()
    for msg in topic[MESSAGES_KEY]:
        if msg[ROUND_KEY] == current_round:
            spoke_now.add(msg["reviewer_id"])
    author_spoke = bool(set(topic[AUTHORS_KEY]) & spoke_now)
    other_spoke = bool(set(non_authors) & spoke_now)
    return author_spoke and not other_spoke


def _non_authors(topic: dict) -> list[str]:
    authors = topic[AUTHORS_KEY]
    participants = topic["participants"]
    others = [member for member in participants if member not in authors]
    if others:
        return others
    return [member for member in participants if member != authors[0]]


def _try_converge_wave(
    topic: dict,
    latest: dict[str, dict],
    non_authors: list[str],
    authors_wave: bool,
) -> bool:
    if not authors_wave and topic[ROUND_KEY] <= 1:
        return False
    active = topic[AUTHORS_KEY] if authors_wave else non_authors
    agreed = _agreed_severity(latest, topic["participants"], active)
    if agreed is None:
        return False
    status = STATUS_DISMISSED if agreed == "none" else STATUS_AGREED
    _close_topic(topic, status, agreed)
    return True


def _round1_agreed(topic: dict, latest: dict[str, dict], non_authors: list[str]) -> bool:
    spoke_now = set()
    for msg in topic[MESSAGES_KEY]:
        if msg[ROUND_KEY] == 1:
            spoke_now.add(msg["reviewer_id"])
    if not set(non_authors).issubset(spoke_now):
        return False
    initial_sev = topic["finding"][SEVERITY_KEY]
    for member in non_authors:
        reply = latest[member]
        if reply["stance"] != "agree":
            return False
        if not reply["resolved"] or reply[SEVERITY_KEY] != initial_sev:
            return False
    return True


def _agreed_severity(
    latest: dict[str, dict],
    participants: list[str],
    active: list[str],
) -> str | None:
    if not all(member in latest for member in participants):
        return None
    severities = {latest[member][SEVERITY_KEY] for member in participants}
    if len(severities) != 1:
        return None
    for member in active:
        reply = latest[member]
        if not reply["resolved"]:
            return None
        if reply["stance"] not in ("agree", "concede"):
            return None
    return next(iter(severities))


def _close_topic(topic: dict, status: str, severity: str | None) -> None:
    topic["status"] = status
    topic["final_severity"] = severity
    topic["next_speakers"] = []
