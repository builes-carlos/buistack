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
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest import mock
from urllib.parse import unquote

BRAINIA = pathlib.Path(__file__).resolve().parent.parent
REPO = BRAINIA.parent
V621 = "7fcb265"  # main when brainia was 6.2.1
V622 = "712917a"  # main when brainia was 6.2.2: the last release with fronts

_spec = importlib.util.spec_from_file_location("migrate_areas", BRAINIA / "scripts" / "migrate_areas.py")
migrate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(migrate)

ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")


def git(cwd, *args):
    return subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t",
                           "-c", "core.autocrlf=false", *args], cwd=cwd,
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

        code, out = self.validate()
        self.assertEqual(code, 0, out)
        status = subprocess.run([sys.executable, "scripts/area.py", "status"], cwd=self.copy,
                                env=ENV, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(status.returncode, 0, status.stdout)
        self.assertIn("water: installed, matches staged source", status.stdout)
        self.assertNotIn("pending migration", status.stdout)

        code, out = run(self.copy, "--apply")
        self.assertEqual(code, 0, out)
        self.assertIn("nothing to migrate", out)
        self.assertEqual(snapshot(self.copy), after)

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
                     "- **vault/fronts/people/**", "> see vault/fronts/health/, not `vault/fronts/a`"]
        kept = ["../x/vault/fronts/a", "D:/x/vault/fronts/a", "~/x/vault/fronts/a", "app/vault/fronts/a",
                "old-vault/fronts/a", "https://example.com/vault/fronts/a",
                "https://example.com/?dir=vault/fronts/a", "`ls vault/fronts/`", "``cd vault/fronts/``",
                "the fronts of vault and fronts/", "```\nls vault/fronts/\n```", "~~~\nvault/fronts/\n~~~"]
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp).resolve() / "instance"
            note = "\n\n".join(rewritten + kept) + "\n"
            put(root, "vault/projects/p/n.md", note)
            code, out = run(root, "--apply")
            self.assertEqual(code, 0, out)
            expected = [line.replace("vault/fronts/", "vault/areas/") for line in rewritten]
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

    def install_light(self, dest, *extra):
        r = subprocess.run([sys.executable, str(BRAINIA / "install.py"), "--instance", str(dest),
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
        (inst / "vault" / "fronts").rmdir()
        self.assertEqual(ask("vault/areas/health/x.md"), "")

    def test_area_py_says_the_migration_is_pending(self):
        inst = self.base / "inst"
        for name in ("area.py", "migrate_areas.py"):
            put(inst, f"scripts/{name}", (BRAINIA / "scripts" / name).read_bytes())
        shutil.copytree(BRAINIA / "areas", inst / "areas")
        (inst / "vault" / "fronts").mkdir(parents=True)
        r = subprocess.run([sys.executable, "scripts/area.py", "status"], cwd=inst, env=self.env,
                           capture_output=True, text=True)
        self.assertIn("python3 scripts/migrate_areas.py --apply", r.stdout)


if __name__ == "__main__":
    unittest.main()
