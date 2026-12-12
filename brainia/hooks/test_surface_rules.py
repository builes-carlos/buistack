"""Two rules about the shipped skills and agents that nothing else enforces.
Run: python -m unittest discover -s hooks   (from brainia/)
"""
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

BRAINIA = pathlib.Path(__file__).resolve().parent.parent


class SurfaceRules(unittest.TestCase):
    def test_a_light_vault_is_told_apart_by_the_missing_version_file_alone(self):
        # install.py --light copies no LIGHT.md, so a test that needs it never matches.
        for path in sorted((BRAINIA / ".claude").rglob("*.md")):
            text = path.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"LIGHT\.md`? present", str(path))
            for m in re.finditer(r"\(no `BRAINIA-VERSION` file[^)]*\)", text):
                self.assertIn("instance root", m.group(0), str(path))

    def test_every_agent_carries_a_model(self):
        # harnessing's dispatch guard denies a dispatch whose model is not determined.
        agents = sorted((BRAINIA / ".claude" / "agents").glob("*.md"))
        self.assertTrue(agents)
        for path in agents:
            head = path.read_text(encoding="utf-8").split("---")[1]
            self.assertRegex(head, r"(?m)^model:\s*\S+", str(path))


class FrontLocalProfiles(unittest.TestCase):
    """The profiles field is kept as a front-local mechanism; no shipped front uses it."""

    def test_no_shipped_front_declares_or_carries_profiles(self):
        for pack in sorted((BRAINIA / "fronts").glob("*.md")):
            if pack.name.startswith("_"):
                continue
            self.assertRegex(pack.read_text(encoding="utf-8"), r"(?m)^profiles: \[\]$", str(pack))
        self.assertEqual([p.name for p in (BRAINIA / "fronts").glob("*/profiles")], [])

    def test_the_validator_accepts_a_front_that_declares_a_profile_file_that_exists(self):
        with tempfile.TemporaryDirectory() as tmp:
            inst = pathlib.Path(tmp) / "inst"
            for rel in ("scripts", "fronts", ".claude", "docs", ".claude-plugin"):
                shutil.copytree(BRAINIA / rel, inst / rel)
            for rel in ("marketplace-entry.json", "AGENTS.md"):
                if (BRAINIA / rel).is_file():
                    shutil.copy(BRAINIA / rel, inst / rel)
            pack = inst / "fronts" / "health.md"
            pack.write_text(pack.read_text(encoding="utf-8").replace("profiles: []", "profiles: [sleep]"),
                            encoding="utf-8")

            def front_line():
                r = subprocess.run(["bash", "scripts/validate-agent-surface.sh"], cwd=inst,
                                   capture_output=True, text=True)
                return "\n".join(l for l in r.stdout.splitlines() if "front" in l.lower())

            self.assertIn("declared profile sleep has no fronts/health/profiles/sleep.md", front_line())
            (inst / "fronts" / "health" / "profiles").mkdir(parents=True)
            (inst / "fronts" / "health" / "profiles" / "sleep.md").write_text("# Sleep\n", encoding="utf-8")
            self.assertNotIn("FAIL: front health", front_line())


if __name__ == "__main__":
    unittest.main()
