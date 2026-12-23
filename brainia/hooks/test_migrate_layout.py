"""The move out of vault/ (8.0.0), on copies of an instance made from this tree. Run:
python -m unittest discover -s hooks   (from brainia/). Git is needed; the tests that ask
the validator or an updater also need bash. Everything lives in temp folders.
"""
import contextlib
import io
import json
import os
import pathlib
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

BRAINIA = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BRAINIA / "scripts"))
import layout  # noqa: E402
import migrate_layout  # noqa: E402
import session_capture  # noqa: E402

GUARD_COMMAND = ('python3 "$CLAUDE_PROJECT_DIR/hooks/guard-vault-writes.py" 2>/dev/null || '
                 'python "$CLAUDE_PROJECT_DIR/hooks/guard-vault-writes.py"')
# Spelled as a person might: tabs, one line, an accent, another hook under a hooks/ folder.
SETTINGS = ('{\n\t"permissions": {"allow": ["Bash(ls:*)"]},\n\t"hooks": {"PreToolUse": [\n'
            '\t\t{"matcher": "Bash", "hooks": [{"type": "command", "command": '
            '"python .claude/hooks/guard-bulk-extraction.py", "statusMessage": "se\u00f1al"}]},\n'
            '\t\t{"matcher": "Edit|Write", "hooks": [{"type": "command", "command": '
            f'{json.dumps(GUARD_COMMAND)}}}]}}\n\t]}}\n}}\n')
# A note's words, each with a marker that must be found exactly once after anything.
NOTES = {
    "vault/me/MY-PROFILE.md": "---\ntype: profile\n---\nTOKEN-profile\n",
    "vault/projects/demo/demo.md": (
        "TOKEN-demo\n"
        "[[projects/demo/demo]] [[vault/projects/demo/demo|me]] [[areas/health/log]]\n"
        "[up](../../map.md) [tpl](../../../06-templates/mine.md) [sib](../../../../Code/app/README.md)\n"
        "[pack](../../../areas/health.md) `vault/projects/demo/` `vault/nothing-of-mine/x`\n"
        "See vault/areas/health/log.md, not https://x.io/vault/projects/a or `ls vault/`.\n"
        "```\nvault/projects/demo/demo.md\n```\n"
        "| note | vault/projects/demo/demo.md |\n"),
    "vault/areas/health/log.md": "TOKEN-log\n[t](../../../06-templates/mine.md)\n",
    # Folders of the person's that differ from a framework folder only in capitals.
    "vault/Scripts/note.md": "TOKEN-vault-scripts\n",
    "vault/Scripts/area.py": "# TOKEN-own-area\n",
    "vault/Hooks/test_area.py": "# TOKEN-own-hook\n",
    "vault/Docs/commands.md": "TOKEN-vault-docs\n",
    "vault/secret.md": "TOKEN-secret\n",
    "06-templates/mine.md": "---\nplace: vault/projects/<slug>/\n---\nTOKEN-template\n[m](../vault/map.md)\n",
    "areas/garden.md": ("---\narea_id: garden\ndisplay_name: Garden\naliases: []\nsibling: Garden/\n"
                        "writes_to: [vault/areas/garden/]\nmethodology: none\nskills: []\n"
                        "profiles: []\n---\nTOKEN-pack\n"),
    "tools/mine.py": "# TOKEN-tool\n",
    # An instance from before 8.0 has the folder brainia used to ship.
    "vault/.obsidian/app.json": "{}\n",
    # A shipped pack the person edited and an update kept.
    "areas/health.md": ("---\narea_id: health\ndisplay_name: Health\naliases: []\nsibling: Health/\n"
                        "writes_to: [vault/areas/health/]\nmethodology: none\nskills: []\n"
                        "profiles: []\n---\nTOKEN-kept\n"),
}
MAP = ("# Map\n\n| Slug | Working folders | Kind | Vault path |\n|---|---|---|---|\n"
       "| demo | Code/demo | code | vault/projects/demo/ |\n")
ENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
           GIT_COMMITTER_EMAIL="t@t", PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")


class Kill(BaseException):
    """A process that dies: no except clause of the script sees it."""


def git(cwd, *args):
    return subprocess.run(["git", "-c", "core.autocrlf=false", *args], cwd=cwd, env=ENV,
                          check=True, capture_output=True).stdout


def put(root, rel, data):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
    return path


def remove_tree(folder):
    """git's objects are read-only, which stops Windows deleting them."""
    shutil.rmtree(folder, onerror=lambda f, p, e: (os.chmod(p, stat.S_IWRITE), f(p)))


def build(base):
    """An instance as brainia-update.sh leaves it: 8.0 files in the old layout, with notes."""
    inst = base / "Brain"
    shutil.copytree(BRAINIA, inst, ignore=shutil.ignore_patterns(
        "__pycache__", "*.pyc", ".activated.json", "*.backup-*"))
    for rel, text in NOTES.items():
        put(inst, rel, text)
    put(inst, "vault/map.md", MAP)
    put(inst, "AGENTS.md.backup-20260101-000000", "old rules\n")
    put(inst, ".claude/settings.json", SETTINGS)
    put(inst, "areas/.activated.json", '{"health": []}\n')
    put(inst, "tmp/session-capture.json", "{}\n")
    ignore = (inst / ".gitignore").read_bytes()
    put(inst, ".gitignore", ignore + b"\nvault/secret.md\n")
    put(inst, "vault/projects/demo/.env", "KEY=1\n")
    put(inst, ".gitignore", (inst / ".gitignore").read_bytes() + b"vault/projects/*/.env\n")
    git(inst, "init", "-q")
    git(inst, "config", "core.autocrlf", "false")
    git(inst, "add", "-A")
    git(inst, "commit", "-qm", "instance")
    put(base, "AGENTS.md", "Read `Brain/vault/map.md` first.\n")
    return inst


def run(inst, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = migrate_layout.main(["--root", str(inst), *args])
    return code, out.getvalue()


def files(root):
    """{relative path: bytes}, without git's own."""
    found = {}
    for base, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
        for name in names:
            path = pathlib.Path(base) / name
            found[path.relative_to(root).as_posix()] = path.read_bytes()
    return found


def git_ignored(inst):
    return set(git(inst, "ls-files", "--others", "--ignored", "--exclude-standard").decode().split())


class Instance(unittest.TestCase):
    """One template instance for the class; each test works on its own copy."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        base = pathlib.Path(cls._tmp.name).resolve() / "template"
        base.mkdir()
        build(base)
        cls.template = base

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.base = pathlib.Path(tmp.name).resolve() / "c"
        shutil.copytree(self.template, self.base)
        self.inst = self.base / "Brain"
        home = self.base / "home" / ".claude"
        home.mkdir(parents=True)
        patch = mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(home)})
        patch.start()
        self.addCleanup(patch.stop)

    def apply(self, *args):
        code, out = run(self.inst, "--apply", *args)
        self.assertEqual(code, 0, out)
        return out

    def refused(self, *args):
        before = files(self.inst)
        code, out = run(self.inst, "--apply", *args)
        self.assertEqual(code, 1, out)
        self.assertEqual(files(self.inst), before, "a refused run wrote something")
        return out

    def read(self, rel):
        return (self.inst / rel).read_text(encoding="utf-8")


class Moved(Instance):
    def test_a_dry_run_writes_nothing(self):
        before = files(self.inst)
        code, out = run(self.inst)
        self.assertEqual(code, 0, out)
        self.assertEqual(files(self.inst), before)
        for expected in ("lift     vault/me -> me", "move     areas -> .framework/areas",
                         "rewrite  vault/projects/demo/demo.md", "Brain/vault/map.md"):
            self.assertIn(expected, out)

    def test_the_notes_end_at_the_root_and_the_framework_in_its_folder(self):
        secret = (self.inst / "vault" / "secret.md").read_bytes()
        out = self.apply()
        for rel in ("me/MY-PROFILE.md", "areas/health/log.md", "projects/demo/demo.md",
                    "Scripts/note.md", "Docs/commands.md", "templates/mine.md", "map.md", "entities.md",
                    "tools/mine.py", ".claude/settings.json", "AGENTS.md", "CLAUDE.md",
                    ".framework/BRAINIA-VERSION", ".framework/areas/garden.md",
                    ".framework/areas/.activated.json", ".framework/scripts/area.py",
                    ".framework/hooks/guard-vault-writes.py", ".framework/brainia-update.sh",
                    ".framework/tmp/session-capture.json", ".framework/docs/commands.md",
                    ".framework/AGENTS.md.backup-20260101-000000"):
            self.assertTrue((self.inst / rel).is_file(), rel)
        for gone in ("vault", "06-templates", "hooks/guard-vault-writes.py", "fronts", "brainia-update.sh",
                     "BRAINIA-VERSION", "scripts/layout.py", "docs/vault-structure.md", layout.MARKER):
            self.assertFalse((self.inst / gone).exists(), gone)
        self.assertEqual((self.inst / "secret.md").read_bytes(), secret)
        self.assertFalse(layout.pending(self.inst))
        self.assertNotIn("Obsidian", out)
        for line in ("--session-capture", "Brain/vault/map.md", "tools/"):
            self.assertIn(line, out)

    def test_the_paths_that_moved_are_rewritten_and_nothing_else(self):
        self.apply()
        self.assertEqual(self.read("projects/demo/demo.md"), (
            "TOKEN-demo\n"
            "[[projects/demo/demo]] [[projects/demo/demo|me]] [[areas/health/log]]\n"
            "[up](../../map.md) [tpl](../../templates/mine.md) [sib](../../../Code/app/README.md)\n"
            "[pack](../../.framework/areas/health.md) `projects/demo/` `vault/nothing-of-mine/x`\n"
            "See areas/health/log.md, not https://x.io/vault/projects/a or `ls vault/`.\n"
            "```\nvault/projects/demo/demo.md\n```\n"
            "| note | projects/demo/demo.md |\n"))
        self.assertIn("[t](../../templates/mine.md)", self.read("areas/health/log.md"))
        self.assertEqual(self.read("templates/mine.md"),
                         "---\nplace: projects/<slug>/\n---\nTOKEN-template\n[m](../map.md)\n")
        self.assertIn("writes_to: [areas/garden/]", self.read(".framework/areas/garden.md"))
        self.assertIn("writes_to: [areas/health/]", self.read(".framework/areas/health.md"))
        self.assertEqual((self.inst / ".framework" / "areas" / "career.md").read_bytes(),
                         (BRAINIA / "areas" / "career.md").read_bytes())
        self.assertIn("| demo | Code/demo | code | projects/demo/ |", self.read("map.md"))

    def test_the_guard_is_re_pointed_and_the_rest_of_settings_is_byte_for_byte(self):
        self.apply()
        want = SETTINGS.replace("$CLAUDE_PROJECT_DIR/hooks/", "$CLAUDE_PROJECT_DIR/.framework/hooks/")
        self.assertEqual(self.read(".claude/settings.json"), want)

    def test_what_git_ignored_stays_ignored(self):
        before = git_ignored(self.inst)
        self.assertIn("vault/secret.md", before)
        self.apply()
        after = git_ignored(self.inst)
        for rel in ("secret.md", "projects/demo/.env", ".framework/areas/.activated.json",
                    ".framework/tmp/session-capture.json"):
            self.assertIn(rel, after)

    def test_a_framework_file_name_is_free_for_the_vault_and_packs_are_told_from_notes(self):
        put(self.inst, "vault/README.md", "TOKEN-own-readme\n")
        self.apply()
        self.assertEqual(self.read("README.md"), "TOKEN-own-readme\n")
        self.assertTrue((self.inst / ".framework" / "README.md").is_file())

    def test_inside_a_bigger_repository_what_was_ignored_stays_ignored(self):
        shutil.rmtree(self.inst / ".git", onerror=lambda f, p, e: (os.chmod(p, stat.S_IWRITE), f(p)))
        put(self.base, ".gitignore", "Brain/vault/private.md\n")
        put(self.inst, "vault/private.md", "TOKEN-private\n")
        git(self.base, "init", "-q")
        git(self.base, "config", "core.autocrlf", "false")
        git(self.base, "add", "-A")
        git(self.base, "commit", "-qm", "all")
        self.apply()
        self.assertIn("private.md", git_ignored(self.inst))

    def test_history_follows_the_notes(self):
        self.apply()
        git(self.inst, "add", "-A")
        status = git(self.inst, "status", "--porcelain", "-M").decode()
        self.assertRegex(status, r"R\s+vault/me/MY-PROFILE.md -> me/MY-PROFILE.md")

    def test_a_second_run_has_nothing_to_do(self):
        self.apply()
        before = files(self.inst)
        self.assertIn("nothing to migrate", self.apply())
        self.assertEqual(files(self.inst), before)

    def test_the_new_place_runs_area_py_and_the_installer_and_session_capture(self):
        out = self.apply()
        env = dict(ENV, CLAUDE_CONFIG_DIR=os.environ["CLAUDE_CONFIG_DIR"])
        status = subprocess.run([sys.executable, ".framework/scripts/area.py", "status"],
                                cwd=self.inst, env=env, capture_output=True, text=True)
        self.assertEqual(status.returncode, 0, status.stdout + status.stderr)
        self.assertNotIn("pending", status.stdout)
        self.assertIn("health", status.stdout)
        # The command the run prints, against a throwaway config folder.
        script, target = re.search(r'python "([^"]+)" --instance "([^"]+)" --session-capture',
                                   out).groups()
        command = [sys.executable, script, "--instance", target, "--session-capture"]
        first = subprocess.run(command, env=env, capture_output=True, text=True)
        self.assertEqual(first.returncode, 0, first.stdout)
        again = subprocess.run(command, env=env, capture_output=True, text=True)
        self.assertNotRegex(again.stdout, r"\[(obstructed|stale|absent|written|updated)")
        settings = pathlib.Path(env["CLAUDE_CONFIG_DIR"], "settings.json").read_text()
        self.assertIn("/Brain/.framework/scripts/session_capture.py", settings)

    @unittest.skipUnless(shutil.which("bash"), "bash needed")
    def test_the_validator_names_the_command_and_then_passes(self):
        def validate(script):
            r = subprocess.run(["bash", script], cwd=self.inst, env=ENV, capture_output=True,
                               text=True, encoding="utf-8")
            return r.returncode, r.stdout

        code, out = validate("scripts/validate-agent-surface.sh")
        self.assertEqual(code, 1)
        self.assertIn("python3 scripts/migrate_layout.py --apply", out)
        self.apply()
        code, out = validate(".framework/scripts/validate-agent-surface.sh")
        self.assertEqual(code, 0, out)

    def test_an_edited_note_refuses_until_allowed(self):
        put(self.inst, "vault/projects/demo/demo.md", "TOKEN-demo edited [[vault/map]]\n")
        self.assertIn("uncommitted: vault/projects/demo/demo.md", self.refused())
        self.apply("--allow-dirty")
        self.assertEqual(self.read("projects/demo/demo.md"), "TOKEN-demo edited [[map]]\n")

    def test_without_git_it_moves_and_says_there_is_no_way_back(self):
        shutil.rmtree(self.inst / ".git", onerror=lambda f, p, e: (os.chmod(p, stat.S_IWRITE), f(p)))
        self.assertIn("no way back", self.apply())
        self.assertTrue((self.inst / "me" / "MY-PROFILE.md").is_file())

    def test_read_only_files_move_too(self):
        for rel in ("vault/projects/demo/demo.md", "scripts/area.py", ".gitignore"):
            os.chmod(self.inst / rel, stat.S_IREAD)
        self.apply()
        for rel in ("projects/demo/demo.md", ".framework/scripts/area.py", ".gitignore"):
            self.assertFalse(os.stat(self.inst / rel).st_mode & stat.S_IWRITE, rel)
            os.chmod(self.inst / rel, stat.S_IREAD | stat.S_IWRITE)


class Refused(Instance):
    def test_a_name_used_twice_stops_whatever_its_case(self):
        for rel in ("projects/mine.md", "Me/mine.md", "templates/mine.md", "vault/templates/x.md",
                    ".obsidian/app.json", "vault/AGENTS.md", "vault/.git/HEAD",
                    "vault/.framework/x", "vault/BRAINIA-VERSION"):
            with self.subTest(rel):
                top = self.inst / rel.split("/")[0]
                existed = top.exists()
                path = put(self.inst, rel, "other\n")
                self.refused()
                path.unlink()
                if not existed:
                    shutil.rmtree(top)
                elif rel.startswith("vault/"):
                    with contextlib.suppress(OSError):
                        path.parent.rmdir()

    def test_notes_sitting_in_the_packs_folder_stop_it(self):
        put(self.inst, "areas/health/log.md", "written in the wrong place\n")
        self.assertIn("areas/ holds more than area packs", self.refused())

    def test_a_note_at_the_top_of_the_packs_folder_stops_it(self):
        put(self.inst, "areas/ideas.md", "# mine\n")
        self.assertIn("areas/ holds more than area packs (ideas.md)", self.refused())

    def test_a_pending_areas_migration_comes_first(self):
        put(self.inst, "vault/fronts/health/x.md", "x\n")
        self.assertIn("python3 scripts/migrate_areas.py --apply", self.refused())

    def test_a_guard_registered_some_other_way_stops_it(self):
        put(self.inst, ".claude/settings.local.json", json.dumps({"hooks": {"PreToolUse": [
            {"matcher": "Edit", "hooks": [{"type": "command",
                                           "command": "python %X%/hooks/guard-vault-writes.py"}]}]}}))
        self.assertIn("cannot re-point", self.refused())

    def test_an_ignored_vault_stops_it(self):
        put(self.inst, ".gitignore", self.read(".gitignore") + "vault/\n")
        self.assertIn("ignores the whole vault", self.refused())

    def test_an_older_framework_must_be_updated_first(self):
        put(self.inst, "hooks/guard-vault-writes.py", "# the 7.0 guard\n")
        self.assertIn("brainia-update.sh --force", self.refused())

    def test_a_light_folder_and_the_clone_are_left_alone(self):
        light = self.base / "light"
        put(light, "vault/map.md", MAP)
        code, out = run(light, "--apply")
        self.assertEqual(code, 1)
        self.assertIn("light", out)
        self.assertEqual(list(files(light)), ["vault/map.md"])
        self.assertFalse(layout.pending(light))
        code, out = run(BRAINIA, "--apply")
        self.assertEqual((code, "clone" in out), (1, True), out)

    def _junction(self, link, target):
        try:
            if os.name == "nt":
                import _winapi
                _winapi.CreateJunction(str(target), str(link))
            else:
                os.symlink(target, link, target_is_directory=True)
        except OSError:
            self.skipTest("no links here")

    def test_a_vault_that_is_a_link_is_not_emptied(self):
        elsewhere = self.base / "cloud"
        os.rename(self.inst / "vault", elsewhere)
        self._junction(self.inst / "vault", elsewhere)
        before = files(elsewhere)
        code, out = run(self.inst, "--apply")
        self.assertEqual(code, 1, out)
        self.assertEqual(files(elsewhere), before)

    def test_a_framework_folder_that_is_a_link_stops_it(self):
        elsewhere = self.base / "docs-elsewhere"
        os.rename(self.inst / "docs", elsewhere)
        self._junction(self.inst / "docs", elsewhere)
        before = files(elsewhere)
        code, out = run(self.inst, "--apply")
        self.assertEqual(code, 1, out)
        self.assertEqual(files(elsewhere), before)

    def test_a_link_into_the_vault_from_inside_it_stops_it_and_one_outside_moves(self):
        self._junction(self.inst / "vault" / "cross" / "mine", self.inst / "vault" / "me")
        self.assertIn("would lead elsewhere", run(self.inst, "--apply")[1])
        os.rmdir(self.inst / "vault" / "cross" / "mine") if os.name == "nt" \
            else os.unlink(self.inst / "vault" / "cross" / "mine")
        outside = self.base / "outside"
        put(outside, "keep.md", "TOKEN-outside\n")
        self._junction(self.inst / "vault" / "cross" / "out", outside)
        self.apply()
        self.assertEqual(self.read("cross/out/keep.md"), "TOKEN-outside\n")
        self.assertEqual(list(files(outside)), ["keep.md"])


class Reviewed(Instance):
    """What two reviews of 8.0.0 broke, one test a finding."""

    def test_a_folder_in_other_capitals_survives_a_stop_at_the_last_step(self):
        real = os.replace

        def die(source, destination):
            if pathlib.Path(source) == self.inst / "BRAINIA-VERSION":
                raise Kill
            return real(source, destination)

        with mock.patch.object(os, "replace", die), self.assertRaises(Kill):
            run(self.inst, "--apply")
        self.apply()
        self.assertEqual(self.read("Scripts/area.py"), "# TOKEN-own-area\n")
        self.assertEqual(self.read("Hooks/test_area.py"), "# TOKEN-own-hook\n")
        self.assertEqual((self.inst / ".framework" / "scripts" / "area.py").read_bytes(),
                         (BRAINIA / "scripts" / "area.py").read_bytes())

    def test_a_root_file_that_is_a_framework_name_in_other_capitals_is_the_persons(self):
        (self.inst / "TO-DO.md").unlink()  # theirs took its place
        put(self.inst, "to-do.md", "TOKEN-own-todo\n")
        self.apply()
        self.assertEqual(self.read("to-do.md"), "TOKEN-own-todo\n")

    def ignored(self, rel):
        put(self.inst, rel, "new\n")
        return rel in git_ignored(self.inst)

    def test_ignore_rules_hold_for_files_that_do_not_exist_yet(self):
        rules = (self.inst / ".gitignore").read_bytes()
        put(self.inst, ".gitignore", rules + b"**/vault/private/\nvault/**/*.key\n"
                                             b"vault/me/*.secret\n!vault/me/open.secret\n")
        put(self.inst, "vault/private/old.md", "old\n")
        git(self.inst, "add", "-A")
        git(self.inst, "commit", "-qm", "rules")
        self.apply()
        for rel in ("private/old.md", "private/new.md", "me/a.key", "brand-new/b.key",
                    "me/a.secret"):
            self.assertTrue(self.ignored(rel), rel)
        self.assertFalse(self.ignored("me/open.secret"))

    def test_a_rule_that_cannot_keep_its_meaning_stops_it(self):
        # "*/drafts/" reaches one folder deeper once the notes are at the root.
        for rule in (b"vault/**\n", b"v*/\n", b"*/drafts/\n"):
            put(self.inst, ".gitignore", (self.template / "Brain" / ".gitignore").read_bytes() + rule)
            self.assertIn(".gitignore", self.refused("--allow-dirty"), rule)

    def test_a_rule_of_a_repository_above_holds_for_later_files(self):
        shutil.rmtree(self.inst / ".git", onerror=lambda f, p, e: (os.chmod(p, stat.S_IWRITE), f(p)))
        put(self.base, ".gitignore", "Brain/vault/private/\n")
        git(self.base, "init", "-q")
        git(self.base, "config", "core.autocrlf", "false")
        git(self.base, "add", "-A")
        git(self.base, "commit", "-qm", "all")
        self.apply()
        self.assertTrue(self.ignored("private/later.md"))

    def test_a_later_rule_above_or_machine_wide_still_overrides_a_negation(self):
        rules = "!{0}vault/projects/**\n*.secret.md\n"
        everyone = put(self.base, "everyone", rules.format(""))
        git(self.inst, "config", "core.excludesFile", everyone.as_posix())
        self.exposes_nothing("projects/x.secret.md")
        git(self.inst, "config", "--unset", "core.excludesFile")
        remove_tree(self.inst)
        shutil.copytree(self.template / "Brain", self.inst)
        remove_tree(self.inst / ".git")
        put(self.base, ".gitignore", rules.format("Brain/"))
        git(self.base, "init", "-q")
        git(self.base, "config", "core.autocrlf", "false")
        git(self.base, "add", "-A")
        git(self.base, "commit", "-qm", "all")
        self.exposes_nothing("projects/x.secret.md")

    def exposes_nothing(self, rel):
        """A new file at rel is ignored after the move, or the run stops at planning."""
        code, out = run(self.inst, "--apply", "--allow-dirty")
        if code:
            self.assertIn("cannot keep their meaning", out)
            self.assertTrue((self.inst / "vault").is_dir())
        else:
            put(self.inst, rel, "new\n")
            r = subprocess.run(["git", "check-ignore", "-q", rel], cwd=self.inst, env=ENV)
            self.assertEqual(r.returncode, 0, f"{rel} came into view\n{out}")

    def test_a_staging_that_git_refuses_stops_it_and_a_rerun_stages(self):
        put(self.inst, "vault/inbox/force.md", "TOKEN-force\n")
        git(self.inst, "add", "-f", "vault/inbox/force.md")
        self.commit_and_clone(b"vault/inbox/force.md\n")
        lock = put(self.inst, ".git/index.lock", "")
        code, out = run(self.inst, "--apply")
        self.assertEqual(code, 1, out)
        self.assertIn("could not stage", out)
        self.assertTrue((self.inst / layout.MARKER).is_file())
        lock.unlink()
        self.apply()
        tracked = git(self.inst, "ls-files").decode().splitlines()
        self.assertIn("inbox/force.md", tracked)
        self.assertNotIn("vault/inbox/force.md", tracked)

    def commit_and_clone(self, rules):
        """A second clone of the instance as committed, with these rules added."""
        put(self.inst, ".gitignore", (self.inst / ".gitignore").read_bytes() + rules)
        git(self.inst, "add", "-A")
        git(self.inst, "commit", "-qm", "rules")
        other = self.base / "other"
        git(self.base, "-c", "core.autocrlf=false", "clone", "-q", str(self.inst), str(other))
        git(other, "config", "core.autocrlf", "false")
        return other

    def test_a_tracked_file_that_a_rule_ignores_stays_tracked(self):
        put(self.inst, "vault/inbox/trip.log", "TOKEN-trip\n")
        put(self.inst, "vault/inbox/force.md", "TOKEN-force\n")
        git(self.inst, "add", "-f", "vault/inbox/trip.log", "vault/inbox/force.md")
        other = self.commit_and_clone(b"*.log\nvault/inbox/force.md\n")
        code, out = run(self.inst)
        self.assertIn("tracked though an ignore rule matches them", out)
        self.assertIn("vault/inbox/force.md", out)
        self.apply()
        git(self.inst, "add", "-A", ".")  # the printed next step
        git(self.inst, "commit", "-qm", "move")
        git(other, "pull", "-q")
        for rel in ("inbox/trip.log", "inbox/force.md"):
            self.assertTrue((other / rel).is_file(), rel)

    def test_a_later_rule_still_overrides_an_earlier_negation(self):
        self.commit_and_clone(b"!vault/projects/**\n*.secret.md\n!vault/me/*\n*secret*\n")
        self.apply()
        for rel in ("projects/demo/a.secret.md", "projects/new/b.secret.md", "me/secret.txt"):
            self.assertTrue(self.ignored(rel), rel)
        self.assertFalse(self.ignored("me/plain.md"))

    def test_an_inbox_that_keeps_only_its_marker_moves(self):
        self.commit_and_clone(b"vault/inbox/*\n!.gitkeep\n")
        self.apply("--allow-dirty")
        self.assertTrue(self.ignored("inbox/later.md"))
        self.assertFalse(self.ignored("inbox/.gitkeep"))

    def test_an_ignored_note_to_rewrite_is_not_answered_with_commit(self):
        put(self.inst, ".gitignore", (self.inst / ".gitignore").read_bytes() + b"vault/cross/own.md\n")
        git(self.inst, "commit", "-qam", "rule")
        put(self.inst, "vault/cross/own.md", "see vault/me/MY-PROFILE.md\n")
        out = self.refused()
        self.assertIn("ignored by git: vault/cross/own.md", out)
        self.assertIn("a plain commit will not take them", out)

    def test_inside_a_parent_repository_there_is_a_way_back(self):
        shutil.rmtree(self.inst / ".git", onerror=lambda f, p, e: (os.chmod(p, stat.S_IWRITE), f(p)))
        put(self.inst, "vault/inbox/trip.log", "TOKEN-trip\n")
        put(self.base, ".gitignore", "*.log\n")
        git(self.base, "init", "-q")
        git(self.base, "config", "core.autocrlf", "false")
        git(self.base, "add", "-A")
        git(self.base, "add", "-f", "Brain/vault/inbox/trip.log")
        git(self.base, "commit", "-qm", "all")
        self.assertNotIn("no way back", self.apply())
        git(self.inst, "add", "-A", ".")
        self.assertIn("Brain/inbox/trip.log", git(self.base, "ls-files").decode())

    def stops_before_anything(self, *args):
        before = files(self.inst)
        dry, said = run(self.inst)
        self.assertEqual((dry, files(self.inst)), (1, before), said)
        out = self.refused(*args)
        self.assertNotIn("stopped part way", out)
        return out

    def test_a_second_templates_folder_stops_it_at_planning(self):
        put(self.inst, "vault/06-templates/entity-template.md", "mine, and different\n")
        out = self.stops_before_anything()
        self.assertIn("differ", out)
        (self.inst / "vault" / "06-templates" / "entity-template.md").unlink()
        put(self.inst, "vault/06-templates/only-mine.md", "mine\n")
        self.assertIn("only-mine.md", self.stops_before_anything())

    @unittest.skipUnless(os.name == "nt", "only Windows refuses to move an open file")
    def test_an_open_file_stops_it_at_planning(self):
        with open(self.inst / "06-templates" / "todo-template.md", "rb"):
            self.assertIn("todo-template.md (another program holds it open)",
                          self.stops_before_anything())
        self.apply()

    @unittest.skipIf(os.name == "nt" or not hasattr(os, "geteuid") or os.geteuid() == 0,
                     "needs POSIX permissions that bind")
    def test_a_read_only_folder_stops_it_at_planning(self):
        folder = self.inst / "vault" / "projects" / "demo"
        os.chmod(folder, 0o500)
        self.addCleanup(lambda: folder.is_dir() and os.chmod(folder, 0o700))
        self.assertIn("read-only", self.stops_before_anything())

    def test_a_link_anywhere_that_would_dangle_stops_it(self):
        (self.inst / "tools2").mkdir()
        self._junction(self.inst / "tools2" / "notes", self.inst / "vault" / "projects")
        self.assertIn("tools2/notes", self.stops_before_anything())
        self._unlink(self.inst / "tools2" / "notes")
        self._junction(self.inst / "vault" / "fwdocs", self.inst / "docs")
        self.assertIn("vault/fwdocs", self.stops_before_anything())

    def test_a_link_beside_the_instance_into_the_vault_is_listed(self):
        self._junction(self.base / "shortcut", self.inst / "vault" / "projects")
        self.assertIn("a link into vault/", self.apply())

    _junction = Refused._junction

    def _unlink(self, link):
        (os.rmdir if os.name == "nt" else os.unlink)(link)

    def test_a_hidden_folder_in_both_places_is_compared_and_neither_is_touched(self):
        put(self.inst, ".obsidian/app.json", '{"a": 1}\n')
        put(self.inst, ".obsidian/root-only.json", "{}\n")
        out = self.stops_before_anything()
        for said in ("vault/.obsidian and .obsidian at the root",
                     "only in .obsidian: root-only.json", "different in both: app.json"):
            self.assertIn(said, out)

    def test_every_file_naming_the_old_places_is_listed_and_none_is_edited(self):
        outside = {"Code/demo/CLAUDE.local.md": "notes live in vault\\projects\\demo\n",
                   "Code/demo/sub/deep/CLAUDE.md": "see <instance-folder>/vault for them\n",
                   "Other/AGENTS.md": "".join(f"line {i} Brain/vault/x\n" for i in range(60))}
        for rel, text in outside.items():
            put(self.base, rel, text)
        inside = {".cursorrules": "write to vault/me\n", ".gemini/settings.md": "vault/\n",
                  ".github/workflows/x.yml": "path: vault/map.md\n",
                  "tools/check.py": "ROOT = 'vault/'\n"}
        for rel, text in inside.items():
            put(self.inst, rel, text)
        put(self.inst, "vault/me/paths.md", "Read `docs/commands.md` first.\n")
        out = self.apply()
        listed = dict.fromkeys(("outside", "still-naming"), "")
        for name in listed:
            path = re.search(rf"All of them: (\S.*brainia-{name}\.txt)", out)
            listed[name] = pathlib.Path(path.group(1)).read_text(encoding="utf-8") if path else out
        for rel in outside:
            self.assertIn(os.path.normpath(rel), os.path.normpath(listed["outside"]), rel)
        self.assertIn("line 59 ", listed["outside"])
        for rel in list(inside) + ["vault/me/paths.md"]:
            self.assertIn(rel, listed["still-naming"], rel)
        for rel, text in outside.items():
            self.assertEqual((self.base / rel).read_text(encoding="utf-8"), text)
        for rel, text in inside.items():
            self.assertEqual(self.read(rel), text)

    def test_code_and_another_repositorys_vault_are_not_rewritten(self):
        put(self.base, "Code/app/README.md", "x\n")
        text = ("Run:\n\n    cp vault/me/MY-PROFILE.md backup/\n\n- item\n\n    in vault/me/ too\n\n"
                "In the Code/app repo, the folder vault/projects/ holds fixtures.\n"
                "That repository keeps vault/projects/ too.\n")
        put(self.inst, "vault/cross/code.md", text)
        self.apply("--allow-dirty")
        self.assertEqual(self.read("cross/code.md"), text.replace("in vault/me/ too", "in me/ too"))

    def test_a_damaged_journal_is_refused_with_a_message(self):
        good = {"version": 2, "phase": "lift", "copies": [], "keep": [], "settings": [],
                "files": [], "ignore": [], "exclude": [], "notes": [], "mentions": [],
                "framework": [], "lift": [], "rewrites": {}}
        broken = [{k: v for k, v in good.items() if k != "rewrites"},
                  {k: v for k, v in good.items() if k != "files"},
                  dict(good, lift=[["vault/a"]]), dict(good, copies=["../outside"]), [1]]
        for journal in broken:
            put(self.inst, layout.MARKER, json.dumps(journal))
            for args in ((), ("--apply",)):
                code, out = run(self.inst, *args)
                self.assertEqual(code, 1, out)
                self.assertIn("cannot be read", out)


class Interrupted(Instance):
    MUTATIONS = ("rename", "replace", "unlink", "rmdir", "mkdir")

    def killed_at(self, number):
        """Run --apply on the instance and die at its number-th change to the disk; returns
        False when the run has fewer changes than that."""
        count = [0]

        def wrap(real):
            def call(*args, **kwargs):
                count[0] += 1
                if count[0] >= number:  # dead from here on: no clean-up runs either
                    raise Kill
                return real(*args, **kwargs)
            return call

        patches = [mock.patch.object(os, n, wrap(getattr(os, n))) for n in self.MUTATIONS]
        for p in patches:
            p.start()
        try:
            run(self.inst, "--apply")
        except Kill:
            return True
        finally:
            for p in patches:
                p.stop()
        return False

    def check_midway(self, number):
        have = {rel: data for rel, data in files(self.inst).items()
                if not rel.endswith(migrate_layout.TEMP)}
        for token in re.findall(r"TOKEN-[\w-]+", "".join(NOTES.values())):
            holders = [r for r, d in have.items() if token.encode() in d
                       and not r.startswith("hooks/") and "/hooks/" not in r
                       and r != layout.MARKER]
            self.assertEqual(len(holders), 1, f"kill {number}: {token} in {holders}")
            if token not in ("TOKEN-pack", "TOKEN-kept"):
                self.assertFalse(holders[0].startswith(".framework/"), f"kill {number}: {holders}")
        settings = json.loads(have[".claude/settings.json"].decode("utf-8"))
        for command in migrate_layout._commands(settings):
            for named in re.findall(r'\$CLAUDE_PROJECT_DIR/([^"]+)', command):
                self.assertIn(named, have, f"kill {number}: a registered hook is missing")
        if layout.MARKER in have:
            self.assertTrue(layout.pending(self.inst))

    def copies(self):
        return [p for p in ("scripts/migrate_layout.py", ".framework/scripts/migrate_layout.py")
                if (self.inst / p).is_file()]

    def from_disk(self, script, *args):
        """The run as a person resumes it: that copy of the script, its own imports."""
        r = subprocess.run([sys.executable, script, *args], cwd=self.inst, capture_output=True,
                           env=dict(ENV, CLAUDE_CONFIG_DIR=os.environ["CLAUDE_CONFIG_DIR"]),
                           text=True, encoding="utf-8", errors="replace")
        self.assertEqual(r.returncode, 0, f"{script}: {r.stdout}{r.stderr}")

    def finish(self):
        """Run again, from whichever copy of the script the messages would name."""
        code, out = run(self.inst, "--apply")
        self.assertEqual(code, 0, out)

    def test_killed_between_every_two_changes_it_loses_nothing_and_finishes(self):
        pristine = self.base / "pristine"
        shutil.copytree(self.inst, pristine)
        self.apply()
        want = {r: d for r, d in files(self.inst).items()}
        number, seen = 0, None
        # BRAINIA_SWEEP_FROM_DISK=1 finishes every stop from each copy of the script on disk,
        # which takes the better part of an hour; without it each set of copies is loaded once.
        whole = os.environ.get("BRAINIA_SWEEP_FROM_DISK")
        while True:
            number += 1
            remove_tree(self.inst)
            shutil.copytree(pristine, self.inst)
            if not self.killed_at(number):
                break
            self.check_midway(number)
            started = layout.MARKER in files(self.inst)
            if started:
                command = layout.command(self.inst, "migrate_layout.py")
                self.assertTrue((self.inst / command.split()[1]).is_file(), f"kill {number}")
            scripts = sorted(r for r in files(self.inst) if r.endswith(".py")
                             and r.rpartition("/")[0] in ("scripts", ".framework/scripts"))
            if started and not whole and scripts != seen:
                seen = scripts
                for script in self.copies():
                    self.from_disk(script)  # a dry run: it loads and reads the journal
            resumes = [None]
            if whole and self.copies():
                half = self.base / "half"
                if half.exists():
                    remove_tree(half)
                shutil.copytree(self.inst, half)
                resumes = self.copies()
            for script in resumes:
                if script != resumes[0]:
                    remove_tree(self.inst)
                    shutil.copytree(half, self.inst)
                if script:
                    self.from_disk(script, "--apply")
                else:
                    self.finish()
                got = {r: d for r, d in files(self.inst).items()
                       if not r.endswith(migrate_layout.TEMP)}
                self.assertEqual(sorted(got), sorted(want), f"kill {number} {script}")
                self.assertEqual([r for r in got if got[r] != want[r]], [], f"kill {number} {script}")
        self.assertGreater(number, 40)

    def half(self):
        """Stop a run just before the first note leaves vault/."""
        real = migrate_layout._lift

        def die(*args):
            raise Kill

        with mock.patch.object(migrate_layout, "_lift", die), self.assertRaises(Kill):
            run(self.inst, "--apply")
        self.assertIs(migrate_layout._lift, real)

    def test_the_command_the_messages_name_finishes_from_disk(self):
        self.half()
        command = layout.command(self.inst, "migrate_layout.py", "--apply").split()
        r = subprocess.run([sys.executable] + command[1:], cwd=self.inst,
                           env=dict(ENV, CLAUDE_CONFIG_DIR=os.environ["CLAUDE_CONFIG_DIR"]),
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(layout.pending(self.inst))
        self.assertFalse((self.inst / "vault").exists())

    def test_session_capture_does_nothing_half_way_and_brings_no_vault_back(self):
        config = pathlib.Path(os.environ["CLAUDE_CONFIG_DIR"])
        work = self.base / "Code" / "demo"
        work.mkdir(parents=True)
        put(config, "projects/p/s1.jsonl", json.dumps({
            "type": "user", "cwd": str(work), "sessionId": "abcdef123456",
            "timestamp": "2026-12-20T10:00:00Z",
            "message": {"role": "user", "content": "hello"}}) + "\n")
        self.half()
        before = files(self.base)
        stats = session_capture.run(self.inst, self.base, config)
        self.assertEqual((stats["archived"], files(self.base)), (0, before))
        self.finish()
        stats = session_capture.run(self.inst, self.base, config)
        self.assertEqual(stats["archived"], 1)
        self.assertTrue((self.inst / "projects" / "demo" / "activity.md").is_file())
        self.assertFalse((self.inst / "vault").exists())
        self.assertTrue((self.inst / ".framework" / "tmp" / "session-capture.json").is_file())

    def test_a_note_written_into_vault_half_way_is_lifted_too(self):
        self.half()
        put(self.inst, "vault/cross/new.md", "written while stopped\n")
        put(self.inst, "vault/brand-new/x.md", "also\n")
        self.finish()
        self.assertEqual(self.read("cross/new.md"), "written while stopped\n")
        self.assertEqual(self.read("brand-new/x.md"), "also\n")

    def test_two_copies_of_one_note_stop_the_resume_and_both_stay(self):
        real = os.rename

        def once(source, destination):
            real(source, destination)
            if pathlib.Path(destination) == self.inst / "projects":
                raise Kill

        with mock.patch.object(os, "rename", once), self.assertRaises(Kill):
            run(self.inst, "--apply")
        put(self.inst, "vault/projects/demo/demo.md", "a second copy\n")
        code, out = run(self.inst, "--apply")
        self.assertEqual(code, 1, out)
        self.assertIn("both exist and differ", out)
        self.assertEqual(self.read("vault/projects/demo/demo.md"), "a second copy\n")
        self.assertIn("TOKEN-demo", self.read("projects/demo/demo.md"))

    def test_a_locked_file_stops_it_and_a_rerun_finishes(self):
        real = os.rename

        def locked(source, destination):
            if pathlib.Path(source) == self.inst / "vault" / "projects":
                raise PermissionError(13, "in use", str(source))
            return real(source, destination)

        with mock.patch.object(os, "rename", locked):
            code, out = run(self.inst, "--apply")
        self.assertEqual(code, 1)
        self.assertIn("Nothing is lost", out)
        self.assertIn("migrate_layout.py --apply", out)
        self.finish()
        self.assertIn("TOKEN-demo", self.read("projects/demo/demo.md"))

    def test_a_guard_run_from_elsewhere_keeps_its_file(self):
        shutil.rmtree(self.inst / "vault" / "Hooks")  # the kept file would share its name
        config = pathlib.Path(os.environ["CLAUDE_CONFIG_DIR"])
        put(config, "settings.json", json.dumps({"hooks": {"PreToolUse": [{"hooks": [{
            "type": "command",
            "command": f'python "{self.inst.as_posix()}/hooks/guard-vault-writes.py"'}]}]}}))
        out = self.apply()
        self.assertTrue((self.inst / "hooks" / "guard-vault-writes.py").is_file())
        kept = subprocess.run(
            [sys.executable, str(self.inst / "hooks" / "guard-vault-writes.py")], env=ENV,
            input=json.dumps({"tool_name": "Write", "cwd": str(self.inst),
                              "tool_input": {"file_path": "projects/x.md"}}),
            capture_output=True, text=True)
        self.assertEqual((kept.returncode, kept.stdout), (0, ""), "the kept guard still works")
        self.assertIn("runs hooks/guard-vault-writes.py by its full path", out)


if __name__ == "__main__":
    unittest.main()
