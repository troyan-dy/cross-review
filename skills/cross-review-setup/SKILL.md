---
name: cross-review-setup
description: >-
  Configure the cross-review panel in TOML and verify interactive MCP transports.
  Use for "cross-review setup", "настрой перекрёстное ревью", or changing review
  roles, models, max_rounds, and reasoning effort.
---

# Cross-review setup

Configure the TOML review panel in `.cross-review/cross-review.toml` (or `~/.agents/cross-review.toml` when outside a repository) and verify that stateful MCP transports are ready.

Let `S` denote `../cross-review/scripts` next to this skill directory and run scripts with `python3 -B` (or `python -B` on Windows).

## Procedure

1. **Inspect current state**:
   - Inside a git repository, run `python3 -B "$S/panel_config.py" setup <repo>` to create `.cross-review/cross-review.toml` from the personal profile or bundled [cross-review.toml](../cross-review/assets/cross-review.toml) without overwriting an existing project file.
   - Outside a repository, inspect or create `~/.agents/cross-review.toml`.
2. **Collect preferences**:
   - Confirm `max_rounds` (integer `1..5`, default `3`).
   - Confirm at least two `[[reviewers]]` entries from at least two distinct providers (`openai`, `anthropic`, `google`).
   - For Google Gemini reviewers, store the family ID in `model` without an effort suffix (for example `gemini-4-neon` with `effort = "high"`; `panel_config.py` resolves `runner_model = "gemini-4-neon-high"`).
   - Keep every reviewer's `intent` focused and non-overlapping.
3. **Validate the saved TOML**:
   - Run `python3 -B "$S/panel_config.py" validate <toml_path>` and confirm exit code `0`.
4. **Verify interactive transports**:
   - If `google` is configured, verify Antigravity MCP with `node "$S/gemini_mcp.mjs" list_models` (or native `list_models` MCP tool).
   - If `openai` is configured, verify `codex-dialogue` MCP or `node --check "$S/codex_mcp.mjs"` and `codex login status`.
5. **Report**:
   - Show the validated path, `max_rounds`, resolved `reviewers` with `runner_model`, and transport check status in Russian.
