"""Tests for install.py, the states the conformance harness does not reach.
Run: python -m unittest discover -s hooks   (from brainia/)

Every test runs the installer as a subprocess against a throwaway home and a
throwaway working folder, so nothing here touches a real ~/.claude or the repo.
Covered: an obstructed settings.json, an obstructed instance path, a stale
instance, `--check` writing nothing, and the repairs and edge cases around them.
"""
import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

BRAINIA = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BRAINIA / "scripts"))
import layout  # noqa: E402
INSTALL = BRAINIA / "install.py"
SHIM = BRAINIA / "global-hooks" / "install.py"
HOOK_NAME = "guard-bulk-extraction.py"
PY = pathlib.Path(sys.executable).as_posix()  # what a registered hook command names


def listing(root):
    """Every path under root with its bytes, for before/after comparison."""
    root = pathlib.Path(root)
    return {p.relative_to(root).as_posix(): (p.read_bytes() if p.is_file() else None)
            for p in sorted(root.rglob("*"))}


class InstallerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = pathlib.Path(self.tmp.name).resolve()
        self.home = base / "home"
        self.work = base / "work"
        (self.home / ".claude").mkdir(parents=True)
        self.work.mkdir()
        self.settings = self.home / ".claude" / "settings.json"
        self.hook = self.home / ".claude" / "hooks" / HOOK_NAME
        self.env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home))
        # The installer honors CLAUDE_CONFIG_DIR: a developer's own must never leak in here.
        self.env.pop("CLAUDE_CONFIG_DIR", None)

    def run_install(self, *args, script=INSTALL):
        return subprocess.run([sys.executable, str(script), *args], env=self.env,
                              cwd=str(self.work), capture_output=True, text=True)

    def line(self, proc, name):
        """The status line for one item, e.g. `[obstructed] guard registration: ...`."""
        for ln in proc.stdout.splitlines():
            if f"] {name}:" in ln:
                return ln
        self.fail(f"no line for {name!r} in:\n{proc.stdout}")

    def fake_instance(self, path, version="0.0.1"):
        path.mkdir(parents=True)
        (path / ".framework").mkdir()
        (path / ".framework" / "BRAINIA-VERSION").write_text(version + "\n")
        (path / ".framework" / "brainia-update.sh").write_text("#!/usr/bin/env bash\n")
        (path / "note.md").write_text("my own content\n")
        return path


class ObstructedSettings(InstallerTest):
    def test_invalid_json_is_obstructed_and_left_alone(self):
        self.settings.write_text("{ not json", encoding="utf-8")
        before = self.settings.read_bytes()
        r = self.run_install()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("[obstructed] guard registration", self.line(r, "guard registration"))
        self.assertEqual(self.settings.read_bytes(), before)

    def test_obstructed_registration_does_not_block_the_script_copy(self):
        self.settings.write_text("[]", encoding="utf-8")
        r = self.run_install()
        self.assertIn("[written", self.line(r, "guard script"))
        self.assertTrue(self.hook.is_file())
        self.assertEqual(self.settings.read_text(encoding="utf-8"), "[]")

    def test_wrong_shapes_are_obstructed(self):
        for body in ({"hooks": []}, {"hooks": {"PreToolUse": {}}},
                     {"hooks": {"PreToolUse": ["x"]}},
                     {"hooks": {"PreToolUse": [{"hooks": "x"}]}}):
            with self.subTest(body=body):
                self.settings.write_text(json.dumps(body), encoding="utf-8")
                before = self.settings.read_bytes()
                r = self.run_install()
                self.assertIn("[obstructed", self.line(r, "guard registration"))
                self.assertEqual(self.settings.read_bytes(), before)

    def test_settings_that_is_a_folder_is_obstructed(self):
        self.settings.mkdir()
        r = self.run_install()
        self.assertIn("[obstructed", self.line(r, "guard registration"))

    def test_a_bom_is_not_invalid_json(self):
        self.settings.write_bytes(b"\xef\xbb\xbf" + json.dumps({"env": {"A": "1"}}).encode())
        r = self.run_install()
        self.assertEqual(r.returncode, 0, r.stdout)
        data = json.loads(self.settings.read_bytes())
        self.assertEqual(data["env"], {"A": "1"})
        self.assertFalse(self.settings.read_bytes().startswith(b"\xef\xbb\xbf"))


class HookRepair(InstallerTest):
    def test_unrelated_settings_survive_and_second_run_is_no_change(self):
        other = {"matcher": "Bash", "hooks": [{"type": "command", "command": "echo hi"}]}
        self.settings.write_text(json.dumps({
            "permissions": {"allow": ["Read"]}, "hooks": {"PreToolUse": [other],
                                                          "Stop": [{"hooks": []}]}}))
        self.assertEqual(self.run_install().returncode, 0)
        data = json.loads(self.settings.read_text())
        self.assertEqual(data["permissions"], {"allow": ["Read"]})
        self.assertEqual(data["hooks"]["Stop"], [{"hooks": []}])
        self.assertEqual(data["hooks"]["PreToolUse"][0], other)
        self.assertEqual(len(data["hooks"]["PreToolUse"]), 2)
        again = self.run_install()
        self.assertEqual(again.returncode, 0)
        self.assertEqual(again.stdout.count("no change"), 2, again.stdout)

    def test_shipped_guard_carries_the_ownership_marker(self):
        m = re.search(r'^HOOK_OWNERSHIP_MARKER = b"(.*)"$', INSTALL.read_text(encoding="utf-8"), re.M)
        self.assertIsNotNone(m)
        self.assertIn(m.group(1).encode(), (BRAINIA / "global-hooks" / HOOK_NAME).read_bytes())

    def test_a_later_change_to_an_installed_guard_is_updated_not_obstructed(self):
        self.assertEqual(self.run_install().returncode, 0)
        with self.hook.open("a", encoding="utf-8") as f:
            f.write("# an older or edited copy\n")
        check = self.run_install("--check")
        self.assertIn("[stale", self.line(check, "guard script"))
        self.assertNotIn("obstructed", check.stdout)
        r = self.run_install()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("[updated", self.line(r, "guard script"))
        self.assertEqual(self.hook.read_bytes(), (BRAINIA / "global-hooks" / HOOK_NAME).read_bytes())

    def test_stale_script_and_registration_are_reported_then_repaired(self):
        self.hook.parent.mkdir()
        self.hook.write_text("PreToolUse guard: blocks the Read tool on raw LLM-export artifacts. old copy\n")
        sibling = {"type": "command", "command": "echo sibling"}
        self.settings.write_text(json.dumps({"hooks": {"PreToolUse": [{
            "matcher": "Edit",
            "hooks": [sibling, {"type": "command", "command": f'python "elsewhere/{HOOK_NAME}"'}],
        }]}}))
        before = self.settings.read_bytes()
        check = self.run_install("--check")
        self.assertEqual(check.returncode, 1)
        self.assertIn("[stale", self.line(check, "guard script"))
        self.assertIn("[stale", self.line(check, "guard registration"))
        self.assertEqual(self.settings.read_bytes(), before)
        self.assertEqual(self.hook.read_text(), "PreToolUse guard: blocks the Read tool on raw LLM-export artifacts. old copy\n")

        r = self.run_install()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("[updated", self.line(r, "guard script"))
        self.assertIn("[updated", self.line(r, "guard registration"))
        pre = json.loads(self.settings.read_text())["hooks"]["PreToolUse"]
        self.assertEqual(pre[0], {"matcher": "Edit", "hooks": [sibling]})
        self.assertEqual(pre[1]["matcher"], "Read")
        self.assertEqual(len(pre), 2)
        self.assertEqual(self.hook.read_bytes(), (BRAINIA / "global-hooks" / HOOK_NAME).read_bytes())

    def test_a_script_we_did_not_write_is_obstructed_and_nothing_is_registered(self):
        self.hook.parent.mkdir()
        self.hook.write_text("somebody else's hook")
        for args in (["--check"], []):
            r = self.run_install(*args)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("[obstructed", self.line(r, "guard script"))
            self.assertIn("[obstructed", self.line(r, "guard registration"))
            self.assertEqual(self.hook.read_text(), "somebody else's hook")
            self.assertFalse(self.settings.exists())

    def test_a_folder_at_the_script_path_leaves_settings_unwritten(self):
        self.hook.mkdir(parents=True)
        r = self.run_install()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("[obstructed", self.line(r, "guard script"))
        self.assertIn("[obstructed", self.line(r, "guard registration"))
        self.assertFalse(self.settings.exists())

    def test_no_claude_home_is_skipped_and_complete(self):
        (self.home / ".claude").rmdir()
        for args in ([], ["--check"]):
            r = self.run_install(*args)
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertIn("[skipped", self.line(r, "guard hook"))
        self.assertFalse((self.home / ".claude").exists())

    def test_shim_forwards_args_and_exit_code(self):
        r = self.run_install("--check", script=SHIM)
        self.assertEqual(r.returncode, 1)
        self.assertIn("[absent", self.line(r, "guard script"))
        self.assertEqual(self.run_install(script=SHIM).returncode, 0)
        self.assertEqual(self.run_install("--check", script=SHIM).returncode, 0)
        self.assertTrue(self.hook.is_file())


class SomebodyElsesHooks(InstallerTest):
    """A handler that only shares a file name with ours belongs to the person."""

    def handlers(self, event):
        data = json.loads(self.settings.read_text(encoding="utf-8"))
        return [h["command"] for b in data["hooks"][event] for h in b["hooks"]]

    def theirs(self, name, script_text="print('mine')\n"):
        path = self.work / "othertool" / "scripts" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(script_text)
        return path.as_posix()

    def test_hooks_that_only_name_our_scripts_survive_both_installs(self):
        guard, capture = self.theirs(HOOK_NAME), self.theirs("session_capture.py")
        pre = [f'python "{guard}"', f'python "gone/{HOOK_NAME}" --strict',
               f"bash wrap.sh {HOOK_NAME}"]
        start = [f'python "{capture}" --hook', 'python "gone/session_capture.py" --hook',
                 'python "gone/scripts/session_capture.py"']
        block = lambda cmds: [{"hooks": [{"type": "command", "command": c} for c in cmds]}]
        self.settings.write_text(json.dumps({"hooks": {"PreToolUse": block(pre),
                                                       "SessionStart": block(start)}}))
        inst = self.work / "inst"
        for _ in range(2):
            r = self.run_install("--instance", str(inst), "--session-capture")
            self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(self.handlers("PreToolUse")[:-1], pre)
        self.assertEqual(self.handlers("PreToolUse")[-1], f'"{PY}" "{self.hook.as_posix()}"')
        self.assertEqual(self.handlers("SessionStart")[:-1], start)
        self.assertIn("--hook", self.handlers("SessionStart")[-1])
        self.assertIn(inst.resolve().as_posix(), self.handlers("SessionStart")[-1])

    def test_shipped_capture_script_carries_the_ownership_marker(self):
        m = re.search(r'^CAPTURE_OWNERSHIP_MARKER = b"(.*)"$',
                      INSTALL.read_text(encoding="utf-8"), re.M)
        self.assertIn(m.group(1).encode(), (BRAINIA / "scripts" / "session_capture.py").read_bytes())


class LegacyCodePage(InstallerTest):
    def test_a_path_the_code_page_cannot_print_does_not_stop_the_install(self):
        inst = self.work / "\u65e5\u672c"
        self.env["PYTHONIOENCODING"] = "cp1252"
        self.env.pop("PYTHONUTF8", None)
        r = self.run_install("--instance", str(inst))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("[written", self.line(r, "instance"))


class CheckWritesNothing(InstallerTest):
    def test_check_with_everything_missing_writes_nothing(self):
        inst = self.work / "container" / "brainia-x"
        home_before, work_before = listing(self.home), listing(self.work)
        r = self.run_install("--check", "--instance", str(inst))
        self.assertEqual(r.returncode, 1)
        self.assertEqual(listing(self.home), home_before)
        self.assertEqual(listing(self.work), work_before)
        self.assertFalse(inst.parent.exists())

    def test_check_never_repairs_a_stale_or_obstructed_item(self):
        self.settings.write_text("{ broken")
        self.hook.parent.mkdir()
        self.hook.write_text("PreToolUse guard: blocks the Read tool on raw LLM-export artifacts. old\n")
        inst = self.fake_instance(self.work / "inst")
        home_before, work_before = listing(self.home), listing(self.work)
        r = self.run_install("--check", "--instance", str(inst))
        self.assertEqual(r.returncode, 1)
        self.assertEqual(listing(self.home), home_before)
        self.assertEqual(listing(self.work), work_before)


class Instance(InstallerTest):
    def test_not_requested_is_skipped_and_not_incomplete(self):
        self.run_install()
        r = self.run_install("--check")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("[skipped", self.line(r, "instance"))

    def test_created_then_current_with_no_generated_files(self):
        inst = self.work / "container" / "brainia-x"
        r = self.run_install("--instance", str(inst))
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("[written", self.line(r, "instance"))
        self.assertEqual((inst / ".framework" / "BRAINIA-VERSION").read_bytes(),
                         (BRAINIA / "BRAINIA-VERSION").read_bytes())
        for rel in (".framework/install.py", ".framework/areas/code.md", ".claude/settings.json",
                    "map.md", "me/BRAINIA-MENTOR-CHARTER.md", "areas/people/README.md",
                    "templates/todo-template.md", ".gitignore", "AGENTS.md"):
            if (BRAINIA / rel).is_file() or rel != ".claude/settings.json":
                self.assertTrue((inst / rel).is_file(), rel)
        for rel in ("vault", "06-templates", "scripts", "install.py", "BRAINIA-VERSION"):
            self.assertFalse((inst / rel).exists(), rel)
        self.assertFalse(list(inst.rglob("__pycache__")))
        self.assertFalse([p for p in inst.parent.iterdir() if p != inst], "work folder left behind")
        again = self.run_install("--instance", str(inst))
        self.assertIn("[ok", self.line(again, "instance"))
        self.assertIn("no change", self.line(again, "instance"))

    def test_an_empty_folder_is_filled(self):
        inst = self.work / "empty"
        inst.mkdir()
        r = self.run_install("--instance", str(inst))
        self.assertIn("[written", self.line(r, "instance"))
        self.assertTrue((inst / ".framework" / "brainia-update.sh").is_file())

    def test_identified_by_contents_not_by_name(self):
        inst = self.fake_instance(self.work / "Brain", version=(BRAINIA / "BRAINIA-VERSION").read_text().strip())
        r = self.run_install("--instance", str(inst))
        self.assertIn("[ok", self.line(r, "instance"))

    def test_an_instance_not_yet_moved_is_stale_and_names_the_command(self):
        inst = self.work / "old"
        inst.mkdir()
        for name in ("BRAINIA-VERSION", "brainia-update.sh"):
            (inst / name).write_bytes((BRAINIA / name).read_bytes())
        (inst / "vault").mkdir()
        before = listing(inst)
        r = self.run_install("--instance", str(inst))
        self.assertIn("[stale", self.line(r, "instance"))
        self.assertIn("migrate_layout.py", self.line(r, "instance"))
        self.assertEqual(listing(inst), before)

    def test_an_installed_instance_checks_itself_and_copies_nowhere_else(self):
        inst = self.work / "inst"
        self.run_install("--instance", str(inst))
        script = inst / ".framework" / "install.py"
        r = self.run_install("--instance", str(inst), script=script)
        self.assertIn("[ok", self.line(r, "instance"))
        other = self.work / "other"
        r = self.run_install("--instance", str(other), script=script)
        self.assertIn("[obstructed", self.line(r, "instance"))
        self.assertFalse(other.exists())
        r = self.run_install("--instance", str(other), "--light", script=script)
        self.assertIn("[obstructed", self.line(r, "light vault"))
        self.assertFalse(other.exists())

    def test_stale_instance_is_reported_and_never_overwritten(self):
        inst = self.fake_instance(self.work / "brainia-old", version="0.0.1")
        before = listing(inst)
        for args in ([], ["--check"]):
            r = self.run_install(*args, "--instance", str(inst))
            self.assertEqual(r.returncode, 1, r.stdout)
            ln = self.line(r, "instance")
            self.assertIn("[stale", ln)
            self.assertIn("brainia-update.sh", ln)
            self.assertIn("/update-brainia", ln)
            self.assertEqual(listing(inst), before)

    def test_obstructed_instance_path_is_never_touched(self):
        inst = self.work / "somebody-elses-folder"
        inst.mkdir()
        (inst / "thesis.md").write_text("not brainia\n")
        (inst / "BRAINIA-VERSION").write_text("5.2.0\n")  # one marker alone is not an instance
        before = listing(inst)
        for args in ([], ["--check"]):
            r = self.run_install(*args, "--instance", str(inst))
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("[obstructed", self.line(r, "instance"))
            self.assertEqual(listing(inst), before)

    def test_a_file_at_the_instance_path_is_obstructed(self):
        inst = self.work / "afile"
        inst.write_text("x")
        r = self.run_install("--instance", str(inst))
        self.assertIn("[obstructed", self.line(r, "instance"))
        self.assertEqual(inst.read_text(), "x")

    def test_the_framework_folder_and_anything_inside_it_are_obstructed(self):
        before = listing(BRAINIA)
        for target in (BRAINIA, BRAINIA / "newplace"):
            r = self.run_install("--instance", str(target))
            self.assertIn("[obstructed", self.line(r, "instance"))
        self.assertEqual(listing(BRAINIA), before)

    def test_a_file_in_the_ancestry_is_obstructed_and_earlier_writes_are_still_named(self):
        blocker = self.work / "afile"
        blocker.write_text("x")
        inst = blocker / "child" / "brainia-x"
        for args in (["--check"], []):
            r = self.run_install(*args, "--instance", str(inst))
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("[obstructed", self.line(r, "instance"))
            self.assertNotIn("Traceback", r.stderr)
        self.assertIn("[written", self.line(r, "guard script"))  # named although the instance failed
        self.assertTrue(self.hook.is_file())
        self.assertEqual(blocker.read_text(), "x")

    def test_missing_parent_folders_are_named_in_the_output(self):
        inst = self.work / "container" / "brainia-x"
        check = self.run_install("--check", "--instance", str(inst))
        self.assertIn(str(inst.parent), self.line(check, "instance"))
        r = self.run_install("--instance", str(inst))
        self.assertIn(str(inst.parent), self.line(r, "instance"))
        again = self.run_install("--instance", str(inst))
        self.assertNotIn("creating", self.line(again, "instance"))

    def test_a_failed_copy_is_reported_and_leaves_nothing_behind(self):
        sys.dont_write_bytecode = True
        spec = importlib.util.spec_from_file_location("brainia_install_under_test", INSTALL)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod  # the dataclass in install.py looks itself up here
        self.addCleanup(sys.modules.pop, spec.name, None)
        spec.loader.exec_module(mod)

        def boom(dest):
            raise OSError("disk full")
        mod._copy_instance = boom
        inst = self.work / "brainia-x"
        steps = mod.install_instance(str(inst), check=False)
        self.assertEqual(steps[0].status, "obstructed")
        self.assertIn("disk full", steps[0].detail)
        self.assertFalse(inst.exists())

    def test_a_parent_of_the_clone_is_obstructed(self):
        r = self.run_install("--instance", str(BRAINIA.parent))
        self.assertIn("[obstructed", self.line(r, "instance"))


def load_install():
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("brainia_install_under_test", INSTALL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # the dataclass in install.py looks itself up here
    spec.loader.exec_module(mod)
    return mod


class FrameworkFolder(InstallerTest):
    """A stand-in for the framework clone: install.py, the files that mark an instance,
    and exactly the shipped vault skeleton. Tests then add to it."""

    def make_folder(self, name="framework"):
        mod = load_install()
        folder = self.work / name
        (folder / "global-hooks").mkdir(parents=True)
        (folder / "scripts").mkdir()
        (folder / "scripts" / "layout.py").write_bytes((BRAINIA / "scripts" / "layout.py").read_bytes())
        (folder / "install.py").write_bytes(INSTALL.read_bytes())
        (folder / "global-hooks" / HOOK_NAME).write_bytes(
            (BRAINIA / "global-hooks" / HOOK_NAME).read_bytes())
        (folder / "BRAINIA-VERSION").write_bytes((BRAINIA / "BRAINIA-VERSION").read_bytes())
        (folder / "brainia-update.sh").write_text("#!/usr/bin/env bash")
        for rel in mod.VAULT_SKELETON:
            (folder / rel).parent.mkdir(parents=True, exist_ok=True)
            (folder / rel).write_text("shipped")
        return folder

    def put(self, folder, rel, body="private"):
        target = folder / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body)
        return target

    def install_from(self, folder, dest, *args):
        return self.run_install(*args, "--instance", str(dest), script=folder / "install.py")


class VaultSkeleton(InstallerTest):
    def test_the_declared_skeleton_is_what_git_ships(self):
        mod = load_install()
        try:
            out = subprocess.run(["git", "ls-files", "vault"], cwd=str(BRAINIA),
                                 capture_output=True, text=True)
        except OSError:
            self.skipTest("git is not available")
        if out.returncode != 0 or not out.stdout.strip():
            self.skipTest("not inside a git checkout of the framework")
        self.assertEqual(set(out.stdout.split()), set(mod.VAULT_SKELETON))


class RunFromAnInstance(FrameworkFolder):
    """install.py copies the folder it sits in. The rule: if that folder's vault/ holds a
    file the framework does not ship, it is an instance in use and nothing is copied."""

    OWN_CONTENT = {
        "inbox note": "vault/inbox/2026-01-01-a-note.md",
        "profile": "vault/me/MY-PROFILE.md",
        "interests": "vault/me/MY-INTERESTS.md",
        "note beside the shipped charter": "vault/me/my-own-note.md",
        "pre-5.0 layout": "vault/00-inbox/MY-PROFILE.md",
        "a project": "vault/projects/someproject/hub.md",
        "area note": "vault/areas/health/log.md",
    }

    def test_a_clean_framework_folder_copies(self):
        folder = self.make_folder()
        dest = self.work / "copy"
        r = self.install_from(folder, dest)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("[written", self.line(r, "instance"))
        self.assertTrue((dest / "map.md").is_file())

    def test_any_unshipped_vault_file_makes_the_instance_item_obstructed(self):
        for label, rel in self.OWN_CONTENT.items():
            with self.subTest(label=label):
                folder = self.make_folder(f"fw-{label.replace(' ', '-')}")
                self.put(folder, rel)
                dest = self.work / f"copy-{label.replace(' ', '-')}"
                before = listing(folder)
                for args in (["--check"], []):
                    r = self.install_from(folder, dest, *args)
                    self.assertEqual(r.returncode, 1, r.stdout)
                    ln = self.line(r, "instance")
                    self.assertIn("[obstructed", ln)
                    self.assertIn("framework clone", ln)
                    self.assertIn(rel, ln)
                    self.assertFalse(dest.exists())
                    self.assertFalse(list(self.work.glob(".copy-*")))
                self.assertEqual(listing(folder), before)

    def test_no_install_gets_an_obsidian_folder(self):
        # A clone someone opened in an editor has one; it neither refuses nor travels.
        folder = self.make_folder()
        for rel in ("vault/.obsidian/workspace.json", "vault/.obsidian/workspace-mobile.json",
                    "vault/.obsidian/cache/x", "vault/.obsidian/plugins/p/main.js",
                    "vault/.obsidian/community-plugins.json"):
            self.put(folder, rel)
        dest = self.work / "copy"
        r = self.install_from(folder, dest)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(list(dest.rglob(".obsidian")), [])
        light = self.work / "light"
        r = self.run_install("--instance", str(light), "--light")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(list(light.rglob(".obsidian")), [])
        self.assertEqual(list(BRAINIA.glob("vault/.obsidian")), [])

    def test_local_and_private_state_is_left_out_of_the_copy(self):
        folder = self.make_folder()
        local = [".git/config", ".env", ".env.local", ".claude/settings.local.json",
                 "CLAUDE.local.md", ".brainia-update.local", "areas/.activated.json",
                 "scripts/__pycache__/x.pyc", ".trash/old.md", "tmp/scratch", "notes.tmp",
                 ".DS_Store", "Thumbs.db", "vault/.trash/gone.md"]
        kept = [".claude/settings.json", "areas/code.md", ".gitignore", "AGENTS.md"]
        for rel in local + kept:
            self.put(folder, rel)
        dest = self.work / "copy"
        r = self.install_from(folder, dest)
        self.assertEqual(r.returncode, 0, r.stdout)
        for rel in local:
            if rel != "vault/.trash/gone.md":
                self.assertFalse((dest / layout.installed_path(rel)).exists(), rel)
        self.assertFalse((dest / ".trash").exists())
        for rel in kept + ["install.py", "BRAINIA-VERSION"]:
            self.assertTrue((dest / layout.installed_path(rel)).is_file(), rel)

    def test_the_hook_item_still_works_from_an_instance(self):
        folder = self.make_folder()
        self.put(folder, "vault/me/MY-PROFILE.md")
        r = self.run_install(script=folder / "install.py")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("[skipped", self.line(r, "instance"))
        self.assertTrue(self.hook.is_file())
        again = self.run_install("--check", script=folder / "install.py")
        self.assertEqual(again.returncode, 0, again.stdout)

    def test_the_real_framework_folder_is_not_taken_for_an_instance(self):
        # Only meaningful where the checkout is clean; a local vault file would refuse.
        mod = load_install()
        own = mod._unshipped_vault_files(BRAINIA)
        if own:
            self.skipTest(f"this checkout has local vault files: {own}")
        r = self.run_install("--check", "--instance", str(self.work / "fresh"))
        self.assertNotIn("holds vault content", r.stdout)

    def test_a_failed_copy_is_reported_and_leaves_nothing_behind(self):
        mod = load_install()

        def boom(dest):
            raise OSError("disk full")
        mod._copy_instance = boom
        inst = self.work / "brainia-x"
        steps = mod.install_instance(str(inst), check=False)
        self.assertEqual(steps[0].status, "obstructed")
        self.assertIn("disk full", steps[0].detail)
        self.assertFalse(inst.exists())


class LightMode(InstallerTest):
    """--light (D26): the vault skeleton, the templates and the container AGENTS.md, written
    only inside the folder, no mentor, no surfaces, no framework copy, no guard hook."""

    def setUp(self):
        super().setUp()
        self.folder = self.work / "shared-folder"

    def light(self, *args):
        return self.run_install("--instance", str(self.folder), "--light", *args)

    def test_needs_an_instance_path(self):
        self.assertEqual(self.run_install("--light").returncode, 2)
        self.assertEqual(self.run_install("--claude-md").returncode, 2)

    def test_creates_only_the_light_tree(self):
        before_clone = listing(BRAINIA)
        r = self.light()
        self.assertEqual(r.returncode, 0, r.stdout)
        files = {p.relative_to(self.folder).as_posix() for p in self.folder.rglob("*") if p.is_file()}
        templates = {f"06-templates/{p.name}" for p in (BRAINIA / "06-templates").glob("*.md")}
        for want in ("AGENTS.md", "vault/map.md", "vault/entities.md", "vault/projects/.gitkeep",
                     "06-templates/process-template.md", "06-templates/todo-template.md",
                     "06-templates/project-hub-template.md"):
            self.assertIn(want, files)
        self.assertTrue(templates <= files)
        for banned in ("BRAINIA-VERSION", "brainia-update.sh", "install.py"):
            self.assertNotIn(banned, files)
        self.assertFalse([f for f in files if "mentor" in f.lower() or f.startswith(
            (".claude", ".gemini", ".kiro", ".cursor", "areas", "docs", "hooks"))], files)
        self.assertFalse(self.hook.exists(), "light mode must not touch ~/.claude")
        self.assertFalse(self.settings.exists())
        self.assertEqual(listing(BRAINIA), before_clone)

    def test_agents_block_is_the_one_in_light_md(self):
        self.light()
        text = (self.folder / "AGENTS.md").read_text(encoding="utf-8")
        spec = (BRAINIA / "LIGHT.md").read_text(encoding="utf-8")
        block = spec[spec.index("<!-- brainia:start -->"):spec.index("<!-- brainia:end -->") + 20]
        self.assertIn(block, text)
        for must in ("Write boundary", "only inside `vault/`", "confirmation", "never copy",
                     "Outside this folder", "sensitive data", "not enforcement",
                     "vault/entities.md", "todo.md", "- [ ]"):
            self.assertIn(must, block)

    def test_second_run_is_no_change_and_check_agrees(self):
        self.light()
        again = self.light()
        self.assertEqual(again.returncode, 0, again.stdout)
        self.assertNotIn("[written", again.stdout)
        self.assertNotIn("[updated", again.stdout)
        check = self.light("--check")
        self.assertEqual(check.returncode, 0, check.stdout)
        self.assertIn("install is complete", check.stdout)

    def test_check_writes_nothing(self):
        r = self.light("--check")
        self.assertEqual(r.returncode, 1)
        self.assertFalse(self.folder.exists())
        self.assertEqual(listing(self.home), {".claude": None})

    def test_existing_files_are_never_overwritten(self):
        (self.folder / "vault").mkdir(parents=True)
        (self.folder / "vault" / "map.md").write_text("my rows\n")
        (self.folder / "thesis.pdf").write_text("source\n")
        self.light()
        self.assertEqual((self.folder / "vault" / "map.md").read_text(), "my rows\n")
        self.assertEqual((self.folder / "thesis.pdf").read_text(), "source\n")
        self.assertTrue((self.folder / "vault" / "entities.md").is_file())

    def test_a_persons_agents_md_without_the_block_is_obstructed_and_untouched(self):
        self.folder.mkdir()
        (self.folder / "AGENTS.md").write_text("my rules\n")
        for args in ([], ["--check"]):
            r = self.light(*args)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("[obstructed", self.line(r, "container AGENTS.md"))
        self.assertEqual((self.folder / "AGENTS.md").read_text(), "my rules\n")

    def test_a_changed_block_is_stale_and_only_repaired_with_update_block(self):
        self.light()
        agents = self.folder / "AGENTS.md"
        mine = agents.read_text(encoding="utf-8").replace("Write boundary", "Write line") \
            + "\nMY OWN LINE\n"
        agents.write_text(mine, encoding="utf-8")
        for args in (["--check"], []):
            r = self.light(*args)
            self.assertEqual(r.returncode, 1, r.stdout)
            ln = self.line(r, "container AGENTS.md")
            self.assertIn("[stale", ln)
            self.assertIn("--update-block", ln)
            self.assertEqual(agents.read_text(encoding="utf-8"), mine)
        r = self.light("--update-block")
        self.assertIn("[updated", self.line(r, "container AGENTS.md"))
        fixed = agents.read_text(encoding="utf-8")
        self.assertIn("Write boundary", fixed)
        self.assertIn("MY OWN LINE", fixed)
        self.assertEqual(self.light("--check").returncode, 0)

    def test_update_block_needs_light(self):
        self.assertEqual(self.run_install("--update-block").returncode, 2)

    def test_another_modules_block_gets_the_brainia_block_appended(self):
        self.folder.mkdir()
        other = "# Mine\n\n<!-- harnessing:start -->\npointer\n<!-- harnessing:end -->\n"
        (self.folder / "AGENTS.md").write_text(other, encoding="utf-8")
        (self.folder / "CLAUDE.md").write_text(other, encoding="utf-8")
        check = self.light("--check")
        self.assertEqual(check.returncode, 1)
        self.assertEqual((self.folder / "AGENTS.md").read_text(encoding="utf-8"), other)
        r = self.light()
        self.assertEqual(r.returncode, 0, r.stdout)
        got = (self.folder / "AGENTS.md").read_text(encoding="utf-8")
        self.assertTrue(got.startswith(other))
        self.assertIn("<!-- brainia:start -->", got)
        self.assertTrue((self.folder / "CLAUDE.md").read_text(encoding="utf-8").startswith(other))
        self.assertIn("@AGENTS.md", (self.folder / "CLAUDE.md").read_text(encoding="utf-8"))
        again = self.light()
        self.assertNotIn("[updated", again.stdout)
        self.assertEqual((self.folder / "AGENTS.md").read_text(encoding="utf-8"), got)

    def test_crlf_files_are_compared_and_written_in_their_own_line_ending(self):
        self.light()
        agents = self.folder / "AGENTS.md"
        crlf = agents.read_bytes().replace(b"\n", b"\r\n")
        agents.write_bytes(crlf)
        r = self.light("--check")
        self.assertEqual(r.returncode, 0, r.stdout)  # CRLF alone is not drift
        other = self.work / "crlf2"
        other.mkdir()
        (other / "AGENTS.md").write_bytes(b"<!-- harnessing:start -->\r\nx\r\n<!-- harnessing:end -->\r\n")
        self.run_install("--instance", str(other), "--light")
        data = (other / "AGENTS.md").read_bytes()
        self.assertNotIn(b"\n", data.replace(b"\r\n", b""))
        self.assertIn(b"brainia:start", data)

    def test_a_non_utf8_agents_md_is_obstructed_not_a_traceback_and_earlier_writes_show(self):
        self.folder.mkdir()
        (self.folder / "AGENTS.md").write_bytes(b"caf\xe9 \xff\xfe\n")
        for args in ([], ["--check"]):
            r = self.light(*args)
            self.assertNotIn("Traceback", r.stderr)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("[obstructed", self.line(r, "container AGENTS.md"))
            self.assertIn("LIGHT.md", self.line(r, "container AGENTS.md"))
        self.assertEqual((self.folder / "AGENTS.md").read_bytes(), b"caf\xe9 \xff\xfe\n")
        self.assertTrue((self.folder / "vault" / "map.md").is_file())  # named earlier, kept

    def test_an_obstructed_agents_md_says_where_the_block_is(self):
        self.folder.mkdir()
        (self.folder / "AGENTS.md").write_text("my rules\n")
        r = self.light()
        self.assertIn("LIGHT.md", self.line(r, "container AGENTS.md"))
        self.assertIn("paste", self.line(r, "container AGENTS.md"))

    def test_refuses_instances_around_and_inside_the_folder(self):
        full = self.fake_instance(self.work / "full", version="1.0.0")
        profile = self.work / "has-profile"
        (profile / "vault" / "me").mkdir(parents=True)
        (profile / "vault" / "me" / "MY-PROFILE.md").write_text("x")
        parent_full = self.fake_instance(self.work / "pfull", version="1.0.0")
        container = self.work / "container"
        (container / "child").mkdir(parents=True)
        (container / "child" / "AGENTS.md").write_text(
            "<!-- brainia:start -->\nx\n<!-- brainia:end -->\n")
        light = self.work / "light-parent"
        self.light_into(light)
        cases = (full, profile, parent_full / "sub", container, light / "nested",
                 self.work / "vault", self.work / "x" / "vault" / "y")
        for target in cases:
            before = listing(self.work)
            r = self.run_install("--instance", str(target), "--light")
            self.assertIn("[obstructed", r.stdout, str(target))
            self.assertEqual(r.returncode, 1)
            self.assertEqual(listing(self.work), before, str(target))

    def light_into(self, folder):
        r = self.run_install("--instance", str(folder), "--light")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_refuses_the_whole_clone_and_a_folder_holding_it(self):
        root = BRAINIA.parent
        before = listing(BRAINIA)
        targets = [root, root / "devaing", root / "harnessing" / "newplace", BRAINIA / "06-templates",
                   root.parent]
        for target in targets:
            r = self.run_install("--instance", str(target), "--light")
            self.assertIn("[obstructed", r.stdout, str(target))
        self.assertEqual(listing(BRAINIA), before)

    def test_symlinks_below_the_folder_are_refused(self):
        outside = self.work / "outside"
        outside.mkdir()
        self.folder.mkdir()
        try:
            (self.folder / "vault").symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks not available")
        r = self.light()
        self.assertIn("symlink", self.line(r, "light vault"))
        self.assertEqual(r.returncode, 1)
        self.assertEqual(list(outside.iterdir()), [])
        link2 = self.work / "real"
        link2.mkdir()
        (link2 / "AGENTS.md").write_text("x")
        d = self.work / "d"
        d.mkdir()
        (d / "AGENTS.md").symlink_to(link2 / "AGENTS.md")
        r = self.run_install("--instance", str(d), "--light")
        self.assertIn("symlink", self.line(r, "container AGENTS.md"))
        self.assertEqual((link2 / "AGENTS.md").read_text(), "x")

    def test_created_parent_folders_are_named_and_next_steps_printed(self):
        deep = self.work / "a" / "b" / "folder"
        check = self.run_install("--instance", str(deep), "--light", "--check")
        self.assertIn(str(self.work / "a"), self.line(check, "light vault"))
        self.assertFalse((self.work / "a").exists())
        r = self.run_install("--instance", str(deep), "--light")
        self.assertIn(str(deep), self.line(r, "light vault"))
        self.assertIn("Before answering, read `AGENTS.md` in folder", r.stdout)
        self.assertIn("interview", r.stdout)
        self.assertIn("step 5", r.stdout)
        again = self.run_install("--instance", str(deep), "--light")
        self.assertNotIn("creating", self.line(again, "light vault"))
        bad = self.run_install("--instance", str(BRAINIA), "--light")
        self.assertNotIn("Before answering", bad.stdout)

    def test_claude_md_only_when_detected_or_asked(self):
        r = self.light()  # ~/.claude exists in this home
        self.assertIn("@AGENTS.md", (self.folder / "CLAUDE.md").read_text())
        self.assertIn("[written", self.line(r, "container CLAUDE.md"))
        other = self.work / "no-claude"
        (self.home / ".claude").rmdir()
        r = self.run_install("--instance", str(other), "--light")
        self.assertIn("[skipped", self.line(r, "container CLAUDE.md"))
        self.assertFalse((other / "CLAUDE.md").exists())
        self.assertEqual(r.returncode, 0, r.stdout)
        r = self.run_install("--instance", str(other), "--light", "--claude-md")
        self.assertTrue((other / "CLAUDE.md").is_file())

    def test_a_claude_md_that_is_not_ours_is_obstructed(self):
        self.folder.mkdir()
        (self.folder / "CLAUDE.md").write_text("mine\n")
        r = self.light()
        self.assertIn("[obstructed", self.line(r, "container CLAUDE.md"))
        self.assertEqual((self.folder / "CLAUDE.md").read_text(), "mine\n")

    def test_the_clone_a_full_instance_and_a_file_are_obstructed(self):
        for target in (BRAINIA / "newplace", ):
            r = self.run_install("--instance", str(target), "--light")
            self.assertIn("[obstructed", r.stdout)
        inst = self.fake_instance(self.work / "full", version="1.0.0")
        r = self.run_install("--instance", str(inst), "--light")
        self.assertIn("[obstructed", r.stdout)
        afile = self.work / "afile"
        afile.write_text("x")
        r = self.run_install("--instance", str(afile), "--light")
        self.assertIn("[obstructed", r.stdout)
        self.assertEqual(afile.read_text(), "x")

    def test_light_note_types_have_templates_and_docs_name_them(self):
        for name in ("process", "context", "analysis", "project-hub", "todo", "entity"):
            self.assertTrue((BRAINIA / "06-templates" / f"{name}-template.md").is_file(), name)
        todo = (BRAINIA / "06-templates" / "todo-template.md").read_text()
        self.assertIn("- [ ]", todo)
        index = (BRAINIA / "vault" / "entities.md").read_text()
        self.assertIn("aliases", index)


class SessionCapture(InstallerTest):
    """The opt-in SessionStart hook that runs the instance's scripts/session_capture.py."""
    NAME = "session capture hook"

    def setUp(self):
        super().setUp()
        self.inst = self.work / "inst"

    def make_instance(self):
        r = self.run_install("--instance", str(self.inst))
        self.assertEqual(r.returncode, 0, r.stdout)

    def registered(self):
        data = json.loads(self.settings.read_text(encoding="utf-8"))
        return [h for b in data.get("hooks", {}).get("SessionStart", []) for h in b["hooks"]]

    def test_check_writes_nothing_and_reports_absent(self):
        before = (listing(self.home), listing(self.work))
        r = self.run_install("--check", "--instance", str(self.inst), "--session-capture")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("[absent", self.line(r, self.NAME))
        self.assertEqual((listing(self.home), listing(self.work)), before)

    def test_without_the_flag_nothing_is_registered(self):
        self.make_instance()
        r = self.run_install("--instance", str(self.inst))
        self.assertNotIn(self.NAME, r.stdout)
        self.assertNotIn("SessionStart", self.settings.read_text(encoding="utf-8"))

    def test_registers_by_absolute_path_and_the_second_run_is_no_change(self):
        r = self.run_install("--instance", str(self.inst), "--session-capture")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("[written", self.line(r, self.NAME))
        (handler,) = self.registered()
        script = (self.inst / ".framework" / "scripts" / "session_capture.py").as_posix()
        self.assertEqual(handler["command"], f'"{PY}" "{script}" --hook')
        self.assertEqual(handler["type"], "command")
        before = self.settings.read_bytes()
        again = self.run_install("--instance", str(self.inst), "--session-capture")
        self.assertEqual(again.returncode, 0, again.stdout)
        self.assertIn("[ok", self.line(again, self.NAME))
        self.assertIn("no change", self.line(again, self.NAME))
        self.assertEqual(self.settings.read_bytes(), before)

    def test_check_after_installing_is_complete_and_writes_nothing(self):
        self.run_install("--instance", str(self.inst), "--session-capture")
        before = (listing(self.home), listing(self.work))
        r = self.run_install("--check", "--instance", str(self.inst), "--session-capture")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual((listing(self.home), listing(self.work)), before)

    def test_other_session_start_hooks_and_settings_survive(self):
        mine = {"matcher": "startup", "hooks": [{"type": "command", "command": "echo hi"}]}
        shared = {"hooks": [{"type": "command", "command": "echo shared"}]}
        self.settings.write_text(json.dumps({"permissions": {"allow": ["Read"]},
                                             "hooks": {"SessionStart": [mine, shared]}}))
        self.run_install("--instance", str(self.inst), "--session-capture")
        data = json.loads(self.settings.read_text())
        self.assertEqual(data["permissions"], {"allow": ["Read"]})
        self.assertEqual(data["hooks"]["SessionStart"][:2], [mine, shared])
        self.assertEqual(len(self.registered()), 3)

    def test_a_registration_for_another_instance_is_repaired_not_duplicated(self):
        self.make_instance()
        self.settings.write_text(json.dumps({"hooks": {"SessionStart": [{"hooks": [
            {"type": "command", "command": 'python "/old/place/scripts/session_capture.py" --hook'},
            {"type": "command", "command": "echo keep me"}]}]}}))
        r = self.run_install("--instance", str(self.inst), "--session-capture")
        self.assertIn("[updated", self.line(r, self.NAME))
        commands = [h["command"] for h in self.registered()]
        self.assertEqual(len(commands), 2)
        self.assertIn("echo keep me", commands)
        self.assertNotIn("/old/place", " ".join(commands))

    def test_an_instance_without_the_script_registers_nothing(self):
        inst = self.fake_instance(self.work / "old", version="0.0.1")
        r = self.run_install("--instance", str(inst), "--session-capture")
        ln = self.line(r, self.NAME)
        self.assertIn("[absent", ln)
        self.assertIn("brainia-update.sh", ln)
        self.assertFalse(self.settings.exists() and "SessionStart" in self.settings.read_text())

    def test_an_obstructed_settings_file_is_left_alone(self):
        self.make_instance()
        for body in ("{ not json", json.dumps({"hooks": {"SessionStart": {}}}),
                     json.dumps({"hooks": {"SessionStart": ["x"]}})):
            with self.subTest(body=body):
                self.settings.write_text(body, encoding="utf-8")
                r = self.run_install("--instance", str(self.inst), "--session-capture")
                self.assertIn("[obstructed", self.line(r, self.NAME))
                # The guard item may rewrite settings around it; this item adds nothing.
                self.assertNotIn("session_capture", self.settings.read_text(encoding="utf-8"))
                if body.startswith("{ "):
                    self.assertEqual(self.settings.read_text(encoding="utf-8"), body)
                else:
                    self.assertEqual(json.loads(self.settings.read_text())["hooks"]["SessionStart"],
                                     json.loads(body)["hooks"]["SessionStart"])

    def test_skipped_without_claude_code(self):
        shutil.rmtree(self.home / ".claude")
        r = self.run_install("--instance", str(self.inst), "--session-capture")
        self.assertIn("[skipped", self.line(r, self.NAME))

    def test_the_flag_needs_a_full_instance(self):
        for args in (["--session-capture"],
                     ["--instance", str(self.inst), "--light", "--session-capture"]):
            with self.subTest(args=args):
                self.assertEqual(self.run_install(*args).returncode, 2)


class ConfigDirAndInterpreter(InstallerTest):
    """Items 4 and 5: Claude Code's settings live in CLAUDE_CONFIG_DIR when it is set, and a
    hook command names the interpreter that ran the installer, not a bare `python`."""

    def setUp(self):
        super().setUp()
        self.custom = self.work.parent / "custom-config"
        self.custom.mkdir()
        self.env["CLAUDE_CONFIG_DIR"] = str(self.custom)

    def test_both_hooks_go_to_claude_config_dir_and_nothing_to_home(self):
        inst = self.work / "inst"
        r = self.run_install("--instance", str(inst), "--session-capture")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue((self.custom / "hooks" / HOOK_NAME).is_file())
        settings = json.loads((self.custom / "settings.json").read_text())
        self.assertIn("SessionStart", settings["hooks"])
        self.assertIn("PreToolUse", settings["hooks"])
        self.assertEqual(listing(self.home / ".claude"), {})  # the default folder is not touched
        again = self.run_install("--instance", str(inst), "--session-capture")
        self.assertEqual(again.returncode, 0, again.stdout)
        self.assertIn("no change", self.line(again, "session capture hook"))

    def test_check_reads_the_same_folder_and_writes_nothing(self):
        inst = self.work / "inst"
        self.run_install("--instance", str(inst), "--session-capture")
        before = (listing(self.custom), listing(self.home))
        r = self.run_install("--check", "--instance", str(inst), "--session-capture")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual((listing(self.custom), listing(self.home)), before)

    def test_a_missing_config_dir_is_skipped_not_created(self):
        self.env["CLAUDE_CONFIG_DIR"] = str(self.work.parent / "does-not-exist")
        r = self.run_install("--instance", str(self.work / "inst"), "--session-capture")
        self.assertIn("[skipped", self.line(r, "guard hook"))
        self.assertIn("[skipped", self.line(r, "session capture hook"))
        self.assertFalse((self.work.parent / "does-not-exist").exists())

    def test_hook_commands_name_the_running_interpreter_in_quotes(self):
        inst = self.work / "inst"
        self.run_install("--instance", str(inst), "--session-capture")
        settings = json.loads((self.custom / "settings.json").read_text())
        guard = settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        capture = settings["hooks"]["SessionStart"][0]["hooks"][0]["command"]
        self.assertTrue(guard.startswith(f'"{PY}" "'), guard)
        self.assertTrue(capture.startswith(f'"{PY}" "'), capture)
        self.assertTrue(capture.endswith(" --hook"))
        self.assertFalse(guard.startswith("python"))
        self.assertFalse(capture.startswith("python"))

    def test_an_entry_for_the_same_script_is_replaced_not_duplicated(self):
        inst = self.work / "inst"
        self.run_install("--instance", str(inst))  # makes the instance, no capture hook yet
        script = (inst.resolve() / ".framework" / "scripts" / "session_capture.py").as_posix()
        for old in ('python "%s" --hook' % script, '"/usr/bin/other-python" "%s" --hook' % script):
            with self.subTest(old=old):
                (self.custom / "settings.json").write_text(json.dumps({"hooks": {"SessionStart": [
                    {"hooks": [{"type": "command", "command": old}]}]}}))
                r = self.run_install("--instance", str(inst), "--session-capture")
                self.assertIn("[updated", self.line(r, "session capture hook"))
                data = json.loads((self.custom / "settings.json").read_text())
                commands = [h["command"] for b in data["hooks"]["SessionStart"] for h in b["hooks"]]
                self.assertEqual(commands, [f'"{PY}" "{script}" --hook'])

    def test_an_older_bare_python_guard_entry_is_not_churned(self):
        inst = self.work / "inst"
        dst = (self.custom / "hooks" / HOOK_NAME).as_posix()
        (self.custom / "hooks").mkdir()
        shutil.copy(BRAINIA / "global-hooks" / HOOK_NAME, self.custom / "hooks" / HOOK_NAME)
        (self.custom / "settings.json").write_text(json.dumps({"hooks": {"PreToolUse": [
            {"matcher": "Read", "hooks": [{"type": "command", "command": f'python "{dst}"'}]}]}}))
        before = (self.custom / "settings.json").read_bytes()
        r = self.run_install("--instance", str(inst))
        self.assertIn("[ok", self.line(r, "guard registration"))
        self.assertEqual((self.custom / "settings.json").read_bytes(), before)


class StaleMessage(InstallerTest):
    def test_a_newer_instance_is_told_to_update_the_clone_not_to_run_the_updater(self):
        inst = self.fake_instance(self.work / "ahead", version="99.0.0")
        r = self.run_install("--instance", str(inst))
        ln = self.line(r, "instance")
        self.assertIn("[stale", ln)
        self.assertIn("git pull", ln)
        self.assertNotIn("run bash brainia-update.sh", ln)

    def test_stale_instance_message_says_the_updater_needs_git(self):
        inst = self.fake_instance(self.work / "old", version="0.0.1")
        r = self.run_install("--instance", str(inst))
        self.assertIn("git init", self.line(r, "instance"))


if __name__ == "__main__":
    unittest.main()
