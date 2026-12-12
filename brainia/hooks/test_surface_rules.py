"""Two rules about the shipped skills and agents that nothing else enforces.
Run: python -m unittest discover -s hooks   (from brainia/)
"""
import pathlib
import re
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


if __name__ == "__main__":
    unittest.main()
