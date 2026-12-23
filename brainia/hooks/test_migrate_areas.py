"""The move from fronts to areas (7.0.0): 6.2.1 and 6.2.2 instances updated and migrated end to
end, and the states around it. Run: python -m unittest discover -s hooks   (from brainia/)

Everything lives in temp folders. The end-to-end tests need git, bash and the commits of those releases.
"""
import contextlib
import importlib.util
import io
import json
import os
import pathlib
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import types
import unittest
from unittest import mock
from urllib.parse import unquote

BRAINIA = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BRAINIA / "scripts"))
import layout  # noqa: E402
REPO = BRAINIA.parent
V621 = "7fcb265"  # main when brainia was 6.2.1
V622 = "712917a"  # main when brainia was 6.2.2: the last release with fronts

_spec = importlib.util.spec_from_file_location("migrate_areas", BRAINIA / "scripts" / "migrate_areas.py")
migrate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(migrate)

ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")


def git(cwd, *args):
    return subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t",
                           "-c", "core.autocrlf=false", "-c", "core.eol=lf", *args], cwd=cwd,
                          check=True, capture_output=True).stdout


def put(root, rel, text):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))


def snapshot(root):
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in root.rglob("*")
            if p.is_file() and ".git" not in p.parts and "__pycache__" not in p.parts}


def released(commit):
    return bool(shutil.which("git")) and subprocess.run(
        ["git", "cat-file", "-e", commit + "^{commit}"], cwd=REPO, capture_output=True).returncode == 0


def run(root, *args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = migrate.main(["--root", str(root), *args])
    return code, out.getvalue() + err.getvalue()


def broken_links(root):
    """Every wikilink, relative markdown link and backticked vault path that leads nowhere."""
    vault, bad = root / "vault", []
    for note in sorted(list(vault.rglob("*.md")) + list((root / "06-templates").glob("*.md"))):
        try:
            text = note.read_bytes().decode("utf-8-sig")
        except UnicodeDecodeError:
            continue  # left alone on purpose, and reported
        text = re.sub(r"^```.*?^```", "", text, flags=re.M | re.S)
        for target in re.findall(r"\[\[((?:vault/)?(?:fronts|areas)/[^\]|#\\]+)", text):
            base = root if target.startswith("vault/") else vault
            if not ((base / target).is_file() or (base / (target + ".md")).is_file()):
                bad.append((note.name, target))
        for target in re.findall(r"\]\((<[^>]+>|[^)#\s]+)", text):
            target = target.strip("<>").split("#")[0]
            if "://" in target or not re.search(r"(fronts|areas|log)", target):
                continue
            plain = unquote(target)
            if not any((base / plain).exists() for base in (note.parent, vault, root)):
                bad.append((note.name, target))
        for target in re.findall(r"`((?:vault/)?(?:fronts|areas)/[^`<>*]*)`", text):
            if not any((base / target).exists() for base in (root, vault)):
                bad.append((note.name, target))
    return bad


LINKS = """---
front: health
related: [vault/fronts/health/log.md]
---
[[fronts/health/log]] [[fronts/health/my note|my note]] ![[fronts/health/log#Week]]
[[fronts/people/jane-doe#Timeline|Jane]] ![[fronts/health/log|embed]] [[vault/fronts/health/log]]
[a](../../fronts/health/log.md) [b](fronts/health/my%20note.md) [c](../../fronts/health/my%20note.md#x)
[d](<../../fronts/health/my note.md>) [e](vault/fronts/health/log.md)
`vault/fronts/health/log.md` `fronts/health/` `vault/fronts/health/my note.md`

| Note | Path |
|---|---|
| log | vault/fronts/health/log.md |
| their code | fronts/components/ |
| link | [[fronts/health/log\\|log]] |

[ref]: ../../fronts/health/log.md

The fronts of this project are its front door; see `src/fronts/app.py`, `Code/app/fronts/x`,
[site](https://example.com/fronts/health) and [local](src/fronts/x.md).
```
ls vault/fronts/
```
"""
UNTOUCHED = ["The fronts of this project are its front door", "`src/fronts/app.py`",
             "`Code/app/fronts/x`", "(https://example.com/fronts/health)", "(src/fronts/x.md)",
             "ls vault/fronts/\n", "| their code | fronts/components/ |"]


@unittest.skipUnless(shutil.which("bash") and released(V621), "git, bash and the 6.2.1 commit needed")
class FromSixTwoOne(unittest.TestCase):
    """The instance as that release made it, updated by its own old script, then migrated."""

    release = V621

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        base = pathlib.Path(cls._tmp.name).resolve()
        up, inst = base / "upstream", base / "instance"
        archive = git(REPO, "archive", "--format=tar", cls.release, "brainia")
        up.mkdir()
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(up)
        git(up, "init", "-q", "-b", "main"); git(up, "add", "-A"); git(up, "commit", "-qm", "release")
        shutil.copytree(up / "brainia", inst)

        put(inst, "fronts/garden.md",
            "---\nfront_id: garden\ndisplay_name: Garden\naliases: []\nsibling: Garden/\n"
            "writes_to: [vault/fronts/garden/]\nmethodology: none\nreads_back: []\n"
            "skills: [water]\nprofiles: []\nintegrations: []\n---\n\n# Garden\n\n"
            "Notes go to `vault/fronts/garden/`.\n")
        put(inst, "fronts/garden/skills/water/SKILL.md",
            "---\nname: water\ndescription: Water the garden.\nfront: garden\n---\n\n"
            "Log it in `vault/fronts/garden/`.\n")
        health = (inst / "fronts" / "health.md").read_bytes() + b"\nMy own line.\n"
        (inst / "fronts" / "health.md").write_bytes(health)
        subprocess.run([sys.executable, "scripts/front.py", "activate", "garden"], cwd=inst,
                       env=ENV, check=True, capture_output=True)
        put(inst, "vault/fronts/health/log.md",
            "\ufeff# Log\r\n\r\n## Week\r\n[up](../../projects/demo/links.md) [me](my%20note.md) "
            "[abs](../../fronts/health/log.md)\r\n")
        put(inst, "vault/fronts/health/my note.md", "# x\n")
        put(inst, "vault/fronts/health/scan.bin", b"\x00\x01\x02")
        put(inst, "vault/fronts/people/jane-doe.md", "# Jane\n\n## Timeline\n")
        put(inst, "vault/fronts/health/latin1.md", "ver `fronts/health/` se\u00f1al\n".encode("latin-1"))
        put(inst, "vault/projects/demo/links.md", LINKS)
        put(inst, "vault/projects/demo/src/fronts/x.md", "# the project's own folder\n")
        put(inst, "vault/me/MY-PROFILE.md", "---\ntype: profile\nactive_fronts: [health, garden]\n---\n")
        put(inst, "06-templates/mine.md", "---\nfront: <front>\n---\n`vault/fronts/people/`\n")
        git(inst, "init", "-q"); git(inst, "config", "core.autocrlf", "false")
        git(inst, "add", "-A"); git(inst, "commit", "-qm", "instance")
        put(inst, "vault/fronts/garden/seeds.md", "# Seeds, never committed\n")

        shutil.rmtree(up / "brainia")
        shutil.copytree(BRAINIA, up / "brainia",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".activated.json"))
        git(up, "add", "-A"); git(up, "commit", "-qm", "current")
        (inst / ".brainia-update.local").write_bytes(
            f'BRAINIA_REMOTE_URL="{up.as_posix()}"\nBRAINIA_REMOTE_PATH_PREFIX="brainia/"\n'.encode())
        (base / "home").mkdir()
        cls.links_before = broken_links(inst)
        cls.vault_before = snapshot(inst / "vault")
        update = subprocess.run(["bash", "brainia-update.sh", "--force"], cwd=inst,
                                env=dict(ENV, HOME=str(base / "home")), capture_output=True)
        cls.update_code = update.returncode
        cls.update_out = (update.stdout + update.stderr).decode("utf-8", "replace")
        cls.after_update = snapshot(inst)
        # The first pass was the old script's; the notice of the new one shows on the next call.
        check = subprocess.run(["bash", "brainia-update.sh", "--check"], cwd=inst,
                               env=dict(ENV, HOME=str(base / "home")), capture_output=True)
        cls.notice = (check.stdout + check.stderr).decode("utf-8", "replace")
        cls.base, cls.inst = base, inst

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def setUp(self):
        # Each test migrates its own copy of the updated instance.
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.copy = pathlib.Path(tmp.name).resolve() / "instance"
        shutil.copytree(self.inst, self.copy)

    def validate(self):
        r = subprocess.run(["bash", "scripts/validate-agent-surface.sh"], cwd=self.copy,
                           env=ENV, capture_output=True)
        return r.returncode, r.stdout.decode("utf-8", "replace")

    def then_the_layout(self):
        """What 8.0 asks next: the validator names it, it runs, and everything then passes."""
        code, out = self.validate()
        self.assertEqual(code, 1, out)
        self.assertIn("python3 scripts/migrate_layout.py --apply", out)
        r = subprocess.run([sys.executable, "scripts/migrate_layout.py", "--apply", "--allow-dirty"],
                           cwd=self.copy, env=ENV, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = subprocess.run(["bash", ".framework/scripts/validate-agent-surface.sh"], cwd=self.copy,
                           env=ENV, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertFalse((self.copy / "vault").exists())

    def test_the_update_leaves_the_vault_alone_and_says_what_to_run(self):
        self.assertEqual(self.update_code, 0, self.update_out)
        self.assertEqual(self.links_before, [], "the fixture itself has broken links")
        self.assertEqual(snapshot(self.inst / "vault"), self.vault_before)
        self.assertFalse((self.inst / "vault" / "areas").exists())
        self.assertIn("scripts/migrate_areas.py", self.update_out)
        self.assertIn("fronts are now called areas", self.notice)
        code, out = self.validate()
        self.assertEqual(code, 1, out)
        self.assertEqual(out.count("FAIL:"), 1, out)
        self.assertIn("python3 scripts/migrate_areas.py --apply", out)

    def test_dry_run_writes_nothing(self):
        code, out = run(self.copy)
        self.assertEqual(code, 0, out)
        self.assertIn("dry run", out)
        self.assertEqual(snapshot(self.copy), self.after_update)

    def test_apply_moves_everything_and_every_link_resolves(self):
        code, out = run(self.copy, "--apply")
        self.assertEqual(code, 0, out)
        after = snapshot(self.copy)
        self.assertFalse((self.copy / "vault" / "fronts").exists())
        self.assertFalse((self.copy / "fronts").exists(), out)
        self.assertEqual(broken_links(self.copy), [])

        for rel in self.after_update:
            new = re.sub(r"^vault/fronts/", "vault/areas/", rel)
            new = "areas/_health.yours.md" if rel == "fronts/health.md" else re.sub(r"^fronts/", "areas/", new)
            self.assertIn(new, after, rel + " was lost")
        self.assertEqual(after["vault/areas/health/scan.bin"], b"\x00\x01\x02")
        self.assertIn(b"My own line.", after["areas/_health.yours.md"])
        self.assertNotIn(b"My own line.", after["areas/health.md"])
        self.assertEqual(after["vault/areas/health/latin1.md"], self.after_update["vault/fronts/health/latin1.md"])
        self.assertIn("latin1.md: not UTF-8", out)

        links = after["vault/projects/demo/links.md"].decode()
        for kept in UNTOUCHED:
            self.assertIn(kept, links)
        self.assertIn("area: health\nrelated: [vault/areas/health/log.md]", links)
        log = after["vault/areas/health/log.md"]
        self.assertTrue(log.startswith(b"\xef\xbb\xbf# Log\r\n"), log)
        self.assertEqual(log.count(b"\n"), log.count(b"\r\n"))
        self.assertIn(b"active_areas: [health, garden]", after["vault/me/MY-PROFILE.md"])
        self.assertIn(b"`vault/areas/people/`", after["06-templates/mine.md"])
        # The shipped templates name the folder in a comment, and no update overwrites them.
        templates = {rel: data for rel, data in after.items() if rel.startswith("06-templates/")}
        for name in ("entity-template", "people-profile-template"):
            rel = f"06-templates/{name}.md"
            shipped = git(REPO, "show", f"{self.release}:brainia/{rel}")
            self.assertEqual(self.after_update[rel].replace(b"\r\n", b"\n"), shipped, rel)
            self.assertIn(b"in vault/areas/people/", after[rel])
        self.assertEqual([rel for rel, data in templates.items() if b"vault/fronts/" in data], [])
        # Only the pack this person edited is kept aside.
        self.assertEqual([rel for rel in after if rel.endswith(".yours.md")], ["areas/_health.yours.md"])
        self.assertIn(b"area_id: garden", after["areas/garden.md"])
        self.assertIn(b"writes_to: [vault/areas/garden/]", after["areas/garden.md"])
        self.assertEqual(after[".claude/skills/water/SKILL.md"], after["areas/garden/skills/water/SKILL.md"])
        self.assertIn(b"area: garden", after[".claude/skills/water/SKILL.md"])
        self.assertEqual(json.loads(after["areas/.activated.json"]), {"garden": ["water"]})
        self.assertIn(b"areas/.activated.json", after[".gitignore"])

        code, out = run(self.copy, "--apply")
        self.assertEqual(code, 0, out)
        self.assertIn("nothing to migrate", out)
        self.assertIn("migrate_layout.py", out)
        self.assertEqual(snapshot(self.copy), after)

        self.then_the_layout()
        status = subprocess.run([sys.executable, ".framework/scripts/area.py", "status"],
                                cwd=self.copy, env=ENV, capture_output=True, text=True,
                                encoding="utf-8")
        self.assertEqual(status.returncode, 0, status.stdout)
        self.assertIn("water: installed, matches staged source", status.stdout)
        self.assertNotIn("pending migration", status.stdout)
        moved = snapshot(self.copy)
        for rel in after:
            if not rel.startswith(("scripts/", "hooks/")) and "__pycache__" not in rel:
                self.assertIn(layout.installed_path(rel), moved, rel + " was lost")

    def test_between_the_update_passes_no_unedited_pack_is_kept_as_yours(self):
        # An older updater copies the new files in one pass and removes the retired ones in
        # the next: the old packs are still there when the validator's command is followed.
        names = git(REPO, "ls-tree", "--name-only", self.release, "brainia/fronts/").decode().split()
        for name in names:
            if name.endswith(".md") and not name.endswith("/health.md"):
                data = git(REPO, "show", f"{self.release}:{name}")
                if name.endswith("/code.md"):
                    data = data.replace(b"\n", b"\r\n")
                put(self.copy, name[len("brainia/"):], data)
        # The updater knows the CRLF copy as unedited too, so it is up for removal.
        check = subprocess.run(["bash", "brainia-update.sh", "--check"], cwd=self.copy,
                               env=dict(ENV, HOME=str(self.base / "home")), capture_output=True)
        self.assertIn("- fronts/code.md", check.stdout.decode("utf-8", "replace"))
        code, out = run(self.copy, "--apply", "--allow-dirty")
        self.assertEqual(code, 0, out)
        self.assertEqual(sorted(p.name for p in (self.copy / "areas").glob("*.yours.md")), ["_health.yours.md"])
        self.assertFalse((self.copy / "fronts").exists(), out)
        self.assertNotRegex(out, r"(?m)^  (docs|hooks|scripts|global-hooks)/\S+:\d+:")
        self.then_the_layout()

    def test_an_interrupted_run_keeps_failing_and_the_next_one_finishes(self):
        whole = self.copy.parent / "whole"
        shutil.copytree(self.copy, whole)
        self.assertEqual(run(whole, "--apply")[0], 0)
        expected = snapshot(whole)
        # os.replace ends each rewrite, os.rename is each move: stop at several of both.
        for name, after in (("replace", 0), ("replace", 4), ("rename", 0), ("rename", 3), ("rename", 7)):
            with self.subTest(stopped_at=(name, after)):
                target = self.copy.parent / f"{name}{after}"
                shutil.copytree(self.copy, target)
                real, calls = getattr(os, name), []

                def failing(*args, **kwargs):
                    if len(calls) == after:
                        raise PermissionError("held by another program")
                    calls.append(1)
                    return real(*args, **kwargs)

                with mock.patch.object(migrate.os, name, failing):
                    code, out = run(target, "--apply")
                self.assertEqual(code, 1, out)
                self.assertIn("run this again", out)
                self.assertTrue((target / "vault" / "fronts").is_dir())
                self.assertTrue(migrate.pending(target))
                self.copy, kept = target, self.copy
                self.assertEqual(self.validate()[0], 1)
                self.copy = kept
                code, out = run(target, "--apply")
                self.assertEqual(code, 0, out)
                self.assertEqual(snapshot(target), expected)

    def test_uncommitted_changes_in_a_file_to_rewrite_are_refused(self):
        note = self.copy / "vault" / "projects" / "demo" / "links.md"
        note.write_bytes(note.read_bytes() + b"unsaved work\n")
        moved_only = self.copy / "vault" / "fronts" / "health" / "my note.md"
        moved_only.write_bytes(b"# changed, but only moves\n")
        before = snapshot(self.copy)
        code, out = run(self.copy, "--apply")
        self.assertEqual(code, 1, out)
        self.assertIn("uncommitted: vault/projects/demo/links.md", out)
        self.assertNotIn("uncommitted: vault/fronts/health/my note.md", out)
        self.assertEqual(snapshot(self.copy), before)
        code, out = run(self.copy, "--apply", "--allow-dirty")
        self.assertEqual(code, 0, out)

    def test_different_files_under_one_path_stop_the_whole_run(self):
        put(self.copy, "vault/areas/health/log.md", "a second tree\n")
        before = snapshot(self.copy)
        code, out = run(self.copy, "--apply", "--allow-dirty")
        self.assertEqual(code, 1, out)
        self.assertIn("vault/fronts/health/log.md and vault/areas/health/log.md differ", out)
        self.assertEqual(snapshot(self.copy), before)

    def test_an_existing_areas_folder_is_merged(self):
        put(self.copy, "vault/areas/health/new.md", "# written since\n")
        put(self.copy, "vault/areas/people/jane-doe.md",
            (self.copy / "vault/fronts/people/jane-doe.md").read_bytes())
        code, out = run(self.copy, "--apply")
        self.assertEqual(code, 0, out)
        self.assertFalse((self.copy / "vault" / "fronts").exists())
        self.assertTrue((self.copy / "vault/areas/health/new.md").is_file())
        self.assertTrue((self.copy / "vault/areas/health/log.md").is_file())


@unittest.skipUnless(shutil.which("bash") and released(V622), "git, bash and the 6.2.2 commit needed")
class FromSixTwoTwo(FromSixTwoOne):
    release = V622


class PlainText(unittest.TestCase):
    def test_a_vault_path_in_plain_text_is_rewritten_and_nothing_else(self):
        rewritten = ["<!-- File name: <name>.md, in vault/fronts/people/ (people). -->",
                     "vault/fronts/health/log.md", "Notes (vault/fronts/x/) and \"vault/fronts/\".",
                     "- **vault/fronts/people/**", "> see vault/fronts/health/, not `vault/fronts/a`",
                     "Everything sits in vault/fronts. Or `vault/fronts` backticked, or (vault/fronts)."]
        kept = ["../x/vault/fronts/a", "D:/x/vault/fronts/a", "~/x/vault/fronts/a", "app/vault/fronts/a",
                "old-vault/fronts/a", "https://example.com/vault/fronts/a",
                "https://example.com/?dir=vault/fronts/a", "`ls vault/fronts/`", "``cd vault/fronts/``",
                "the fronts of vault and fronts/", "vault/fronts-old and vault/fronts.bak", "```\nls vault/fronts/\n```", "~~~\nvault/fronts/\n~~~"]
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp).resolve() / "instance"
            note = "\n\n".join(rewritten + kept) + "\n"
            put(root, "vault/projects/p/n.md", note)
            put(root, "vault/fronts/health/log.md", "# Log\n")
            code, out = run(root, "--apply")
            self.assertEqual(code, 0, out)
            expected = [line.replace("vault/fronts", "vault/areas") for line in rewritten]
            self.assertEqual((root / "vault/projects/p/n.md").read_bytes().decode(),
                             "\n\n".join(expected + kept) + "\n")
            code, out = run(root, "--apply")
            self.assertIn("nothing to migrate", out)


class ShippedPacks(unittest.TestCase):
    @unittest.skipUnless(released(V622), "git and the 6.2.2 commit needed")
    def test_the_migration_knows_every_pack_the_last_fronts_release_shipped(self):
        names = git(REPO, "ls-tree", "--name-only", V622, "brainia/fronts/").decode().split()
        self.assertEqual({n.rsplit("/", 1)[1] for n in names if n.endswith(".md")}, migrate.SHIPPED_PACKS)


class LightAndGuards(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = pathlib.Path(tmp.name).resolve()
        (self.base / "home").mkdir()
        self.env = dict(ENV, HOME=str(self.base / "home"), USERPROFILE=str(self.base / "home"),
                        CLAUDE_CONFIG_DIR=str(self.base / "home" / ".claude"))
        # This file ships to instances in use, whose map, entities and templates are the
        # person's. The installer under test takes those from stubs.
        self.source = self.base / "source"
        for name in ("install.py", "LIGHT.md", "BRAINIA-VERSION"):
            put(self.source, name, (BRAINIA / name).read_bytes())
        for name in ("migrate_areas.py", "layout.py", "fileops.py"):
            put(self.source, f"scripts/{name}", (BRAINIA / "scripts" / name).read_bytes())
        put(self.source, "vault/map.md", "| project | vault |\n|---|---|\n")
        put(self.source, "vault/entities.md", "| name | note |\n|---|---|\n| x | areas/people/x.md |\n")
        put(self.source, "06-templates/todo-template.md", "# Todo\n")

    def install_light(self, dest, *extra):
        r = subprocess.run([sys.executable, str(self.source / "install.py"), "--instance", str(dest),
                            "--light", *extra], env=self.env, capture_output=True)
        return r.stdout.decode("utf-8", "replace")

    def old_light(self):
        """A light folder as 6.2.1 left it: the same layout, with the old names."""
        dest = self.base / "mine"
        self.install_light(dest)
        (dest / "vault" / "areas").rename(dest / "vault" / "fronts")
        agents = (dest / "AGENTS.md").read_bytes()
        (dest / "AGENTS.md").write_bytes(agents.replace(b"areas/", b"fronts/").replace(b"<area>", b"<front>"))
        entities = (dest / "vault/entities.md").read_bytes()
        (dest / "vault/entities.md").write_bytes(entities.replace(b"areas/", b"fronts/"))
        put(dest, "vault/fronts/people/.gitkeep", "")
        put(dest, "vault/fronts/health/log.md", "# Log\n")
        put(dest, "vault/projects/p/n.md", "[[fronts/health/log]] `vault/fronts/health/log.md`\n")
        put(dest, "vault/fronts/people/x.md", "# x\n")
        return dest

    def test_a_light_folder_is_migrated_and_the_installer_waits_for_it(self):
        dest = self.old_light()
        before = snapshot(dest)
        out = self.install_light(dest, "--update-block")
        self.assertIn("obstructed", out)
        self.assertIn("migrate_areas.py", out)
        self.assertFalse((dest / "vault" / "areas").exists())
        self.assertEqual(snapshot(dest), before)
        code, out = run(dest, "--apply")
        self.assertEqual(code, 0, out)
        self.assertIn("--update-block", out)
        self.assertIn(b"vault/areas/", (dest / "AGENTS.md").read_bytes())
        self.assertNotIn(b"vault/fronts/", (dest / "AGENTS.md").read_bytes())
        self.assertEqual(broken_links(dest), [])
        self.assertTrue((dest / "vault/areas/.gitkeep").is_file())
        self.assertNotIn("obstructed", self.install_light(dest, "--update-block"))

    def test_a_folder_that_is_the_vault_is_migrated(self):
        dest = self.base / "flat"
        put(dest, "map.md", "| p | vault |\n")
        put(dest, "fronts/health/log.md", "# Log\n")
        put(dest, "projects/p/n.md", "[[fronts/health/log]] [l](../../fronts/health/log.md)\n")
        code, out = run(dest, "--apply")
        self.assertEqual(code, 0, out)
        self.assertEqual((dest / "projects/p/n.md").read_bytes(),
                         b"[[areas/health/log]] [l](../../areas/health/log.md)\n")
        self.assertTrue((dest / "areas/health/log.md").is_file())
        self.assertFalse((dest / "fronts").exists())

    def test_a_folder_that_is_not_brainia_is_refused(self):
        put(self.base, "other/fronts/a.md", "x\n")
        code, out = run(self.base / "other", "--apply")
        self.assertEqual(code, 1, out)
        self.assertTrue((self.base / "other/fronts/a.md").is_file())

    def test_the_write_guard_refuses_a_second_tree(self):
        inst = self.base / "inst"
        (inst / "vault" / "fronts").mkdir(parents=True)
        put(inst, "hooks/guard-vault-writes.py", (BRAINIA / "hooks/guard-vault-writes.py").read_bytes())

        def ask(rel):
            payload = {"tool_name": "Write", "tool_input": {"file_path": str(inst / rel)}, "cwd": str(inst)}
            return subprocess.run([sys.executable, str(inst / "hooks/guard-vault-writes.py")],
                                  input=json.dumps(payload), capture_output=True, text=True).stdout

        self.assertIn("scripts/migrate_areas.py", ask("vault/areas/health/x.md"))
        self.assertEqual(ask("vault/projects/p/x.md"), "")
        self.assertEqual(ask("vault/fronts/health/x.md"), "")
        # A second tree: the old one is closed and the new one stays open, never both shut.
        (inst / "vault" / "areas").mkdir()
        self.assertIn("areas", ask("vault/fronts/health/x.md"))
        self.assertEqual(ask("vault/areas/health/x.md"), "")
        # Migrated: nothing may bring the old folder back.
        (inst / "vault" / "fronts").rmdir()
        for rel in ("vault/fronts/health/x.md", "vault/fronts"):
            self.assertIn("deny", ask(rel))
        self.assertEqual(ask("vault/areas/health/x.md"), "")
        (inst / "vault" / "areas").rmdir()
        self.assertIn("deny", ask("vault/fronts/x.md"))
        self.assertEqual(ask("vault/areas/x.md"), "")

    def test_area_py_says_the_migration_is_pending(self):
        inst = self.base / "inst"
        for name in ("area.py", "migrate_areas.py", "layout.py", "fileops.py"):
            put(inst, f"scripts/{name}", (BRAINIA / "scripts" / name).read_bytes())
        shutil.copytree(BRAINIA / "areas", inst / "areas")
        (inst / "vault" / "fronts").mkdir(parents=True)
        r = subprocess.run([sys.executable, "scripts/area.py", "status"], cwd=inst, env=self.env,
                           capture_output=True, text=True)
        self.assertIn("python3 scripts/migrate_areas.py --apply", r.stdout)


def link_folder(at, target):
    """A junction on Windows (no privilege needed), a symlink elsewhere."""
    at.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(at), str(target)], check=True, capture_output=True)
    else:
        os.symlink(target, at, target_is_directory=True)


def can_symlink():
    with tempfile.TemporaryDirectory() as tmp:
        try:
            os.symlink("x", os.path.join(tmp, "y"))
        except OSError:
            return False
    return True


class Folder(unittest.TestCase):
    """A few files in a temporary folder, one broken state each."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = pathlib.Path(tmp.name).resolve()
        self.root = self.base / "instance"
        (self.root / "vault").mkdir(parents=True)

    def note(self, rel="vault/projects/p/n.md", text="[[fronts/health/log]]\n"):
        put(self.root, rel, text)
        return self.root / rel

    def apply(self, *extra, code=0):
        got, out = run(self.root, "--apply", *extra)
        self.assertEqual(got, code, out)
        return out


class Small(Folder):

    def test_one_place_under_two_names_stops_before_anything_is_deleted(self):
        for tree in ("vault/", ""):
            for real, alias in (("fronts", "areas"), ("areas", "fronts")):
                with self.subTest(tree=tree, real=real):
                    self.root = self.base / f"{len(tree)}{real}"
                    (self.root / "vault").mkdir(parents=True)
                    put(self.root, f"{tree}{real}/health/log.md", "only copy\n")
                    link_folder(self.root / (tree + alias), self.root / (tree + real))
                    out = self.apply(code=1)
                    self.assertIn("same place", out)
                    self.assertEqual((self.root / tree / real / "health/log.md").read_text(), "only copy\n")

    def test_a_file_is_never_dropped_as_its_own_twin(self):
        self.note("vault/fronts/health/log.md", "only copy\n")
        (self.root / "vault/areas/health").mkdir(parents=True)
        os.link(self.root / "vault/fronts/health/log.md", self.root / "vault/areas/health/log.md")
        self.assertIn("one file or a link", self.apply(code=1))
        self.assertTrue((self.root / "vault/fronts/health/log.md").is_file())

    def test_two_files_never_move_to_one_name(self):
        put(self.root, "fronts/health.md", "edited\n")
        put(self.root, "fronts/_health.yours.md", "another\n")
        put(self.root, "areas/health.md", "shipped\n")
        before = snapshot(self.root)
        self.assertIn("differ", self.apply(code=1))
        self.assertEqual(snapshot(self.root), before)

    def test_a_linked_folder_is_moved_as_a_link_and_never_entered(self):
        outside = self.base / "outside"
        put(outside, "n.md", "---\nfront: health\n---\n[[fronts/health/log]]\n")
        put(outside, "Thumbs.db", "junk")
        before = snapshot(outside)
        link_folder(self.root / "vault/fronts/health/shared", outside)
        link_folder(self.root / "vault/projects/p/ext", outside)
        link_folder(self.root / ".claude/skills/mine", outside)
        self.note("vault/fronts/health/log.md", "# Log\n")
        self.apply()
        self.assertEqual(snapshot(outside), before)
        self.assertTrue(migrate.is_link(self.root / "vault/areas/health/shared"))
        self.assertEqual((self.root / "vault/areas/health/shared/n.md").read_bytes(), before["n.md"])
        self.assertFalse((self.root / "vault/fronts").exists())

    def test_a_tree_that_is_a_link_moves_as_a_link(self):
        outside = self.base / "synced"
        put(outside, "health/log.md", "[[fronts/health/log]]\n")
        before = snapshot(outside)
        link_folder(self.root / "vault/fronts", outside)
        self.apply()
        self.assertEqual(snapshot(outside), before)
        self.assertTrue(migrate.is_link(self.root / "vault/areas"))

    def test_a_link_into_the_moved_tree_stops_the_run(self):
        self.note("vault/fronts/health/log.md", "# Log\n")
        link_folder(self.root / "vault/fronts/latest", self.root / "vault/fronts/health")
        before = snapshot(self.root / "vault/fronts/health")
        out = self.apply(code=1)
        self.assertIn("vault/fronts/latest is a link and cannot be moved", out)
        self.assertEqual(snapshot(self.root / "vault/fronts/health"), before)
        self.assertFalse((self.root / "vault/areas").exists())

    @unittest.skipUnless(can_symlink(), "symlinks need a privilege here")
    def test_a_linked_note_is_not_rewritten_through_its_link(self):
        put(self.base, "out.md", "[[fronts/health/log]]\n")
        self.note("vault/fronts/health/log.md", "# Log\n")
        (self.root / "vault/projects/p").mkdir(parents=True)
        os.symlink(self.base / "out.md", self.root / "vault/projects/p/n.md")
        self.apply()
        self.assertTrue((self.root / "vault/projects/p/n.md").is_symlink())
        self.assertEqual((self.base / "out.md").read_bytes(), b"[[fronts/health/log]]\n")

    def test_a_cloud_placeholder_is_a_file_and_a_junction_is_a_link(self):
        for tag, link in ((0x9000001A, False), (0x9000601A, False), (0xA0000003, True), (0xA000000C, True)):
            info = types.SimpleNamespace(st_mode=stat.S_IFREG, st_reparse_tag=tag)
            with mock.patch.object(migrate.os, "lstat", return_value=info):
                self.assertEqual(migrate.is_link("x"), link, hex(tag))

    def test_a_read_only_note_is_rewritten_and_stays_read_only(self):
        self.note("vault/fronts/health/log.md", "# Log\n")
        note = self.note()
        leftover = self.note("vault/projects/p/n.md" + migrate.TEMP, "half")
        for path in (note, leftover):
            os.chmod(path, stat.S_IREAD)
        self.addCleanup(lambda: note.exists() and os.chmod(note, stat.S_IREAD | stat.S_IWRITE))
        self.apply()
        self.assertEqual(note.read_bytes(), b"[[areas/health/log]]\n")
        self.assertFalse(os.stat(note).st_mode & stat.S_IWRITE)
        self.assertEqual(sorted(p.name for p in note.parent.iterdir()), ["n.md"])

    def test_a_write_that_fails_names_the_file_and_the_next_run_finishes(self):
        self.note("vault/fronts/health/log.md", "# Log\n")
        self.note()
        with mock.patch.object(migrate.os, "replace", side_effect=PermissionError(13, "denied", "n.md")):
            out = self.apply(code=1)
        self.assertIn("denied", out)
        self.assertEqual(list(self.root.rglob("*.tmp")), [])
        self.assertTrue(migrate.pending(self.root))
        stuck = PermissionError(13, "denied", str(self.root / "vault/projects/p/n.md"))
        with mock.patch.object(migrate.os, "replace", side_effect=stuck), \
                mock.patch.object(migrate.os, "access", return_value=False):
            self.assertIn("is read-only for you", self.apply("--allow-dirty", code=1))
        self.apply()

    def test_long_lines_take_seconds_not_minutes(self):
        self.note("vault/fronts/health/log.md", "# Log\n")
        size = 5_000_000
        lines = ["<img src=\"data:image/png;base64," + "A" * size + "\"> vault/fronts/health/log.md",
                 "|" + " " * size + "vault/fronts/health/log.md" + " |",
                 "](" * (size // 2) + " vault/fronts/x/", "[[" * (size // 2) + " fronts/",
                 "`" * 20000 + " vault/fronts/x/", "](<" * (size // 3) + " fronts/",
                 " " * size + "``` fronts/", "a" * size + " vault/fronts/x/"]
        self.note(text="\n".join(lines) + "\n")
        self.note("vault/projects/p/m.md", "---\nk: " + "a" * size + " vault/fronts/x/\n---\n")
        start = time.monotonic()
        self.apply()
        self.assertLess(time.monotonic() - start, 40)
        self.assertIn(b"vault/areas/health/log.md", (self.root / "vault/projects/p/n.md").read_bytes()[:size + 100])

    def test_a_rule_is_not_frontmatter_and_a_quoted_fence_is_a_fence(self):
        self.note("vault/fronts/health/log.md", "# Log\n")
        kept = ("---\n\nfront: of the house\n\n```\nls vault/fronts/\n```\n\n---\n"
                "> ```sh\n> cat vault/fronts/x\n> ```\n- item\n\n      ~~~\n      vault/fronts/x\n      ~~~\n")
        note = self.note(text=kept + "> after vault/fronts/x\n> ```\n> vault/fronts/y\nout vault/fronts/z\n")
        self.apply()
        self.assertEqual(note.read_bytes().decode(), kept +
                         "> after vault/areas/x\n> ```\n> vault/fronts/y\nout vault/areas/z\n")

    def test_a_migrated_folder_is_never_written_again(self):
        self.note("vault/areas/health/log.md", "# Log\n")
        self.note(text="---\nfront: page\n---\n[[fronts/health/log]] vault/fronts/x\n")
        self.note("06-templates/mine.md", "`vault/fronts/people/`\n")
        before = snapshot(self.root)
        out = self.apply()
        self.assertIn("nothing to migrate", out)
        self.assertIn("left alone: vault/projects/p/n.md", out)
        self.assertEqual(snapshot(self.root), before)

    def test_old_names_without_an_old_folder_stay_pending_until_the_run_finishes(self):
        put(self.root, "06-templates/entity-template.md", "<!-- in vault/fronts/people/ -->\n")
        self.note("vault/me/MY-PROFILE.md", "---\nactive_fronts: [health]\n---\n")
        self.note()
        self.assertTrue(migrate.pending(self.root))
        real, calls = os.replace, []

        def once(*args):
            if calls:
                raise PermissionError("held")
            calls.append(1)
            real(*args)

        for name in ("first", "last"):
            with self.subTest(name), mock.patch.object(migrate.os, "replace", once):
                calls[:] = [] if name == "first" else calls
                self.apply(code=1)
                self.assertTrue(migrate.pending(self.root))
        self.apply()
        self.assertEqual(migrate.pending(self.root), [])
        self.assertFalse((self.root / migrate.MARKER).exists())
        self.assertIn(b"areas/health/log", (self.root / "vault/projects/p/n.md").read_bytes())

    def test_a_capitalised_wikilink_is_rewritten_when_it_names_a_file(self):
        self.note("vault/fronts/health/log.md", "# Log\n")
        self.note("vault/projects/p/Fronts/own.md", "# theirs\n")
        note = self.note(text="[[Fronts/health/log]] [[Vault/Fronts/Health/Log|l]] [[Fronts/own]] [[Fronts/nothing]]\n")
        out = self.apply()
        self.assertEqual(note.read_bytes(), b"[[areas/health/log]] [[Vault/areas/Health/Log|l]] "
                                            b"[[Fronts/own]] [[Fronts/nothing]]\n")
        self.assertIn("vault/projects/p/n.md:1:", out)

    def test_allow_dirty_does_not_need_git(self):
        (self.root / ".git").mkdir()
        self.note("vault/fronts/health/log.md", "# Log\n")
        self.note()
        with mock.patch.object(migrate.subprocess, "run", side_effect=FileNotFoundError("git")):
            self.assertIn("--allow-dirty", self.apply(code=1))
            self.apply("--allow-dirty")

    def test_other_files_naming_the_old_paths_are_listed_and_not_changed(self):
        self.note("vault/fronts/health/log.md", "# Log\n")
        others = {"lint.js": "ok\nglob('fronts/people/*.md')\n", ".cursorrules": "Write to vault/fronts/.\n",
                  ".gemini/x.md": "vault/fronts\n", ".kiro/steering/y.md": "fronts/health\n",
                  ".obsidian/app.json": '{"newFileFolderPath": "vault/fronts"}\n',
                  "tools/p.py": "os.path.join('vault', 'fronts')\n",
                  "areas/garden/skills/water/run.py": "open('vault/fronts/garden/x')\n"}
        skipped = {".brainia/sessions/s.md": "fronts/a\n", "lint.js.backup-20260101-000000": "fronts/a\n",
                   "blob.bin": "\0fronts/a\n", "app/.git/HEAD": "x\n", "app/x.js": "fronts/a\n"}
        for rel, text in {**others, **skipped}.items():
            put(self.root, rel, text)
        out = self.apply()
        for rel in others:
            self.assertIn(f"  {rel}:{2 if rel == 'lint.js' else 1}:", out)
            self.assertEqual((self.root / rel).read_bytes().decode(), others[rel])
        for rel in skipped:
            self.assertNotIn(f"  {rel}:", out)

    def test_the_frameworks_own_files_are_not_rewritten(self):
        self.note("vault/fronts/health/log.md", "# Log\n")
        put(self.root, "brainia-update.sh", 'FRAMEWORK_FILES=(\n  "AGENTS.md"\n)\n')
        note = self.note("AGENTS.md", "If `vault/fronts/` exists, migrate first.\n")
        out = self.apply()
        self.assertEqual(note.read_bytes(), b"If `vault/fronts/` exists, migrate first.\n")
        self.assertNotIn("AGENTS.md", out)

    def test_every_version_of_a_shipped_pack_counts_as_unedited(self):
        if not released(V622):
            self.skipTest("git history needed")
        put(self.base, "x", "x")
        for commit in git(REPO, "log", "--format=%H", V622, "--", "brainia/fronts").decode().split():
            for name in migrate.SHIPPED_PACKS:
                got = subprocess.run(["git", "show", f"{commit}:brainia/fronts/{name}"], cwd=REPO, capture_output=True)
                if got.returncode == 0:
                    for data in (got.stdout, got.stdout.replace(b"\n", b"\r\n")):
                        put(self.base, name, data)
                        self.assertTrue(migrate.unedited(self.base / name), f"{commit[:7]} {name}")
        put(self.base, "health.md", "mine\n")
        self.assertFalse(migrate.unedited(self.base / "health.md"))


class Frontmatter(Folder):
    def test_frontmatter_forms_still_get_their_keys_renamed(self):
        self.note("vault/fronts/health/log.md", "# Log\n")
        forms = {"comment": "# mine\n", "blank": "\n", "parens": "fecha (aprox): 2024\n",
                 "slash": "a/b: c\n", "double": 'desc: "one\ntwo"\n', "single": "l:\n  - 'it''s\nsplit'\n"}
        notes = {k: self.note(f"vault/projects/p/{k}.md", f"---\n{v}front: health\n---\n") for k, v in forms.items()}
        self.apply()
        for name, path in notes.items():
            with self.subTest(name):
                self.assertEqual(path.read_bytes().decode(), f"---\n{forms[name]}area: health\n---\n")

    def test_a_note_that_opens_with_a_rule_keeps_its_words(self):
        self.note("vault/fronts/health/log.md", "# Log\n")
        texts = ["---\n# Heading\nfront: of the house\nand prose\n---\n",
                 "---\n#tag\nfront: of the house\nand prose\n---\n",
                 '---\nsaid: "so\nit went\nthen"\nfront: of the house\nand prose\n---\n']
        notes = [self.note(f"vault/projects/p/{i}.md", t) for i, t in enumerate(texts)]
        self.apply()
        self.assertEqual([n.read_bytes().decode() for n in notes], texts)

    def test_an_ambiguous_block_is_left_alone_and_listed(self):
        self.note("vault/fronts/health/log.md", "# Log\n")
        text = "---\nfront: health\nand then some prose\n---\n"
        unclosed = '---\nx: "never closed\nfront: health\nprose\n---\n'
        notes = [self.note(text=text), self.note("vault/projects/p/u.md", unclosed)]
        out = self.apply()
        self.assertEqual([n.read_bytes().decode() for n in notes], [text, unclosed])
        self.assertIn("vault/projects/p/n.md:2: front:", out)
        self.assertIn("vault/projects/p/u.md:3: front:", out)


class LongNames(Folder):
    def test_a_long_file_name_is_rewritten(self):
        self.note("vault/fronts/health/log.md", "# Log\n")
        note = self.note("vault/projects/p/" + "\u00e9" * 118 + ".md")  # 239 bytes
        real, names = os.replace, []

        def watch(source, destination):
            names.append(os.path.basename(str(source)))
            real(source, destination)

        with mock.patch.object(migrate.os, "replace", watch):
            self.apply()
        self.assertEqual(note.read_bytes(), b"[[areas/health/log]]\n")
        self.assertTrue(names)
        self.assertEqual([n for n in names if len(n.encode("utf-8")) > 255], [])

    def test_leftover_temporaries_are_removed_only_beside_their_original(self):
        self.note("vault/fronts/health/log.md", "# Log\n")
        note = self.note()
        short = self.note("vault/projects/p/" + migrate.temp_path(note).name, "half")
        long = self.note("vault/projects/p/n.md" + migrate.TEMP, "half")
        orphan = self.note("vault/projects/p/" + migrate.temp_path(note.with_name("gone.md")).name, "only")
        self.apply()
        self.assertEqual((short.exists(), long.exists(), orphan.read_bytes()), (False, False, b"only"))


class Planning(Folder):
    def test_planning_does_not_compare_every_move_with_every_other(self):
        for number in range(300):
            self.note(f"vault/fronts/health/{number}.md", "x\n")
        real, calls = pathlib.PurePath.__eq__, []

        def counted(one, other):
            calls.append(1)
            return real(one, other)

        with mock.patch.object(pathlib.PurePath, "__eq__", counted):
            plan = migrate.Plan(self.root)
        self.assertEqual(len(plan.moves), 300)
        self.assertLess(len(calls), 30000)  # linear is about 34 a note; pairwise adds 44850


class ByHand(Folder):
    """A pending sign in a file no run rewrites is named, with the edit that clears it."""

    TEMPLATE = "06-templates/entity-template.md"
    EDIT = 'change "in vault/fronts/people/" to "in vault/areas/people/"'

    def check(self, rel):
        code, out = run(self.root)
        self.assertIn(rel, out)
        out = self.apply(code=1)
        self.assertIn(rel, out)
        self.assertIn(self.EDIT, out)

    def test_a_latin_1_template(self):
        put(self.root, self.TEMPLATE, "<!-- caf\u00e9 in vault/fronts/people/ -->\n".encode("latin-1"))
        self.check(self.TEMPLATE)

    def test_a_linked_templates_folder(self):
        put(self.base / "shared", "entity-template.md", "<!-- in vault/fronts/people/ -->\n")
        link_folder(self.root / "06-templates", self.base / "shared")
        self.check(self.TEMPLATE)

    def test_a_sentence_in_a_code_span(self):
        put(self.root, self.TEMPLATE, "`lives in vault/fronts/people/`\n[[fronts/health/log]]\n")
        self.check(self.TEMPLATE)

    def test_a_sign_a_run_clears_is_not_by_hand(self):
        put(self.root, self.TEMPLATE, "<!-- in vault/fronts/people/ -->\n")
        self.assertNotIn("by hand", self.apply())

    @unittest.skipUnless(shutil.which("bash"), "bash needed")
    def test_the_validator_names_the_edit(self):
        for name in ("validate-agent-surface.sh", "migrate_areas.py", "layout.py", "fileops.py"):
            put(self.root, f"scripts/{name}", (BRAINIA / "scripts" / name).read_bytes().replace(b"\r\n", b"\n"))
        put(self.root, self.TEMPLATE, "`lives in vault/fronts/people/`\n")
        r = subprocess.run(["bash", "scripts/validate-agent-surface.sh"], cwd=self.root, env=ENV,
                           capture_output=True, text=True, encoding="utf-8")
        self.assertIn(self.TEMPLATE, r.stdout)
        self.assertIn(self.EDIT, r.stdout)
        self.assertNotIn("--apply", r.stdout)


class HalfFinished(Folder):
    def test_the_guard_sends_a_waiting_note_to_the_migration_which_then_opens_it(self):
        spec = importlib.util.spec_from_file_location("guard", BRAINIA / "hooks" / "guard-vault-writes.py")
        guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guard)

        def ask(rel):
            payload = {"tool_name": "Edit", "tool_input": {"file_path": str(self.root / rel)}}
            return guard.decide(payload, str(self.root))

        self.note("vault/fronts/health/log.md", "# Log\n")
        self.note("vault/areas/people/x.md", "# x\n")
        (self.root / migrate.MARKER).write_bytes(b"")
        reason = ask("vault/fronts/health/log.md")
        self.assertIn(migrate.command(True), reason)
        self.assertNotIn(os.path.join("areas", "health"), reason)
        self.apply()
        self.assertIsNone(ask("vault/areas/health/log.md"))


class Instructions(unittest.TestCase):
    """The writers no hook stops are told in words."""

    def read(self, rel):
        return (BRAINIA / rel).read_text(encoding="utf-8")

    def test_agents_are_told_to_migrate_before_writing(self):
        # Either migration pending: the areas one (vault/fronts/), then the layout one.
        for rel in ("AGENTS.md", ".claude/agents/people-updater.md"):
            line = re.search(r"(?m)^If `vault/.*migrate_areas\.py.*$", self.read(rel))
            self.assertIsNotNone(line, rel)
            for said in ("`vault/fronts/` exists", "`BRAINIA-VERSION`", "migrate_layout.py"):
                self.assertIn(said, line.group(0), rel)

    def test_the_by_hand_steps_name_every_key(self):
        steps = self.read("LIGHT.md")
        for old, new in migrate.KEYS.items():
            self.assertIn(f"`{old}:` to `{new}:`", steps)


if __name__ == "__main__":
    unittest.main()
