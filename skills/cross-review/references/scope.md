# Scope and run directory

## Subject resolution

Resolve the reviewed change without mutating git history or working tree state.

| User request | Git or CLI input | Notes |
| --- | --- | --- |
| Branch vs base | `git diff <base>...HEAD` and `git log --oneline <base>..HEAD` | Default `<base>` to `origin/HEAD` or `master` / `main` |
| Commit range | `git diff <from>..<to>` | List commits in range |
| GitHub PR | `gh pr view <ref>` and `gh pr diff <ref>` | Read-only PR lookup |
| GitLab MR | `glab mr view <ref>` and `glab mr diff <ref>` | Read-only MR lookup |
| Working tree | `git status -sb`, `git diff`, `git diff --staged` | Record a local snapshot timestamp before launching reviewers |
| Directory or package | Target path list and `git diff` if applicable | Limit scope to the named files |

## Run directory layout

Store run artifacts under `<repo>/.cross-review/runs/<task>/<run>/`.

- `<task>` is a short lowercase slug for the branch, PR, or topic.
- `<run>` is a sequential tag (`run-1`, `run-2`) or timestamp (`YYYYMMDD-HHMMSS`).
- `panel_dialogue.py init` automatically creates `<repo>/.cross-review/runs/.gitignore` with `*` so run artifacts stay untracked even if the repository `.gitignore` uses an allowlist.

Files inside `<run_dir>`:

- `dialogue.json` stores reviewer sessions, findings, topic messages, statuses, and decisions.
- `transcript.md` holds the rendered Russian Markdown transcript updated after every command.
- Temporary prompt briefs and raw JSON answers (`*.json`, `*.txt`) for that run.
