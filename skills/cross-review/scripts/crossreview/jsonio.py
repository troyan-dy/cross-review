"""JSON serialization and UTF-8 stdio helpers for CLI scripts."""

from __future__ import annotations

import io
import json
import re
import sys
from contextlib import suppress
from datetime import datetime

UTF8 = "utf-8"
FENCE = re.compile(r"```(?:json)?\s*\n(.*?)\n\s*```", re.S)


def utf8_stdio() -> None:
    """Reconfigure stdout and stderr to UTF-8 when wrapped as text streams."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding=UTF8, errors="replace")


def now() -> str:
    """Return the current local timestamp with second precision."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def emit(payload: object, *, sort_keys: bool = False) -> None:
    """Print payload as a single JSON line to stdout."""
    line = json.dumps(payload, ensure_ascii=False, sort_keys=sort_keys)
    sys.stdout.write(f"{line}\n")


def fail(message: str) -> int:
    """Print an error JSON line and return exit status 1."""
    emit({"error": message})
    return 1


def pretty_json(payload: object, *, ensure_ascii: bool = False) -> str:
    """Format payload as indented JSON with a trailing newline."""
    formatted = json.dumps(payload, ensure_ascii=ensure_ascii, indent=2)
    return f"{formatted}\n"


def extract_json(text: str) -> object:
    """Parse JSON from raw text, a fenced code block, or the outermost braces."""
    fenced = [fence.group(1) for fence in FENCE.finditer(text)]
    candidates = [text.strip(), *fenced]
    start = text.find("{")
    end = text.rfind("}")
    if 0 <= start < end:
        candidates.append(text[start:end + 1])
    for candidate in candidates:
        with suppress(ValueError):
            return json.loads(candidate)
    raise ValueError("no JSON object in the answer")
