"""Tests for guard-vault-writes.py. Run: python -m unittest discover -s hooks

Each test builds a throwaway instance (<tmp>/inst/hooks + <tmp>/inst/vault) and a
sibling project folder, so nothing here touches a real instance.
"""
import contextlib
import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HOOK_SRC = pathlib.Path(__file__).resolve().parent / "guard-vault-writes.py"


class GuardVaultWrites(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = pathlib.Path(self.tmp.name).resolve()
        self.root = base / "inst"
        (self.root / "hooks").mkdir(parents=True)
        (self.root / "vault" / "projects" / "flotti").mkdir(parents=True)
        (base / "Code" / "Acme").mkdir(parents=True)
        self.outside = base / "Code" / "Acme" / "x.md"
        self.hook = self.root / "hooks" / "guard-vault-writes.py"
        shutil.copy(HOOK_SRC, self.hook)  # installed copy: the root comes from its location

    def run_hook(self, tool, path, cwd=None):
        key = "notebook_path" if tool == "NotebookEdit" else "file_path"
        payload = {"tool_name": tool, "tool_input": {key: str(path)},
                   "cwd": str(cwd or self.root)}
        proc = subprocess.run([sys.executable, str(self.hook)], input=json.dumps(payload),
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        if not proc.stdout.strip():
            return None
        out = json.loads(proc.stdout)["hookSpecificOutput"]
        self.assertEqual(out["permissionDecision"], "deny")
        return out["permissionDecisionReason"]

    def test_path_outside_vault_is_denied(self):
        for tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
            self.assertIsNotNone(self.run_hook(tool, self.outside), tool)

    def test_path_inside_vault_is_allowed(self):
        target = self.root / "vault" / "projects" / "flotti" / "x.md"
        for tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
            self.assertIsNone(self.run_hook(tool, target), tool)

    def test_instance_files_outside_vault_are_denied(self):
        self.assertIsNotNone(self.run_hook("Write", self.root / "AGENTS.md"))

    def test_relative_path_resolves_against_session_cwd(self):
        # Same relative string, two cwds, two verdicts.
        self.assertIsNone(self.run_hook("Write", "projects/flotti/x.md", cwd=self.root / "vault"))
        self.assertIsNotNone(self.run_hook("Write", "projects/flotti/x.md", cwd=self.root))

    def test_dotdot_that_escapes_vault_is_denied(self):
        sneaky = self.root / "vault" / ".." / ".." / "Code" / "Acme" / "x.md"
        self.assertIsNotNone(self.run_hook("Write", sneaky))

    def test_dotdot_that_stays_inside_vault_is_allowed(self):
        inner = self.root / "vault" / "projects" / ".." / "projects" / "flotti" / "x.md"
        self.assertIsNone(self.run_hook("Write", inner))

    def test_sibling_folder_named_like_vault_is_denied(self):
        lookalike = self.root / "vault-old" / "x.md"
        self.assertIsNotNone(self.run_hook("Write", lookalike))

    def test_other_tools_and_bad_payloads_pass_in_silence(self):
        payload = {"tool_name": "Read", "tool_input": {"file_path": str(self.outside)}}
        proc = subprocess.run([sys.executable, str(self.hook)], input=json.dumps(payload),
                              capture_output=True, text=True)
        self.assertEqual((proc.returncode, proc.stdout), (0, ""))
        proc = subprocess.run([sys.executable, str(self.hook)], input="not json",
                              capture_output=True, text=True)
        self.assertEqual((proc.returncode, proc.stdout), (0, ""))

    def test_multiedit_is_judged_like_edit(self):
        self.assertIsNotNone(self.run_hook("MultiEdit", self.outside))
        self.assertIsNone(self.run_hook("MultiEdit", self.root / "vault" / "x.md"))

    def test_tool_input_that_is_not_a_dict_allows_in_silence(self):
        for bad in ("a string", ["list"], None, 7):
            payload = {"tool_name": "Write", "tool_input": bad, "cwd": str(self.root)}
            proc = subprocess.run([sys.executable, str(self.hook)], input=json.dumps(payload),
                                  capture_output=True, text=True)
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, "", ""), repr(bad))

    def test_target_that_is_not_a_string_allows_in_silence(self):
        payload = {"tool_name": "Write", "tool_input": {"file_path": ["x"]}, "cwd": str(self.root)}
        proc = subprocess.run([sys.executable, str(self.hook)], input=json.dumps(payload),
                              capture_output=True, text=True)
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, "", ""))

    def load(self):
        spec = importlib.util.spec_from_file_location("guard_vault_writes", self.hook)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_a_note_waiting_to_be_moved_is_not_sent_to_the_new_path(self):
        old = self.root / "vault" / "fronts" / "health"
        new = self.root / "vault" / "areas" / "health"
        old.mkdir(parents=True)
        new.mkdir(parents=True)
        (old / "log.md").write_text("x")
        for marker in (False, True):
            if marker:
                (self.root / ".brainia-migrating").write_text("")
            reason = self.run_hook("Edit", old / "log.md")
            self.assertIn("python3 scripts/migrate_areas.py --apply", reason)
            self.assertNotIn(str(new / "log.md"), reason)
            # Not waiting: nothing by that name is left to move.
            self.assertIn(str(new / "new.md"), self.run_hook("Write", old / "new.md"))

    def test_the_suggested_path_keeps_its_case(self):
        (self.root / "vault" / "areas").mkdir()
        mod = self.load()
        payload = {"tool_name": "Write", "tool_input":
                   {"file_path": str(self.root / "vault" / "fronts" / "Health" / "My Note.md")}}
        # Where the OS keeps case, stand in for one that folds it.
        fold = mock.patch.object(os.path, "normcase", str.lower) if os.name != "nt" else contextlib.nullcontext()
        with fold:
            reason = mod.decide(payload, str(self.root))
        self.assertIn(str(self.root / "vault" / "areas" / "Health" / "My Note.md"), reason)

    def test_decide_is_importable_and_agrees(self):
        spec = importlib.util.spec_from_file_location("guard_vault_writes", self.hook)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        root = str(self.root)
        self.assertIsNotNone(mod.decide({"tool_name": "Write", "tool_input": {"file_path": str(self.outside)}}, root))
        inside = str(self.root / "vault" / "x.md")
        self.assertIsNone(mod.decide({"tool_name": "Write", "tool_input": {"file_path": inside}}, root))


if __name__ == "__main__":
    unittest.main()
