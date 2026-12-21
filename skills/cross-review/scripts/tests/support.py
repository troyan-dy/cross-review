"""Shared helpers for cross-review CLI and dialogue tests."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

TESTS = Path(__file__).resolve().parent
SCRIPTS = TESTS.parent
SKILL = SCRIPTS.parent

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

os.environ["GIT_CONFIG_GLOBAL"] = os.devnull
os.environ["GIT_CONFIG_NOSYSTEM"] = "1"


def git(repo: Path, *args: str) -> str:
    """Run git inside repo with a disposable test identity."""
    identity = ("-c", "user.name=test", "-c", "user.email=test@example.com")
    argv = ["git", "-C", str(repo), *identity, *args]
    return subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", check=True).stdout


def git_init(path: Path, commit: bool = False) -> Path:
    """Initialize a fresh git repository at path."""
    path.mkdir(parents=True, exist_ok=True)
    git(path, "init", "-q", "-b", "master")
    if commit:
        git(path, "commit", "-q", "--allow-empty", "-m", "init")
    return path


def run(
    script: str,
    *args: object,
    cwd: Path | None = None,
    env_overrides: dict[str, str] | None = None,
) -> subprocess.CompletedProcess:
    """Execute scripts/<script>.py under UTF-8 and return its completed process."""
    script_path = SCRIPTS / f"{script}.py"
    argv = [sys.executable, "-B", str(script_path), *map(str, args)]
    env = {**os.environ, "PYTHONUTF8": "1", **(env_overrides or {})}
    opts = {"capture_output": True, "text": True, "encoding": "utf-8", "cwd": cwd, "env": env}
    return subprocess.run(argv, **opts)


def write_json(path: Path, payload: object) -> Path:
    """Write payload as UTF-8 JSON to path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    formatted = json.dumps(payload, ensure_ascii=False, indent=2)
    path.write_text(f"{formatted}\n", encoding="utf-8")
    return path


def read_json(path: Path) -> object:
    """Read UTF-8 JSON from path."""
    return json.loads(path.read_text(encoding="utf-8"))


def last_json_line(stdout: str) -> dict:
    """Parse the final JSON line printed by a CLI script."""
    return json.loads(stdout.strip().splitlines()[-1])
