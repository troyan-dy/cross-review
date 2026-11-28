---
name: cross-review-setup
description: Configure the cross-review panel in TOML. Use for "cross-review setup", "настрой перекрёстное ревью", or changing review roles, models, and reasoning effort.
argument-hint: "[путь к репозиторию]"
---

# Cross-review setup

Follow the [panel setup](../cross-review/references/panel.md#setup). Use the repository the user names, or the current Git root. Outside a repository, tune the personal profile at `~/.agents/cross-review.toml`. Resolve the adjacent review skill directory before running commands. Preserve an existing TOML profile and apply only the edits the user chooses. Show roles, intents, models, and efforts. The invoking session compares the arguments and decides the outcome.

For an explicit request to prepare the original Claude/Codex JSON tiers, prompts, or lenses, run `cross_config.py setup <repo>` from the review skill's scripts directory and inspect `cross_config.py show <repo>`. See the [JSON configuration reference](../cross-review/references/config.md).
