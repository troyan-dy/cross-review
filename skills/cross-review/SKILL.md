---
name: cross-review
description: >-
  Review a change through an interactive multi-vendor MCP dialogue (Codex, Gemini,
  Claude) and cross-check findings. Use for «перекрёстное ревью», «дебаты моделей»,
  «cross-review», or continuing a prior review round.
---

# Cross-review

Conduct a multi-vendor code review as a stateful interactive dialogue across at least two providers configured in `cross-review.toml`.

Let `S` denote `scripts` next to this file and run scripts with `python3 -B` (or `python -B` on Windows).

## Rules

- Keep the reviewed repository and its git state read-only. Never commit, checkout, pull, or fetch.
- Require at least two distinct providers from `panel_config.py show`.
- Keep every reviewer in one persistent session from initial review through every dialogue turn. Never spawn ephemeral sessions per round.
- Write all findings, dialogue quotes, verdicts, and reports in Russian.
- Verify every accepted or disputed claim directly against the source files in the host session before recording a final decision.

## Procedure

### 1. Resolve scope and initialize the run

1. Determine the review subject, git base, and run directory `.cross-review/runs/<task>/<run>/` using [scope.md](references/scope.md).
2. Read the active panel profile (default starter is [cross-review.toml](assets/cross-review.toml)) with `python3 -B "$S/panel_config.py" show <repo>`.
3. Initialize the dialogue state with `python3 -B "$S/panel_dialogue.py" init <run_dir> <repo> --subject "<subject>"`.

### 2. Run independent reviews in persistent sessions

1. Launch all configured reviewers in parallel using the stateful transports in [transports.md](references/transports.md).
2. Ask each reviewer to inspect the resolved scope according to its `intent`, verify file paths and line numbers in code, and return `find` JSON in Russian.
3. Capture each reviewer's persistent session identifier (`thread_id`, `conversation_id`, or native agent ID).
4. Record every initial answer with `python3 -B "$S/panel_dialogue.py" record-find <run_dir> <reviewer_id> <answer_file> --transport <mcp|native|cli> --session-id <id>`.

### 3. Run the interactive multi-turn dialogue

1. Group overlapping or competing findings across vendors into topics and register them with `python3 -B "$S/panel_dialogue.py" open-topics <run_dir> <topics_json>`.
2. Loop while `python3 -B "$S/panel_dialogue.py" next <run_dir>` returns `"done": false`.
3. For each entry in `turns`, send the reviewer ONLY the open topics and their `opponent_messages` in its existing persistent session (`codex_reply`, Antigravity `reply`/`converse`, or `SendMessage`/`--resume`).
4. Validate and store each turn with `python3 -B "$S/panel_dialogue.py" record-turn <run_dir> <reviewer_id> <answer_file> <topic_ids...>`.
5. Print a concise Russian quote of each substantive exchange in chat so the user can follow the live debate.
6. Topics that reach agreement or concession close automatically (`agreed` or `dismissed`). Topics still open at `max_rounds` escalate to `needs_decision`.

### 4. Verify in code and decide

1. Read the source files referenced by `agreed` and `needs_decision` topics directly in the host session.
2. Write the final host verdicts (`decision` JSON) and record them with `python3 -B "$S/panel_dialogue.py" record-decision <run_dir> <decisions_json>`.

### 5. Present the Russian report

Summarize the review scope, participating reviewers with their transports and session IDs, accepted findings grouped by severity (`critical`, `major`, `minor`), unresolved or dismissed disputes, and the path to `<run_dir>/transcript.md`. End with a clear question on the next action.
