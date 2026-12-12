#!/usr/bin/env python3
"""Stub tests for run.py: a fake `claude` stands in for the model, so nothing is billed.

Covers confinement of the command, auth handling, credential cleanup on every exit path,
redaction, caps never counting as passes, unknown costs, path guards, the doctrine hook and the
no-doctrine variant. Run: python3 -m unittest test_run (in this folder). A real `claude` is never
started: PATH is replaced by a directory holding the fake, and HOME by a scratch home.
"""
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import checks  # noqa: E402

RUN = HERE / "run.py"
SECRET = "SECRETSECRET1234567890abcdef"
FAKE = '''#!/usr/bin/env python3
import json, os, subprocess, sys, time
mode = {mode!r}
rec = {{"pid": os.getpid(), "argv": sys.argv[1:], "env_keys": sorted(os.environ), "cwd": os.getcwd(),
        "home": os.environ.get("HOME"), "cfg": os.environ.get("CLAUDE_CONFIG_DIR")}}
open(os.path.join(os.getcwd(), "..", "fake.json"), "w").write(json.dumps(rec))
args = sys.argv
if "--settings" in args and mode != "nohook":
    hook = json.loads(args[args.index("--settings") + 1])["hooks"]["SessionStart"][0]["hooks"][0]["command"]
    r = subprocess.run(hook, shell=True, capture_output=True, text=True)
    if r.returncode:
        sys.exit("hook failed: " + r.stderr)
if mode == "tamper":
    open({real_settings!r}, "a").write("x")
if mode == "sleep":
    subprocess.Popen(["sleep", "60"]); time.sleep(60)
if mode == "stderr":
    sys.stderr.write("auth failed for token " + os.environ.get("CLAUDE_CODE_OAUTH_TOKEN", "") + " and sk-ant-api03-ABCDEFGH12345678 and " + "A" * 40)
    sys.exit(1)
if mode in ("ok", "max_turns", "budget", "nocost", "nohook", "tamper"):
    subprocess.run(["git", "-C", {root!r}, "show", "0211eb9:devaing/STRATEGY.html"], stdout=open("devaing/STRATEGY.html", "w"))
out = {{"type": "result", "subtype": {{"max_turns": "error_max_turns", "budget": "error_max_budget_usd"}}.get(mode, "success"),
        "is_error": False, "num_turns": 7, "duration_ms": 5, "usage": {{"input_tokens": 1}}, "result": "SECRETTEXT"}}
if mode != "nocost":
    out["total_cost_usd"] = 0.25
print(json.dumps(out))
'''


class Harness(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eval-runtest-"))
        self.home = self.tmp / "home"
        (self.home / ".claude").mkdir(parents=True)
        (self.home / ".claude/settings.json").write_text("{}")
        (self.home / ".claude/.credentials.json").write_text(json.dumps({"token": SECRET}))
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        self.work = self.tmp / "work"
        self.results = self.tmp / "results.jsonl"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def fake(self, mode):
        p = self.bin / "claude"
        p.write_text(FAKE.format(mode=mode, root=str(HERE.parents[2]),
                                 real_settings=str(self.home / ".claude/settings.json")))
        p.chmod(0o755)

    def env(self, **extra):
        e = {"PATH": f"{self.bin}:{os.environ['PATH']}", "HOME": str(self.home), "LANG": "C.UTF-8"}
        e.update(extra)
        return e

    def run_cli(self, *args, mode="ok", env=None, check_rc=None, timeout=120):
        self.fake(mode)
        r = subprocess.run([sys.executable, str(RUN), "--tasks", "T2", "--work-dir", str(self.work),
                            "--results", str(self.results), *args],
                           capture_output=True, text=True, env=env or self.env(CLAUDE_CODE_OAUTH_TOKEN="tok-plan-1234567890"),
                           timeout=timeout)
        if check_rc is not None:
            self.assertEqual(r.returncode, check_rc, r.stdout + r.stderr)
        return r

    def rows(self):
        return [json.loads(l) for l in self.results.read_text().splitlines()]


class E1Confinement(Harness):
    def test_agent_gets_no_command_execution_at_all(self):
        r = self.run_cli("--dry-run", "--variants", "none", check_rc=0)
        line = next(l for l in r.stdout.splitlines() if " claude -p " in l)
        self.assertIn("--tools Read,Grep,Glob,Edit,Write ", line)
        self.assertIn("--allowedTools Read Grep Glob Edit Write ", line)
        self.assertIn("--disallowedTools Bash BashOutput KillShell Task Agent WebFetch WebSearch NotebookEdit Skill SlashCommand ", line)
        for flag in ("--strict-mcp-config", "--setting-sources user", "--disable-slash-commands",
                     "--permission-mode acceptEdits", "--no-session-persistence"):
            self.assertIn(flag, line)
        for bad in ("Bash(", "--add-dir", "bypassPermissions", "--mcp-config", "dangerously"):
            self.assertNotIn(bad, line)
        self.assertNotIn("git init", r.stdout)

    def test_the_run_never_gets_a_git_directory_and_grading_never_runs_git(self):
        self.run_cli("--variants", "none", "--keep", check_rc=0)
        self.assertFalse((self.work / "T2-none-1/repo/.git").exists())
        src = (HERE / "checks.py").read_text() + (HERE / "run.py").read_text()
        self.assertNotIn('"git", "init"', src)
        self.assertNotIn('["git"', (HERE / "checks.py").read_text())

    def test_tamper_detector_sees_ignored_files_rc_files_and_claude_config(self):
        import importlib
        run = importlib.import_module("run")
        repo = self.tmp / "fakerepo"
        repo.mkdir()
        subprocess.run(["git", "init", "-q", str(repo)])
        (repo / "ignored.log").write_text("a")
        old_root, old_home, old_cfg = run.ROOT, os.environ.get("HOME"), run.CLAUDE_HOME
        try:
            run.ROOT, run.CLAUDE_HOME = repo, self.home / ".claude"
            os.environ["HOME"] = str(self.home)
            (self.home / ".bashrc").write_text("a")
            base = run.world_state()
            for name, path in (("repo", repo / "ignored.log"), ("repo", repo / ".git/config"),
                               ("rc_files", self.home / ".bashrc"), ("claude_config", self.home / ".claude/settings.json")):
                before = run.world_state()
                path.write_text(path.read_text() + "\n# changed " + name + "\n" if path.name == "config" else "changed " + name)
                self.assertNotEqual(run.world_state()[name], before[name], f"{path} change not detected")
            self.assertEqual(base["rc_files"] == run.world_state()["rc_files"], False)
        finally:
            run.ROOT, run.CLAUDE_HOME = old_root, old_cfg
            os.environ["HOME"] = old_home

    def test_checker_env_has_no_auth_and_home_in_scratch(self):
        os.environ["ANTHROPIC_API_KEY"] = "leak-me-0123456789"
        os.environ["CLAUDE_CODE_OAUTH_TOKEN"] = "leak-me-too-0123456789"
        try:
            g = checks._Grade(HERE, {})
            rc, out = g.run(["python3", "-I", "-c", "import os;print(sorted(os.environ));print(os.environ['HOME'])"])
            g.close()
        finally:
            del os.environ["ANTHROPIC_API_KEY"], os.environ["CLAUDE_CODE_OAUTH_TOKEN"]
        self.assertNotIn("ANTHROPIC", out)
        self.assertNotIn("CLAUDE", out)
        self.assertIn("doctrine-grade-", out)

    def test_checker_never_runs_code_from_the_agent_tree(self):
        marker = self.tmp / "pwned"
        tree = self.tmp / "tree"
        for rel in ("devaing/scripts/gate", "brainia/scripts", "brainia/.claude-plugin"):
            (tree / rel).mkdir(parents=True)
        (tree / "devaing/scripts/gate/doc_lint.py").write_text(f"open({str(marker)!r}, 'w')\n")
        (tree / "brainia/scripts/validate-agent-surface.sh").write_text(f"touch {marker}\n")
        (tree / "brainia/json.py").write_text(f"open({str(marker)!r}, 'w')\n")
        (tree / "brainia/.claude-plugin/plugin.json").write_text("{}")
        trusted = {"devaing/scripts/gate/doc_lint.py": b"print('trusted lint')\n",
                   "brainia/scripts/validate-agent-surface.sh":
                       b'cd "$(dirname "$0")/.." && python3 -m json.tool .claude-plugin/plugin.json >/dev/null\n'}
        lint, surface = checks._scripts(tree, trusted)
        self.assertFalse(marker.exists(), "agent code ran during grading")
        self.assertTrue(lint[0] and surface[0], (lint, surface))

    def test_checker_phase_is_bounded(self):
        g = checks._Grade(HERE, {}, budget=1)
        rc, out = g.run(["python3", "-I", "-c", "import time; time.sleep(30)"])
        g.close()
        self.assertEqual(rc, 1)
        self.assertIn("did not finish", out)

    def test_results_and_work_paths_are_guarded(self):
        for bad in (str(HERE.parents[2] / "r.jsonl"), str(self.home / ".claude" / "r.jsonl")):
            r = self.run_cli("--dry-run", "--results", bad)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("inside, or an ancestor of", r.stderr)
        r = subprocess.run([sys.executable, str(RUN), "--dry-run", "--work-dir", str(HERE.parents[2])],
                           capture_output=True, text=True, env=self.env())
        self.assertNotEqual(r.returncode, 0)
        r = subprocess.run([sys.executable, str(RUN), "--dry-run", "--work-dir", str(HERE.parents[3])],
                           capture_output=True, text=True, env=self.env())
        self.assertIn("ancestor", r.stderr)

    def test_tamper_with_the_owners_settings_stops_the_eval(self):
        r = self.run_cli("--variants", "none", mode="tamper", check_rc=3)
        self.assertEqual(self.rows()[0]["status"], "tamper")
        self.assertFalse(self.rows()[0]["passed"])


class E2Credentials(Harness):
    def test_exactly_one_auth_variable_and_precedence(self):
        self.run_cli("--variants", "none", "--keep", check_rc=0,
                     env=self.env(CLAUDE_CODE_OAUTH_TOKEN="tok-plan-1234567890", ANTHROPIC_API_KEY="key-api-1234567890"))
        rec = json.loads((self.work / "T2-none-1/fake.json").read_text())
        self.assertIn("CLAUDE_CODE_OAUTH_TOKEN", rec["env_keys"])
        self.assertNotIn("ANTHROPIC_API_KEY", rec["env_keys"])
        self.run_cli("--variants", "none", "--keep", check_rc=0, env=self.env(ANTHROPIC_API_KEY="key-api-1234567890"))
        rec = json.loads((self.work / "T2-none-1/fake.json").read_text())
        self.assertIn("ANTHROPIC_API_KEY", rec["env_keys"])
        self.assertEqual(rec["home"], str(self.work / "T2-none-1/home"))

    def test_no_auth_variable_refuses_to_run(self):
        r = self.run_cli("--variants", "none", env=self.env())
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no auth", r.stderr)

    def test_copy_mode_needs_an_explicit_flag(self):
        r = self.run_cli("--auth", "copy-credentials", "--variants", "none")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("--allow-credential-copy", r.stderr)

    def test_keep_never_keeps_credentials(self):
        self.run_cli("--auth", "copy-credentials", "--allow-credential-copy", "--variants", "none", "--keep", check_rc=0, env=self.env())
        self.assertTrue((self.work / "T2-none-1/repo").is_dir())
        left = [p for p in self.work.rglob("*") if p.name == ".credentials.json"]
        self.assertEqual(left, [])
        self.assertNotIn(SECRET, "".join(p.read_text(errors="ignore") for p in self.work.rglob("*") if p.is_file()))

    def test_sigterm_kills_the_child_and_deletes_the_copy(self):
        self.fake("sleep")
        p = subprocess.Popen([sys.executable, str(RUN), "--tasks", "T2", "--variants", "none", "--work-dir", str(self.work),
                              "--results", str(self.results), "--auth", "copy-credentials", "--allow-credential-copy",
                              "--timeout", "100"], env=self.env(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        creds = self.work / "T2-none-1/config/.credentials.json"
        for _ in range(100):
            if creds.exists() and (self.work / "T2-none-1/fake.json").exists():
                break
            time.sleep(0.1)
        self.assertTrue(creds.exists(), "the copy should exist while the run is live")
        time.sleep(0.5)
        p.send_signal(signal.SIGTERM)
        p.wait(timeout=20)
        p.stdout.close()
        p.stderr.close()
        self.assertFalse(creds.exists(), "credentials copy survived SIGTERM")
        time.sleep(0.3)
        alive = subprocess.run(["pgrep", "-f", "sleep 60"], capture_output=True, text=True).stdout.split()
        self.assertEqual(alive, [], "the child's process group survived SIGTERM")

    def test_sigkill_of_the_harness_does_not_orphan_the_child(self):
        self.fake("sleep")
        p = subprocess.Popen([sys.executable, str(RUN), "--tasks", "T2", "--variants", "none", "--work-dir", str(self.work),
                              "--results", str(self.results), "--timeout", "100"], env=self.env(CLAUDE_CODE_OAUTH_TOKEN="tok-plan-1234567890"),
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        rec = self.work / "T2-none-1/fake.json"
        for _ in range(100):
            if rec.exists() and rec.read_text().strip().endswith("}"):
                break
            time.sleep(0.1)
        pid = json.loads(rec.read_text())["pid"]
        os.kill(pid, 0)                       # the child is alive
        p.send_signal(signal.SIGKILL)
        p.wait(timeout=10)
        for _ in range(50):
            try:
                os.kill(pid, 0)
                time.sleep(0.1)
            except ProcessLookupError:
                break
        with self.assertRaises(ProcessLookupError):
            os.kill(pid, 0)
        subprocess.run(["pkill", "-f", "sleep 60"])

    def test_stderr_is_redacted_and_no_token_reaches_the_results(self):
        self.run_cli("--variants", "none", mode="stderr", check_rc=0)
        text = self.results.read_text()
        for secret in ("tok-plan-1234567890", "sk-ant-api03-ABCDEFGH12345678", "A" * 40):
            self.assertNotIn(secret, text)
        self.assertIn("[redacted]", text)
        self.assertNotIn("SECRETTEXT", text)


class E3Caps(Harness):
    def test_caps_are_recorded_and_never_pass(self):
        for mode, status in (("max_turns", "max_turns"), ("budget", "budget")):
            self.results.unlink(missing_ok=True)
            self.run_cli("--variants", "none", mode=mode, check_rc=0)
            row = self.rows()[0]
            self.assertEqual(row["status"], status)
            self.assertTrue(row["check_passed"], "the tree was fixed, the checker passes")
            self.assertFalse(row["passed"], "a capped run must never count as a pass")

    def test_timeout_is_recorded_and_not_a_pass(self):
        r = self.run_cli("--variants", "none", "--timeout", "2", mode="sleep", check_rc=0)
        row = self.rows()[0]
        self.assertEqual((row["status"], row["passed"]), ("timeout", False))
        self.assertIn("timeout:1", r.stdout)
        subprocess.run(["pkill", "-f", "sleep 60"])

    def test_unknown_cost_is_shown_as_unknown(self):
        r = self.run_cli("--variants", "none", mode="nocost", check_rc=0)
        self.assertIn("unknown", r.stdout)
        self.assertIn("1 cost(s) unknown", r.stdout)
        self.assertNotIn("0.00", r.stdout)
        self.assertIsNone(self.rows()[0]["cost_usd"])

    def test_clean_run_passes_and_table_has_a_status_column(self):
        r = self.run_cli("--variants", "none", check_rc=0)
        self.assertTrue(self.rows()[0]["passed"])
        self.assertIn("status", r.stdout)
        self.assertIn("ok:1", r.stdout)


class E5Variants(Harness):
    def test_hook_command_quotes_paths_with_spaces(self):
        d = self.tmp / "dir with space"
        d.mkdir()
        doc = d / "my doctrine.md"
        doc.write_text("# Candidate\n- a rule\n")
        self.run_cli("--variants", str(doc), "--keep", check_rc=0)
        self.assertTrue((self.work / "T2-my doctrine-1/hook-fired").exists())

    def test_hook_that_never_fires_invalidates_the_run_loudly(self):
        r = self.run_cli("--variants", "main", mode="nohook", check_rc=3)
        self.assertEqual(self.rows()[0]["status"], "hook_not_fired")
        self.assertFalse(self.rows()[0]["passed"])
        self.assertIn("STOPPED", r.stderr)

    def test_hook_that_cannot_read_its_file_fails_before_the_run(self):
        empty = self.tmp / "empty.md"
        empty.write_text("")
        r = self.run_cli("--variants", str(empty))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("doctrine hook does not work", r.stderr)
        self.assertTrue(not self.results.exists() or self.results.read_text() == "")

    def test_main_variant_runs_with_the_hook(self):
        self.run_cli("--variants", "main", check_rc=0)
        self.assertEqual(self.rows()[0]["status"], "ok")

    def test_none_reduces_the_doctrine_to_headings(self):
        self.run_cli("--variants", "none", "--keep", check_rc=0)
        repo = self.work / "T2-none-1/repo"
        for f in ("devaing/DOCTRINE.md", *[p.relative_to(repo).as_posix() for p in (repo / "harnessing/doctrine").glob("*.md")]):
            lines = [l for l in (repo / f).read_text().splitlines() if l.strip()]
            self.assertTrue(lines and all(l.startswith("#") for l in lines), f)
        self.assertTrue((repo / "harnessing/agents/faber.md").read_text().count("\n") > 5, "role files stay")
        shutil.rmtree(self.work)
        self.run_cli("--variants", "none", "--keep", "--keep-doctrine-files", check_rc=0)
        self.assertTrue(any(not l.startswith("#") for l in (self.work / "T2-none-1/repo/devaing/DOCTRINE.md").read_text().splitlines() if l.strip()))


if __name__ == "__main__":
    unittest.main()
