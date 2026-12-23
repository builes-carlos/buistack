"""scripts/layout.py, the guard in each layout and an updater on a migrated instance. Run:
python -m unittest discover -s hooks   (from brainia/).
"""
import io
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest

BRAINIA = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BRAINIA / "scripts"))
import layout  # noqa: E402

UPDATER = (BRAINIA / "brainia-update.sh").read_text(encoding="utf-8")
ENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
           GIT_COMMITTER_EMAIL="t@t", PYTHONDONTWRITEBYTECODE="1")


def tracked():
    """The source paths: what git tracks here, or the updater's own lists in an instance."""
    r = subprocess.run(["git", "ls-files", "-z", "--", "."], cwd=BRAINIA, capture_output=True,
                       text=True)
    names = [f for f in r.stdout.split("\0") if f]
    return names or re.findall(r'^\s*"([^" ]+)"', UPDATER, re.M)


def put(root, rel, text=""):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


class Temp(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.base = pathlib.Path(tmp.name).resolve()
        self.root = self.base / "inst"
        self.root.mkdir()


class Map(unittest.TestCase):
    def test_every_source_file_has_one_installed_place_of_its_own(self):
        places = {}
        for source in tracked():
            places.setdefault(layout.installed_path(source).casefold(), []).append(source)
        self.assertEqual({k: v for k, v in places.items() if len(v) > 1}, {})

    def test_the_table(self):
        for source, installed in ((".claude/skills/x/SKILL.md", ".claude/skills/x/SKILL.md"),
                                  ("AGENTS.md", "AGENTS.md"), (".gitignore", ".gitignore"),
                                  ("vault/map.md", "map.md"),
                                  ("06-templates/a.md", "templates/a.md"),
                                  ("areas/code.md", ".framework/areas/code.md"),
                                  (".claude-plugin/plugin.json",
                                   ".framework/.claude-plugin/plugin.json")):
            self.assertEqual(layout.installed_path(source), installed)

    @unittest.skipUnless(shutil.which("bash"), "bash needed")
    def test_the_updater_places_every_file_where_the_installer_does(self):
        function = re.search(r"^installed_path\(\) \{.*?^\}$", UPDATER, re.M | re.S).group(0)
        script = function + '\nwhile IFS= read -r f; do installed_path "$f"; echo; done\n'
        names = tracked()
        r = subprocess.run(["bash", "-c", script], input="".join(n + "\n" for n in names).encode(),
                           capture_output=True, check=True)
        self.assertEqual(r.stdout.decode().splitlines(), [layout.installed_path(n) for n in names])


class Locate(Temp):
    def test_the_three_layouts(self):
        put(self.base, ".claude-plugin/marketplace.json",
            json.dumps({"plugins": [{"name": "b", "source": "./inst"}]}))
        put(self.root, "BRAINIA-VERSION", "8.0.0\n")
        put(self.root, "vault/map.md")
        source = layout.locate(self.root / "scripts" / "x.py")
        self.assertEqual((source.root, source.vault, source.installed),
                         (self.root, self.root / "vault", False))
        self.assertFalse(layout.pending(self.root), "the clone is not waiting for anything")
        (self.base / ".claude-plugin" / "marketplace.json").unlink()
        old = layout.locate(self.root / "scripts" / "x.py")
        self.assertEqual(old.vault, self.root / "vault")
        self.assertTrue(layout.pending(self.root))
        shutil.rmtree(self.root / "vault")
        (self.root / "BRAINIA-VERSION").unlink()
        put(self.root, ".framework/BRAINIA-VERSION", "8.0.0\n")
        put(self.root, "map.md")
        new = layout.locate(self.root / ".framework" / "scripts" / "x.py")
        self.assertEqual((new.root, new.framework, new.vault, new.templates),
                         (self.root, self.root / ".framework", self.root, self.root / "templates"))
        self.assertFalse(layout.pending(self.root))

    def test_a_light_folder_is_not_pending_and_keeps_its_vault(self):
        put(self.root, "vault/map.md")
        self.assertFalse(layout.pending(self.root))
        self.assertEqual(layout.of(self.root).vault, self.root / "vault")

    def test_a_command_is_built_from_where_the_script_is(self):
        put(self.root, ".framework/scripts/area.py")
        self.assertEqual(layout.command(self.root, "area.py", "status"),
                         "python3 .framework/scripts/area.py status")
        put(self.root, "scripts/area.py")
        self.assertEqual(layout.command(self.root, "area.py"), "python3 scripts/area.py")


class Guard(Temp):
    def install(self, framework=".framework"):
        self.fw = self.root / framework
        for rel in ("hooks/guard-vault-writes.py", "scripts/layout.py"):
            put(self.fw, rel, (BRAINIA / rel).read_text(encoding="utf-8"))
        put(self.fw, "BRAINIA-VERSION", "8.0.0\n")
        put(self.fw, "scripts/migrate_layout.py")

    def ask(self, rel):
        """'' when the write is allowed, else the reason."""
        payload = {"tool_name": "Write", "cwd": str(self.root),
                   "tool_input": {"file_path": str(rel)}}
        r = subprocess.run([sys.executable, str(self.fw / "hooks" / "guard-vault-writes.py")],
                           input=json.dumps(payload), capture_output=True, text=True, env=ENV)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout and json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"]

    def test_installed_the_notes_are_writable_and_the_framework_is_not(self):
        self.install()
        for rel in ("map.md", "projects/x/x.md", "templates/t.md", "new-folder/x.md", "tools/a.py",
                    "projects/x/CLAUDE.md", "areas/health/log.md"):
            self.assertEqual(self.ask(rel), "", rel)
        denied = [".framework/scripts/area.py", ".claude/settings.json", ".git/config",
                  ".obsidian/app.json", ".gitignore", "AGENTS.md", "claude.md", "GEMINI.md",
                  "CLAUDE.local.md", ".FRAMEWORK/x", "projects/../AGENTS.md", "../other/x.md",
                  str(self.root)]
        if os.name == "nt":
            denied += ["AGENTS.md.", "AGENTS.md::$DATA", ".claude./settings.json"]
        for rel in denied:
            self.assertIn("Blocked", self.ask(rel), rel)

    def test_installed_it_brings_no_vault_back(self):
        self.install()
        self.assertIn("Write", self.ask("vault/projects/x.md"))

    def test_before_the_migration_only_the_vault_and_the_way_out_is_named(self):
        self.install(framework=".")
        (self.root / "vault" / "projects").mkdir(parents=True)
        self.assertEqual(self.ask("vault/projects/x.md"), "")
        reason = self.ask("projects/x.md")
        self.assertIn("python3 scripts/migrate_layout.py --apply", reason)

    def test_half_way_each_name_is_writable_in_exactly_one_place(self):
        self.install(framework=".")
        put(self.root, layout.MARKER, "{}")
        for rel in ("vault/projects/a.md", "me/a.md", "06-templates/t.md"):
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
        (self.root / "me").mkdir(exist_ok=True)
        for name, place, other in (("projects", "vault/projects", "projects"),
                                   ("me", "me", "vault/me"),
                                   ("new", "new", "vault/new"),
                                   ("templates", "06-templates", "templates")):
            self.assertEqual(self.ask(f"{place}/x.md"), "", name)
            self.assertIn("migrate_layout.py --apply", self.ask(f"{other}/x.md"), name)
        self.assertIn("Blocked", self.ask("AGENTS.md"))
        self.assertIn("Blocked", self.ask(".claude/settings.json"))

    def test_without_its_helper_it_keeps_the_narrowest_boundary(self):
        self.install()
        (self.fw / "scripts" / "layout.py").unlink()
        self.assertIn("brainia-update.sh", self.ask("map.md"))


@unittest.skipUnless(shutil.which("git") and shutil.which("bash"), "git and bash needed")
class UpdateOfAnInstalledInstance(Temp):
    def git(self, cwd, *args):
        subprocess.run(["git", "-c", "core.autocrlf=false", *args], cwd=cwd, env=ENV, check=True,
                       capture_output=True)

    def test_it_writes_only_into_the_framework_and_brings_no_old_folder_back(self):
        upstream = self.base / "upstream"
        shutil.copytree(BRAINIA, upstream / "brainia", ignore=shutil.ignore_patterns(
            "__pycache__", "*.pyc", ".activated.json", "*.backup-*"))
        self.root.rmdir()
        subprocess.run([sys.executable, str(upstream / "brainia" / "install.py"), "--instance",
                        str(self.root)], env=dict(ENV, CLAUDE_CONFIG_DIR=str(self.base / "cfg")),
                       check=True, capture_output=True)
        self.git(upstream, "init", "-q", "-b", "main")
        self.git(upstream, "add", "-A")
        self.git(upstream, "commit", "-qm", "8.0.0")
        put(self.root, ".framework/.brainia-update.local",
            f'BRAINIA_REMOTE_URL="{upstream.as_posix()}"\nBRAINIA_REMOTE_PATH_PREFIX="brainia/"\n')
        self.git(self.root, "init", "-q")
        self.git(self.root, "add", "-A")
        self.git(self.root, "commit", "-qm", "instance")
        put(self.root, "map.md", "my rows\n")
        # A file of theirs under a framework name in other capitals: on Windows and macOS
        # it is the only file that name opens.
        (self.root / ".framework" / "SETUP.md").unlink()
        put(self.root, ".framework/setup.md", "my setup notes\n")
        (self.root / "entities.md").unlink()
        for rel in ("docs/commands.md", "AGENTS.md", "SETUP.md", "vault/map.md", "06-templates/todo-template.md"):
            path = upstream / "brainia" / rel
            path.write_bytes(path.read_bytes() + b"\nupstream change\n")
        self.git(upstream, "commit", "-qam", "next")

        r = subprocess.run(["bash", ".framework/brainia-update.sh", "--force"], cwd=self.root,
                           env=ENV, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("all checks passed", r.stdout)
        self.assertEqual((self.root / ".framework" / "setup.md").read_text(), "my setup notes\n")
        for rel in (".framework/docs/commands.md", "AGENTS.md"):
            self.assertIn("upstream change", (self.root / rel).read_text(encoding="utf-8"), rel)
        self.assertEqual((self.root / "map.md").read_text(), "my rows\n")
        self.assertNotIn("upstream change",
                         (self.root / "templates" / "todo-template.md").read_text(encoding="utf-8"))
        self.assertTrue((self.root / "entities.md").is_file(), "a missing starter goes to the root")
        for rel in ("vault", "06-templates", "docs", "scripts", "hooks", "brainia-update.sh",
                    "BRAINIA-VERSION"):
            self.assertFalse((self.root / rel).exists(), rel)

    def test_half_way_it_refuses(self):
        put(self.root, ".framework/brainia-update.sh", UPDATER)
        put(self.root, layout.MARKER, "{}")
        r = subprocess.run(["bash", ".framework/brainia-update.sh", "--force"], cwd=self.root,
                           env=ENV, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("migrate_layout.py --apply", r.stderr)


# brainia 7.0.0 as released.
V700 = "02ba4b5"
REPO = BRAINIA.parent


def released(commit):
    return (REPO / ".git").exists() and subprocess.run(
        ["git", "cat-file", "-e", f"{commit}^{{commit}}"], cwd=REPO, capture_output=True).returncode == 0


@unittest.skipUnless(shutil.which("bash") and released(V700), "git, bash and the 7.0.0 commit needed")
class FromSevenZero(Temp):
    # 7.0.0 shipped these and 8.0.0 does not. Nothing may take them from an instance.
    OBSIDIAN = ("app.json", "appearance.json", "core-plugins.json", "graph.json")

    def test_its_own_updater_then_the_move_each_named_by_the_one_before(self):
        self.from_seven(edited=False)

    def test_obsidian_files_the_person_edited_stay_as_they_are(self):
        self.from_seven(edited=True)

    def from_seven(self, edited):
        upstream = self.base / "upstream"
        upstream.mkdir()
        archive = subprocess.run(["git", "archive", "--format=tar", V700, "brainia"], cwd=REPO,
                                 check=True, capture_output=True).stdout
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(upstream)

        def git(cwd, *args):
            subprocess.run(["git", "-c", "core.autocrlf=false", *args], cwd=cwd, env=ENV,
                           check=True, capture_output=True)

        git(upstream, "init", "-q", "-b", "main")
        git(upstream, "add", "-A")
        git(upstream, "commit", "-qm", "7.0.0")
        inst = self.root
        shutil.copytree(upstream / "brainia", inst, dirs_exist_ok=True)
        put(inst, "vault/projects/demo/demo.md", "[tpl](../../../06-templates/todo-template.md)\n")
        if edited:
            for name in self.OBSIDIAN:
                put(inst, f"vault/.obsidian/{name}", f'{{"mine": "{name}"}}\n')
        kept = {name: (inst / "vault" / ".obsidian" / name).read_bytes() for name in self.OBSIDIAN}

        def obsidian(folder):
            return {name: (folder / name).read_bytes() for name in self.OBSIDIAN
                    if (folder / name).is_file()}

        git(inst, "init", "-q")
        git(inst, "add", "-A")
        git(inst, "commit", "-qm", "instance")
        shutil.rmtree(upstream / "brainia")
        shutil.copytree(BRAINIA, upstream / "brainia", ignore=shutil.ignore_patterns(
            "__pycache__", "*.pyc", ".activated.json", "*.backup-*"))
        git(upstream, "add", "-A")
        git(upstream, "commit", "-qm", "8.0.0")
        put(inst, ".brainia-update.local",
            f'BRAINIA_REMOTE_URL="{upstream.as_posix()}"\nBRAINIA_REMOTE_PATH_PREFIX="brainia/"\n')

        def bash(*args):
            r = subprocess.run(["bash", *args], cwd=inst, env=ENV, capture_output=True, text=True,
                               encoding="utf-8", errors="replace")
            return r.returncode, r.stdout + r.stderr

        code, out = bash("brainia-update.sh", "--force")
        self.assertEqual(code, 0, out)
        self.assertIn("python3 scripts/migrate_layout.py --apply", out)
        self.assertFalse((inst / ".framework").exists())
        self.assertEqual(obsidian(inst / "vault" / ".obsidian"), kept, "after the update")
        for extra in ((), ("--apply", "--allow-dirty")):
            r = subprocess.run([sys.executable, "scripts/migrate_layout.py", *extra], cwd=inst,
                               env=dict(ENV, CLAUDE_CONFIG_DIR=str(self.base / "cfg")),
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        code, out = bash(".framework/scripts/validate-agent-surface.sh")
        self.assertEqual(code, 0, out)
        self.assertEqual((inst / "projects" / "demo" / "demo.md").read_text(),
                         "[tpl](../../templates/todo-template.md)\n")
        self.assertEqual(obsidian(inst / ".obsidian"), kept, "after the migration")
        code, out = bash(".framework/brainia-update.sh", "--force")
        self.assertEqual(code, 0, out)
        self.assertEqual(obsidian(inst / ".obsidian"), kept, "after the next update")
        self.assertFalse((inst / "vault").exists() or (inst / "06-templates").exists())


class SurfaceMap(unittest.TestCase):
    def test_a_framework_path_in_the_instructions_names_a_file_the_framework_ships(self):
        # The shipped text speaks the installed layout; a wrong path must fail here.
        names = tracked()
        placed = {layout.installed_path(n) for n in names}
        folders = {p.rsplit("/", i)[0] for p in placed for i in range(1, p.count("/") + 1)}
        bad = []
        for name in names:
            if not name.endswith(".md") or name == "CHANGELOG.md" or not (BRAINIA / name).is_file():
                continue
            text = (BRAINIA / name).read_text(encoding="utf-8")
            for path in re.findall(r"(?<![\w/])\.framework/[\w./-]*[\w-]", text):
                # .framework/X is a placeholder; tmp/ is made at run time.
                if path not in placed | folders and path != ".framework/X" \
                        and not (path + "/").startswith(".framework/tmp/") \
                        and not path.endswith((".brainia-update.local", ".activated.json")):
                    bad.append(f"{name}: {path}")
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
