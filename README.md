# cross-review

[![tests](https://github.com/troyan-dy/cross-review/actions/workflows/test.yml/badge.svg)](https://github.com/troyan-dy/cross-review/actions/workflows/test.yml)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](./LICENSE)

Интерактивное перекрёстное ревью кода несколькими вендорами моделей (OpenAI Codex, Google Gemini, Anthropic Claude) через stateful MCP-диалог. Ревьюеры сохраняют свои сессии между раундами, спорят по конкретным замечаниям в коде, а финальное решение после проверки исходников выносит ведущая сессия.

[Установка](#установка) · [Настройка панели и MCP](#настройка-панели-и-mcp) · [Как устроен диалог](#как-устроен-диалог) · [CLI и артефакты](#cli-и-артефакты) · [Разработка](./DEVELOPMENT.md)

## Установка

### Claude Code

Репозиторий работает как маркетплейс и плагин Claude Code. В сессии Claude Code выполните команды ниже.

```text
/plugin marketplace add troyan-dy/cross-review
/plugin install cross-review@cross-review
```

Либо через терминал.

```sh
claude plugin marketplace add troyan-dy/cross-review
claude plugin install cross-review@cross-review
```

Обновление плагина выполняется командой `claude plugin update cross-review@cross-review`.

### Codex и Antigravity

Скопируйте каталоги `skills/cross-review` и `skills/cross-review-setup` в `~/.agents/skills/` (или в `~/.codex/skills/`). Чтобы хост-сессия могла вести stateful-диалог с Codex через MCP, зарегистрируйте встроенный сервер [`codex_mcp_server.mjs`](./skills/cross-review/scripts/codex_mcp_server.mjs).

```sh
agy mcp add codex-dialogue node /path/to/skills/cross-review/scripts/codex_mcp_server.mjs
claude mcp add codex-dialogue -- node /path/to/skills/cross-review/scripts/codex_mcp_server.mjs
```

Для Gemini подключите локальный MCP-сервер `antigravity` с инструментами `list_models`, `converse` и `reply`. При запуске из CLI без MCP-инструментов в чате скил использует встроенные обёртки [`codex_mcp.mjs`](./skills/cross-review/scripts/codex_mcp.mjs) и [`gemini_mcp.mjs`](./skills/cross-review/scripts/gemini_mcp.mjs).

## Настройка панели и MCP

Вызовите `/cross-review:cross-review-setup` в Claude Code или `$cross-review-setup` в Codex/Antigravity. Скил создаст `.cross-review/cross-review.toml` на основе персонального профиля `~/.agents/cross-review.toml` или шаблона [`cross-review.toml`](./skills/cross-review/assets/cross-review.toml).

```toml
max_rounds = 3

[[reviewers]]
id = "behavior"
provider = "openai"
model = "gpt-6.2-astra"
effort = "high"
intent = "Trace the change through its callers. Check behavioral regressions and compatibility."

[[reviewers]]
id = "edge-cases"
provider = "google"
model = "gemini-4-neon"
effort = "high"
intent = "Check boundary cases, retries, concurrency and partial failures."
```

Правила конфигурации панели описаны ниже.

- Панель должна содержать минимум двух ревьюеров от разных вендоров (`openai`, `anthropic`, `google`).
- Необязательный параметр `max_rounds` ограничивает число раундов спора (`1..5`, по умолчанию `3`).
- Для Google Gemini в `model` указывается семейство модели без суффикса effort (например `gemini-4-neon`), а `panel_config.py` собирает `runner_model` вида `gemini-4-neon-high`.
- По умолчанию Codex запускается в режиме `--sandbox read-only` с `--ignore-user-config`. Если вашему окружению нужен пользовательский конфиг Codex, задайте `CROSS_REVIEW_CODEX_USER_CONFIG=1`.

## Что нужно заранее

- **Python 3.11 или новее** для чтения `cross-review.toml` через `tomllib` (CLI-валидация ответов и базовый контракт работают начиная с Python 3.9).
- **Node.js 20+** и пакет `@modelcontextprotocol/sdk` (плюс `zod` для `codex_mcp_server.mjs`), если используются MCP-скрипты.
- **Git** для определения области ревью без изменения рабочей копии и истории.
- **Необязательно `gh` или `glab`** для ревью GitHub PR или GitLab MR по номеру и ссылке.

## Как устроен диалог

Процедура скила описана в [`SKILL.md`](./skills/cross-review/SKILL.md), правила области ревью в [`references/scope.md`](./skills/cross-review/references/scope.md), а транспорты и JSON-схемы в [`references/transports.md`](./skills/cross-review/references/transports.md).

1. **Область и инициализация.** Скил определяет дифф (ветка, коммиты, PR/MR, незакоммиченные правки) и вызывает `panel_dialogue.py init`.
2. **Независимый поиск в постоянных сессиях.** Все ревьюеры параллельно читают изменения и возвращают `find` JSON с сохранением `thread_id`, `conversation_id` или ID нативного агента.
3. **Интерактивные раунды.** Пересекающиеся или спорные находки объединяются в кросс-вендорные темы (`open-topics`). На каждом шаге ревьюер получает только свежие реплики оппонентов в свою существующую сессию (`codex_reply`, `reply`, `SendMessage`), а содержательные цитаты на русском языке выводятся пользователю в чат.
4. **Сходимость и эскалация.** Согласованные или снятые темы закрываются сразу (`agreed`, `dismissed`). При исчерпании `max_rounds` тема переходит в `needs_decision`.
5. **Проверка ведущим и отчёт.** Хост-сессия проверяет спорные и принятые пункты по коду, записывает вердикты (`record-decision`) и выводит отчёт со ссылкой на `transcript.md`.

## CLI и артефакты

В плагине два Python-скрипта: [`panel_config.py`](./skills/cross-review/scripts/panel_config.py) для конфигурации и [`panel_dialogue.py`](./skills/cross-review/scripts/panel_dialogue.py) для управления диалогом и валидации ответов.

Данные прогона пишутся в `<repo>/.cross-review/runs/<task>/<run>/`. При инициализации скрипт сам создаёт `.cross-review/runs/.gitignore` со строкой `*`, чтобы артефакты не попадали в git. Внутри каталога лежат `dialogue.json` и читаемый русский отчёт `transcript.md`.

## Лицензия

Проект распространяется по лицензии [MIT](./LICENSE).
