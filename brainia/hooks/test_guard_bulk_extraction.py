"""global-hooks/guard-bulk-extraction.py: deny raw LLM-export reads, stay silent otherwise."""
import json
import pathlib
import subprocess
import sys
import unittest

HOOK = pathlib.Path(__file__).resolve().parent.parent / "global-hooks" / "guard-bulk-extraction.py"


def run(stdin):
    return subprocess.run([sys.executable, str(HOOK)], input=stdin, capture_output=True, text=True)


def read(path, tool="Read"):
    return run(json.dumps({"tool_name": tool, "tool_input": {"file_path": path}}))


class Guard(unittest.TestCase):
    def test_denies_both_patterns(self):
        for p in ("/x/LLM Memories/a.md", "C:\\x\\llm memories\\a.md", "/x/conversations.json"):
            r = read(p)
            self.assertEqual(r.returncode, 0)
            out = json.loads(r.stdout)["hookSpecificOutput"]
            self.assertEqual(out["hookEventName"], "PreToolUse")
            self.assertEqual(out["permissionDecision"], "deny")
            self.assertNotIn("worker", out["permissionDecisionReason"])

    def test_a_session_archive_is_exempt_but_only_a_plain_md_file_outside_an_export_folder(self):
        for p in ("/x/alpha/.brainia/sessions/2026-12-10-claude-aaaaaaaa.md",
                  "C:\\x\\alpha\\.brainia\\sessions\\2026-12-10-claude-aaaaaaaa.md"):
            self.assertEqual((read(p).returncode, read(p).stdout), (0, ""), p)
        for p in ("/x/LLM Memories/y/.brainia/sessions/conversations.json",
                  "/x/LLM Memories/y/.brainia/sessions/2026-12-10-claude-aaaaaaaa.md",
                  "/x/alpha/.brainia/sessions/conversations.json",
                  "/x/alpha/.brainia/sessions/sub/conversations.json"):
            out = json.loads(read(p).stdout)["hookSpecificOutput"]
            self.assertEqual(out["permissionDecision"], "deny", p)

    def test_silence_otherwise(self):
        for r in (read("/x/notes.md"), read("/x/conversations.json", tool="Grep"),
                  read("/x/conversations.jsonl"), run("not json"), run("")):
            self.assertEqual((r.returncode, r.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main()
