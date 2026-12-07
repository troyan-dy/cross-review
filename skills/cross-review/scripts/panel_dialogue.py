#!/usr/bin/env python3
"""Manage stateful interactive cross-review dialogues, answers, and Russian transcripts."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from crossreview.dialogue_cli import build_parser, dispatch  # noqa: E402
from crossreview.errors import ConfigError  # noqa: E402
from crossreview.jsonio import emit, fail, utf8_stdio  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    """Run one panel_dialogue subcommand and print a single JSON line."""
    utf8_stdio()
    args = build_parser(__doc__).parse_args(argv)
    try:
        emit(dispatch(args))
    except (ConfigError, OSError, ValueError) as error:
        return fail(str(error))
    return 0


if __name__ == "__main__":
    sys.exit(main())
