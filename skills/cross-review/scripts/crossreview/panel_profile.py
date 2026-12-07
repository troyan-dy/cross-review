"""Load TOML review panels and resolve the exact model ID for each transport."""

from __future__ import annotations

import importlib
import re
from pathlib import Path

from crossreview import json_schema
from crossreview.errors import ConfigError
from crossreview.links import REPO_DIR, confined
from crossreview.schema import check_schema, summary

PANEL_FILE = "cross-review.toml"
DEFAULT_PANEL = Path(__file__).resolve().parents[2] / "assets" / PANEL_FILE
REVIEWERS_KEY = "reviewers"
DEFAULT_MAX_ROUNDS = 3
MIN_ROUNDS = 1
MAX_ROUNDS = 5
MIN_VENDORS = 2
ROLE_NAME = re.compile(r"[a-z0-9][a-z0-9_-]*")
MODEL_NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9.-]*")
PROVIDER_EFFORTS = (
    ("openai", ("low", "medium", "high", "xhigh", "max", "ultra")),
    ("anthropic", ("low", "medium", "high", "xhigh", "max")),
    ("google", ("low", "medium", "high", "xhigh")),
)


def resolve_panel(repo: Path, user: Path) -> Path:
    """Resolve the active panel path: project, personal profile, or bundled starter."""
    project = confined(repo, repo / REPO_DIR / PANEL_FILE)
    if project.exists():
        return project
    return user if user.exists() else DEFAULT_PANEL


def read_panel(path: Path) -> dict:
    """Parse and validate a TOML panel, resolving runner models and round limits."""
    try:
        toml_mod = importlib.import_module("tomllib")
    except ModuleNotFoundError:
        raise ConfigError("TOML panels require Python 3.11 or later") from None
    with path.open("rb") as stream:
        profile = toml_mod.load(stream)
    errors = check_schema(profile, _roster_schema(), str(path))
    if errors:
        raise ConfigError(summary(errors))
    reviewers = _reviewers(profile[REVIEWERS_KEY], path)
    return {
        "path": str(path),
        REVIEWERS_KEY: reviewers,
        "decision": "host",
        "max_rounds": profile.get("max_rounds", DEFAULT_MAX_ROUNDS),
    }


def setup_panel(repo: Path, user: Path) -> dict:
    """Create a project TOML panel once while preserving existing owner files."""
    target = confined(repo, repo / REPO_DIR / PANEL_FILE)
    kept = {"path": str(target), "created": False}
    if target.exists():
        return kept
    source = resolve_panel(repo, user)
    read_panel(source)
    target.parent.mkdir(exist_ok=True)
    template = source.read_bytes()
    try:
        with target.open("xb") as stream:
            stream.write(template)
    except FileExistsError:
        return kept
    return {"path": str(target), "created": True}


def _roster_schema() -> dict:
    efforts = dict(PROVIDER_EFFORTS)
    reviewer_schema = json_schema.closed(
        id=json_schema.string(),
        provider=json_schema.enum(*efforts),
        model=json_schema.string(),
        effort=json_schema.string(),
        intent=json_schema.string(),
    )
    return json_schema.typed(
        "object",
        additionalProperties=False,
        required=[REVIEWERS_KEY],
        properties={
            "max_rounds": json_schema.typed("integer", minimum=MIN_ROUNDS, maximum=MAX_ROUNDS),
            REVIEWERS_KEY: json_schema.array(reviewer_schema),
        },
    )


def _reviewers(entries: list[dict], path: Path) -> list[dict]:
    names = {reviewer["id"] for reviewer in entries}
    if len(names) != len(entries):
        raise ConfigError(f"{path}: duplicate reviewer id")
    providers = {reviewer["provider"] for reviewer in entries}
    if len(providers) < MIN_VENDORS:
        raise ConfigError(f"{path}: choose reviewers from at least two vendors")
    return [_reviewer(reviewer, path) for reviewer in entries]


def _reviewer(reviewer: dict, path: Path) -> dict:
    label = f"{path}: reviewer {reviewer['id']!r}"
    if not ROLE_NAME.fullmatch(reviewer["id"]):
        raise ConfigError(f"{label}: use a lowercase role id")
    if not reviewer["intent"].strip():
        raise ConfigError(f"{label}: intent is empty")
    runner_model = _runner_model(reviewer, label)
    return {**reviewer, "runner_model": runner_model}


def _runner_model(reviewer: dict, label: str) -> str:
    provider = reviewer["provider"]
    effort = reviewer["effort"]
    model = reviewer["model"]
    allowed = dict(PROVIDER_EFFORTS)[provider]
    if effort not in allowed:
        raise ConfigError(f"{label}: effort {effort!r} is unsupported for {provider}")
    if not MODEL_NAME.fullmatch(model):
        raise ConfigError(f"{label}: invalid model ID")
    if provider != "google":
        return model
    has_effort = model.rsplit("-", 1)[-1] in allowed
    if not model.startswith("gemini-") or has_effort:
        raise ConfigError(f"{label}: use a Gemini family ID without the effort suffix")
    return f"{model}-{effort}"
