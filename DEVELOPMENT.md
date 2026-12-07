# Разработка cross-review

Заметки для сопровождающих и контрибьюторов. Пользовательское описание в [README.md](./README.md).

## Раскладка репозитория

```text
.claude-plugin/
├── plugin.json                        # манифест плагина и semver-версия
└── marketplace.json                   # описание маркетплейса с корнем './'
skills/
├── cross-review/                      # основной скил интерактивного кросс-ревью
│   ├── SKILL.md                       # процедура ревью для агента
│   ├── assets/cross-review.toml       # стартовый шаблон панели
│   ├── references/
│   │   ├── scope.md                   # определение области ревью и каталога прогона
│   │   └── transports.md              # MCP/агентные транспорты и контракты ответов
│   └── scripts/
│       ├── codex_mcp_server.mjs       # встроенный read-only MCP-сервер Codex (codex_start/codex_reply)
│       ├── codex_mcp.mjs              # stdio MCP-клиент для Codex
│       ├── gemini_mcp.mjs             # stdio MCP-клиент для Antigravity Gemini
│       ├── panel_config.py            # CLI для TOML-панели (show, setup, validate)
│       ├── panel_dialogue.py          # CLI машины состояний диалога и валидатора ответов
│       ├── crossreview/               # чистая stdlib-логика скриптов
│       └── tests/                     # unit- и поведенческие тесты
└── cross-review-setup/                # скил настройки TOML-панели и транспортов
    └── SKILL.md
.github/
├── scripts/check_manifests.py         # сверка версий plugin.json, marketplace.json, CHANGELOG.md и SKILL.md
└── workflows/test.yml                 # CI: unittest (Python 3.9, 3.14), node --check, ruff, flake8 WPS
setup.cfg                              # настройки flake8 (select = WPS)
ruff.toml                              # настройки ruff (target-version = py39)
```

## Модули пакета `crossreview`

| Модуль | Назначение |
| --- | --- |
| `cli`, `errors`, `jsonio`, `json_schema`, `schema`, `links` | Парсер CLI, ошибки конфигурации, UTF-8 JSON, JSON Schema, проверка симлинков в `.cross-review/` |
| `panel_profile`, `panel_results` | Разбор и валидация `cross-review.toml`, проверка ответов стадий `find`, `dialogue`, `decision` |
| `dialogue_store`, `dialogue_setup`, `dialogue_topics` | Хранилище `dialogue.json`, привязка сессий, начальные находки, регистрация кросс-вендорных тем |
| `dialogue_converge`, `dialogue_plan`, `dialogue_turns` | Оценка сходимости раундов, нарезка `opponent_messages`, фиксация ходов |
| `dialogue_report`, `dialogue_decisions`, `dialogue_cli` | Русский `transcript.md`, вердикты ведущего, разбор подкоманд `panel_dialogue.py` |

## Требования к коду и тестам

- **Совместимость Python.** Все `.py`-файлы содержат `from __future__ import annotations`, обходятся только стандартной библиотекой и не используют `match` или runtime-аннотации `X | Y`. Импорт `tomllib` делается лениво в `panel_profile.py` с понятной ошибкой на Python ниже 3.11.
- **Стиль и линтеры.** Код проходит `ruff==0.17.2` и `wemake-python-styleguide==1.8.1` без добавления исключений в `setup.cfg` для рабочего кода. В нетестовых модулях избегаются изменяемые константы уровня модуля, `MappingProxyType`, лишние локальные переменные (не более 5) и перегруженные модули (не более 7 членов).
- **Контракт CLI.** Тест `tests/test_cli.py` проверяет каждый `scripts/*.py` (`panel_config.py`, `panel_dialogue.py`): `-h`/`--help` возвращает код 0 и `usage:` в stdout, отсутствие аргументов или неизвестный флаг дают код 2 и `usage:` в stderr.
- **Достижимость файлов.** На каждый файл внутри `skills/cross-review/` должна вести ссылка из `SKILL.md` или `references/`.

## Локальные проверки

Запускайте из корня репозитория.

```sh
python -B -m unittest discover -s skills/cross-review/scripts/tests -v
uv run --python 3.9 python -B -m unittest discover -s skills/cross-review/scripts/tests
uv run --python 3.14 python -B -m unittest discover -s skills/cross-review/scripts/tests
node --check skills/cross-review/scripts/codex_mcp_server.mjs
node --check skills/cross-review/scripts/codex_mcp.mjs
node --check skills/cross-review/scripts/gemini_mcp.mjs
uvx ruff==0.17.2 check .
uvx --python 3.14 --from flake8 --with wemake-python-styleguide==1.8.1 flake8 .
python .github/scripts/check_manifests.py
claude plugin validate .claude-plugin/plugin.json
claude plugin validate .
```

## Выпуск новой версии

1. Обновите `version` в [`.claude-plugin/plugin.json`](./.claude-plugin/plugin.json).
2. Добавьте раздел версии в [`CHANGELOG.md`](./CHANGELOG.md).
3. Проверьте `python .github/scripts/check_manifests.py`, закоммитьте изменения и поставьте тег `v<версия>`.
