"""Load TOML review roles and resolve the exact model passed to each transport."""

from __future__ import annotations

import importlib
import re
from pathlib import Path
from types import MappingProxyType

from crossreview import json_schema
from crossreview.errors import ConfigError
from crossreview.layers import NAME, PLUGIN
from crossreview.links import REPO_DIR, confined
from crossreview.schema import check_schema, summary

PANEL_FILE = "cross-review.toml"
DEFAULT_PANEL = PLUGIN / PANEL_FILE
EFFORTS = MappingProxyType({
    "openai": ("low", "medium", "high", "xhigh", "max", "ultra"),
    "anthropic": ("low", "medium", "high", "xhigh", "max"),
    "google": ("low", "medium", "high", "xhigh"),
})
MODEL_NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9.-]*")
ROSTER = json_schema.closed(reviewers=json_schema.array(json_schema.closed(
    id=json_schema.string(),
    provider=json_schema.enum(*EFFORTS),
    model=json_schema.string(),
    effort=json_schema.string(),
    intent=json_schema.string(),
)))


def resolve_panel(repo: Path, user: Path) -> Path:
    """A project owns its panel; the personal and shipped profiles are fallbacks."""
    project = confined(repo, repo / REPO_DIR / PANEL_FILE)
    if project.exists():
        return project
    return user if user.exists() else DEFAULT_PANEL


def read_panel(path: Path) -> dict:
    """The resolved roster, with the host fixed as the decision maker."""
    try:
        parser = importlib.import_module("tomllib")
    except ModuleNotFoundError:
        raise ConfigError("TOML panels require Python 3.11 or later") from None
    with path.open("rb") as stream:
        profile = parser.load(stream)
    errors = check_schema(profile, ROSTER, str(path))
    if errors:
        raise ConfigError(summary(errors))
    reviewers = _reviewers(profile["reviewers"], path)
    return {"path": str(path), "reviewers": reviewers, "decision": "host"}


def setup_panel(repo: Path, user: Path) -> dict:
    """Create a starter config once, preserving any owner changes."""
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


def _reviewers(entries: list[dict], path: Path) -> list[dict]:
    names = {reviewer["id"] for reviewer in entries}
    if len(names) != len(entries):
        raise ConfigError(f"{path}: duplicate reviewer id")
    providers = {reviewer["provider"] for reviewer in entries}
    if len(providers) < 2:
        raise ConfigError(f"{path}: choose reviewers from at least two vendors")
    return [_reviewer(reviewer, path) for reviewer in entries]


def _reviewer(reviewer: dict, path: Path) -> dict:
    label = f"{path}: reviewer {reviewer['id']!r}"
    _check_role(reviewer, label)
    provider = reviewer["provider"]
    effort = reviewer["effort"]
    model = reviewer["model"]
    if effort not in EFFORTS[provider]:
        raise ConfigError(f"{label}: effort {effort!r} is unsupported for {provider}")
    if not MODEL_NAME.fullmatch(model):
        raise ConfigError(f"{label}: invalid model ID")
    runner_model = _runner_model(provider, model, effort, label)
    return {**reviewer, "runner_model": runner_model}


def _check_role(reviewer: dict, label: str) -> None:
    if not NAME.fullmatch(reviewer["id"]):
        raise ConfigError(f"{label}: use a lowercase role id")
    if not reviewer["intent"].strip():
        raise ConfigError(f"{label}: intent is empty")


def _runner_model(provider: str, model: str, effort: str, label: str) -> str:
    if provider != "google":
        return model
    has_effort = model.rsplit("-", 1)[-1] in EFFORTS[provider]
    if not model.startswith("gemini-") or has_effort:
        raise ConfigError(f"{label}: use a Gemini family ID without the effort suffix")
    return f"{model}-{effort}"
