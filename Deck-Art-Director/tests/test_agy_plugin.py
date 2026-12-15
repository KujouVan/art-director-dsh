"""Unit tests for Deck Art Director Antigravity plugin packaging, manifest guardrails, and cross-CWD scripts."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import install_skill  # noqa: E402


class DeckAgyPluginTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "home"
        self.home.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_manifest_validation_guardrails(self):
        bad_dir = Path(self.tmp.name) / "bad-plugin"
        bad_dir.mkdir()
        (bad_dir / "plugin.json").write_text(
            json.dumps(
                {
                    "name": "Bad_Name",
                    "description": "",
                    "logo": "https://example.com/logo.svg",
                    "suggestedPrompts": ["a", "b", "c", "d"],
                    "extraField": True,
                }
            ),
            encoding="utf-8",
        )
        errors = install_skill.validate_plugin_manifest(bad_dir)
        joined = "\n".join(errors)
        self.assertIn("未定义顶层字段", joined)
        self.assertIn("kebab-case", joined)
        self.assertIn("description", joined)
        self.assertIn("相对路径", joined)
        self.assertIn("1~3", joined)

    def test_install_doctor_legacy_cleanup_and_uninstall(self):
        legacy = self.home / ".gemini" / "config" / "skills" / "deck-art-director"
        legacy.mkdir(parents=True)
        (legacy / "SKILL.md").write_text("legacy loose skill", encoding="utf-8")

        res_codex = install_skill.install_codex(home=self.home)
        res_agy = install_skill.install_antigravity(home=self.home, cleanup_legacy=True)
        self.assertTrue(res_codex["ok"])
        self.assertTrue(res_agy["ok"])
        self.assertTrue(res_agy["removed_legacy_skill"])
        self.assertFalse(legacy.exists())

        agy_dir = Path(res_agy["dest"])
        self.assertTrue((agy_dir / "plugin.json").is_file())
        self.assertTrue((agy_dir / "README.md").is_file())
        self.assertTrue((agy_dir / "assets" / "logo.svg").is_file())
        self.assertTrue((agy_dir / "skills" / "deck-art-director" / "SKILL.md").is_file())
        self.assertFalse((agy_dir / "skills" / "deck-art-director" / "agents" / "openai.yaml").exists())

        skill_text = (agy_dir / "skills" / "deck-art-director" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("image-generator", skill_text)
        self.assertIn("read_file", skill_text)
        self.assertIn("Deck Art Director 规范结束", skill_text)

        doc = install_skill.doctor(home=self.home, target="all")
        self.assertTrue(doc["all_ok"], f"Unexpected doctor failure: {doc}")
        self.assertEqual(doc["antigravity"]["manifest_errors"], [])

        un = install_skill.uninstall_target("antigravity", home=self.home)
        self.assertTrue(un["removed"])
        self.assertFalse(agy_dir.exists())
        self.assertTrue((ROOT / "scripts" / "install_skill.py").is_file())

    def test_scripts_work_from_external_working_directory(self):
        out_dir = Path(self.tmp.name) / "outside"
        out_dir.mkdir()
        for script_args in (
            [str(SCRIPTS / "list_assets.py"), "styles"],
            [str(SCRIPTS / "motion_library.py"), "search"],
        ):
            proc = subprocess.run(
                [sys.executable, "-X", "utf8", *script_args],
                cwd=str(out_dir),
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(json.loads(proc.stdout))


if __name__ == "__main__":
    unittest.main()
