"""Symlink confinement checks for .cross-review/ inside the reviewed repository."""

from __future__ import annotations

from pathlib import Path

from crossreview.errors import ConfigError

REPO_DIR = ".cross-review"


def symlink_error(path: Path) -> ConfigError:
    """Build a configuration error for symlinks inside .cross-review/."""
    return ConfigError(f"{path}: a symlink in the repository's {REPO_DIR}/, remove it")


def confined(repo: Path, path: Path) -> Path:
    """Ensure path stays inside repo without crossing any symlinks."""
    root = Path(repo)
    try:
        parts = Path(path).relative_to(root).parts
    except ValueError:
        raise ConfigError(f"{path}: not inside the repository {root}") from None
    current = root
    for part in parts:
        current /= part
        if current.is_symlink():
            raise symlink_error(current)
    if ".." in parts or not path.resolve().is_relative_to(root.resolve()):
        raise ConfigError(f"{path}: leads outside the repository {root}")
    return path
