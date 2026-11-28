from __future__ import annotations

import json
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

from support import git_init, run

from crossreview.panel_profile import setup_panel

TOML_AVAILABLE = find_spec("tomllib") is not None
PANEL_FILE = "cross-review.toml"
REVIEWERS = """[[reviewers]]
id = "contracts"
provider = "openai"
model = "gpt-6.2-astra"
effort = "high"
intent = "Review behavior"

[[reviewers]]
id = "edge-cases"
provider = "google"
model = "gemini-4-neon"
effort = "xhigh"
intent = "Trace edge cases"
"""


@unittest.skipUnless(TOML_AVAILABLE, "TOML panels require Python 3.11+")
class PanelConfigTest(unittest.TestCase):
    def test_проектный_профиль_даёт_точный_mcp_id(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repo = git_init(Path(directory))
            config = repo / ".cross-review" / PANEL_FILE
            config.parent.mkdir()
            config.write_text(REVIEWERS, encoding="utf-8")
            response = run("panel_config", "show", repo)
            self.assertEqual(response.returncode, 0, response.stdout)
            panel = json.loads(response.stdout)
            self.assertEqual(panel["path"], str(config.resolve()))
            self.assertEqual(panel["reviewers"][1]["runner_model"], "gemini-4-neon-xhigh")
            self.assertEqual(panel["decision"], "host")

    def test_setup_сохраняет_файл_владельца(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repo = git_init(Path(directory))
            response = run("panel_config", "setup", repo)
            self.assertEqual(response.returncode, 0, response.stdout)
            self.assertTrue(json.loads(response.stdout)["created"])
            config = repo / ".cross-review" / PANEL_FILE
            config.write_text(REVIEWERS, encoding="utf-8")
            kept = run("panel_config", "setup", repo)
            self.assertEqual(kept.returncode, 0, kept.stdout)
            self.assertFalse(json.loads(kept.stdout)["created"])
            self.assertEqual(config.read_text(encoding="utf-8"), REVIEWERS)

    def test_setup_берёт_за_основу_персональный_профиль(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = git_init(root / "repo")
            profile = root / "personal.toml"
            profile.write_text(REVIEWERS, encoding="utf-8")
            created = setup_panel(repo, profile)
            self.assertTrue(created["created"])
            self.assertEqual(Path(created["path"]).read_text(encoding="utf-8"), REVIEWERS)

    def test_неверные_панели_отклоняются(self) -> None:
        changes = (
            ("unknown key", f"[decision]\nprovider = 'google'\n\n{REVIEWERS}"),
            ("at least two", REVIEWERS.replace('"google"', '"openai"')),
            ("duplicate", REVIEWERS.replace('"edge-cases"', '"contracts"')),
            ("effort", REVIEWERS.replace('"xhigh"', '"max"')),
            ("family ID", REVIEWERS.replace('"gemini-4-neon"', '"gemini-4-neon-xhigh"')),
        )
        with tempfile.TemporaryDirectory() as directory:
            for message, text in changes:
                with self.subTest(message=message):
                    self._assert_invalid(Path(directory) / PANEL_FILE, text, message)

    def _assert_invalid(self, config: Path, text: str, message: str) -> None:
        config.write_text(text, encoding="utf-8")
        response = run("panel_config", "validate", config)
        self.assertEqual(response.returncode, 1, response.stdout)
        self.assertIn(message, json.loads(response.stdout)["error"])


class PanelAnswerTest(unittest.TestCase):
    def test_перекрестная_проверка_принимает_только_назначенные_id(self) -> None:
        check = {"id": "F1", "verdict": "confirmed", "reason": "reproduced", "evidence": "test"}
        with tempfile.TemporaryDirectory() as directory:
            response_file = Path(directory) / "answer.txt"
            response_file.write_text(json.dumps({"checks": [check]}), encoding="utf-8")
            response = run("panel_answer", "check", response_file, "F1")
            self.assertEqual(response.returncode, 0, response.stdout)
            self.assertEqual(json.loads(response.stdout)["checks"], [check])
            wrong = run("panel_answer", "check", response_file, "F2")
            self.assertEqual(wrong.returncode, 1, wrong.stdout)
            self.assertIn("assigned ID", json.loads(wrong.stdout)["error"])
