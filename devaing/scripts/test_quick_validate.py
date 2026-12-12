"""Tests for scripts/quick_validate.py. Run from devaing/: python -m unittest scripts.test_quick_validate

Each case writes a SKILL.md into a temporary folder and checks the verdict. Where PyYAML is
importable, the accepted fixtures are also loaded with it, to show the reader agrees with a
real YAML parser on what is valid."""

import tempfile
import unittest
from pathlib import Path

from scripts.quick_validate import validate_skill

try:
    import yaml
except ImportError:  # the reader must work without it
    yaml = None

GOOD_DESC = '"Implement the next slice: a GitHub issue or a direct task."'


def check(frontmatter, raw=None):
    with tempfile.TemporaryDirectory() as d:
        text = raw if raw is not None else f"---\n{frontmatter}\n---\n\nbody\n"
        Path(d, "SKILL.md").write_bytes(text.encode("utf-8"))
        return validate_skill(d)


class Accepts(unittest.TestCase):
    cases = {
        "plain": "name: my-skill\ndescription: Does a thing",
        "double quoted with colon": f"name: my-skill\ndescription: {GOOD_DESC}",
        "single quoted": "name: my-skill\ndescription: 'It''s a: thing # ok'",
        "folded block": "name: my-skill\ndescription: >\n  first line\n  second line",
        "literal block": "name: my-skill\ndescription: |-\n  first\n  second",
        "multi-line quoted": 'name: my-skill\ndescription: "first\nsecond"',
        "block list": "name: my-skill\ndescription: x\nallowed-tools:\n- Bash\n- Read",
        "indented block list": "name: my-skill\ndescription: x\nallowed-tools:\n  - Bash\n  - Read",
        "flow list": "name: my-skill\ndescription: x\nallowed-tools: [Bash, Read]",
        "nested metadata": "name: my-skill\ndescription: x\nmetadata:\n  version: 1\n  owner: me",
        "anchor": "name: my-skill\ndescription: x\nlicense: &l MIT",
        "comment line": "# note\nname: my-skill\ndescription: x",
        "digits in name": "name: v2-tool\ndescription: x",
        "compatibility": "name: my-skill\ndescription: x\ncompatibility: claude code",
    }

    def test_accepted(self):
        for label, fm in self.cases.items():
            with self.subTest(label):
                ok, msg = check(fm)
                self.assertTrue(ok, msg)

    @unittest.skipIf(yaml is None, "PyYAML not installed")
    def test_agrees_with_pyyaml(self):
        for label, fm in self.cases.items():
            with self.subTest(label):
                self.assertIsInstance(yaml.safe_load(fm), dict)

    def test_crlf_and_bare_cr(self):
        self.assertTrue(check(None, "---\r\nname: my-skill\r\ndescription: x\r\n---\r\n")[0])
        self.assertTrue(check(None, '---\nname: my-skill\ndescription: "a\r"\n---\n')[0])


class Rejects(unittest.TestCase):
    cases = {
        "plain scalar with colon-space":
            "name: my-skill\ndescription: Implement the next vertical slice end-to-end: a GitHub issue",
        "plain scalar with space-hash is a comment risk": "name: my-skill\ndescription: fix issue #12 now",
        "unterminated double quote": 'name: my-skill\ndescription: "never closed',
        "unterminated single quote": "name: my-skill\ndescription: 'never closed",
        "text after closing quote": 'name: my-skill\ndescription: "x" y',
        "tab indented line": "name: my-skill\ndescription: x\nmetadata:\n\tk: v",
        "empty description": "name: my-skill\ndescription:",
        "blank quoted description": "name: my-skill\ndescription: ''",
        "numeric name": "name: 123\ndescription: x",
        "bool name": "name: yes\ndescription: x",
        "list name": "name:\n- a\ndescription: x",
        "flow list description": "name: my-skill\ndescription: [a, b]",
        "numeric description": "name: my-skill\ndescription: 42",
        "null description": "name: my-skill\ndescription: null",
        "alias as name": "name: *n\ndescription: x",
        "missing name": "description: x",
        "missing description": "name: my-skill",
        "unknown key": "name: my-skill\ndescription: x\nauthor: me",
        "uppercase name": "name: My-Skill\ndescription: x",
        "underscore name": "name: my_skill\ndescription: x",
        "leading hyphen": "name: -my-skill\ndescription: x",
        "double hyphen": "name: my--skill\ndescription: x",
        "name too long": f"name: {'a' * 65}\ndescription: x",
        "description too long": f"name: my-skill\ndescription: {'a' * 1025}",
        "angle brackets": 'name: my-skill\ndescription: "use <this>"',
        "compatibility too long": f"name: my-skill\ndescription: x\ncompatibility: {'a' * 501}",
        "compatibility not text": "name: my-skill\ndescription: x\ncompatibility: [a]",
        "duplicate key": "name: my-skill\nname: other\ndescription: x",
        "unbalanced flow list": "name: my-skill\ndescription: x\nallowed-tools: [Bash",
        "stray indented line": "name: my-skill\ndescription: x\n   junk",
        "plain value that is a block list item": "name: my-skill\ndescription: - x",
        "plain value that is a complex key": "name: my-skill\ndescription: ? x",
        "plain value that is an anchor": "name: my-skill\ndescription: & x",
    }

    def test_rejected(self):
        for label, fm in self.cases.items():
            with self.subTest(label):
                ok, msg = check(fm)
                self.assertFalse(ok, f"accepted: {fm!r}")
                self.assertTrue(msg)

    def test_fences(self):
        body = "name: my-skill\ndescription: x"
        for label, raw in {
            "no frontmatter": "# just a heading\n",
            "empty file": "",
            "opening fence with trailing space": f"--- \n{body}\n---\n",
            "closing fence indented": f"---\n{body}\n  ---\n",
            "closing fence with trailing space": f"---\n{body}\n--- \n",
            "no closing fence": f"---\n{body}\n",
            "text before the fence": f"\n---\n{body}\n---\n",
        }.items():
            with self.subTest(label):
                self.assertFalse(check(None, raw)[0])

    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(validate_skill(d)[0])


class RealSkills(unittest.TestCase):
    def test_every_devaing_skill_is_valid(self):
        root = Path(__file__).resolve().parent.parent / "skills"
        folders = sorted(p for p in root.iterdir() if (p / "SKILL.md").exists())
        self.assertTrue(folders)
        for folder in folders:
            with self.subTest(folder.name):
                ok, msg = validate_skill(folder)
                self.assertTrue(ok, msg)


if __name__ == "__main__":
    unittest.main()
