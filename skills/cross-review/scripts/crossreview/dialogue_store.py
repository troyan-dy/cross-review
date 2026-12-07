"""State persistence, session tracking, and .gitignore confinement for dialogue runs."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from crossreview.errors import ConfigError
from crossreview.jsonio import UTF8, pretty_json
from crossreview.links import REPO_DIR, confined

STATE_FILE = "dialogue.json"
TRANSCRIPT_FILE = "transcript.md"
TRANSPORTS = ("mcp", "native", "cli")
RUNS_DIR = "runs"
SESSION_KEY = "session"
SESSION_ID_KEY = "session_id"


@dataclass(frozen=True)
class SessionRef:
    """Transport and session identifier for a persistent reviewer."""

    transport: str | None = None
    session_id: str | None = None


def load_state(run_dir: Path) -> tuple[Path, dict]:
    """Load dialogue.json from run_dir and return the resolved directory and state."""
    target_dir = run_dir.expanduser().resolve()
    state_path = target_dir / STATE_FILE
    if not state_path.is_file():
        raise ConfigError(f"dialogue state not found: {state_path}")
    try:
        state = json.loads(state_path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise ConfigError(f"invalid dialogue state {state_path}: {error}") from None
    return target_dir, state


def save_state(run_dir: Path, state: dict, transcript: str) -> None:
    """Persist dialogue.json and transcript.md in UTF-8."""
    (run_dir / STATE_FILE).write_text(pretty_json(state), encoding=UTF8)
    (run_dir / TRANSCRIPT_FILE).write_text(transcript, encoding=UTF8)


def get_reviewer(state: dict, reviewer_id: str) -> dict:
    """Return a reviewer entry from state or raise ConfigError."""
    reviewers = state["reviewers"]
    if reviewer_id not in reviewers:
        raise ConfigError(f"unknown reviewer id {reviewer_id!r}")
    return reviewers[reviewer_id]


def touch_session(reviewer: dict, ref: SessionRef) -> None:
    """Validate and update a reviewer's transport, session_id, and turn counter."""
    if ref.transport is not None and ref.transport not in TRANSPORTS:
        raise ConfigError(f"unsupported transport {ref.transport!r}")
    if ref.session_id is not None and not ref.session_id.strip():
        raise ConfigError("session_id must not be empty")
    existing = reviewer[SESSION_KEY]
    if existing is None and ref.session_id is None and ref.transport is None:
        return
    transport, session_id = _resolve_session_fields(existing, ref, reviewer["id"])
    turns = ((existing or {}).get("turns") or 0) + 1
    reviewer[SESSION_KEY] = {
        "transport": transport,
        SESSION_ID_KEY: session_id,
        "turns": turns,
    }


def ensure_runs_gitignore(run_dir: Path, repo_root: Path) -> None:
    """Keep .cross-review/runs/ ignored in git and confined without symlinks."""
    runs_root = repo_root / REPO_DIR / RUNS_DIR
    try:
        run_dir.relative_to(runs_root)
    except ValueError:
        return
    confined(repo_root, run_dir)
    runs_root.mkdir(parents=True, exist_ok=True)
    gitignore = confined(repo_root, runs_root / ".gitignore")
    if not gitignore.exists():
        gitignore.write_text("*\n", encoding=UTF8)


def _resolve_session_fields(existing: dict | None, ref: SessionRef, reviewer_id: str) -> tuple[str, str]:
    prior = existing or {}
    transport = ref.transport or prior.get("transport") or "mcp"
    raw_id = prior.get(SESSION_ID_KEY) if ref.session_id is None else ref.session_id
    session_id = raw_id.strip() if isinstance(raw_id, str) else ""
    if not session_id:
        raise ConfigError(f"reviewer {reviewer_id!r}: session_id is required when setting transport")
    return transport, session_id
