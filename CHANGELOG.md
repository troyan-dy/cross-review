# Changelog

Формат по [Keep a Changelog](https://keepachangelog.com/ru/1.1.0/), версии по [semver](https://semver.org/lang/ru/).

## [Unreleased]

## [1.0.0] - 2026-12-07

Полное переписывание плагина вокруг единого TOML-конфига панели и интерактивного многораундового MCP-диалога моделей.

### Добавлено

- Интерактивная машина состояний диалога (`skills/cross-review/scripts/panel_dialogue.py` и модули `dialogue_*` в `scripts/crossreview/`), поддерживающая этапы `find`, `dialogue` и `decision`, маршрутизацию ходов, раннюю сходимость, эскалацию при исчерпании `max_rounds` и генерацию `transcript.md` на русском языке.
- Встроенный read-only MCP-сервер `skills/cross-review/scripts/codex_mcp_server.mjs` (`codex_start`, `codex_reply`) и MCP-клиент `codex_mcp.mjs` для stateful-сессий Codex через `thread_id`.
- Поддержка stateful-диалогов `converse` и `reply` через `conversation_id` в `gemini_mcp.mjs`.
- Необязательный параметр `max_rounds` (`1..5`, по умолчанию `3`) в `cross-review.toml`.

### Изменено

- Скиллы `cross-review` и `cross-review-setup`, справочники `references/scope.md` и `references/transports.md`, а также документация переписаны с нуля под единую архитектуру интерактивного MCP-диалога.
- CI проверяет синтаксис `.mjs`-скриптов через `node --check` вместе с `unittest` (Python 3.9 и 3.14), `ruff`, `wemake-python-styleguide` и `check_manifests.py`.

### Удалено

- Устаревший JSON/batch-конвейер версии 0.1.0 (`cross-review.json`, `cross_config.py`, `codex_run.sh`, `panel_answer.py`, `review_*.py`, `debate_*.py`, старые линзы, промты и HTML-шаблон).

## [0.2.0] - 2026-11-29

### Добавлено

- Панель в `cross-review.toml`. Для каждой роли выбираются вендор, модель, effort и задача ревью.
- Gemini через Antigravity MCP на этапах поиска и перекрёстной проверки. Итог выносит запустившая скилл сессия.
- Команды создания TOML и проверки ответов панели. Прежние JSON-настройки и архивы поддерживаются.

### Изменено

- Логика скриптов скила переехала в пакет `scripts/crossreview/`, скрипты стали тонкими CLI. Аргументы,
  вывод и форматы файлов прогона прежние.
- Код скриптов и тестов проходит wemake-python-styleguide без нарушений; CI проверяет его в job `lint`,
  SessionStart-хук ставит его рядом с ruff. Рантайм по-прежнему Python 3.9+ и только stdlib.

## [0.1.0] — 2026-10-21

Первый публичный выпуск.

### Добавлено

- Скил `cross-review`: находки Claude и Codex по одному ростеру линз, синтез, проверка по коду, спор
  сторон в два раунда, модератор — сессия Claude или пара независимых моделей, итог с пересчитанными
  приоритетами, `report.md` и HTML-страница отчёта.
- Скил `cross-review-setup`: `.cross-review/` в репозитории с минимальным `cross-review.json`, README
  для владельца и копией дефолтов плагина.
- Двухслойная конфигурация: дефолты плагина и `.cross-review/` репозитория — уровни моделей, ростер,
  стадии, промты и линзы.
- PR GitHub и MR GitLab как предмет ревью через `gh` и `glab`.
- Маркетплейс Claude Code в том же репозитории: `claude plugin marketplace add troyan-dy/cross-review`.

[Unreleased]: https://github.com/troyan-dy/cross-review/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/troyan-dy/cross-review/compare/v0.2.0...v1.0.0
[0.2.0]: https://github.com/troyan-dy/cross-review/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/troyan-dy/cross-review/releases/tag/v0.1.0
