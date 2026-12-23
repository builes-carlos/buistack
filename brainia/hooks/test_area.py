"""area.py status on an instance whose activated area lists a skill that no longer ships.
Run: python -m unittest discover -s hooks   (from brainia/)
"""
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

BRAINIA = pathlib.Path(__file__).resolve().parent.parent


class StatusAfterARetirement(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.inst = pathlib.Path(tmp.name).resolve() / "inst"
        (self.inst / "scripts").mkdir(parents=True)
        (self.inst / ".claude" / "skills").mkdir(parents=True)
        for name in ("area.py", "migrate_areas.py", "layout.py", "fileops.py"):
            shutil.copy(BRAINIA / "scripts" / name, self.inst / "scripts" / name)
        shutil.copytree(BRAINIA / "areas", self.inst / "areas", ignore=shutil.ignore_patterns(".activated.json"))

    def status(self):
        return subprocess.run([sys.executable, "scripts/area.py", "status"], cwd=self.inst,
                              capture_output=True, text=True)

    def test_an_area_listing_a_skill_that_no_longer_ships_gets_the_way_out(self):
        (self.inst / "areas" / ".activated.json").write_text(json.dumps({"work": ["team-brief"]}))
        r = self.status()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("python3 scripts/area.py deactivate work", r.stdout)
        self.assertEqual(r.stdout.count("deactivate work"), 1)

    def test_no_hint_when_nothing_is_missing(self):
        (self.inst / "areas" / ".activated.json").write_text("{}")
        r = self.status()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertNotIn("deactivate", r.stdout)


if __name__ == "__main__":
    unittest.main()
