# Changelog

Формат — [Keep a Changelog](https://keepachangelog.com/ru/1.1.0/), версии — [semver](https://semver.org/lang/ru/).

## [Unreleased]

## [0.2.0] — 2026-11-29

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

[Unreleased]: https://github.com/troyan-dy/cross-review/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/troyan-dy/cross-review/releases/tag/v0.1.0
