#!/usr/bin/env python3
"""Read one panel answer, validate its stage and assigned finding IDs, and emit JSON."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from crossreview import cli  # noqa: E402
from crossreview.errors import ConfigError  # noqa: E402
from crossreview.jsonio import emit, fail  # noqa: E402
from crossreview.panel_results import SCHEMAS, read_answer  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    """Validate a response before handing it to the next stage."""
    parser = cli.parser(__doc__)
    parser.add_argument("stage", choices=tuple(SCHEMAS))
    parser.add_argument("answer", type=Path)
    parser.add_argument("ids", nargs="*")
    args = parser.parse_args(argv)
    try:
        emit(read_answer(args.stage, args.answer, args.ids))
    except (ConfigError, OSError, ValueError) as error:
        return fail(str(error))
    return 0


if __name__ == "__main__":
    sys.exit(main())
