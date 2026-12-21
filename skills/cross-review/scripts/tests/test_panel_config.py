from __future__ import annotations

import json
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

from support import git_init, run

from crossreview.panel_profile import DEFAULT_PANEL, setup_panel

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
    def test_проектный_профиль_даёт_точный_mcp_id_и_дефолт_раундов(self) -> None:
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
            self.assertEqual(panel["max_rounds"], 3)

    def test_встроенный_шаблон_валиден_и_задаёт_три_раунда(self) -> None:
        response = run("panel_config", "validate", DEFAULT_PANEL)
        self.assertEqual(response.returncode, 0, response.stdout)
        panel = json.loads(response.stdout)
        self.assertEqual(panel["max_rounds"], 3)
        self.assertEqual(len(panel["reviewers"]), 2)

    def test_setup_сохраняет_файл_владельца(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = git_init(root / "repo")
            home = root / "home"
            home.mkdir()
            self.assertTrue(self._setup_payload(repo, home)["created"])
            config = repo / ".cross-review" / PANEL_FILE
            config.write_text(REVIEWERS, encoding="utf-8")
            self.assertFalse(self._setup_payload(repo, home)["created"])
            self.assertEqual(config.read_text(encoding="utf-8"), REVIEWERS)

    def test_setup_берёт_за_основу_персональный_профиль(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            profile = root / "personal.toml"
            profile.write_text(f"max_rounds = 4\n\n{REVIEWERS}", encoding="utf-8")
            created = setup_panel(git_init(root / "repo"), profile)
            self.assertTrue(created["created"])
            actual = Path(created["path"]).read_text(encoding="utf-8")
            self.assertEqual(actual, profile.read_text(encoding="utf-8"))

    def test_неверные_панели_отклоняются(self) -> None:
        changes = (
            ("unknown key", f"[decision]\nprovider = 'google'\n\n{REVIEWERS}"),
            ("below 1", f"max_rounds = 0\n\n{REVIEWERS}"),
            ("above 5", f"max_rounds = 6\n\n{REVIEWERS}"),
            ("at least two", REVIEWERS.replace('"google"', '"openai"')),
            ("duplicate", REVIEWERS.replace('"edge-cases"', '"contracts"')),
            ("effort", REVIEWERS.replace('"xhigh"', '"max"')),
            ("family ID", REVIEWERS.replace('"gemini-4-neon"', '"gemini-4-neon-xhigh"')),
        )
        with tempfile.TemporaryDirectory() as directory:
            for message, text in changes:
                with self.subTest(message=message):
                    self._assert_invalid(Path(directory) / PANEL_FILE, text, message)

    def test_симлинк_в_слое_репозитория_отклоняется(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = git_init(root / "repo")
            secret = root / "secret.toml"
            secret.write_text(REVIEWERS, encoding="utf-8")
            self._symlink_or_skip(repo, secret)
            response = run("panel_config", "show", repo)
            self.assertEqual(response.returncode, 1, response.stdout)
            self.assertIn("symlink", json.loads(response.stdout)["error"])

    def _setup_payload(self, repo: Path, home: Path) -> dict:
        env = {"HOME": str(home), "USERPROFILE": str(home)}
        response = run("panel_config", "setup", repo, env_overrides=env)
        self.assertEqual(response.returncode, 0, response.stdout)
        return json.loads(response.stdout)

    def _symlink_or_skip(self, repo: Path, target: Path) -> None:
        layer = repo / ".cross-review"
        layer.mkdir()
        try:
            (layer / PANEL_FILE).symlink_to(target)
        except OSError:
            self.skipTest("symlinks unavailable")

    def _assert_invalid(self, config: Path, text: str, message: str) -> None:
        config.write_text(text, encoding="utf-8")
        response = run("panel_config", "validate", config)
        self.assertEqual(response.returncode, 1, response.stdout)
        self.assertIn(message, json.loads(response.stdout)["error"])


@unittest.skipIf(TOML_AVAILABLE, "Python 3.9/3.10 fallback error test")
class PythonLegacyConfigTest(unittest.TestCase):
    def test_ошибка_на_старом_python_понятна(self) -> None:
        response = run("panel_config", "validate", DEFAULT_PANEL)
        self.assertEqual(response.returncode, 1, response.stdout)
        self.assertIn("Python 3.11", json.loads(response.stdout)["error"])


if __name__ == "__main__":
    unittest.main()
