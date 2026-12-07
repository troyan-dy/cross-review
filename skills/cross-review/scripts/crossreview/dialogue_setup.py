"""Initialization, session binding, and initial findings recording."""

from __future__ import annotations

from pathlib import Path

from crossreview import dialogue_store as store
from crossreview.dialogue_report import format_transcript
from crossreview.errors import ConfigError
from crossreview.jsonio import now
from crossreview.panel_profile import MAX_ROUNDS, MIN_ROUNDS, PANEL_FILE, read_panel, resolve_panel
from crossreview.panel_results import read_answer

REVIEWERS_KEY = "reviewers"
FINDINGS_KEY = "findings"
GAPS_KEY = "coverage_gaps"


def init_dialogue(
    run_dir: Path,
    repo: Path,
    subject: str,
    max_rounds: int | None = None,
    config_path: Path | None = None,
) -> dict:
    """Create a new dialogue run directory with dialogue.json and transcript.md."""
    if not subject.strip():
        raise ConfigError("subject must not be empty")
    repo_root = _resolve_repo(repo)
    panel = read_panel(_pick_profile(repo_root, config_path))
    rounds = _resolve_rounds(panel["max_rounds"], max_rounds)

    target_dir = run_dir.expanduser().resolve()
    store.ensure_runs_gitignore(target_dir, repo_root)
    target_dir.mkdir(parents=True, exist_ok=True)
    state = _initial_state(subject, repo_root, panel["path"], rounds, panel[REVIEWERS_KEY])
    store.save_state(target_dir, state, format_transcript(state))
    return {
        "run_dir": str(target_dir),
        "state_path": str(target_dir / store.STATE_FILE),
        "transcript_path": str(target_dir / store.TRANSCRIPT_FILE),
        "panel_path": panel["path"],
        "max_rounds": rounds,
        REVIEWERS_KEY: list(state[REVIEWERS_KEY].values()),
    }


def set_session(run_dir: Path, reviewer_id: str, ref: store.SessionRef) -> dict:
    """Bind or update a reviewer's persistent session ID and transport."""
    if ref.transport not in store.TRANSPORTS:
        raise ConfigError(f"unsupported transport {ref.transport!r}")
    if not ref.session_id or not ref.session_id.strip():
        raise ConfigError("session_id must not be empty")
    target_dir, state = store.load_state(run_dir)
    reviewer = store.get_reviewer(state, reviewer_id)
    turns = (reviewer[store.SESSION_KEY] or {}).get("turns", 0)
    reviewer[store.SESSION_KEY] = {
        "transport": ref.transport,
        "session_id": ref.session_id.strip(),
        "turns": turns,
    }
    store.save_state(target_dir, state, format_transcript(state))
    return {"reviewer_id": reviewer_id, store.SESSION_KEY: reviewer[store.SESSION_KEY]}


def record_find(
    run_dir: Path,
    reviewer_id: str,
    answer_path: Path,
    ref: store.SessionRef | None = None,
) -> dict:
    """Validate and record a reviewer's initial independent findings."""
    target_dir, state = store.load_state(run_dir)
    reviewer = store.get_reviewer(state, reviewer_id)
    answer = read_answer("find", answer_path, [])
    store.touch_session(reviewer, ref or store.SessionRef())
    reviewer[FINDINGS_KEY] = answer[FINDINGS_KEY]
    reviewer[GAPS_KEY] = answer[GAPS_KEY]
    store.save_state(target_dir, state, format_transcript(state))
    return {
        "reviewer_id": reviewer_id,
        "findings_count": len(answer[FINDINGS_KEY]),
        "coverage_gaps_count": len(answer[GAPS_KEY]),
        store.SESSION_KEY: reviewer[store.SESSION_KEY],
    }


def _resolve_repo(repo: Path) -> Path:
    repo_root = repo.expanduser().resolve()
    if not repo_root.is_dir():
        raise ConfigError(f"repository directory does not exist: {repo_root}")
    return repo_root


def _resolve_rounds(default_rounds: int, override: int | None) -> int:
    rounds = default_rounds if override is None else override
    if isinstance(rounds, bool) or not isinstance(rounds, int):
        raise ConfigError("max_rounds must be an integer between 1 and 5")
    if not MIN_ROUNDS <= rounds <= MAX_ROUNDS:
        raise ConfigError("max_rounds must be an integer between 1 and 5")
    return rounds


def _pick_profile(repo_root: Path, config_path: Path | None) -> Path:
    if config_path is not None:
        return config_path.expanduser().resolve()
    return resolve_panel(repo_root, Path.home() / ".agents" / PANEL_FILE)


def _initial_state(
    subject: str,
    repo_root: Path,
    panel_path: str,
    rounds: int,
    entries: list[dict],
) -> dict:
    reviewers = {
        reviewer["id"]: {
            **reviewer,
            store.SESSION_KEY: None,
            FINDINGS_KEY: None,
            GAPS_KEY: [],
        }
        for reviewer in entries
    }
    return {
        "version": 1,
        "subject": subject.strip(),
        "repo": str(repo_root),
        "panel_path": panel_path,
        "max_rounds": rounds,
        "created_at": now(),
        REVIEWERS_KEY: reviewers,
        "topics": {},
        "decisions": {},
    }
