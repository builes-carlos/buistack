#!/usr/bin/env python3
"""Tests for harnessing installed as a plugin: hooks.json, plugin_hook.py and install.py
run from a plugin cache.

Every run uses a throwaway HOME and CLAUDE_CONFIG_DIR, so nothing here reads or writes a
real Claude home.
"""
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HARNESSING = Path(__file__).resolve().parent.parent
HOOKS = json.loads((HARNESSING / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]


def listing(root: Path) -> dict:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


class PluginHooks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.home = self.base / "home"
        self.config = self.home / ".claude"
        self.config.mkdir(parents=True)
        self.env = {k: v for k, v in os.environ.items()
                    if k not in ("CLAUDE_CONFIG_DIR", "CLAUDE_PLUGIN_ROOT", "HARNESSING_GUARD_ASK")}
        self.env.update(HOME=str(self.home), USERPROFILE=str(self.home),
                        CLAUDE_PLUGIN_ROOT=str(HARNESSING), PYTHONDONTWRITEBYTECODE="1")

    def fire(self, event: str, payload: dict | None = None) -> str:
        """Run the command hooks.json declares, the plugin root substituted as Claude Code does."""
        command = HOOKS[event][0]["hooks"][0]["command"]
        argv = shlex.split(command.replace("${CLAUDE_PLUGIN_ROOT}", HARNESSING.as_posix()))
        self.assertEqual(argv[0], "python")
        r = subprocess.run([sys.executable, *argv[1:]], input=json.dumps(payload or {}).encode(),
                           capture_output=True, env=self.env, cwd=str(self.base))
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.decode("utf-8")

    def install_by_script(self):
        r = subprocess.run([sys.executable, str(HARNESSING / "install.py"), "--skip-doctrine",
                            "--skip-skills", "--skip-agents"], env=self.env, capture_output=True,
                           text=True, cwd=str(self.base))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def dispatch(self, **tool_input) -> str:
        return self.fire("PreToolUse", {"tool_name": "Agent", "session_id": "s",
                                        "cwd": str(self.base), "tool_input": tool_input})

    def test_the_session_start_injects_the_doctrine_and_writes_nothing(self):
        before = listing(self.home)
        out = json.loads(self.fire("SessionStart", {"cwd": str(self.base)}))
        text = (HARNESSING / "doctrine" / "condensed.md").read_text(encoding="utf-8")
        self.assertEqual(out["hookSpecificOutput"]["additionalContext"], text)
        self.assertNotIn("systemMessage", out)
        self.assertEqual(listing(self.home), before)

    def test_the_guard_refuses_an_unnamed_model_and_reads_the_plugin_definitions(self):
        self.assertIn('"deny"', self.dispatch(subagent_type="general-purpose", prompt="x"))
        self.assertEqual(self.dispatch(subagent_type="harnessing:faber", prompt="x"), "")
        self.assertIn('"ask"', self.dispatch(subagent_type="harnessing:faber", prompt="y"))

    def test_both_hooks_stand_down_when_install_py_registered_them(self):
        self.install_by_script()
        self.assertEqual(self.fire("SessionStart"), "")
        self.assertEqual(self.dispatch(subagent_type="general-purpose", prompt="x"), "")

    def test_they_run_when_the_registration_would_not(self):
        self.install_by_script()
        settings = self.config / "settings.json"
        good = json.loads(settings.read_text(encoding="utf-8"))

        def dead(s):
            for blocks in s["hooks"].values():
                hook = blocks[0]["hooks"][0]
                hook["command"] = hook["command"].replace('python "', 'python "/gone')

        def other_matcher(s):
            for blocks in s["hooks"].values():
                blocks[0]["matcher"] = "Bash"

        for change in (dead, other_matcher, None):
            with self.subTest(change=getattr(change, "__name__", "unreadable")):
                if change is None:
                    settings.write_text("{ not json", encoding="utf-8")
                else:
                    broken = json.loads(json.dumps(good))
                    change(broken)
                    settings.write_text(json.dumps(broken), encoding="utf-8")
                self.assertIn("additionalContext", self.fire("SessionStart"))
                self.assertIn('"deny"', self.dispatch(subagent_type="general-purpose", prompt="x"))

    def test_the_settings_claude_code_reads_are_the_ones_checked(self):
        self.install_by_script()
        self.env["CLAUDE_CONFIG_DIR"] = str(self.base / "elsewhere")
        self.assertIn("additionalContext", self.fire("SessionStart"))

    def test_install_py_run_from_claude_codes_plugin_folder_leaves_links_and_hooks_to_the_plugin(self):
        for where in ("cache/buistack/harnessing/1.0.0", "marketplaces/buistack/harnessing"):
            with self.subTest(where=where):
                copy = self.home / ".claude" / "plugins" / Path(where)
                shutil.copytree(HARNESSING, copy, ignore=shutil.ignore_patterns("__pycache__", "evals"))
                r = subprocess.run([sys.executable, str(copy / "install.py"), "--skip-doctrine"],
                                   env=self.env, capture_output=True, text=True, cwd=str(self.base))
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn("plugin folder", r.stdout)
                for made in ("skills", "agents", "hooks", "settings.json"):
                    self.assertFalse((self.config / made).exists(), made)

    def test_install_and_hooks_leave_the_instance_path_alone(self):
        recorded = self.home / ".buistack" / "instance-path"
        recorded.parent.mkdir()
        recorded.write_bytes(b"C:/somewhere/instance\n")
        self.install_by_script()
        self.fire("SessionStart")
        self.assertEqual(recorded.read_bytes(), b"C:/somewhere/instance\n")


if __name__ == "__main__":
    unittest.main()
