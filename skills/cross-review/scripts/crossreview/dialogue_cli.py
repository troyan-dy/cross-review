"""Argument parsing and command dispatch for panel_dialogue.py."""

from __future__ import annotations

import argparse
from pathlib import Path

from crossreview import cli
from crossreview.dialogue_decisions import record_decision
from crossreview.dialogue_report import render_transcript
from crossreview.dialogue_setup import init_dialogue, record_find, set_session
from crossreview.dialogue_store import SessionRef
from crossreview.dialogue_topics import open_topics
from crossreview.dialogue_turns import TurnOptions, next_turns, record_turn
from crossreview.panel_results import STAGES, read_answer

ARG_RUN_DIR = "run_dir"
ARG_ANSWER = "answer"
ARG_REVIEWER = "reviewer"


def build_parser(doc: str | None) -> argparse.ArgumentParser:
    """Create the subcommand parser for interactive panel dialogue operations."""
    root = cli.parser(doc)
    commands = root.add_subparsers(dest="command", required=True)
    _add_init_command(commands)
    _add_session_commands(commands)
    _add_turn_commands(commands)
    _add_report_commands(commands)
    return root


def dispatch(args: argparse.Namespace) -> dict:
    """Execute one panel_dialogue subcommand and return its JSON payload."""
    cmd = args.command
    if cmd == "init":
        return init_dialogue(
            args.run_dir,
            args.repo,
            args.subject,
            max_rounds=args.max_rounds,
            config_path=args.config,
        )
    if cmd == "session":
        ref = SessionRef(transport=args.transport, session_id=args.session_id)
        return set_session(args.run_dir, args.reviewer, ref)
    if cmd == "record-find":
        ref = SessionRef(transport=args.transport, session_id=args.session_id)
        return record_find(args.run_dir, args.reviewer, args.answer, ref=ref)
    if cmd == "open-topics":
        return open_topics(args.run_dir, args.topics)
    return _dispatch_turns(args)


def _add_init_command(commands: argparse._SubParsersAction) -> None:
    init_cmd = commands.add_parser("init")
    init_cmd.add_argument(ARG_RUN_DIR, type=Path)
    init_cmd.add_argument("repo", type=Path)
    init_cmd.add_argument("--subject", required=True)
    init_cmd.add_argument("--max-rounds", type=int, default=None)
    init_cmd.add_argument("--config", type=Path, default=None)


def _add_session_commands(commands: argparse._SubParsersAction) -> None:
    sess_cmd = commands.add_parser("session")
    sess_cmd.add_argument(ARG_RUN_DIR, type=Path)
    sess_cmd.add_argument(ARG_REVIEWER)
    sess_cmd.add_argument("--transport", required=True)
    sess_cmd.add_argument("--session-id", required=True)

    find_cmd = commands.add_parser("record-find")
    find_cmd.add_argument(ARG_RUN_DIR, type=Path)
    find_cmd.add_argument(ARG_REVIEWER)
    find_cmd.add_argument(ARG_ANSWER, type=Path)
    find_cmd.add_argument("--transport", default=None)
    find_cmd.add_argument("--session-id", default=None)


def _add_turn_commands(commands: argparse._SubParsersAction) -> None:
    open_cmd = commands.add_parser("open-topics")
    open_cmd.add_argument(ARG_RUN_DIR, type=Path)
    open_cmd.add_argument("topics", type=Path)

    turn_cmd = commands.add_parser("record-turn")
    turn_cmd.add_argument(ARG_RUN_DIR, type=Path)
    turn_cmd.add_argument(ARG_REVIEWER)
    turn_cmd.add_argument(ARG_ANSWER, type=Path)
    turn_cmd.add_argument("ids", nargs="+")
    turn_cmd.add_argument("--round", dest="round_num", type=int, default=None)
    turn_cmd.add_argument("--transport", default=None)
    turn_cmd.add_argument("--session-id", default=None)


def _add_report_commands(commands: argparse._SubParsersAction) -> None:
    commands.add_parser("next").add_argument(ARG_RUN_DIR, type=Path)

    dec_cmd = commands.add_parser("record-decision")
    dec_cmd.add_argument(ARG_RUN_DIR, type=Path)
    dec_cmd.add_argument(ARG_ANSWER, type=Path)
    dec_cmd.add_argument("ids", nargs="*")

    commands.add_parser("transcript").add_argument(ARG_RUN_DIR, type=Path)

    val_cmd = commands.add_parser("validate")
    val_cmd.add_argument("stage", choices=STAGES)
    val_cmd.add_argument(ARG_ANSWER, type=Path)
    val_cmd.add_argument("ids", nargs="*")


def _dispatch_turns(args: argparse.Namespace) -> dict:
    cmd = args.command
    if cmd == "record-turn":
        opts = TurnOptions(
            round_num=args.round_num,
            transport=args.transport,
            session_id=args.session_id,
        )
        return record_turn(args.run_dir, args.reviewer, args.answer, args.ids, options=opts)
    if cmd == "next":
        return next_turns(args.run_dir)
    if cmd == "record-decision":
        return record_decision(args.run_dir, args.answer, args.ids or None)
    if cmd == "transcript":
        return render_transcript(args.run_dir)
    return read_answer(args.stage, args.answer, args.ids)
