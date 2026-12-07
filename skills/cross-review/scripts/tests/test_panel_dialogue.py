from __future__ import annotations

import json
import tempfile
import unittest
from collections.abc import Iterator
from contextlib import contextmanager
from importlib.util import find_spec
from pathlib import Path

from support import git_init, run, write_json

TOML_AVAILABLE = find_spec("tomllib") is not None
PANEL_FILE = "cross-review.toml"
PANEL_TOML = """max_rounds = 3

[[reviewers]]
id = "codex"
provider = "openai"
model = "gpt-6.2-astra"
effort = "high"
intent = "Check regressions"

[[reviewers]]
id = "gemini"
provider = "google"
model = "gemini-4-neon"
effort = "high"
intent = "Check edge cases"
"""


@contextmanager
def _temp_root() -> Iterator[Path]:
    with tempfile.TemporaryDirectory() as directory:
        yield Path(directory)


def _finding(title: str = "Off by one", severity: str = "major") -> dict:
    return {
        "title": title,
        "severity": severity,
        "path": "src/app.py",
        "line": 12,
        "claim": "Loop stops one element too early",
        "evidence": "src/app.py:12 uses range(len(items) - 1)",
        "impact": "Last item is never processed",
        "fix": "Iterate over range(len(items))",
    }


def _topic(
    topic_id: str = "F1",
    authors: list[str] | None = None,
    participants: list[str] | None = None,
) -> dict:
    return {
        "id": topic_id,
        "authors": authors or ["codex"],
        "participants": participants or ["codex", "gemini"],
        "finding": _finding(),
    }


def _reply(stance: str, severity: str, message: str, resolved: bool) -> dict:
    return {
        "responses": [{
            "id": "F1",
            "stance": stance,
            "severity": severity,
            "message": message,
            "evidence": "src/app.py:12",
            "resolved": resolved,
        }],
    }


class DialogueValidateTest(unittest.TestCase):
    def test_проверка_валидных_ответов_dialogue(self) -> None:
        with _temp_root() as root:
            valid = write_json(root / "valid.json", _reply("challenge", "minor", "Sentinel skipped", False))
            res = run("panel_dialogue", "validate", "dialogue", valid, "F1")
            self.assertEqual(res.returncode, 0, res.stdout)

    def test_проверка_невалидных_ответов_dialogue_и_decision(self) -> None:
        with _temp_root() as root:
            for case in self._bad_answer_cases(root):
                self._assert_bad_case(*case)

    def _assert_bad_case(self, marker: str, stage: str, path: Path, ids: list[str]) -> None:
        with self.subTest(marker=marker):
            bad = run("panel_dialogue", "validate", stage, path, *ids)
            self.assertEqual(bad.returncode, 1, bad.stdout)
            self.assertIn(marker, json.loads(bad.stdout)["error"])

    def _bad_answer_cases(self, root: Path) -> tuple[tuple, ...]:
        return (
            ("assigned ID", "dialogue", self._write_reply(root, "ok.json", "agree", "ok", True), ["F2"]),
            ("empty", "dialogue", self._write_reply(root, "empty.json", "agree", "   ", True), ["F1"]),
            ("resolved=true", "dialogue", self._write_reply(root, "q.json", "question", "?", True), ["F1"]),
            ("accepted", "decision", self._write_bad_decision(root), ["F1"]),
        )

    def _write_reply(self, root: Path, name: str, stance: str, message: str, resolved: bool) -> Path:
        return write_json(root / name, _reply(stance, "major", message, resolved))

    def _write_bad_decision(self, root: Path) -> Path:
        return write_json(root / "dec.json", {
            "decisions": [{
                "id": "F1",
                "outcome": "dismissed",
                "severity": "minor",
                "reason": "False alarm",
                "evidence": "src/app.py:10",
            }],
        })


@unittest.skipUnless(TOML_AVAILABLE, "TOML panels require Python 3.11+")
class DialogueWorkflowTest(unittest.TestCase):
    def test_инициализация_создаёт_gitignore_и_сохраняет_сессию(self) -> None:
        with _temp_root() as root:
            repo, run_dir = self._init_repo_run(root)
            self._assert_gitignore(repo)
            find_file = write_json(root / "find.json", {"findings": [_finding()], "coverage_gaps": []})
            payload = self._run_json("record-find", run_dir, "codex", find_file, "--transport", "mcp", "--session-id", "th-1")
            self.assertEqual(payload["session"]["session_id"], "th-1")
            self.assertEqual(payload["session"]["turns"], 1)

    def test_один_вендор_в_теме_отклоняется(self) -> None:
        with _temp_root() as root:
            _, run_dir = self._init_repo_run(root)
            single = _topic("F1", ["codex"], ["codex"])
            topics = write_json(root / "topics.json", {"topics": [single]})
            bad = run("panel_dialogue", "open-topics", run_dir, topics)
            self.assertEqual(bad.returncode, 1, bad.stdout)
            self.assertIn("two providers", json.loads(bad.stdout)["error"])

    def test_согласие_в_первом_раунде_закрывает_тему(self) -> None:
        with _temp_root() as root:
            _, run_dir = self._init_repo_run(root)
            self._open_default_topic(root, run_dir)
            payload = self._turn(run_dir, "gemini", ("agree", "major", "Подтверждаю баг", True))
            self.assertTrue(payload["done"])
            self.assertEqual(payload["agreed_ids"], ["F1"])

    def test_многораундовый_диалог_с_уточнением_и_согласием(self) -> None:
        with _temp_root() as root:
            run_dir = self._setup_two_sessions(root)
            t1 = self._turn(run_dir, "gemini", ("challenge", "minor", "Только пустой буфер", False))
            self.assertFalse(t1["done"])
            self._assert_next_turn(t1["next_turns"][0], "codex", "th-1", 1)

            t2 = self._turn(run_dir, "codex", ("amend", "minor", "Снижаю до minor", False))
            self.assertEqual(t2["next_turns"][0]["session"]["session_id"], "cv-1")
            t3 = self._turn(run_dir, "gemini", ("agree", "minor", "Согласен на minor", True))
            self.assertTrue(t3["done"])
            self.assertEqual(t3["agreed_ids"], ["F1"])

    def test_уступка_автора_снимает_замечание(self) -> None:
        with _temp_root() as root:
            run_dir = self._setup_two_sessions(root)
            self._turn(run_dir, "gemini", ("challenge", "none", "Маркер EOF", False))
            t2 = self._turn(run_dir, "codex", ("concede", "none", "Снимаю замечание", True))
            self.assertTrue(t2["done"])
            self.assertEqual(t2["dismissed_ids"], ["F1"])

    def test_исчерпание_раундов_и_решение_ведущего_пишут_русский_transcript(self) -> None:
        with _temp_root() as root:
            run_dir = self._setup_two_sessions(root, max_rounds=2)
            self._turn(run_dir, "gemini", ("challenge", "none", "Буфер с нулём", False))
            t2 = self._turn(run_dir, "codex", ("challenge", "major", "Не при прямом вызове", False))
            self.assertTrue(t2["done"])
            self.assertEqual(t2["needs_decision"], ["F1"])
            self._record_and_check_decision(root, run_dir)

    def _assert_gitignore(self, repo: Path) -> None:
        gitignore = repo / ".cross-review" / "runs" / ".gitignore"
        self.assertEqual(gitignore.read_text(encoding="utf-8"), "*\n")

    def _init_repo_run(self, root: Path, max_rounds: int = 3) -> tuple[Path, Path]:
        repo = git_init(root / "repo")
        cfg = repo / ".cross-review" / PANEL_FILE
        cfg.parent.mkdir(parents=True, exist_ok=True)
        cfg.write_text(PANEL_TOML.replace("max_rounds = 3", f"max_rounds = {max_rounds}"), encoding="utf-8")
        run_dir = repo / ".cross-review" / "runs" / "demo" / "run-1"
        self._run_json("init", run_dir, repo, "--subject", "PR #1")
        return repo, run_dir

    def _open_default_topic(self, root: Path, run_dir: Path) -> None:
        topics = write_json(root / "topics.json", {"topics": [_topic()]})
        self._run_json("open-topics", run_dir, topics)

    def _setup_two_sessions(self, root: Path, max_rounds: int = 3) -> Path:
        _, run_dir = self._init_repo_run(root, max_rounds=max_rounds)
        self._run_json("session", run_dir, "codex", "--transport", "mcp", "--session-id", "th-1")
        self._run_json("session", run_dir, "gemini", "--transport", "mcp", "--session-id", "cv-1")
        self._open_default_topic(root, run_dir)
        return run_dir

    def _turn(self, run_dir: Path, reviewer: str, spec: tuple[str, str, str, bool]) -> dict:
        answer = write_json(run_dir / f"{reviewer}_turn.json", _reply(*spec))
        return self._run_json("record-turn", run_dir, reviewer, answer, "F1")

    def _run_json(self, *args: object) -> dict:
        res = run("panel_dialogue", *args)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        return json.loads(res.stdout)

    def _assert_next_turn(self, batch: dict, reviewer_id: str, session_id: str, opp_count: int) -> None:
        self.assertEqual(batch["reviewer_id"], reviewer_id)
        self.assertEqual(batch["session"]["session_id"], session_id)
        self.assertEqual(len(batch["topics"][0]["opponent_messages"]), opp_count)

    def _record_and_check_decision(self, root: Path, run_dir: Path) -> None:
        dec = write_json(root / "decision.json", {
            "decisions": [{
                "id": "F1",
                "outcome": "accepted",
                "severity": "major",
                "reason": "Нет проверки при прямом вызове",
                "evidence": "src/app.py:12",
            }],
        })
        res = self._run_json("record-decision", run_dir, dec)
        self.assertEqual(res["counts"]["accepted"], 1)
        transcript = (run_dir / "transcript.md").read_text(encoding="utf-8")
        for expected in ("Интерактивный диалог кросс-ревью: PR #1", "th-1", "cv-1", "Решение ведущего", "принято"):
            self.assertIn(expected, transcript)


if __name__ == "__main__":
    unittest.main()
