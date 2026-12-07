# Reviewer transports and answer contracts

Every reviewer keeps one persistent session across independent review (`find`) and interactive debate (`dialogue`).

Let `S` denote `scripts` next to `SKILL.md`.

## OpenAI (Codex)

1. **MCP `codex-dialogue` (preferred when available in the host session)**:
   - Initial review: call `codex_start` with `prompt`, `model`, `effort`, and `cwd`. Save the returned `thread_id`.
   - Dialogue turns: call `codex_reply` with the saved `thread_id`, `prompt`, `model`, `effort`, and `cwd`.
2. **Native Codex subagent**: when running inside Codex, keep one persistent subagent and continue it across rounds.
3. **Bundled MCP CLI fallback** (when host chat lacks MCP tools):
   - Start: `node "$S/codex_mcp.mjs" start <model> <effort> <workdir> <brief-file>` (uses bundled `codex_mcp_server.mjs`, prints JSON with `thread_id`).
   - Reply: `node "$S/codex_mcp.mjs" reply <thread_id> <model> <effort> <workdir> <brief-file>`.

Both `codex_mcp_server.mjs` and `codex_mcp.mjs` enforce a read-only sandbox and pass `--ignore-user-config` unless `CROSS_REVIEW_CODEX_USER_CONFIG=1` is set.

## Google (Gemini)

1. **Antigravity MCP (preferred when available in the host session)**:
   - Initial review: call `converse` with `model` set to `runner_model` and `prompt`. Save `conversation_id`.
   - Dialogue turns: call `reply` (or `converse`) with `conversation_id`, `model` set to `runner_model`, and `prompt`.
   - Use `list_models` when verifying model IDs during setup.
2. **MCP CLI fallback**:
   - Start: `node "$S/gemini_mcp.mjs" converse <runner_model> <brief-file>` (prints JSON with `conversation_id`).
   - Reply: `node "$S/gemini_mcp.mjs" converse <runner_model> <brief-file> --conversation <id>`.

## Anthropic (Claude)

1. **Native Claude Code Agent (preferred when running inside Claude Code)**:
   - Spawn one persistent `Agent` per Claude reviewer and continue it with `SendMessage` using its agent ID.
2. **CLI fallback**:
   - Start: `claude --print --model <model> --effort <effort> --output-format json --disable-slash-commands --strict-mcp-config --tools ""` and capture `session_id`.
   - Reply: rerun with `--resume <session_id>`.

## Answer contracts

Validate any answer file with `python3 -B "$S/panel_dialogue.py" validate <stage> <answer_file> [topic_ids...]`.

### `find`

```json
{
  "findings": [
    {
      "title": "Короткий заголовок",
      "severity": "critical|major|minor",
      "path": "relative/path.py",
      "line": 42,
      "claim": "Что сломано",
      "evidence": "Точная ссылка на код или вывод",
      "impact": "Последствие",
      "fix": "Как исправить"
    }
  ],
  "coverage_gaps": ["Файлы или ветки без полной проверки"]
}
```

### `dialogue`

`question` must always set `"resolved": false`. Empty `message` values are rejected.

```json
{
  "responses": [
    {
      "id": "F1",
      "stance": "agree|challenge|amend|concede|question",
      "severity": "critical|major|minor|none",
      "message": "Аргумент по-русски",
      "evidence": "relative/path.py:42",
      "resolved": true
    }
  ]
}
```

### `decision`

Only `accepted` decisions carry `critical`, `major`, or `minor`; `dismissed` and `unresolved` must use `"none"`.

```json
{
  "decisions": [
    {
      "id": "F1",
      "outcome": "accepted|dismissed|unresolved",
      "severity": "critical|major|minor|none",
      "reason": "Итог проверки ведущего по коду",
      "evidence": "relative/path.py:42"
    }
  ]
}
```
