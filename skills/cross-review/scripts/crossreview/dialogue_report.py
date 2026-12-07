"""Russian transcript formatting for interactive cross-review runs."""

from __future__ import annotations

from pathlib import Path

from crossreview.dialogue_store import SESSION_KEY, TRANSCRIPT_FILE, load_state
from crossreview.jsonio import UTF8

STATUS_OPEN = "open"
STATUS_AGREED = "agreed"
STATUS_DISMISSED = "dismissed"
STATUS_NEEDS_DECISION = "needs_decision"
DECISIONS_KEY = "decisions"
OUTCOME_KEY = "outcome"


def format_transcript(state: dict) -> str:
    """Render the full interactive dialogue state as Russian Markdown."""
    lines = [
        f"# Интерактивный диалог кросс-ревью: {state['subject']}",
        "",
        f"- Репозиторий: `{state['repo']}`",
        f"- Профиль панели: `{state['panel_path']}`",
        f"- Лимит раундов диалога: `{state['max_rounds']}`",
        f"- Создано: `{state['created_at']}`",
        "",
        "## Участники и сессии",
        "",
        *[_format_reviewer(reviewer) for reviewer in state["reviewers"].values()],
        "",
        "## Темы диалога",
        "",
    ]
    topics = state["topics"]
    if not topics:
        lines.append("_Темы диалога ещё не открыты._")
    for topic in topics.values():
        decision = state[DECISIONS_KEY].get(topic["id"])
        lines.extend(_format_topic(topic, decision))
    body = "\n".join(lines).rstrip()
    return f"{body}\n"


def render_transcript(run_dir: Path) -> dict:
    """Regenerate transcript.md from dialogue.json and return its metadata."""
    target_dir, state = load_state(run_dir)
    transcript = format_transcript(state)
    transcript_path = target_dir / TRANSCRIPT_FILE
    transcript_path.write_text(transcript, encoding=UTF8)
    return {"transcript_path": str(transcript_path), "bytes": len(transcript.encode(UTF8))}


def _format_reviewer(reviewer: dict) -> str:
    sess = reviewer[SESSION_KEY]
    if sess:
        sess_text = f"транспорт `{sess['transport']}`, сессия `{sess['session_id']}`, ходов: {sess['turns']}"
    else:
        sess_text = "сессия не открыта"
    findings = reviewer["findings"]
    count = "—" if findings is None else len(findings)
    return (
        f"- **{reviewer['id']}** (`{reviewer['provider']}` · `{reviewer['runner_model']}` "
        f"· effort `{reviewer['effort']}`) — {sess_text}; находок: {count}"
    )


def _format_topic(topic: dict, decision: dict | None) -> list[str]:
    lines = _topic_header(topic)
    if not topic["messages"]:
        lines.append("_Реплик в диалоге пока нет._")
    for message in topic["messages"]:
        lines.extend(_format_message(message))
    if decision:
        outcome_ru = _ru_label(OUTCOME_KEY, decision[OUTCOME_KEY])
        lines.extend([
            "",
            f"- **Решение ведущего**: **{outcome_ru}** (`{decision['severity']}`) — {decision['reason']}",
            f"  - Основание: {decision['evidence']}",
        ])
    lines.append("")
    return lines


def _topic_header(topic: dict) -> list[str]:
    finding = topic["finding"]
    status_ru = _ru_label("status", topic["status"])
    final_sev = f", итог: `{topic['final_severity']}`" if topic["final_severity"] else ""
    authors = ", ".join(topic["authors"])
    members = ", ".join(topic["participants"])
    return [
        f"### {topic['id']}: {finding['title']}",
        "",
        f"- Файл: `{finding['path']}:{finding['line']}`",
        f"- Авторы: {authors} | Участники: {members}",
        f"- Начальная серьёзность: `{finding['severity']}` | Статус: **{status_ru}**{final_sev}",
        f"- Утверждение: {finding['claim']}",
        f"- Доказательство: {finding['evidence']}",
        "",
    ]


def _format_message(message: dict) -> list[str]:
    stance_ru = _ru_label("stance", message["stance"])
    resolved_ru = "разрешено" if message["resolved"] else "открыто"
    sess_note = f", session `{message['session_id']}`" if message["session_id"] else ""
    line = (
        f"- **[Раунд {message['round']}] {message['reviewer_id']}** "
        f"(`{message['model']}`{sess_note}) — *{stance_ru}* "
        f"(`{message['severity']}`, {resolved_ru}): {message['message']}"
    )
    if message["evidence"]:
        return [line, f"  - Доказательство: {message['evidence']}"]
    return [line]


def _ru_label(group: str, key: str) -> str:
    tables = {
        "stance": {
            "agree": "согласие",
            "challenge": "возражение",
            "amend": "уточнение",
            "concede": "уступка",
            "question": "вопрос",
        },
        "status": {
            STATUS_OPEN: "идёт диалог",
            STATUS_AGREED: "согласовано",
            STATUS_DISMISSED: "снято",
            STATUS_NEEDS_DECISION: "требует решения ведущего",
        },
        OUTCOME_KEY: {
            "accepted": "принято",
            "dismissed": "отклонено",
            "unresolved": "не разрешено",
        },
    }
    return tables[group].get(key, key)
