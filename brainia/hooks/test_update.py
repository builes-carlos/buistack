"""brainia-update.sh against a two-commit upstream: an instance made at 5.5.0, an upstream
that then adds files (a framework file, starters). Run: python -m unittest discover -s hooks
(from brainia/). Needs git and bash; skipped without them. Everything lives in a temp folder
and the instance's remote is a local path, so nothing touches the network or a real home.
"""
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

BRAINIA = pathlib.Path(__file__).resolve().parent.parent
NEW_STARTERS = ("vault/entities.md", "06-templates/process-template.md",
                "06-templates/entity-template.md")


def git(cwd, *args):
    return subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *args], cwd=cwd,
                          check=True, capture_output=True, text=True).stdout


def copy_tree(dst):
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", ".git", "areas/.activated.json")
    shutil.copytree(BRAINIA, dst, ignore=ignore)


@unittest.skipUnless(shutil.which("git") and shutil.which("bash"), "git and bash needed")
class Fixture:
    old_script = True  # the 5.5.0 script: it reads its own file list, not upstream's

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = pathlib.Path(tmp.name).resolve()
        up = self.base / "upstream"
        (up / "brainia").parent.mkdir(parents=True)
        git(self.base, "init", "-q", "-b", "main", "upstream")
        # Commit 1: the 5.5.0 release, as an old script and an old file list knew it.
        copy_tree(up / "brainia")
        script = up / "brainia" / "brainia-update.sh"
        text = script.read_text()
        text = re.sub(r"^STARTER_FILES=\(.*?^\)\n", "", text, flags=re.S | re.M)
        text = text.replace('  "LIGHT.md"\n', "")
        if self.old_script:
            text = text.replace("  load_upstream_lists\n", "")
            text = re.sub(r"  # Starters: only when absent here.*?\n  done\n|"
                          r"  # Starters: only when absent here.*?\n  fi\n  done\n", "", text, flags=re.S)
        script.write_text(text)
        (up / "brainia" / "BRAINIA-VERSION").write_text("5.5.0\n")
        for gone in ("LIGHT.md", "vault/entities.md", *[n for n in NEW_STARTERS if n.startswith("06")]):
            (up / "brainia" / gone).unlink(missing_ok=True)
        git(up, "add", "-A"); git(up, "commit", "-qm", "5.5.0")
        self.inst = self.base / "instance"
        shutil.copytree(up / "brainia", self.inst, ignore=shutil.ignore_patterns(".git"))
        git(self.inst, "init", "-q"); git(self.inst, "add", "-A"); git(self.inst, "commit", "-qm", "inst")
        # Commit 2: the current tree.
        shutil.rmtree(up / "brainia"); copy_tree(up / "brainia")
        git(up, "add", "-A"); git(up, "commit", "-qm", "current")
        (self.inst / ".brainia-update.local").write_text(
            f'BRAINIA_REMOTE_URL="{up}"\nBRAINIA_REMOTE_PATH_PREFIX="brainia/"\n')
        self.env = dict(os.environ, HOME=str(self.base / "home"))
        (self.base / "home").mkdir()

    def update(self, *args):
        return subprocess.run(["bash", "brainia-update.sh", *args], cwd=self.inst, env=self.env,
                              capture_output=True, text=True)

    def prepare_user_files(self):
        mine = self.inst / "vault" / "map.md"
        mine.write_text("my rows\n")
        (self.inst / "vault" / "projects").mkdir(exist_ok=True)
        note = self.inst / "vault" / "projects" / "note.md"
        note.write_text("mine\n")
        existing = self.inst / "06-templates" / "people-profile-template.md"
        existing.write_text("my edited template\n")
        return {mine: b"my rows\n", note: b"mine\n", existing: b"my edited template\n"}

    def assert_delivered_and_untouched(self, before):
        self.assertTrue((self.inst / "LIGHT.md").is_file(), "LIGHT.md not delivered")
        for f in NEW_STARTERS:
            self.assertTrue((self.inst / f).is_file(), f)
        self.assertEqual((self.inst / "BRAINIA-VERSION").read_text().strip(),
                         (BRAINIA / "BRAINIA-VERSION").read_text().strip())
        for p, data in before.items():
            self.assertEqual(p.read_bytes(), data, f"{p} was touched")


class UpdateWithTheOldScript(Fixture, unittest.TestCase):
    def test_an_old_script_needs_a_second_run_for_the_new_files(self):
        before = self.prepare_user_files()
        r = self.update("--force")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # The script that ran was the old one, so it only knew its own list; it replaced
        # itself, and the next run reads upstream's.
        self.assertFalse((self.inst / "LIGHT.md").exists())
        self.assertIn("load_upstream_lists", (self.inst / "brainia-update.sh").read_text())
        r = self.update("--force")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assert_delivered_and_untouched(before)
        self.assertIn("up to date", self.update("--check").stdout)

    def test_a_starter_the_user_edited_is_not_overwritten(self):
        self.update("--force")
        starter = self.inst / "vault" / "entities.md"
        starter.write_text("my index\n")
        self.update("--force")
        self.assertEqual(starter.read_text(), "my index\n")


class UpdateWithTheNewScript(Fixture, unittest.TestCase):
    old_script = False

    def test_one_run_delivers_the_new_files_and_touches_no_user_content(self):
        before = self.prepare_user_files()
        check = self.update("--check")
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
        self.assertIn("LIGHT.md", check.stdout)
        self.assertIn("vault/entities.md", check.stdout)
        self.assertFalse((self.inst / "LIGHT.md").exists(), "--check wrote something")
        r = self.update("--force")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assert_delivered_and_untouched(before)
        self.assertIn("up to date", self.update("--check").stdout)

    def test_a_file_added_upstream_after_the_instance_script_was_made_arrives_in_one_run(self):
        up = self.base / "upstream" / "brainia"
        script = up / "brainia-update.sh"
        script.write_text(script.read_text().replace('  "LIGHT.md"\n', '  "LIGHT.md"\n  "ADDED-LATER.md"\n', 1))
        (up / "ADDED-LATER.md").write_text("later\n")
        git(self.base / "upstream", "add", "-A"); git(self.base / "upstream", "commit", "-qm", "3")
        r = self.update("--force")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((self.inst / "ADDED-LATER.md").is_file())


class RetiredFiles(Fixture, unittest.TestCase):
    """A file an earlier release shipped and a later one dropped: removed when the person
    never edited it, reported and kept when they did."""
    old_script = False
    GONE = ".claude/skills/daily-brief/SKILL.md"
    KEPT = ".claude/agents/worker-analyst.md"
    MINE = "vault/me/notes.md"

    def setUp(self):
        super().setUp()
        up = self.base / "upstream"
        # The instance carries both files as shipped by an earlier upstream commit.
        for rel in (self.GONE, self.KEPT):
            for root in (up / "brainia", self.inst):
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                (root / rel).write_text("shipped " + rel + "\n")
        git(up, "add", "-A"); git(up, "commit", "-qm", "ships the files")
        for rel in (self.GONE, self.KEPT):
            (up / "brainia" / rel).unlink()
        git(up, "add", "-A"); git(up, "commit", "-qm", "retires them")
        (self.inst / self.KEPT).write_text("my own edit\n")
        (self.inst / self.MINE).parent.mkdir(parents=True, exist_ok=True)
        (self.inst / self.MINE).write_text("mine\n")

    def test_check_lists_and_writes_nothing(self):
        r = self.update("--check")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(self.GONE, r.stdout)
        self.assertTrue((self.inst / self.GONE).exists())

    def test_force_removes_the_unedited_and_keeps_the_edited(self):
        r = self.update("--force")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse((self.inst / self.GONE).exists())
        self.assertFalse((self.inst / self.GONE).parent.exists(), "empty folder left behind")
        self.assertEqual((self.inst / self.KEPT).read_text(), "my own edit\n")
        self.assertIn(self.KEPT, r.stdout)
        self.assertEqual((self.inst / self.MINE).read_text(), "mine\n")


REPO = BRAINIA.parent
V560 = "efc5061"  # main when brainia was 5.6.0: its script has no RETIRED_FILES


def has_commit(rev):
    return subprocess.run(["git", "cat-file", "-e", rev + "^{commit}"], cwd=REPO,
                          capture_output=True).returncode == 0


@unittest.skipUnless(shutil.which("git") and shutil.which("bash") and has_commit(V560),
                     "git, bash and the 5.6.0 commit needed")
class FromFiveSixZero(unittest.TestCase):
    """An instance made at 5.6.0 updates to the current tree in two runs: the first is run by
    the 5.6.0 script, which does not know about retired files, the second by the new one."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = pathlib.Path(tmp.name).resolve()
        up = base / "upstream"
        up.mkdir()
        git(base, "init", "-q", "-b", "main", "upstream")
        self.inst = base / "instance"
        self.inst.mkdir()
        archive = subprocess.run(["git", "archive", V560, "brainia"], cwd=REPO, check=True,
                                 capture_output=True).stdout
        for dest in (up, base / "old"):
            dest.mkdir(exist_ok=True)
            subprocess.run(["tar", "-x", "-C", str(dest)], input=archive, check=True)
        git(up, "add", "-A"); git(up, "commit", "-qm", "5.6.0")
        shutil.copytree(base / "old" / "brainia", self.inst, dirs_exist_ok=True)
        git(self.inst, "init", "-q"); git(self.inst, "add", "-A"); git(self.inst, "commit", "-qm", "inst")
        shutil.rmtree(up / "brainia"); copy_tree(up / "brainia")
        git(up, "add", "-A"); git(up, "commit", "-qm", "current")
        (self.inst / ".brainia-update.local").write_text(
            f'BRAINIA_REMOTE_URL="{up}"\nBRAINIA_REMOTE_PATH_PREFIX="brainia/"\n')
        self.env = dict(os.environ, HOME=str(base / "home"))
        (base / "home").mkdir()
        self.retired = [".claude/agents/brief-people-updater.md", ".claude/skills/daily-brief/SKILL.md",
                        "docs/workers.md", "fronts/code/profiles/engineer.md",
                        "fronts/work/profiles/founder.md"]

    def update(self):
        return subprocess.run(["bash", "brainia-update.sh", "--force"], cwd=self.inst, env=self.env,
                              capture_output=True, text=True)

    def migrate(self):
        r = subprocess.run([sys.executable, "scripts/migrate_areas.py", "--apply"], cwd=self.inst,
                           env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def validate(self):
        """The layout migration, which the validator asks for next, then the validator."""
        r = subprocess.run([sys.executable, "scripts/migrate_layout.py", "--apply", "--allow-dirty"],
                           cwd=self.inst, env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return subprocess.run(["bash", ".framework/scripts/validate-agent-surface.sh"],
                              cwd=self.inst, capture_output=True, text=True)

    def test_second_run_ends_clean(self):
        for rel in self.retired:
            self.assertTrue((self.inst / rel).is_file(), rel + " missing from the 5.6.0 fixture")
        first = self.update()
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        second = self.update()
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        # The 5.6.0 vault has vault/fronts/: the updater leaves it and the migration moves it.
        for line in second.stdout.splitlines():
            if line.startswith("FAIL"):
                self.assertIn("pending migration to areas", line)
        self.migrate()
        self.assertNotIn("Packaging validation reported issues", second.stdout)
        for rel in self.retired:
            self.assertFalse((self.inst / rel).exists(), rel + " still present after the second run")
        self.assertEqual((self.inst / "BRAINIA-VERSION").read_text(),
                         (BRAINIA / "BRAINIA-VERSION").read_text())
        self.assertTrue((self.inst / ".claude/agents/people-updater.md").is_file())
        check = self.validate()
        self.assertEqual(check.returncode, 0, check.stdout)
        self.assertNotIn("warn:", check.stdout)

    def test_an_edited_retired_file_is_a_warning_naming_it_not_a_failure(self):
        self.assertEqual(self.update().returncode, 0)
        kept = self.inst / ".claude/skills/team-brief/SKILL.md"
        kept.parent.mkdir(parents=True, exist_ok=True)
        kept.write_text("---\nname: team-brief\ndescription: mine\narea: work\n---\nmy edit\n")
        r = self.update()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(kept.is_file())
        self.migrate()
        check = self.validate()
        self.assertEqual(check.returncode, 0, check.stdout)
        self.assertRegex(check.stdout, r"warn: .*\.claude/skills/team-brief/SKILL\.md")
        self.assertNotIn("FAIL", check.stdout)


class Refusals(Fixture, unittest.TestCase):
    old_script = False

    def test_a_newer_instance_is_not_downgraded(self):
        (self.inst / "BRAINIA-VERSION").write_text("99.0.0\n")
        for mode in ("--check", "--dry-run", "--force"):
            r = self.update(mode)
            self.assertEqual(r.returncode, 1, mode)
        self.assertEqual((self.inst / "BRAINIA-VERSION").read_text(), "99.0.0\n")

    def test_dry_run_writes_nothing_and_unknown_option_fails(self):
        r = self.update("--dry-run")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse((self.inst / "LIGHT.md").exists())
        self.assertEqual(self.update("--nope").returncode, 1)

    def test_force_leaves_a_backup_of_a_replaced_file(self):
        (self.inst / "AGENTS.md").write_text("edited\n")
        self.update("--force")
        self.assertTrue(list(self.inst.glob("AGENTS.md.backup-*")))
