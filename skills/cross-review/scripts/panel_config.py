#!/usr/bin/env python3
"""Show, set up, or validate a cross-review TOML panel."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from crossreview import cli  # noqa: E402
from crossreview.errors import ConfigError  # noqa: E402
from crossreview.jsonio import emit, fail, utf8_stdio  # noqa: E402
from crossreview.panel_profile import PANEL_FILE, read_panel, resolve_panel, setup_panel  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    """Print one JSON line with the panel or a configuration error."""
    utf8_stdio()
    args = _parser().parse_args(argv)
    try:
        emit(_run(args))
    except (ConfigError, OSError, ValueError) as error:
        return fail(str(error))
    return 0


def _parser() -> argparse.ArgumentParser:
    root = cli.parser(__doc__)
    commands = root.add_subparsers(dest="command", required=True)
    for name in ("show", "setup", "validate"):
        commands.add_parser(name).add_argument("path", type=Path)
    return root


def _run(args: argparse.Namespace) -> dict:
    path = args.path.expanduser().resolve()
    user = Path.home() / ".agents" / PANEL_FILE
    if args.command == "setup":
        return setup_panel(path, user)
    if args.command == "show":
        path = resolve_panel(path, user)
    return read_panel(path)


if __name__ == "__main__":
    sys.exit(main())
