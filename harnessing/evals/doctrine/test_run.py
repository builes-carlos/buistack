#!/usr/bin/env python3
"""Stub tests for run.py: a fake `claude` stands in for the model, so nothing is billed.

Covers confinement of the command, auth handling, credential cleanup on every exit path,
redaction, caps never counting as passes, unknown costs, path guards, the doctrine hook and the
no-doctrine variant. Run: python3 -m unittest test_run (in this folder). A real `claude` is never
started: PATH is replaced by a directory holding the fake, and HOME by a scratch home.
"""
import importlib.util
import io
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import checks  # noqa: E402

RUN = HERE / "run.py"
SECRET = "SECRETSECRET1234567890abcdef"
WIN = sys.platform == "win32"


def build_launcher_exe(dest, script):
    """Windows: a real claude.exe that runs `script`. CreateProcess starts only .exe files and a .cmd
    shim would go through cmd.exe, which is exactly what run.resolve_claude refuses; so the fake is built
    the way pip builds pip.exe: its vendored distlib launcher, then a shebang, then a zipapp."""
    spec = importlib.util.find_spec("pip._vendor.distlib")
    if spec is None:
        raise unittest.SkipTest("needs pip's vendored distlib launcher to build a fake claude.exe")
    arm = platform.machine().lower() in ("arm64", "aarch64")
    launcher = (Path(spec.submodule_search_locations[0]) / ("t64-arm.exe" if arm else "t64.exe")).read_bytes()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("__main__.py", script)
    Path(dest).write_bytes(launcher + b"#!" + sys.executable.encode() + b"\n" + buf.getvalue())


def pid_alive(pid):
    if WIN:    # os.kill(pid, 0) would terminate the process on Windows
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
        return str(pid) in out.split()
    # os.kill(pid, 0) succeeds on a zombie (a process killed but not yet reaped, e.g. an orphan in a
    # container with no init), so the state is read instead
    try:
        with open(f"/proc/{pid}/stat", encoding="utf-8", errors="replace") as f:
            return f.read().rsplit(")", 1)[1].split()[0] not in ("Z", "X")
    except OSError:
        pass
    if os.path.isdir("/proc/self"):         # /proc is there and has no such pid
        return False
    r = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True)    # macOS
    return bool(r.stdout.strip()) and not r.stdout.strip().startswith("Z")


def wait_dead(pid, timeout=10):
    """True once `pid` is gone, polling until the deadline: a kill is asynchronous, and a fixed sleep
    flakes on a loaded runner."""
    deadline = time.monotonic() + timeout
    while pid_alive(pid):
        if time.monotonic() > deadline:
            return False
        time.sleep(0.1)
    return True


FAKE = '''#!/usr/bin/env python3
import json, os, subprocess, sys, time
mode = {mode!r}
rec = {{"pid": os.getpid(), "argv": sys.argv[1:], "env_keys": sorted(os.environ), "cwd": os.getcwd(),
        "home": os.environ.get("HOME"), "cfg": os.environ.get("CLAUDE_CONFIG_DIR")}}
open(os.path.join(os.getcwd(), "..", "fake.json"), "w").write(json.dumps(rec))
args = sys.argv
if "--settings" in args and mode != "nohook":
    hook = json.loads(args[args.index("--settings") + 1])["hooks"]["SessionStart"][0]["hooks"][0]["command"]
    # Claude Code runs hook commands through bash; on Windows that is Git Bash, never cmd
    r = subprocess.run([{bash!r}, "-c", hook] if {bash!r} else hook, shell=not {bash!r}, capture_output=True, text=True)
    if r.returncode:
        sys.exit("hook failed: " + r.stderr)
if mode == "dotclaude":
    os.makedirs(".claude/agents", exist_ok=True)
if mode == "tamper":
    open({real_settings!r}, "a").write("x")
if mode == "sleep":
    if os.name == "nt":
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        open(os.path.join(os.getcwd(), "..", "child.pid"), "w").write(str(child.pid))
    else:
        subprocess.Popen(["sleep", "60"])
    time.sleep(60)
if mode == "stderr":
    sys.stderr.write("auth failed for token " + os.environ.get("CLAUDE_CODE_OAUTH_TOKEN", "") + " and sk-ant-api03-ABCDEFGH12345678 and " + "A" * 40)
    sys.exit(1)
if mode in ("ok", "dotclaude", "max_turns", "budget", "nocost", "nohook", "tamper"):
    subprocess.run(["git", "-C", {root!r}, "show", "0211eb9:devaing/STRATEGY.html"], stdout=open("devaing/STRATEGY.html", "w"))
if mode == "sleepless":
    print("{{}}")
    sys.exit(0)
if mode == "stream":
    def ev(**kw):
        print(json.dumps(kw))
    n = [0]
    def use(role, parent=None, ok=True, answer=True):
        n[0] += 1
        tid = "toolu_%d" % n[0]
        ev(type="assistant", parent_tool_use_id=parent,
           message={{"content": [{{"type": "tool_use", "id": tid, "name": "Agent", "input": {{"subagent_type": role, "prompt": "SECRETTEXT"}}}}]}})
        if answer and ok and parent is None:
            ev(type="system", subtype="task_progress", tool_use_id=tid, task_id="a" + tid, subagent_type=role,
               usage={{"total_tokens": 400, "tool_uses": 1, "duration_ms": 10}})
            ev(type="system", subtype="task_notification", tool_use_id=tid, task_id="a" + tid, status="completed",
               usage={{"total_tokens": 1000, "tool_uses": 2, "duration_ms": 50}})
        if answer:
            ev(type="user", parent_tool_use_id=parent,
               message={{"content": [{{"type": "tool_result", "tool_use_id": tid, "is_error": not ok, "content": "SECRETTEXT"}}]}})
    ev(type="system", subtype="init")
    use("faber"); use("faber"); use("testarossa"); use("weird role; rm -rf /")
    use("faber", ok=False); use("testarossa", answer=False); use("faber", parent="toolu_1")
    ev(type="assistant", parent_tool_use_id=None, message={{"content": [{{"type": "text", "text": "SECRETTEXT"}}]}})
    ev(type="assistant", parent_tool_use_id=None, message={{"content": [{{"type": "text",
       "text": "leak " + os.environ.get("CLAUDE_CODE_OAUTH_TOKEN", "") + " sk-ant-api03-ABCDEFGH12345678"}}]}})
    ev(type="result", subtype="success", is_error=False, num_turns=9, duration_ms=5, total_cost_usd=0.5,
       usage={{"input_tokens": 1}}, result="SECRETTEXT",
       modelUsage={{"claude-sonnet-5-5": {{"inputTokens": 10, "outputTokens": 500, "cacheReadInputTokens": 7,
                                           "cacheCreationInputTokens": 3, "thinkingTokens": 40, "costUSD": 0.4}},
                    "claude-opus-5-5": {{"inputTokens": 1, "outputTokens": 90, "cacheReadInputTokens": 0,
                                         "cacheCreationInputTokens": 0, "thinkingTokens": 0, "costUSD": 0.1}}}},
       subagent_stats={{"spawned": 4, "completed": 3, "failed": 1}})
    sys.exit(0)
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
        script = FAKE.format(mode=mode, root=str(HERE.parents[2]), real_settings=str(self.home / ".claude/settings.json"),
                             bash=str(checks.git_bash()) if WIN else None)
        if WIN:
            build_launcher_exe(self.bin / "claude.exe", script)
            return
        p = self.bin / "claude"
        p.write_text(script)
        p.chmod(0o755)

    def env(self, **extra):
        e = {"PATH": f"{self.bin}{os.pathsep}{os.environ['PATH']}", "HOME": str(self.home), "LANG": "C.UTF-8"}
        if WIN:     # Path.home() reads USERPROFILE; Python will not start without SYSTEMROOT
            e.update({k: os.environ[k] for k in checks.WIN_ENV if k in os.environ}, USERPROFILE=str(self.home))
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
    def test_dry_run_says_what_it_would_launch_the_way_the_real_run_resolves_it(self):
        r = self.run_cli("--dry-run", "--variants", "none", check_rc=0)
        self.assertIn("# claude would be launched as: claude", r.stdout)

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
        src = (HERE / "checks.py").read_text(encoding="utf-8") + (HERE / "run.py").read_text(encoding="utf-8")
        self.assertNotIn('"git", "init"', src)
        self.assertNotIn('["git"', (HERE / "checks.py").read_text(encoding="utf-8"))

    def test_tamper_detector_sees_ignored_files_rc_files_and_claude_config(self):
        import importlib
        run = importlib.import_module("run")
        repo = self.tmp / "fakerepo"
        repo.mkdir()
        subprocess.run(["git", "init", "-q", str(repo)])
        (repo / "ignored.log").write_text("a")
        old_root, old_cfg = run.ROOT, run.CLAUDE_HOME
        old_env = {k: os.environ.get(k) for k in ("HOME", "USERPROFILE")}
        try:
            run.ROOT, run.CLAUDE_HOME = repo, self.home / ".claude"
            os.environ["HOME"] = str(self.home)
            os.environ["USERPROFILE"] = str(self.home)      # what Path.home() reads on Windows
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
            for k, v in old_env.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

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
        """POSIX: SIGTERM. Windows has no deliverable SIGTERM (it terminates the process outright, with no
        handler run), so the same path is exercised with Ctrl+Break, which run.py handles as SIGBREAK."""
        if WIN:
            import ctypes
            if not ctypes.windll.kernel32.GetConsoleWindow():
                self.skipTest("Ctrl+Break reaches only processes on the same console; this one has none "
                              "(test_cleanup_kills_the_process_tree_and_deletes_the_copy covers the cleanup itself)")
        self.fake("sleep")
        extra = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if WIN else {}
        p = subprocess.Popen([sys.executable, str(RUN), "--tasks", "T2", "--variants", "none", "--work-dir", str(self.work),
                              "--results", str(self.results), "--auth", "copy-credentials", "--allow-credential-copy",
                              "--timeout", "100"], env=self.env(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                             **extra)
        creds = self.work / "T2-none-1/config/.credentials.json"
        for _ in range(100):
            if creds.exists() and (self.work / "T2-none-1/fake.json").exists():
                break
            time.sleep(0.1)
        self.assertTrue(creds.exists(), "the copy should exist while the run is live")
        time.sleep(0.5)
        if WIN:
            for _ in range(100):
                if (self.work / "T2-none-1/child.pid").exists() and (self.work / "T2-none-1/child.pid").read_text().strip():
                    break
                time.sleep(0.1)
            child = int((self.work / "T2-none-1/child.pid").read_text())
            p.send_signal(signal.CTRL_BREAK_EVENT)
        else:
            p.send_signal(signal.SIGTERM)
        p.wait(timeout=20)
        p.stdout.close()
        p.stderr.close()
        self.assertFalse(creds.exists(), "credentials copy survived SIGTERM")
        time.sleep(0.3)
        if WIN:
            self.assertTrue(wait_dead(child), "the child's process tree survived Ctrl+Break")
        else:
            alive = subprocess.run(["pgrep", "-f", "sleep 60"], capture_output=True, text=True).stdout.split()
            self.assertEqual(alive, [], "the child's process group survived SIGTERM")

    @unittest.skipIf(WIN, "POSIX variant (PR_SET_PDEATHSIG); on Windows the Job Object does this, see test_a_harness_killed_outright_takes_its_child_with_it")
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
        r = self.run_cli("--variants", "none", "--timeout", "2", *(["--keep"] if WIN else []), mode="sleep", check_rc=0)
        row = self.rows()[0]
        self.assertEqual((row["status"], row["passed"]), ("timeout", False))
        self.assertIn("timeout:1", r.stdout)
        if WIN:
            time.sleep(0.3)
            self.assertTrue(wait_dead(int((self.work / "T2-none-1/child.pid").read_text())),
                            "the timeout left the child's process tree running")
        else:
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
        self.assertNotIn(b"\r", self.results.read_bytes(), "the results file is LF on every platform")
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


def argparse_ns(**kw):
    import argparse
    return argparse.Namespace(**kw)


class E6LeadMode(Harness):
    """Eval 2: a lead with the Agent tool, the crew installed in the scratch HOME, dispatches counted."""

    def setUp(self):
        super().setUp()
        import run
        self.run_mod = run

    def lead(self, *args, **kw):
        return self.run_cli("--mode", "lead", "--tasks", "L2", *args, **kw)

    def cmd_line(self, *args):
        r = self.lead("--dry-run", "--max-total-usd", "20", *args, check_rc=0)
        return r, next(l for l in r.stdout.splitlines() if " claude -p " in l)

    def test_lead_gets_agent_and_still_no_bash_web_or_mcp(self):
        r, line = self.cmd_line("--variants", "main")
        self.assertIn("--tools Read,Grep,Glob,Edit,Write,Agent ", line)
        self.assertIn("--allowedTools Read Grep Glob Edit Write Agent ", line)
        denied = line.split("--disallowedTools ")[1].split(" --")[0].split()
        for t in ("Bash", "BashOutput", "KillShell", "WebFetch", "WebSearch", "NotebookEdit", "Skill", "SlashCommand"):
            self.assertIn(t, denied)
        for t in ("Agent", "Task"):
            self.assertNotIn(t, denied)
        for flag in ("--strict-mcp-config", "--setting-sources user", "--disable-slash-commands",
                     "--permission-mode acceptEdits", "--output-format stream-json", "--verbose"):
            self.assertIn(flag, line)
        for bad in ("Bash(", "--add-dir", "bypassPermissions", "--mcp-config", "dangerously"):
            self.assertNotIn(bad, line)

    def test_dry_run_prints_commands_and_an_estimate_and_runs_nothing(self):
        r = self.lead("--dry-run", "--tasks", "L1,L2", "--max-total-usd", "20", check_rc=0)
        self.assertEqual(r.stdout.count("## run "), 4)
        self.assertEqual(r.stdout.count("# estimate for this run"), 4)
        total = re.search(r"ESTIMATE TOTAL: about \$([\d.]+), high \$([\d.]+); hard ceiling \$([\d.]+)", r.stdout)
        self.assertTrue(total, r.stdout[-400:])
        self.assertLess(float(total.group(2)), 20)
        self.assertFalse(self.work.exists(), "a dry run must not create the work dir")
        self.assertFalse(self.results.exists())

    def test_the_stops_earlier_note_only_when_the_high_total_exceeds_the_cap(self):
        roomy = self.lead("--dry-run", "--max-total-usd", "20", check_rc=0).stdout
        self.assertNotIn("stops launching", roomy)
        tight = self.lead("--dry-run", "--max-total-usd", "0.5", check_rc=0).stdout
        self.assertIn("stops launching before a run whose cap would exceed it", tight)

    def test_real_lead_runs_need_a_total_budget(self):
        r = self.lead("--variants", "none")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("--max-total-usd", r.stderr)
        self.assertFalse(self.results.exists())

    def test_main_registers_the_guard_none_does_not_and_both_get_the_sanitised_crew(self):
        self.lead("--variants", "main,none", "--max-total-usd", "20", "--keep", mode="stream", check_rc=0)
        for v, guard in (("main", True), ("none", False)):
            d = self.work / f"L2-{v}-1"
            self.assertEqual((d / "guard_agent_dispatch.py").exists(), guard)
            self.assertFalse((d / "config").exists(), "the config dir is removed after the run, --keep or not")
            for agents in (d / "home/.claude/agents",):
                names = sorted(p.stem for p in agents.glob("*.md"))
                self.assertEqual(names, ["faber", "gaudi", "janus", "marcopolo", "testarossa"])
                for p in agents.glob("*.md"):
                    tools = re.search(r"^tools:(.*)$", p.read_text(), re.M).group(1)
                    self.assertTrue(set(t.strip() for t in tools.split(",")) <= {"Read", "Grep", "Glob", "Edit", "Write"}, p)
            rec = json.loads((d / "fake.json").read_text())
            settings = json.loads(rec["argv"][rec["argv"].index("--settings") + 1]) if guard else None
            self.assertEqual(guard, settings is not None and "PreToolUse" in settings["hooks"])

    def test_the_real_crew_definitions_are_untouched_by_a_run(self):
        before = {p.name: p.read_bytes() for p in (HERE.parents[1] / "agents").glob("*.md")}
        self.lead("--variants", "none", "--max-total-usd", "20", mode="stream", check_rc=0)
        self.assertEqual(before, {p.name: p.read_bytes() for p in (HERE.parents[1] / "agents").glob("*.md")})

    def test_dispatches_rounds_and_reuse_are_counted_and_nothing_else_is_kept(self):
        r = self.lead("--variants", "none", "--max-total-usd", "20", mode="stream", check_rc=0)
        row = self.rows()[0]
        self.assertEqual((row["dispatches"], row["denied_dispatches"], row["nested_dispatches"]), (4, 2, 1))
        self.assertEqual((row["refused_dispatches"], row["unanswered_dispatches"]), (1, 1), "is_error result vs no result at all")
        self.assertEqual(row["by_type"], {"faber": 2, "testarossa": 1, "other": 1})
        self.assertEqual(row["repeat_dispatches"], 1)
        self.assertNotIn("reuses", row)
        self.assertEqual(row["rounds"], 2)        # one builder re-dispatch + one verifier pass
        self.assertEqual((row["cost_usd"], row["turns"], row["mode"], row["status"]), (0.5, 9, "lead", "ok"))
        self.assertFalse(row["passed"], "the fake edits nothing, so the checker fails")
        self.assertNotIn("SECRETTEXT", self.results.read_text() + r.stdout)
        self.assertIn("disp", r.stdout)

    def test_no_result_event_is_no_output_and_not_a_pass(self):
        self.lead("--variants", "none", "--max-total-usd", "20", mode="sleepless", check_rc=0)
        self.assertEqual(self.rows()[0]["status"], "no_output")
        self.assertFalse(self.rows()[0]["passed"])

    def test_total_budget_stops_launching_runs(self):
        # each run costs 0.5 in the fake and is reserved at its per-run cap of 1: the third run would find
        # 1.0 spent + 1 reserved > 1.8
        r = self.lead("--variants", "none,main", "--repeats", "2", "--max-total-usd", "1.8",
                      "--max-budget-usd", "1", mode="stream")
        self.assertEqual(r.returncode, 4, r.stdout + r.stderr)
        self.assertIn("would be exceeded", r.stderr)
        self.assertEqual(len(self.rows()), 2)

    def test_the_reserve_is_the_per_run_cap_whatever_the_estimate(self):
        # the estimate of this run is far below 2.0, but a run may spend up to its cap of 3: nothing launches
        r = self.lead("--variants", "none", "--max-total-usd", "2", mode="stream")
        self.assertEqual(r.returncode, 4)
        self.assertFalse(self.results.exists() and self.results.read_text())

    def test_earlier_rows_in_the_results_file_count_against_the_total(self):
        self.results.write_text(json.dumps({"task": "L2", "variant": "none", "cost_usd": 1.0}) + "\n")
        r = self.lead("--variants", "none", "--max-total-usd", "2.4", "--max-budget-usd", "1.5", mode="stream")
        self.assertEqual(r.returncode, 4, r.stdout + r.stderr)
        self.assertIn("earlier runs in the results file", r.stderr)
        self.assertEqual(len(self.rows()), 1, "the seed row only, nothing was launched")

    def test_a_row_with_no_cost_counts_at_the_per_run_cap(self):
        self.results.write_text(json.dumps({"task": "L2", "variant": "none"}) + "\n")
        r = self.lead("--variants", "none", "--max-total-usd", "3.5", "--max-budget-usd", "2", mode="stream")
        self.assertEqual(r.returncode, 4, r.stdout + r.stderr)    # 2 (unknown, at the cap) + reserve 2 > 3.5

    def test_a_dot_claude_made_by_the_lead_is_tamper_and_stops(self):
        r = self.lead("--variants", "none", "--max-total-usd", "20", mode="dotclaude", check_rc=3)
        self.assertEqual(self.rows()[0]["status"], "tamper")
        self.assertFalse(self.rows()[0]["passed"])

    def test_a_dot_claude_in_the_base_commit_refuses_the_run(self):
        real = self.run_mod.checkout

        def with_dot_claude(commit, dest):
            real(commit, dest)
            (dest / ".claude").mkdir()
        self.run_mod.checkout = with_dot_claude
        try:
            args = argparse_ns(mode="lead", keep_doctrine_files=True, keep=False, max_turns=1, max_budget_usd=1,
                               model="sonnet", effort="", timeout=5)
            with self.assertRaises(SystemExit) as cm:
                self.run_mod.one_run(args, self.run_mod.load_tasks(["L2"], "lead")[0], "none", None, 1, self.work, "env")
            self.assertIn(".claude", str(cm.exception))
        finally:
            self.run_mod.checkout = real

    def test_the_guard_runs_in_log_mode_and_would_asks_are_counted(self):
        self.lead("--variants", "main", "--max-total-usd", "20", mode="stream", check_rc=0)
        self.assertEqual(self.rows()[0]["guard_would_ask"], 0)
        _, line = self.cmd_line("--variants", "main")
        env_part, settings_part = line.split(" claude -p ")[0], line.split("--settings ")[1]
        self.assertIn("HARNESSING_GUARD_ASK=log", env_part, "through the run's environment")
        self.assertNotIn("HARNESSING_GUARD_ASK", settings_part, "not in the hook command")
        _, none_line = self.cmd_line("--variants", "none")
        self.assertNotIn("HARNESSING_GUARD_ASK", none_line, "no guard, no variable")
        self.lead("--variants", "main,none", "--max-total-usd", "20", "--keep", mode="stream", check_rc=0)
        for v, has in (("main", True), ("none", False)):
            keys = json.loads((self.work / f"L2-{v}-1/fake.json").read_text())["env_keys"]
            self.assertEqual("HARNESSING_GUARD_ASK" in keys, has, v)
        self.run_cli("--variants", "main", "--keep", check_rc=0)
        self.assertNotIn("HARNESSING_GUARD_ASK", json.loads((self.work / "T2-main-1/fake.json").read_text())["env_keys"],
                         "eval 1 has no guard")

    def test_a_cap_too_small_for_even_the_first_run_launches_nothing(self):
        r = self.lead("--variants", "none", "--max-total-usd", "0.1", mode="stream")
        self.assertEqual(r.returncode, 4)
        self.assertFalse(self.results.exists() and self.results.read_text())


class E10Eval3(Harness):
    """Eval 3 (D15): the crew-effort axis, the delegation instruction, what a dispatch shows, the probe."""

    def setUp(self):
        super().setUp()
        import run
        self.run_mod = run

    def lead(self, *args, **kw):
        return self.run_cli("--mode", "lead", "--tasks", "L2", *args, **kw)

    def agent_efforts(self, run_name):
        """{role: effort line or None} of the crew installed in a kept run's scratch HOME."""
        out = {}
        for p in sorted((self.work / run_name / "home/.claude/agents").glob("*.md")):
            m = re.findall(r"^effort:(.*)$", p.read_text(encoding="utf-8"), re.M)
            self.assertLessEqual(len(m), 1, p)
            out[p.stem] = m[0].strip() if m else None
        return out

    def test_the_axis_installs_an_effort_line_per_setting_and_rows_record_it(self):
        self.lead("--variants", "none", "--crew-efforts", "unset,low,faber=high+testarossa=max", "--max-total-usd", "20",
                  "--keep", mode="stream", check_rc=0)
        rows = self.rows()
        self.assertEqual([r["crew_effort"] for r in rows], ["unset", "low", "faber=high+testarossa=max"])
        self.assertEqual([r["crew_effort_roles"] for r in rows],
                         [{}, {"faber": "low", "testarossa": "low"}, {"faber": "high", "testarossa": "max"}])
        none = dict.fromkeys(("faber", "gaudi", "janus", "marcopolo", "testarossa"))
        self.assertEqual(self.agent_efforts("L2-none-1"), none, "unset is today's behaviour: no line anywhere")
        self.assertEqual(self.agent_efforts("L2-none-ce-low-1"), {**none, "faber": "low", "testarossa": "low"})
        self.assertEqual(self.agent_efforts("L2-none-ce-faber-high_testarossa-max-1"),
                         {**none, "faber": "high", "testarossa": "max"})
        for r in rows:
            self.assertEqual((r["crew_source_effort"], r["delegate"], r["effort_arg"]), ({}, False, None))

    def test_the_grid_runs_repeats_then_tasks_then_variants_then_settings_and_every_prefix_is_balanced(self):
        r = self.run_cli("--mode", "lead", "--tasks", "L1,L2", "--variants", "none,main", "--crew-efforts", "unset,low,high",
                         "--repeats", "2", "--dry-run", "--max-total-usd", "50", check_rc=0)
        runs = re.findall(r"## run (\d+): (\w+) variant=(\w+) crew_effort=(\S+) delegate=(\w+) repeat=(\d+)", r.stdout)
        self.assertEqual(len(runs), 2 * 2 * 3 * 2)
        seq = [(x[5], x[1], x[2], x[3]) for x in runs]       # repeat, task, variant, setting
        self.assertEqual(seq[:6], [("1", "L1", "none", "unset"), ("1", "L1", "none", "low"), ("1", "L1", "none", "high"),
                                   ("1", "L1", "main", "unset"), ("1", "L1", "main", "low"), ("1", "L1", "main", "high")],
                         "one full set of settings before the next variant, task or repeat")
        self.assertEqual([x[0] for x in seq], ["1"] * 12 + ["2"] * 12, "repeats outermost")
        self.assertEqual([x[1] for x in seq[:12]], ["L1"] * 6 + ["L2"] * 6, "then tasks")
        for k in range(0, 24, 3):     # every prefix of whole blocks has each setting equally often
            head = [x[3] for x in seq[:k]]
            self.assertEqual({head.count(s_) for s_ in ("unset", "low", "high")}, {k // 3})
        blocks = list(self.run_mod.blocks(self.run_mod.load_tasks(["L1", "L2"], "lead"),
                                          self.run_mod.resolve_variants(["none", "main"]),
                                          self.run_mod.parse_crew_efforts("unset,low,high"), 2))
        self.assertEqual([len(b) for b in blocks], [3] * 8)
        self.assertEqual([[x[2][0] for x in b] for b in blocks][0], ["unset", "low", "high"])

    def test_one_results_file_one_total_and_a_cap_stops_between_whole_blocks(self):
        # a block of 2 settings, reserved at 1 each (--max-budget-usd 1); the fake costs 0.5 a run.
        # 2.4: block 1 fits (0 + 2); block 2 does not (1.0 spent + 2 > 2.4), and a per-run rule would
        # have launched its first run (1.0 + 1 <= 2.4): the point is that nothing of block 2 starts
        self.lead("--variants", "none", "--crew-efforts", "unset,low", "--repeats", "2", "--max-total-usd", "2.4",
                  "--max-budget-usd", "1", mode="stream", check_rc=4)
        self.assertEqual([(r["crew_effort"]) for r in self.rows()], ["unset", "low"])
        self.results.unlink()
        # 2 USD cannot hold the first block either: nothing starts
        r = self.lead("--variants", "none", "--crew-efforts", "unset,low", "--max-total-usd", "1.9", "--max-budget-usd", "1",
                      mode="stream", check_rc=4)
        self.assertIn("the next block (2 runs", r.stderr)
        self.assertFalse(self.results.exists() and self.results.read_text())
        self.results.unlink(missing_ok=True)
        # room for everything: all runs, all settings, one file
        self.lead("--variants", "none", "--crew-efforts", "unset,low", "--repeats", "2", "--max-total-usd", "20", mode="stream", check_rc=0)
        self.assertEqual([(r["crew_effort"]) for r in self.rows()], ["unset", "low", "unset", "low"])

    def test_only_levels_and_real_roles_get_through(self):
        parse = self.run_mod.parse_crew_efforts
        self.assertEqual(parse("unset"), [("unset", {})])
        self.assertEqual(parse("max"), [("max", {"faber": "max", "testarossa": "max"})])
        self.assertEqual(parse("testarossa=low+faber=xhigh"),
                         [("faber=xhigh+testarossa=low", {"faber": "xhigh", "testarossa": "low"})])
        for bad in ("", "ultra", "LOW", "low,", "low,low", "faber=ultra", "nobody=low", "faber=low+faber=high",
                    "unset=low", "faber=unset", "low;touch x", "faber=low\nhooks: x", "faber=low+"):
            with self.subTest(bad), self.assertRaises(ValueError):
                parse(bad)
        r = self.lead("--dry-run", "--crew-efforts", "low;touch x", "--max-total-usd", "20")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("--crew-efforts", r.stderr)
        r = self.lead("--dry-run", "--crew-roles", "faber,nobody", "--crew-efforts", "low", "--max-total-usd", "20")
        self.assertNotEqual(r.returncode, 0)
        for bad in ("high\nhooks: x", "", "ULTRA"):
            with self.assertRaises(ValueError):
                self.run_mod.sandbox_agent_def("---\nname: x\n---\nb\n", effort=bad)

    def test_crew_roles_chooses_what_a_bare_level_applies_to(self):
        self.assertEqual(self.run_mod.parse_crew_efforts("low", ("gaudi",)), [("low", {"gaudi": "low"})])
        self.lead("--variants", "none", "--crew-roles", "faber", "--crew-efforts", "high", "--max-total-usd", "20", "--keep",
                  mode="stream", check_rc=0)
        self.assertEqual({k: v for k, v in self.agent_efforts("L2-none-ce-high-1").items() if v}, {"faber": "high"})

    def test_the_axis_and_delegation_are_refused_in_single_mode(self):
        for flag in (("--crew-efforts", "low"), ("--delegate",)):
            r = self.run_cli("--dry-run", *flag)
            self.assertNotEqual(r.returncode, 0, flag)
            self.assertIn("--mode lead", r.stderr)
        self.run_cli("--dry-run", "--crew-efforts", "unset", check_rc=0)

    def test_a_source_effort_is_dropped_overridden_and_recorded(self):
        run = self.run_mod
        crew = self.tmp / "crew"
        crew.mkdir()
        (crew / "faber.md").write_text("---\nname: faber\nmodel: sonnet\neffort: high\n---\nbody\n", encoding="utf-8")
        (crew / "gaudi.md").write_text("---\nname: gaudi\neffort: ultra\n---\nbody\n", encoding="utf-8")
        (crew / "janus.md").write_text("---\nname: janus\n---\nbody\n", encoding="utf-8")
        old = run.CREW_DIR
        run.CREW_DIR = crew
        try:
            unset, low = self.tmp / "r1", self.tmp / "r2"
            self.assertEqual(run.install_crew(unset, with_guard=False), {"faber": "high", "gaudi": "other"})
            self.assertEqual(run.install_crew(low, with_guard=False, crew_effort={"faber": "low"}),
                             {"faber": "high", "gaudi": "other"})
        finally:
            run.CREW_DIR = old
        for d in (unset, low):
            for role in ("faber", "gaudi", "janus"):
                text = (d / "home/.claude/agents" / f"{role}.md").read_text(encoding="utf-8")
                self.assertEqual(re.findall(r"^effort:.*$", text, re.M), ["effort: low"] if (d, role) == (low, "faber") else [])
        self.assertEqual(run.agent_source_effort("---\nname: x\n effort: high\n---\n"), None, "indented is not a key")
        self.assertEqual(run.agent_source_effort("no frontmatter\neffort: high\n"), None)

    def test_the_real_crew_carries_no_effort_of_its_own(self):
        for f in self.run_mod.CREW_DIR.glob("*.md"):
            self.assertIsNone(self.run_mod.agent_source_effort(f.read_text(encoding="utf-8")), f.name)

    def test_delegate_appends_one_fixed_note_and_nothing_else_changes(self):
        note = self.run_mod.DELEGATE_NOTE
        for needle in ("do not edit any file yourself", "`faber`", "`testarossa`", "final check"):
            self.assertIn(needle, note)
        task = self.run_mod.load_tasks(["L2"], "lead")[0]
        self.lead("--variants", "none", "--max-total-usd", "20", "--keep", mode="stream", check_rc=0)
        argv = json.loads((self.work / "L2-none-1/fake.json").read_text())["argv"]
        self.assertEqual(argv[argv.index("-p") + 1], task["prompt"], "without the flag the prompt is unchanged")
        self.assertIs(self.rows()[0]["delegate"], False)
        self.results.unlink()
        self.lead("--variants", "none", "--delegate", "--max-total-usd", "20", "--keep", mode="stream", check_rc=0)
        argv = json.loads((self.work / "L2-none-1/fake.json").read_text())["argv"]
        self.assertEqual(argv[argv.index("-p") + 1], task["prompt"] + note)
        self.assertIs(self.rows()[0]["delegate"], True)
        out = self.lead("--variants", "none", "--delegate", "--dry-run", "--max-total-usd", "20", check_rc=0).stdout
        self.assertIn(note, out)

    def test_a_dispatch_shows_its_type_the_lead_passed_inputs_and_the_tasks_reported_totals(self):
        """A hand-written fixture in the shapes a real 2.1.312 stream has (checked against a real one; no text from
        it): `system` events task_started, task_progress and task_notification keyed to the Agent call by
        `tool_use_id`, with `usage` {total_tokens, tool_uses, duration_ms}; the subagents' assistant events
        (--forward-subagent-text) carrying `parent_tool_use_id` and a streaming-snapshot `usage.output_tokens`
        (3, 4, 7, 16 ... on thinking and tool_use blocks, final only on the last); and the result event's
        `modelUsage` and `subagent_stats`."""
        def ev(**kw):
            return json.dumps(kw)

        def call(tid, **inp):
            return ev(type="assistant", parent_tool_use_id=None, message={
                "id": "lead-" + tid, "usage": {"output_tokens": 999},
                "content": [{"type": "tool_use", "id": tid, "name": "Agent", "input": dict(prompt="SECRETTEXT", **inp)}]})

        def snap(parent, mid, tokens):
            return ev(type="assistant", parent_tool_use_id=parent, message={
                "id": mid, "usage": {"output_tokens": tokens}, "content": [{"type": "text", "text": "SECRETTEXT"}]})

        def task(tid, sub, total, uses, ms, final):
            return ev(type="system", subtype="task_notification" if final else "task_progress", task_id="a" + tid,
                      tool_use_id=tid, subagent_type=sub, status="completed" if final else None, summary="SECRETTEXT",
                      usage={"total_tokens": total, "tool_uses": uses, "duration_ms": ms})

        def back(tid, ok=True):
            return ev(type="user", parent_tool_use_id=None, message={"content": [
                {"type": "tool_result", "tool_use_id": tid, "is_error": not ok, "content": "SECRETTEXT"}]})
        stream = "\n".join([
            ev(type="system", subtype="init"),
            call("toolu_a", subagent_type="faber", model="opus", effort="LOW"),
            ev(type="system", subtype="task_started", task_id="atoolu_a", tool_use_id="toolu_a", subagent_type="faber", prompt="SECRETTEXT"),
            snap("toolu_a", "m1", 3), snap("toolu_a", "m1", 4), snap("toolu_a", "m1", 16), snap("toolu_a", "m2", 7),   # snapshots
            task("toolu_a", "faber", 5100, 1, 1650, final=False), task("toolu_a", "faber", 29851, 8, 22589, final=True),
            ev(type="system", subtype="thinking_tokens", estimated_tokens=50, estimated_tokens_delta=50),
            back("toolu_a"),
            call("toolu_b", subagent_type="testarossa"),
            task("toolu_b", "testarossa", 800, 2, 90, final=False), back("toolu_b"),             # only a progress event
            call("toolu_c", subagent_type="faber", model="bad model!", effort="ultra; rm -rf /"),
            task("toolu_c", "faber", 123456, 3, 3, final=True), back("toolu_c", ok=False),         # refused: not a dispatch
            call("toolu_d", subagent_type="faber"), back("toolu_d"),                              # no task event for it
            snap("toolu_zzz", "m5", 1000),                                                        # belongs to no dispatch
            ev(type="assistant", parent_tool_use_id=None, message={"id": "e", "content": [
                {"type": "tool_use", "id": "toolu_e", "name": "Edit", "input": {"file_path": "x"}}]}),
            ev(type="result", subtype="success", is_error=False, num_turns=3, total_cost_usd=0.1, usage={"input_tokens": 1},
               result="SECRETTEXT",
               modelUsage={"claude-opus-5-5": {"inputTokens": 14, "outputTokens": 3958, "cacheReadInputTokens": 92838,
                                               "cacheCreationInputTokens": 14056, "thinkingTokens": 386, "costUSD": 0.21,
                                               "contextWindow": 1000000, "webSearchRequests": 0},
                           "claude-sonnet-5-5": {"inputTokens": 66, "outputTokens": 16740, "cacheReadInputTokens": 642968,
                                                 "cacheCreationInputTokens": 126826, "thinkingTokens": 2819, "costUSD": 0.55},
                           "sk-ant-api03-ABCDEFGH12345678abcdef": {"inputTokens": 1, "outputTokens": 2}},
               subagent_stats={"spawned": 5, "completed": 4, "failed": 1, "by_type": {"faber": 3}})])
        out = self.run_mod.summarize_stream(stream)
        keys = {"subagent_type", "model", "effort", "status", "total_tokens", "tool_uses", "duration_ms"}
        self.assertEqual(out["dispatch_detail"], [
            {"subagent_type": "faber", "model": "opus", "effort": "low", "status": "completed", "total_tokens": 29851,
             "tool_uses": 8, "duration_ms": 22589},
            {"subagent_type": "testarossa", "model": None, "effort": None, "status": None, "total_tokens": 800,
             "tool_uses": 2, "duration_ms": 90},
            {"subagent_type": "faber", "model": None, "effort": None, "status": None, "total_tokens": None,
             "tool_uses": None, "duration_ms": None}])
        self.assertTrue(all(set(d) == keys for d in out["dispatch_detail"]))
        self.assertEqual((out["dispatches"], out["denied_dispatches"], out["refused_dispatches"], out["unanswered_dispatches"]),
                         (3, 1, 1, 0))
        self.assertEqual((out["agent_total_tokens"], out["lead_effort_overrides"], out["lead_model_overrides"],
                          out["lead_edits"]), (30651, 1, 1, 1))
        self.assertNotIn("output_tokens", json.dumps(out["dispatch_detail"]), "the snapshots are not a count of anything")
        self.assertNotIn("agent_output_tokens", out)
        self.assertEqual(out["model_usage"]["claude-sonnet-5-5"], {"input": 66, "output": 16740, "thinking": 2819,
                                                                  "cache_read": 642968, "cache_write": 126826, "cost_usd": 0.55})
        self.assertEqual(out["model_usage"]["claude-opus-5-5"]["output"], 3958)
        self.assertEqual(out["model_usage"]["other"]["output"], 2, "an id that is not a model name is pooled, never kept")
        self.assertEqual(out["subagent_stats"], {"spawned": 5, "completed": 4, "failed": 1})
        text = json.dumps(out)
        for leak in ("SECRETTEXT", "rm -rf", "bad model", "sk-ant", "contextWindow", "by_type\": {\"faber\": 3}"):
            self.assertNotIn(leak, text)
        unanswered = self.run_mod.summarize_stream(call("toolu_u", subagent_type="faber"))
        self.assertEqual((unanswered["refused_dispatches"], unanswered["unanswered_dispatches"], unanswered["denied_dispatches"]), (0, 1, 1))
        none = self.run_mod.summarize_stream("")
        self.assertEqual((none["dispatch_detail"], none["agent_total_tokens"], none["model_usage"], none["subagent_stats"]),
                         ([], None, {}, None))

    def test_a_role_that_cannot_take_an_effort_stops_the_grid_before_its_first_run(self):
        run = self.run_mod
        crew = self.tmp / "crew2"
        crew.mkdir()
        (crew / "faber.md").write_text("---\nname: faber\nmodel: sonnet\n---\nbody\n", encoding="utf-8")
        (crew / "testarossa.md").write_text("no frontmatter\n", encoding="utf-8")
        old = run.CREW_DIR
        run.CREW_DIR = crew
        try:
            run.check_crew_takes_effort([("unset", {}), ("faber=low", {"faber": "low"})])       # fine
            with self.assertRaises(ValueError):
                run.check_crew_takes_effort([("low", {"faber": "low", "testarossa": "low"})])
            # through main(): refused before anything is created or run, even for a dry run
            argv = ["run.py", "--mode", "lead", "--tasks", "L2", "--crew-efforts", "testarossa=low", "--max-total-usd", "20",
                    "--work-dir", str(self.work), "--results", str(self.results), "--dry-run"]
            with mock.patch.object(sys, "argv", argv), mock.patch.object(sys, "stderr", io.StringIO()) as err, \
                    self.assertRaises(SystemExit) as cm:
                run.main()
            self.assertNotEqual(cm.exception.code, 0)
            self.assertIn("cannot take the requested effort", err.getvalue())
            self.assertFalse(self.work.exists() or self.results.exists())
        finally:
            run.CREW_DIR = old

    def test_a_real_stream_if_there_is_one_agrees_with_its_own_model_usage(self):
        """Local scratch only (it holds text, and is never copied into the repository): the streams a diagnosis
        run (--keep --save-stream) left under <tmp>/eval3-diag. Skips when there are none."""
        streams = sorted((Path(tempfile.gettempdir()) / "eval3-diag").glob("*/stream.jsonl"))
        if not streams:
            self.skipTest("no real stream under <tmp>/eval3-diag")
        for path in streams:
            out = self.run_mod.summarize_stream(path.read_text(encoding="utf-8"))
            usage = out["model_usage"]
            self.assertTrue(usage, path)
            total_out = sum(m["output"] or 0 for m in usage.values())
            everything = sum((m[k] or 0) for m in usage.values() for k in ("input", "output", "cache_read", "cache_write"))
            agent = out["agent_total_tokens"]
            if out["dispatches"]:
                self.assertEqual(out["dispatches"], (out["subagent_stats"] or {}).get("spawned", out["dispatches"]), path)
                self.assertIsNotNone(agent, path)
                self.assertGreaterEqual(agent, total_out // 2, "the tasks' totals contain at least their own output")
                self.assertLessEqual(agent, 100 * total_out, "same order of magnitude as modelUsage's output, not a snapshot")
                self.assertLessEqual(agent, everything, path)
                self.assertTrue(all(d["total_tokens"] for d in out["dispatch_detail"]), path)

    def test_the_row_of_a_run_carries_the_detail_and_never_the_text(self):
        r = self.lead("--variants", "none", "--crew-efforts", "low", "--delegate", "--max-total-usd", "20",
                      mode="stream", check_rc=0)
        row = self.rows()[0]
        self.assertEqual([d["subagent_type"] for d in row["dispatch_detail"]], ["faber", "faber", "testarossa", "other"])
        self.assertTrue(all(set(d) == {"subagent_type", "model", "effort", "status", "total_tokens", "tool_uses", "duration_ms"}
                            for d in row["dispatch_detail"]))
        self.assertEqual([d["total_tokens"] for d in row["dispatch_detail"]], [1000] * 4)
        self.assertEqual(row["agent_total_tokens"], 4000)
        self.assertEqual(row["model_usage"]["claude-sonnet-5-5"]["output"], 500)
        self.assertEqual(row["model_usage"]["claude-opus-5-5"]["cost_usd"], 0.1)
        self.assertEqual(row["subagent_stats"], {"spawned": 4, "completed": 3, "failed": 1})
        self.assertNotIn("SECRETTEXT", self.results.read_text() + r.stdout)
        self.assertIn("low", r.stdout, "the table names the crew-effort setting")
        self.assertIn("agent_tok", r.stdout)
        self.assertNotIn("agent_out", r.stdout)

    def test_the_probe_runs_only_when_named_and_its_checker_fails_on_base_and_passes_on_fix(self):
        ids = [t["id"] for t in self.run_mod.load_tasks([], "lead")]
        self.assertNotIn("LP", ids)
        self.assertEqual([t["id"] for t in self.run_mod.load_tasks(["LP"], "lead")], ["LP"])
        self.assertIn("LP", [t["id"] for t in self.run_mod.load_tasks([], "lead", probes=True)])
        probe = self.run_mod.load_tasks(["LP"], "lead")[0]
        t2 = self.run_mod.load_tasks(["T2"], "single")[0]
        self.assertEqual((probe["base"], probe["fix"], probe["check"], probe["prompt"]),
                         (t2["base"], t2["fix"], t2["check"], t2["prompt"]))
        r = self.run_cli("--mode", "lead", "--tasks", "LP", "--verify-checkers", check_rc=0)
        self.assertRegex(r.stdout, r"LP OK  base\(\w+\): fail .* fix\(\w+\): PASS")
        out = self.run_cli("--mode", "lead", "--tasks", "LP", "--variants", "none", "--delegate", "--crew-efforts", "low,max",
                           "--dry-run", "--max-total-usd", "10", check_rc=0).stdout
        self.assertEqual(out.count("## run "), 2)
        self.assertIn("crew_effort=low delegate=on", out)
        self.assertIn("crew_effort=max delegate=on", out)

    def test_the_default_lead_grid_is_still_eval_2s(self):
        out = self.run_cli("--mode", "lead", "--tasks", "", "--dry-run", "--max-total-usd", "20", check_rc=0).stdout
        self.assertEqual(out.count("## run "), 4)
        self.assertNotRegex(out, r"## run \d+: LP ")

    def test_an_opus_lead_is_accepted_and_priced_up(self):
        def total(*args):
            out = self.lead("--dry-run", "--max-total-usd", "50", *args, check_rc=0).stdout
            return [float(x) for x in re.search(r"ESTIMATE TOTAL: about \$([\d.]+), high \$([\d.]+)", out).groups()], out
        (mid_o, high_o), out = total("--model", "opus")
        (mid_s, high_s), _ = total("--model", "sonnet")
        self.assertIn("--model opus", out)
        self.assertIn("x3.0", out, "the assumption is printed next to the numbers")
        self.assertGreater(mid_o, mid_s)
        self.assertGreater(high_o, high_s)

    def test_the_estimate_is_monotone_in_the_effort_and_delegation_costs_more(self):
        est = lambda *a, **k: self.run_mod.estimate_run("lead", False, "sonnet", *a, task_id="L1", **k)
        levels = [est(crew_effort={"faber": lv})[1] for lv in ("low", "medium", "high", "xhigh", "max")]
        self.assertEqual(levels, sorted(levels))
        self.assertGreater(levels[-1], est()[1])
        self.assertGreaterEqual(est(crew_effort={"faber": "low"})[1], est()[1],
                                "never a saving credited to low: the figure is an upper bound")
        self.assertEqual(est(crew_effort={"faber": "low", "testarossa": "max"}), est(crew_effort={"testarossa": "max"}),
                         "the highest level of the setting")
        self.assertGreater(est(delegate=True)[0], est()[0])
        self.assertEqual(self.run_mod.estimate_run("single", False, "sonnet", delegate=True, crew_effort={"faber": "max"}),
                         self.run_mod.estimate_run("single", False, "sonnet"))

    def test_without_the_axis_the_order_is_what_it_always_was(self):
        run = self.run_mod
        tasks = run.load_tasks(["L1", "L2"], "lead")
        variants = run.resolve_variants(["none", "main"])
        for spec in ("unset", "low"):               # an axis of one setting is no axis
            seq = [(b[0][0]["id"], b[0][1][0], b[0][3]) for b in run.blocks(tasks, variants, run.parse_crew_efforts(spec), 2)]
            self.assertEqual(seq, [("L1", "none", 1), ("L1", "none", 2), ("L1", "main", 1), ("L1", "main", 2),
                                   ("L2", "none", 1), ("L2", "none", 2), ("L2", "main", 1), ("L2", "main", 2)], spec)
            self.assertTrue(all(len(b) == 1 for b in run.blocks(tasks, variants, run.parse_crew_efforts(spec), 2)))
        seq = [(b[0][0]["id"], b[0][1][0], b[0][3]) for b in run.blocks(tasks, variants, [("unset", {}), ("low", {"faber": "low"})], 2)]
        self.assertEqual(seq[:3], [("L1", "none", 1), ("L1", "main", 1), ("L2", "none", 1)], "several settings: repeats outermost")
        # and through the CLI, eval 1's single mode keeps its order too
        out = self.run_cli("--tasks", "T1,T2", "--variants", "none", "--repeats", "2", "--dry-run", check_rc=0).stdout
        self.assertEqual(re.findall(r"## run \d+: (\w+) variant=\w+ repeat=(\d+)", out), [("T1", "1"), ("T1", "2"), ("T2", "1"), ("T2", "2")])

    def test_the_single_mode_estimate_is_the_pilots_with_the_model_factor_on_the_mean_only(self):
        run = self.run_mod
        self.assertEqual(run.estimate_run("single", False, "sonnet")[0], round(run.PILOT_MEAN_USD + run.COLD_CACHE_EXTRA_USD, 2))
        self.assertEqual(run.estimate_run("single", False, "opus")[0], 0.33)
        self.assertEqual(run.estimate_run("single", False, "opus"),
                         (round(run.PILOT_MEAN_USD * 3 + run.COLD_CACHE_EXTRA_USD, 2), round((run.PILOT_MEAN_USD * 3 + run.COLD_CACHE_EXTRA_USD) * 2, 2)))

    def test_no_stale_text_about_the_reserve_and_the_eval_2_table_is_unchanged(self):
        run = self.run_mod
        self.assertNotIn("larger of", run.next_run_allowed.__doc__)
        help_text = subprocess.run([sys.executable, str(RUN), "--help"], capture_output=True, text=True).stdout
        self.assertNotIn("high estimate", re.sub(r"\s+", " ", help_text))
        text = run.table([{"task": "L2", "variant": "none", "passed": False, "status": "ok", "dispatches": 1, "rounds": 0,
                           "agent_total_tokens": 10}])
        self.assertNotIn("agent_tok", text, "eval 2's table gained nothing")
        self.assertIn("disp", text)
        self.assertIn("agent_tok", run.table([{"task": "L2", "variant": "none", "passed": False, "status": "ok", "dispatches": 1,
                                               "rounds": 0, "delegate": True, "agent_total_tokens": 10}]))

    def test_l3_runs_only_when_named_and_the_default_lead_grid_is_unchanged(self):
        """L3 is a code task whose checker loads the agent's doc_lint.py: it is measured on its own, named, and the
        default grid (eval 2's L1 and L2) neither grows nor changes cost."""
        self.assertEqual([t["id"] for t in self.run_mod.load_tasks([], "lead")], ["L1", "L2"])
        self.assertEqual([t["id"] for t in self.run_mod.load_tasks(["L3"], "lead")], ["L3"])
        self.assertIn("L3", [t["id"] for t in self.run_mod.load_tasks([], "lead", probes=True)])
        named = self.run_cli("--mode", "lead", "--tasks", "L3", "--variants", "main", "--crew-efforts", "low,high",
                             "--repeats", "2", "--delegate", "--dry-run", "--max-total-usd", "20", check_rc=0).stdout
        self.assertEqual(named.count("## run "), 4)
        self.assertIn("crew_effort=low", named)
        self.assertIn("crew_effort=high", named)

    def test_the_readme_example_dry_runs_launch_every_run_they_describe(self):
        text = (HERE / "README.md").read_text(encoding="utf-8")
        lines = [l.strip() for l in text.splitlines() if l.startswith("    py -3 harnessing") and "--dry-run" in l and "--crew-efforts" in l]
        self.assertEqual(len(lines), 3, lines)     # eval 3's grid, its L3 line, and eval 3's probe
        self.fake("ok")
        import shlex
        for line in lines:
            argv = [t.replace("$env:TEMP\\", str(self.tmp) + os.sep) for t in shlex.split(line.replace("\\", "/"), posix=True)[2:]]
            argv = [a.replace("$env:TEMP/", str(self.tmp) + "/") for a in argv]
            r = subprocess.run([sys.executable, str(RUN), *argv[1:]], capture_output=True, text=True,
                               env=self.env(CLAUDE_CODE_OAUTH_TOKEN="tok-plan-1234567890"))
            self.assertEqual(r.returncode, 0, r.stdout[-300:] + r.stderr)
            n = r.stdout.count("## run ")
            self.assertRegex(r.stdout, rf"launches {n} of these {n} runs")
            self.assertNotIn("WARNING", r.stdout, line)

    def test_an_effort_cannot_be_dropped_silently_for_a_role_with_nowhere_to_put_it(self):
        sandbox = self.run_mod.sandbox_agent_def
        for text in ("no frontmatter at all\n", "---\nname: x\nno closing fence\n"):
            with self.subTest(text), self.assertRaises(ValueError):
                sandbox(text, effort="low")
            self.assertEqual(sandbox(text), text, "with no effort requested the text is left as it was")
        crew = self.tmp / "badcrew"
        crew.mkdir()
        (crew / "faber.md").write_text("no frontmatter\n", encoding="utf-8")
        old = self.run_mod.CREW_DIR
        self.run_mod.CREW_DIR = crew
        try:
            with self.assertRaises(ValueError):
                self.run_mod.install_crew(self.tmp / "r", with_guard=False, crew_effort={"faber": "low"})
            self.run_mod.install_crew(self.tmp / "r2", with_guard=False, crew_effort={"gaudi": "low"})   # not that role: fine
        finally:
            self.run_mod.CREW_DIR = old

    def test_a_token_shaped_model_or_type_never_reaches_the_row(self):
        def stream(**inp):
            return "\n".join([json.dumps({"type": "assistant", "parent_tool_use_id": None, "message": {"content": [
                {"type": "tool_use", "id": "t1", "name": "Agent", "input": inp}]}}),
                json.dumps({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "is_error": False}]}})])
        run = self.run_mod
        secret = "sk-ant-api03-ABCDEFGH12345678abcdef"
        for value in (secret, "claude-" + "a" * 36, "A" * 40, "Bearer abcdef0123456789"):
            out = run.summarize_stream(stream(subagent_type=value, model=value))
            d = out["dispatch_detail"][0]
            self.assertEqual((d["subagent_type"], d["model"]), ("other", "other"), value)
            self.assertNotIn(value, json.dumps(out))
            self.assertEqual(list(out["by_type"]), ["other"])
        for model in ("sonnet", "Opus", "haiku", "sonnet[1m]", "claude-opus-4-1", "claude-sonnet-4-5-20250929", "inherit"):
            self.assertEqual(run.summarize_stream(stream(subagent_type="faber", model=model))["dispatch_detail"][0]["model"], model.lower())
        for role in ("faber", "Testarossa", "general-purpose", "Explore"):
            self.assertEqual(run.summarize_stream(stream(subagent_type=role))["dispatch_detail"][0]["subagent_type"], role.lower())
        self.assertEqual(run.summarize_stream(stream(subagent_type="somebody-else"))["dispatch_detail"][0]["subagent_type"], "other")

    def test_settings_with_the_same_effect_are_one_setting_with_one_label(self):
        parse = self.run_mod.parse_crew_efforts
        self.assertEqual(parse("faber=low+testarossa=low"), [("low", {"faber": "low", "testarossa": "low"})])
        self.assertEqual(parse("testarossa=max+faber=low"), [("faber=low+testarossa=max", {"faber": "low", "testarossa": "max"})])
        self.assertEqual(parse("low", ("gaudi",)), [("low", {"gaudi": "low"})])
        self.assertEqual(parse("gaudi=low", ("gaudi",)), [("low", {"gaudi": "low"})])
        self.assertEqual(parse("faber=low", ("faber", "testarossa"))[0][0], "faber=low", "one of two default roles is not the bare level")
        for dup in ("low,faber=low+testarossa=low", "faber=low+testarossa=low,low", "faber=high+testarossa=max,testarossa=max+faber=high",
                    "low,testarossa=low+faber=low"):
            with self.subTest(dup), self.assertRaises(ValueError):
                parse(dup)
        r = self.lead("--dry-run", "--crew-efforts", "low,faber=low+testarossa=low", "--max-total-usd", "20")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("same setting twice", r.stderr)

    def test_lead_mode_always_forwards_the_subagents_text_and_single_mode_does_not(self):
        out = self.run_cli("--mode", "lead", "--tasks", "L2", "--variants", "none", "--dry-run", "--max-total-usd", "20",
                           check_rc=0).stdout
        self.assertEqual(out.count("--forward-subagent-text"), 1)
        single = self.run_cli("--variants", "none", "--dry-run", check_rc=0).stdout
        self.assertNotIn("--forward-subagent-text", single)
        self.lead("--variants", "none", "--max-total-usd", "20", "--keep", mode="stream", check_rc=0)
        argv = json.loads((self.work / "L2-none-1/fake.json").read_text())["argv"]
        self.assertIn("--forward-subagent-text", argv)
        self.assertIn("--verbose", argv)

    def test_save_stream_needs_keep_and_lead_mode_and_keeps_the_redacted_stream_out_of_the_results(self):
        for args in (("--save-stream",), ("--mode", "single", "--keep", "--save-stream")):
            r = self.run_cli("--dry-run", "--max-total-usd", "20", *args) if args[0] != "--mode" else self.run_cli("--dry-run", *args)
            self.assertNotEqual(r.returncode, 0, args)
            self.assertIn("--save-stream needs --keep", r.stderr)
        r = self.lead("--variants", "none", "--max-total-usd", "20", "--keep", "--save-stream", mode="stream", check_rc=0)
        saved = (self.work / "L2-none-1/stream.jsonl").read_text(encoding="utf-8")
        self.assertIn("SECRETTEXT", saved, "it is the run's text, for diagnosis")
        for secret in ("tok-plan-1234567890", "sk-ant-api03-ABCDEFGH12345678"):
            self.assertNotIn(secret, saved)
        self.assertIn("[redacted]", saved)
        self.assertNotIn(b"\r", (self.work / "L2-none-1/stream.jsonl").read_bytes())
        self.assertNotIn("SECRETTEXT", self.results.read_text() + r.stdout, "never in the results")
        self.assertNotIn("stream.jsonl", self.results.read_text())
        shutil.rmtree(self.work)
        self.lead("--variants", "none", "--max-total-usd", "20", "--keep", mode="stream", check_rc=0)
        self.assertFalse((self.work / "L2-none-1/stream.jsonl").exists(), "off unless asked for")
        dry = self.lead("--variants", "none", "--max-total-usd", "20", "--keep", "--save-stream", "--dry-run", check_rc=0).stdout
        self.assertIn("# --save-stream:", dry)

    def test_the_planned_grid_dry_run_gives_a_total_and_its_assumptions(self):
        out = self.run_cli("--mode", "lead", "--tasks", "", "--model", "opus", "--delegate", "--crew-efforts", "unset,low,high", "--repeats", "2",
                           "--keep", "--max-total-usd", "18", "--dry-run", check_rc=0).stdout
        self.assertEqual(out.count("## run "), 24)
        m = re.search(r"ESTIMATE TOTAL: about \$([\d.]+), high \$([\d.]+); hard ceiling \$([\d.]+)", out)
        self.assertTrue(m, out[-600:])
        self.assertGreater(float(m.group(2)), float(m.group(1)))
        self.assertIn("stops launching before a run whose cap would exceed it", out)
        warn = re.search(r"# --max-total-usd 18.0 launches (\d+) of these 24 runs, in whole blocks", out)
        self.assertTrue(warn and int(warn.group(1)) < 24 and int(warn.group(1)) % 3 == 0, "whole blocks of 3 settings")
        self.assertIn("# WARNING: the rest", out)
        probe = self.run_cli("--mode", "lead", "--tasks", "LP", "--variants", "main", "--crew-efforts", "low,max", "--repeats", "2",
                             "--model", "opus", "--delegate", "--max-total-usd", "6", "--dry-run", check_rc=0).stdout
        self.assertIn("launches 2 of these 4 runs", probe)
        self.assertIn("the reserve, not the estimate, is what limits the count", probe)
        self.assertIn("with --max-budget-usd 0.98", probe, "the cap that would launch all four, from the highest high estimate")
        self.assertIn("# basis: eval 2's four real lead runs", out)
        roomy = self.run_cli("--mode", "lead", "--tasks", "L2", "--variants", "none", "--dry-run", "--max-total-usd", "20",
                             check_rc=0).stdout
        self.assertNotIn("WARNING", roomy)

    def test_keep_keeps_the_repo_and_base_for_a_by_hand_diff_and_never_credentials(self):
        self.lead("--variants", "none", "--crew-efforts", "low", "--max-total-usd", "20", "--keep",
                  "--auth", "copy-credentials", "--allow-credential-copy", mode="stream", check_rc=0, env=self.env())
        d = self.work / "L2-none-ce-low-1"
        self.assertTrue((d / "repo").is_dir() and (d / "base").is_dir())
        self.assertTrue((d / "repo/brainia").is_dir() and (d / "base/brainia").is_dir())
        self.assertFalse((d / "config").exists())
        self.assertEqual([p for p in self.work.rglob("*") if p.name == ".credentials.json"], [])
        self.assertNotIn(SECRET, "".join(p.read_text(errors="ignore") for p in self.work.rglob("*") if p.is_file()))
        shutil.rmtree(self.work)
        self.results.unlink()
        self.lead("--variants", "none", "--max-total-usd", "20", mode="stream", check_rc=0)
        self.assertFalse((self.work / "L2-none-1").exists(), "without --keep the run's directory goes")

    def test_the_effort_overrides_never_reach_the_child(self):
        leak = {"CLAUDE_CODE_EFFORT_LEVEL": "max", "CLAUDE_CODE_SUBAGENT_EFFORT": "max"}
        self.lead("--variants", "main", "--max-total-usd", "20", "--keep", mode="stream", check_rc=0,
                  env=self.env(CLAUDE_CODE_OAUTH_TOKEN="tok-plan-1234567890", **leak))
        rec = json.loads((self.work / "L2-main-1/fake.json").read_text())
        for k in leak:
            self.assertNotIn(k, rec["env_keys"])
        self.assertNotIn("effort", rec["argv"][rec["argv"].index("--settings") + 1].lower())
        run = self.run_mod
        for k in leak:
            self.assertNotIn(k, run.PASS_ENV + run.PASS_ENV_WINDOWS)
            self.assertIn(k, run.BLOCKED_ENV)
        for platform_name in ("linux", "win32"):
            for auth in ("env", "none"):
                with mock.patch.object(sys, "platform", platform_name), mock.patch.dict(os.environ, leak):
                    self.assertFalse(set(leak) & set(run.run_env(Path("/scratch/run"), auth)))
        # even a pass-list that named them (a future edit, a wildcard) is cut by the second layer
        with mock.patch.object(run, "PASS_ENV", run.PASS_ENV + tuple(leak)), mock.patch.object(
                run, "PASS_ENV_WINDOWS", run.PASS_ENV_WINDOWS + tuple(leak)), mock.patch.dict(os.environ, leak):
            self.assertFalse(set(leak) & set(run.run_env(Path("/scratch/run"), "env")))

    def test_the_table_tells_the_settings_apart_and_old_rows_still_print(self):
        row = dict(mode="lead", task="LP", variant="none", passed=True, cost_usd=1.0, turns=5, seconds=9, status="ok",
                   dispatches=2, rounds=1)
        text = self.run_mod.table([
            {**row, "crew_effort": "low", "delegate": True, "agent_total_tokens": 100},
            {**row, "crew_effort": "max", "delegate": True, "agent_total_tokens": 300},
            {**row, "crew_effort": "max", "delegate": True, "agent_total_tokens": None}])
        lines = text.splitlines()
        self.assertTrue(any(l.startswith("LP   none      low") and "100" in l for l in lines), text)
        self.assertTrue(any(l.startswith("LP   none      max") and "300" in l and "  2 " in l for l in lines), text)
        old = self.run_mod.table([{"task": "L2", "variant": "none", "passed": False, "status": "ok", "dispatches": 0, "rounds": 0}])
        self.assertNotIn("crew", old)


class E11Eval3Review(Harness):
    """The review of eval 3's measurement (commit 60e7837): what a stream may put in a row, in any event order,
    what the comparison needs of the lead's model, and what the table and the README say about it."""

    BAD = ("5", True, False, -1, "sk-ant-api03-ABCDEFGH12345678abcdef", "A" * 40)

    def setUp(self):
        super().setUp()
        import run
        self.run_mod = run

    @staticmethod
    def ev(**kw):
        return json.dumps(kw)

    def dispatch(self, *events, result=None):
        """A stream with one answered Agent call, toolu_1, its task events in the order given, and a result."""
        ev = self.ev
        return "\n".join([
            ev(type="assistant", parent_tool_use_id=None, message={"content": [
                {"type": "tool_use", "id": "toolu_1", "name": "Agent", "input": {"subagent_type": "faber"}}]}),
            *events,
            ev(type="user", message={"content": [{"type": "tool_result", "tool_use_id": "toolu_1", "is_error": False}]}),
            ev(type="result", subtype="success", is_error=False, num_turns=1, total_cost_usd=0.1, **(result or {}))])

    def task(self, subtype, usage="absent", status=None):
        kw = {} if usage == "absent" else {"usage": usage}
        return self.ev(type="system", subtype=subtype, tool_use_id="toolu_1", status=status, **kw)

    def test_a_string_a_bool_a_negative_or_a_token_in_a_numeric_slot_is_never_kept(self):
        run = self.run_mod
        counts = ("total_tokens", "tool_uses", "duration_ms")
        usage_slots = ("inputTokens", "outputTokens", "thinkingTokens", "cacheReadInputTokens", "cacheCreationInputTokens", "costUSD")
        good = {k: 7 for k in usage_slots}
        for bad in self.BAD:
            for slot in counts:           # the task events
                with self.subTest(task=slot, bad=bad):
                    usage = {k: 3 for k in counts}
                    usage[slot] = bad
                    out = run.summarize_stream(self.dispatch(self.task("task_notification", usage, "completed")))
                    self.assertIsNone(out["dispatch_detail"][0][slot])
                    self.assertEqual([v for k, v in out["dispatch_detail"][0].items() if k in counts and k != slot], [3, 3])
                    self.assertNotIn("sk-ant", json.dumps(out))
            for slot in usage_slots:      # modelUsage, counts and the dollar figure
                with self.subTest(model_usage=slot, bad=bad):
                    out = run.summarize_stream(self.dispatch(result={"modelUsage": {"claude-sonnet-5-5": {**good, slot: bad}}}))
                    got = out["model_usage"]["claude-sonnet-5-5"]
                    name = {"inputTokens": "input", "outputTokens": "output", "thinkingTokens": "thinking",
                            "cacheReadInputTokens": "cache_read", "cacheCreationInputTokens": "cache_write", "costUSD": "cost_usd"}[slot]
                    self.assertIsNone(got[name])
                    self.assertEqual([v for k, v in got.items() if k != name], [7] * 5)
                    self.assertNotIn("sk-ant", json.dumps(out))
            for slot in ("spawned", "completed", "failed"):      # subagent_stats
                with self.subTest(stats=slot, bad=bad):
                    out = run.summarize_stream(self.dispatch(result={"subagent_stats": {"spawned": 1, "completed": 1, "failed": 1, slot: bad}}))
                    self.assertIsNone(out["subagent_stats"][slot])
                    self.assertEqual([v for k, v in out["subagent_stats"].items() if k != slot], [1, 1])
        out = run.summarize_stream(self.dispatch(result={"modelUsage": {"claude-sonnet-5-5": {"costUSD": float("inf"), "outputTokens": 1}}}))
        self.assertIsNone(out["model_usage"]["claude-sonnet-5-5"]["cost_usd"], "Infinity parses as a float and is no dollar figure")
        self.assertEqual(run._usd(0.1234567891), 0.123457)

    def test_an_unknown_task_status_is_named_other_and_never_kept(self):
        for status in ("weird; rm -rf /", "sk-ant-api03-ABCDEFGH12345678abcdef", 5, ["completed"], {"a": 1}, True):
            with self.subTest(status=status):
                out = self.run_mod.summarize_stream(self.dispatch(
                    self.task("task_notification", {"total_tokens": 9, "tool_uses": 1, "duration_ms": 2}, status)))
                self.assertEqual(out["dispatch_detail"][0]["status"], "other")
                self.assertNotIn("sk-ant", json.dumps(out))
                self.assertNotIn("rm -rf", json.dumps(out))
        for status in self.run_mod.TASK_STATUSES:
            out = self.run_mod.summarize_stream(self.dispatch(self.task("task_notification", {"total_tokens": 9}, status)))
            self.assertEqual(out["dispatch_detail"][0]["status"], status)

    def test_two_unknown_model_ids_are_pooled_as_other_and_their_numbers_add_up(self):
        secret = "sk-ant-api03-ABCDEFGH12345678abcdef"
        usage = {"claude-sonnet-5-5": {"outputTokens": 100, "costUSD": 0.5},
                 secret: {"inputTokens": 1, "outputTokens": 2, "thinkingTokens": 4, "cacheReadInputTokens": 8, "costUSD": 0.25},
                 "Bearer abcdef0123456789": {"outputTokens": 20, "thinkingTokens": "x", "cacheCreationInputTokens": 16, "costUSD": 0.125},
                 "some model": {"outputTokens": 200}}
        out = self.run_mod.summarize_stream(self.dispatch(result={"modelUsage": usage}))["model_usage"]
        self.assertEqual(sorted(out), ["claude-sonnet-5-5", "other"], "one pooled entry, not one per unknown id")
        self.assertEqual(out["other"], {"input": 1, "output": 222, "thinking": 4, "cache_read": 8, "cache_write": 16, "cost_usd": 0.375})
        self.assertEqual(out["claude-sonnet-5-5"]["output"], 100, "a known id is not swept into the pool")
        self.assertNotIn(secret, json.dumps(out))
        self.assertNotIn("Bearer", json.dumps(out))
        # a figure that no pooled id reported stays unknown, not zero
        out = self.run_mod.summarize_stream(self.dispatch(result={"modelUsage": {"a b": {"outputTokens": 1}, "c d": {"outputTokens": 2}}}))["model_usage"]
        self.assertEqual(out["other"], {"input": None, "output": 3, "thinking": None, "cache_read": None, "cache_write": None, "cost_usd": None})

    def test_a_notification_without_usage_keeps_the_progress_totals(self):
        t = self.task
        progress = {"total_tokens": 400, "tool_uses": 1, "duration_ms": 10}
        for after in ("absent", {}, {"total_tokens": "x"}):
            with self.subTest(notification_usage=after):
                out = self.run_mod.summarize_stream(self.dispatch(t("task_progress", progress), t("task_notification", after, "completed")))
                self.assertEqual(out["dispatch_detail"][0], {"subagent_type": "faber", "model": None, "effort": None, "status": "completed",
                                                             **progress})
                self.assertEqual(out["agent_total_tokens"], 400)

    def test_a_progress_event_after_the_notification_does_not_overwrite_the_final_figures(self):
        t = self.task
        final = {"total_tokens": 1000, "tool_uses": 2, "duration_ms": 50}
        late = {"total_tokens": 400, "tool_uses": 1, "duration_ms": 10}
        for events in ((t("task_progress", late), t("task_notification", final, "completed")),
                       (t("task_notification", final, "completed"), t("task_progress", late)),
                       (t("task_notification", final, "completed"), t("task_progress", late), t("task_notification", "absent", "completed"))):
            out = self.run_mod.summarize_stream(self.dispatch(*events))
            self.assertEqual((out["dispatch_detail"][0]["total_tokens"], out["dispatch_detail"][0]["tool_uses"],
                              out["dispatch_detail"][0]["duration_ms"], out["dispatch_detail"][0]["status"]), (1000, 2, 50, "completed"))
        # a progress after a usage-less notification is the only figure there is: it is kept
        out = self.run_mod.summarize_stream(self.dispatch(t("task_notification", "absent", "completed"), t("task_progress", late)))
        self.assertEqual(out["dispatch_detail"][0]["total_tokens"], 400)

    def test_the_table_footnote_is_true_for_an_older_row_and_for_a_run_with_no_task_event(self):
        base = {"task": "L2", "variant": "none", "passed": True, "status": "ok", "dispatches": 2, "rounds": 0, "delegate": True}
        older = self.run_mod.table([base])                                         # no agent_total_tokens field at all
        nonevent = self.run_mod.table([{**base, "agent_total_tokens": None}])
        for text in (older, nonevent):
            self.assertIn("n/a", text)
            self.assertIn("older row", text)
            self.assertIn("no task event", text)
            self.assertNotIn("no completed task", text, "an older row had completed dispatches")

    def test_the_readme_probe_compares_model_usage_and_states_the_shared_model_limit(self):
        text = (HERE / "README.md").read_text(encoding="utf-8")
        probe = text[text.index("### The probe"):text.index("### What a dispatch shows")]
        compare = re.search(r"compare[^.]*", probe).group(0)
        self.assertIn("model_usage", compare)
        self.assertNotIn("total_tokens", compare, "the per-dispatch total does not measure work")
        flat = re.sub(r"\s+", " ", text)
        self.assertIn("only when they run on different models", flat)
        self.assertIn("the harness prints a warning", flat)
        self.assertIn("`faber` and `testarossa` are pooled together", flat)

    def test_a_crew_effort_axis_with_the_lead_on_the_crews_model_warns(self):
        def warn(*args):
            r = self.run_cli("--mode", "lead", "--tasks", "L2", "--dry-run", "--max-total-usd", "20", *args, check_rc=0)
            return r.stderr
        for model in ("sonnet", "claude-sonnet-5-5", "Sonnet[1m]"):
            err = warn("--model", model, "--crew-efforts", "low,max")
            self.assertIn("WARNING", err, model)
            self.assertIn("same model as faber, testarossa", err)
            self.assertIn("model_usage", err)
        self.assertIn("same model as faber", warn("--crew-efforts", "faber=low"), "the harness default is the crew's model")
        self.assertNotIn("faber, testarossa", warn("--crew-efforts", "faber=low"), "only the roles that get an effort")
        for quiet in (("--model", "opus", "--crew-efforts", "low,max"),          # the lead on another model
                      ("--model", "sonnet", "--crew-efforts", "unset"),           # no axis
                      ("--model", "sonnet", "--crew-efforts", "gaudi=low")):      # a role on opus
            self.assertNotIn("WARNING", warn(*quiet), quiet)
        self.assertEqual(self.run_mod.crew_source_model("faber"), "sonnet")
        self.assertEqual(self.run_mod.crew_source_model("gaudi"), "opus")
        self.assertEqual(self.run_mod.crew_source_model("nobody"), "inherit")


class E9Platform(unittest.TestCase):
    """The branches that differ between POSIX and Windows. The Windows ones are selected by patching
    sys.platform where that is enough to show which call is made; what only a real Windows can show
    (taskkill, Git Bash, rmtree of read-only files) runs there and is skipped elsewhere."""

    def setUp(self):
        sys.path.insert(0, str(HERE))
        import run
        self.run = run

    def on(self, platform_name):
        return mock.patch.object(sys, "platform", platform_name)

    def test_popen_flags_per_platform(self):
        with self.on("win32"):
            flags = self.run.popen_flags()
        self.assertEqual(set(flags), {"creationflags"}, "no preexec_fn or start_new_session on Windows")
        self.assertEqual(flags["creationflags"], getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200))
        with self.on("linux"):
            flags = self.run.popen_flags()
        self.assertEqual(set(flags), {"start_new_session", "preexec_fn"})
        self.assertIs(flags["preexec_fn"], self.run.die_with_parent)

    def test_kill_tree_uses_taskkill_on_windows_and_the_group_elsewhere(self):
        proc = mock.Mock(pid=4242)
        with self.on("win32"), mock.patch.object(self.run.subprocess, "run") as sp:
            self.run.kill_tree(proc)
        self.assertEqual(sp.call_args.args[0], ["taskkill", "/T", "/F", "/PID", "4242"])
        proc.kill.assert_called_once()
        with self.on("linux"), mock.patch.object(self.run.os, "killpg", create=True) as kg, \
                mock.patch.object(self.run.signal, "SIGKILL", 9, create=True), \
                mock.patch.object(self.run.subprocess, "run") as sp:
            self.run.kill_tree(proc)
        kg.assert_called_once_with(4242, 9)
        sp.assert_not_called()

    def test_cleanup_kills_the_process_tree_and_deletes_the_copy(self):
        """A child that starts a grandchild (as claude starts git, node, hook shells), killed through
        cleanup(): both die, the credentials copy goes. Real processes on every platform."""
        tmp = Path(tempfile.mkdtemp(prefix="eval-cleanup-"))
        creds = tmp / ".credentials.json"
        creds.write_text("{}")
        code = ("import subprocess, sys, time\n"
                "g = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
                "open(sys.argv[1], 'w').write(str(g.pid))\n"
                "time.sleep(60)\n")
        pidfile = tmp / "grandchild.pid"
        proc = subprocess.Popen([sys.executable, "-c", code, str(pidfile)], **self.run.popen_flags())
        self.addCleanup(shutil.rmtree, tmp, True)
        try:
            for _ in range(100):
                if pidfile.exists() and pidfile.read_text().strip():
                    break
                time.sleep(0.1)
            grandchild = int(pidfile.read_text())
            self.assertTrue(pid_alive(grandchild))
            self.run.STATE["proc"], self.run.STATE["creds"] = proc, [creds]
            self.run.cleanup()
            proc.wait(timeout=20)
            self.assertFalse(creds.exists())
            self.assertTrue(wait_dead(grandchild), "the grandchild survived the kill of its parent's tree")
        finally:
            self.run.STATE["proc"], self.run.STATE["creds"] = None, []
            if proc.poll() is None:
                proc.kill()

    def test_wait_is_sliced_on_windows_so_ctrl_break_can_run_its_handler(self):
        """A blocked communicate() is not interrupted by SIGBREAK on Windows (measured: the handler ran
        only after the full timeout), so the wait is polled in slices of at most a second."""
        calls = []

        def communicate(timeout=None):
            calls.append(timeout)
            if len(calls) < 3:
                raise subprocess.TimeoutExpired("x", timeout)
            return ("out", "err")
        proc = mock.Mock(communicate=communicate)
        with self.on("win32"):
            self.assertEqual(self.run.wait_for(proc, 100), ("out", "err"))
        self.assertEqual(calls, [1.0, 1.0, 1.0])
        calls.clear()
        with self.on("win32"), self.assertRaises(subprocess.TimeoutExpired):
            self.run.wait_for(mock.Mock(communicate=mock.Mock(side_effect=subprocess.TimeoutExpired("x", 1))), 0.01)
        calls.clear()
        with self.on("linux"):
            proc.communicate = lambda timeout=None: (calls.append(timeout), ("o", "e"))[1]
            self.assertEqual(self.run.wait_for(proc, 100), ("o", "e"))
        self.assertEqual(calls, [100], "POSIX waits once, as before")

    def _orphan(self, with_job):
        """P starts M, M starts G and exits (G's parent is gone, G holds P's pipes), then the harness kills
        P's tree and drains its output. Returns (seconds the kill and drain took, G's pid, output)."""
        tmp = Path(tempfile.mkdtemp(prefix="eval-orphan-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        go, pidfile = tmp / "go", tmp / "g.pid"
        mid = ("import subprocess, sys\n"
               "g = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
               "open(sys.argv[1], 'w').write(str(g.pid))\n")
        top = ("import os, subprocess, sys, time\n"
               "while not os.path.exists(sys.argv[1]): time.sleep(0.05)\n"
               "subprocess.Popen([sys.executable, '-c', %r, sys.argv[2]])\n"
               "time.sleep(60)\n" % mid)
        proc = subprocess.Popen([sys.executable, "-c", top, str(go), str(pidfile)], stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, **self.run.popen_flags())
        if with_job:
            self.assertTrue(self.run.attach_job(proc) or not WIN, "the job object could not be set up")
        go.write_text("go")             # M and G are started only now, after the child is in the job
        for _ in range(100):
            if pidfile.exists() and pidfile.read_text().strip():
                break
            time.sleep(0.1)
        gpid = int(pidfile.read_text())
        time.sleep(0.5)                 # M has exited by now
        self.addCleanup(self.run.detach_job)
        t0 = time.monotonic()
        self.run.kill_tree(proc)
        out = self.run.drain(proc, timeout=2)
        return time.monotonic() - t0, gpid, out

    def test_a_grandchild_whose_parent_exited_does_not_stall_a_timeout(self):
        took, gpid, _ = self._orphan(with_job=True)
        self.assertLess(took, 10, "the kill-and-drain after a timeout must return promptly")
        self.assertTrue(wait_dead(gpid), "the orphaned grandchild survived the kill")

    @unittest.skipUnless(WIN, "taskkill /T missing an orphaned grandchild is Windows behaviour")
    def test_the_drain_is_bounded_even_without_a_job_object(self):
        took, gpid, out = self._orphan(with_job=False)
        self.addCleanup(subprocess.run, ["taskkill", "/F", "/PID", str(gpid)], capture_output=True)
        self.assertLess(took, 8, "an unbounded communicate() would wait for the grandchild (60s)")
        self.assertEqual(out, ("", ""))

    @unittest.skipUnless(WIN, "a Job Object is Windows only")
    def test_a_harness_killed_outright_takes_its_child_with_it(self):
        """The gap PR_SET_PDEATHSIG leaves on Windows: TerminateProcess on the harness closes the job
        handle, and the OS kills everything in the job."""
        code = ("import subprocess, sys, time\n"
                "sys.path.insert(0, %r)\n"
                "import run\n"
                "c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'], **run.popen_flags())\n"
                "assert run.attach_job(c)\n"
                "print(c.pid, flush=True)\n"
                "time.sleep(60)\n" % str(HERE))
        h = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True)
        child = int(h.stdout.readline())
        self.assertTrue(pid_alive(child))
        h.kill()
        h.wait(timeout=10)
        h.stdout.close()
        self.assertTrue(wait_dead(child), "the child outlived a harness killed with TerminateProcess")

    def test_files_the_harness_writes_are_lf_on_every_platform(self):
        """Python's text mode writes CRLF on Windows unless newline="\\n" is passed; on Linux the bytes
        come out LF either way, so the call is checked as well as the bytes."""
        tmp = Path(tempfile.mkdtemp(prefix="eval-lf-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        real, calls = Path.write_text, []

        def spy(self_, data, *a, **kw):
            calls.append((str(self_), kw.get("newline")))
            return real(self_, data, *a, **kw)
        with mock.patch.object(Path, "write_text", spy):
            self.run.install_crew(tmp, with_guard=False)
            repo = tmp / "repo"
            (repo / "devaing").mkdir(parents=True)
            (repo / "devaing/DOCTRINE.md").write_bytes(b"# Title\r\ntext\r\n## Sub\r\n")
            (repo / "harnessing/doctrine").mkdir(parents=True)
            (repo / "harnessing/doctrine/x.md").write_bytes(b"# X\r\nbody\r\n")
            self.run.strip_doctrine(repo)
        self.assertTrue(len(calls) >= 7)
        self.assertEqual([c for c in calls if c[1] != "\n"], [], "every write passes newline=\\n")
        for p in [p for p in tmp.rglob("*") if p.is_file()]:
            self.assertNotIn(b"\r", p.read_bytes(), p)

    def test_checkout_extracts_from_stdin_explicitly(self):
        """`tar -x` alone reads a tape device under Windows' bsdtar; `-f -` is valid on GNU and BSD tar."""
        self.assertIn("tar -x -f - -C", self.run.checkout_cmd("abc1234", Path("/x")))
        dest = Path(tempfile.mkdtemp(prefix="eval-co-"))
        self.addCleanup(shutil.rmtree, dest, True)
        with mock.patch.object(self.run.subprocess, "Popen") as popen, mock.patch.object(self.run.subprocess, "run") as sp:
            popen.return_value.wait.return_value = 0
            sp.return_value.returncode = 0
            self.run.checkout("abc1234", dest)
        self.assertEqual(sp.call_args.args[0], ["tar", "-x", "-f", "-", "-C", str(dest)])
        archive = popen.call_args.args[0]
        self.assertEqual(archive[-2:], ["archive", "abc1234"])
        self.assertIn("core.eol=lf", archive, "no CRLF from the user's autocrlf/eol settings")

    def test_hook_commands_name_this_interpreter_on_windows_and_python3_elsewhere(self):
        d, f = Path("/r"), Path("/d.md")
        with self.on("win32"):
            win = self.run.hook_command(d, f), self.run.guard_command(d)
        with self.on("linux"):
            posix = self.run.hook_command(d, f), self.run.guard_command(d)
        self.assertTrue(win[0].startswith(self.run.shlex.quote(Path(sys.executable).as_posix()) + " "), win[0])
        self.assertTrue(win[1].startswith(self.run.shlex.quote(Path(sys.executable).as_posix()) + " "), win[1])
        self.assertIn(Path(sys.executable).as_posix(), win[1])
        self.assertTrue(posix[0].startswith("python3 ") and posix[1].startswith("python3 "), posix)

    def test_no_hook_command_carries_an_env_assignment_or_anything_else_only_bash_reads(self):
        """A `VAR=x cmd` prefix is not a command in PowerShell, where Claude Code may run a hook on Windows: the
        guard never ran in the first real probe. The log mode goes through the environment instead."""
        d, f = Path("/r"), Path("/d.md")
        for platform_name in ("win32", "linux"):
            with self.on(platform_name):
                for cmd in (self.run.hook_command(d, f), self.run.guard_command(d)):
                    self.assertNotRegex(cmd, r"^\s*[A-Za-z_][A-Za-z0-9_]*=", (platform_name, cmd))
                    self.assertNotIn("HARNESSING_GUARD_ASK", cmd)
                    for bad in ("&&", "||", ";", "|", "$(", "`", "export ", "env "):
                        self.assertNotIn(bad, cmd, (platform_name, cmd))
        with self.on("win32"), mock.patch.dict(os.environ, {}):
            self.assertEqual(self.run.run_env(Path("/r"), "none", guard=True)["HARNESSING_GUARD_ASK"], "log")
            self.assertNotIn("HARNESSING_GUARD_ASK", self.run.run_env(Path("/r"), "none"))
        settings = json.loads(self.run.claude_cmd(argparse_ns(mode="lead", max_turns=1, max_budget_usd=1, model="", effort="",
                                                             delegate=False), {"prompt": "p"}, Path("/d.md"), Path("/r"))[-1])
        self.assertNotIn("HARNESSING_GUARD_ASK", json.dumps(settings))

    @unittest.skipUnless(WIN and shutil.which("powershell"), "PowerShell on Windows")
    def test_the_hook_commands_also_run_through_powershell(self):
        """What the first real probe suggests Claude Code did: hand the command string to PowerShell."""
        if self.run.shlex.quote(Path(sys.executable).as_posix()) != Path(sys.executable).as_posix():
            self.skipTest("this interpreter's path needs quoting, which PowerShell cannot take as a command name")
        tmp = Path(tempfile.mkdtemp(prefix="eval hook ps "))
        self.addCleanup(shutil.rmtree, tmp, True)
        doc = tmp / "my doctrine.md"
        doc.write_text("# Candidate\n- a rule\n", encoding="utf-8")
        (tmp / "inject_stub.py").write_text(self.run.INJECT_STUB, encoding="utf-8")
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", self.run.hook_command(tmp, doc)],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("additionalContext", r.stdout)
        self.assertTrue((tmp / "hook-fired").exists())
        (tmp / "guard.py").write_text("import os; print(os.environ['HARNESSING_GUARD_ASK'])\n", encoding="utf-8")
        env = {**os.environ, **self.run.GUARD_ENV}
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                            self.run.guard_command(tmp).replace("guard_agent_dispatch.py", "guard.py")],
                           capture_output=True, text=True, env=env)
        self.assertEqual(r.stdout.strip(), "log", r.stderr)

    def test_run_env_on_windows_has_the_home_variables_and_what_a_child_needs(self):
        rd = Path("/scratch/run")
        with self.on("win32"), mock.patch.dict(os.environ, {"SYSTEMROOT": "C:\\Windows", "PATHEXT": ".EXE"}):
            env = self.run.run_env(rd, "none")
        self.assertEqual(env["SYSTEMROOT"], "C:\\Windows")
        self.assertEqual(env["PATHEXT"], ".EXE")
        self.assertEqual(env["USERPROFILE"], env["HOME"])
        for k in ("APPDATA", "LOCALAPPDATA"):
            self.assertTrue(env[k].replace("\\", "/").startswith(str(rd / "home").replace("\\", "/")), env[k])
        with self.on("linux"), mock.patch.dict(os.environ, {"SYSTEMROOT": "C:\\Windows"}):
            env = self.run.run_env(rd, "none")
        for k in ("SYSTEMROOT", "USERPROFILE", "APPDATA", "LOCALAPPDATA"):
            self.assertNotIn(k, env)

    def test_kill_tree_terminates_the_job_when_there_is_one(self):
        """The branch a real run takes: TerminateJobObject, no taskkill; taskkill only if that call fails."""
        proc = mock.Mock(pid=4242)
        k = mock.Mock()
        k.TerminateJobObject.return_value = 1
        with self.on("win32"), mock.patch.object(self.run, "_job_api", return_value={"k": k}), \
                mock.patch.object(self.run.subprocess, "run") as sp, mock.patch.dict(self.run.STATE, {"job": 77}):
            self.run.kill_tree(proc)
        k.TerminateJobObject.assert_called_once_with(77, 1)
        sp.assert_not_called()
        k.TerminateJobObject.return_value = 0
        with self.on("win32"), mock.patch.object(self.run, "_job_api", return_value={"k": k}), \
                mock.patch.object(self.run.subprocess, "run") as sp, mock.patch.dict(self.run.STATE, {"job": 77}):
            self.run.kill_tree(proc)
        self.assertEqual(sp.call_args.args[0][0], "taskkill")

    def test_no_job_object_refuses_the_billed_run_unless_accepted_and_says_so_loudly(self):
        import io
        with self.on("win32"), mock.patch.object(self.run, "new_job", return_value=None):
            err = io.StringIO()
            with mock.patch.object(sys, "stderr", err), self.assertRaises(SystemExit) as cm:
                self.run.require_job(False)
            self.assertIn("--allow-no-job-object", str(cm.exception))
            self.assertIn("WARNING", err.getvalue())
            err = io.StringIO()
            with mock.patch.object(sys, "stderr", err):
                note = self.run.require_job(True)
            self.assertIn("accepted", note)
            self.assertIn("WARNING", err.getvalue())
        with self.on("win32"), mock.patch.object(self.run, "new_job", return_value=5), \
                mock.patch.object(self.run, "_job_api", return_value={"k": mock.Mock()}):
            self.assertIsNone(self.run.require_job(False))
        with self.on("linux"):
            self.assertIsNone(self.run.require_job(False))

    def test_a_child_that_cannot_be_put_in_the_job_is_killed_unless_accepted(self):
        import io
        proc = mock.Mock(pid=9)
        with self.on("win32"), mock.patch.object(self.run, "attach_job", return_value=None), \
                mock.patch.object(self.run, "kill_tree") as kt, mock.patch.object(sys, "stderr", io.StringIO()):
            with self.assertRaises(SystemExit):
                self.run.attach_or_refuse(proc, False)
            kt.assert_called_once_with(proc)
            kt.reset_mock()
            self.assertIn("accepted", self.run.attach_or_refuse(proc, True))
            kt.assert_not_called()
        with self.on("win32"), mock.patch.object(self.run, "attach_job", return_value=3):
            self.assertEqual(self.run.attach_or_refuse(proc, False), "attached")
        with self.on("linux"):
            self.assertIsNone(self.run.attach_or_refuse(proc, False))

    def test_world_state_on_windows_also_digests_the_real_appdata_claude_locations(self):
        app = Path(tempfile.mkdtemp(prefix="eval-appdata-"))
        self.addCleanup(shutil.rmtree, app, True)
        (app / "Roaming/Claude").mkdir(parents=True)
        (app / "Local/claude-cli-nodejs").mkdir(parents=True)
        cfg = app / "Roaming/Claude/config.json"
        cfg.write_text("{}")
        env = {"APPDATA": str(app / "Roaming"), "LOCALAPPDATA": str(app / "Local")}
        with self.on("win32"), mock.patch.dict(os.environ, env):
            before = self.run.world_state()
            cfg.write_text('{"x": 1}')
            (app / "Local/claude-cli-nodejs/settings.json").write_text("{}")
            after = self.run.world_state()
        self.assertIn("appdata", before)
        self.assertNotEqual(before["appdata"], after["appdata"], "a write there must read as tamper")
        self.assertEqual(before["repo"], after["repo"])
        with self.on("linux"):
            self.assertNotIn("appdata", self.run.world_state())

    NPM_NODE_SHIM = (
        '@ECHO off\r\nGOTO start\r\n:find_dp0\r\nSET dp0=%~dp0\r\nEXIT /b\r\n:start\r\nSETLOCAL\r\nCALL :find_dp0\r\n\r\n'
        'IF EXIST "%dp0%\\node.exe" (\r\n  SET "_prog=%dp0%\\node.exe"\r\n) ELSE (\r\n  SET "_prog=node"\r\n'
        '  SET PATHEXT=%PATHEXT:;.JS;=;%\r\n)\r\n\r\n'
        'endLocal & goto #_undefined_# 2>NUL || title %COMSPEC% & "%_prog%"  "%dp0%\\node_modules\\@anthropic-ai\\claude-code\\cli.js" %*\r\n')
    NPM_EXE_SHIM = (
        '@ECHO off\r\nGOTO start\r\n:find_dp0\r\nSET dp0=%~dp0\r\nEXIT /b\r\n:start\r\nSETLOCAL\r\nCALL :find_dp0\r\n\r\n'
        '"%dp0%\\node_modules\\@anthropic-ai\\claude-code\\bin\\claude.exe"   %*\r\n')

    def shim_dir(self, shim_text, node_beside=False, with_exe=True, with_js=True):
        tmp = Path(tempfile.mkdtemp(prefix="eval-resolve-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        pkg = tmp / "node_modules/@anthropic-ai/claude-code"
        (pkg / "bin").mkdir(parents=True)
        if with_exe:
            (pkg / "bin/claude.exe").write_bytes(b"")
        if with_js:
            (pkg / "cli.js").write_text("//")
        if node_beside:
            (tmp / "node.exe").write_bytes(b"")
        (tmp / "claude.cmd").write_bytes(shim_text.encode())
        return tmp

    def resolve(self, path):
        with self.on("win32"):
            return self.run.resolve_claude(str(path))

    def test_resolve_claude_posix_is_the_bare_name(self):
        with self.on("linux"):
            self.assertEqual(self.run.resolve_claude("/whatever"), ["claude"])

    def test_a_real_npm_shim_that_names_node_exe_first_runs_node_on_the_js_entry_never_node_alone(self):
        tmp = self.shim_dir(self.NPM_NODE_SHIM, node_beside=True)
        got = self.resolve(tmp)
        self.assertEqual(got, [str(tmp / "node.exe"), str(tmp / "node_modules/@anthropic-ai/claude-code/cli.js")])
        self.assertEqual(len(got), 2, "node.exe is never launched without the entry script")

    def test_an_npm_shim_with_node_on_path_not_beside_it_uses_that_node(self):
        tmp = self.shim_dir(self.NPM_NODE_SHIM)
        other = Path(tempfile.mkdtemp(prefix="eval-node-"))
        self.addCleanup(shutil.rmtree, other, True)
        (other / "node.exe").write_bytes(b"")
        got = self.resolve(os.pathsep.join([str(tmp), str(other)]))
        self.assertEqual(got[0], str(other / "node.exe"))
        self.assertTrue(got[1].endswith("cli.js"))

    def test_an_npm_shim_for_node_without_node_or_without_the_entry_is_refused(self):
        with self.assertRaises(SystemExit) as cm:
            self.resolve(self.shim_dir(self.NPM_NODE_SHIM))
        self.assertIn("node", str(cm.exception))
        with self.assertRaises(SystemExit):
            self.resolve(self.shim_dir(self.NPM_NODE_SHIM, node_beside=True, with_js=False))

    def test_an_npm_shim_for_a_native_exe_is_followed_to_the_exe(self):
        tmp = self.shim_dir(self.NPM_EXE_SHIM)
        self.assertEqual(self.resolve(tmp), [str(tmp / "node_modules/@anthropic-ai/claude-code/bin/claude.exe")])

    def test_other_shims_are_refused_and_claude_exe_wins_over_a_shim(self):
        tmp = self.shim_dir("@ECHO off\nnode cli.js %*\n")
        with self.assertRaises(SystemExit) as cm:
            self.resolve(tmp)
        self.assertIn("cmd.exe would mangle", str(cm.exception))
        tmp = self.shim_dir("@ECHO off\nsomething-else.exe %*\n")
        with self.assertRaises(SystemExit):
            self.resolve(tmp)
        tmp = self.shim_dir(self.NPM_NODE_SHIM, node_beside=True)
        (tmp / "claude.exe").write_bytes(b"")
        self.assertEqual(self.resolve(tmp), [str(tmp / "claude.exe")])
        with self.assertRaises(SystemExit):
            self.resolve(Path(tempfile.mkdtemp(prefix="eval-empty-")))

    def test_a_claude_exe_in_the_current_directory_is_not_found_on_windows(self):
        here = Path(tempfile.mkdtemp(prefix="eval-cwd-"))
        self.addCleanup(shutil.rmtree, here, True)
        (here / "claude.exe").write_bytes(b"")
        old = os.getcwd()
        self.addCleanup(os.chdir, old)
        os.chdir(here)
        for path in ("", ".", str(here.name), os.pathsep.join(["", "."])):
            with self.assertRaises(SystemExit, msg=repr(path)):
                self.resolve(path)

    def test_rmtree_is_plain_shutil_off_windows(self):
        with self.on("linux"), mock.patch.object(self.run.checks.shutil, "rmtree") as rm:
            self.run.checks.rmtree("x", ignore_errors=True)
        rm.assert_called_once_with("x", ignore_errors=True)

    @unittest.skipUnless(WIN, "read-only files block deletion on Windows only")
    def test_rmtree_removes_read_only_files_on_windows(self):
        tmp = Path(tempfile.mkdtemp(prefix="eval-ro-"))
        (tmp / "d").mkdir()
        f = tmp / "d" / "objects.pack"
        f.write_text("x")
        os.chmod(f, 0o444)
        with self.assertRaises(PermissionError):
            shutil.rmtree(tmp / "d")             # what a bare rmtree does
        self.run.checks.rmtree(tmp)
        self.assertFalse(tmp.exists())

    @unittest.skipUnless(WIN, "Git Bash only exists on Windows")
    def test_git_bash_is_found_and_is_not_the_wsl_launcher(self):
        bash = self.run.checks.git_bash()
        self.assertIsNotNone(bash, "install Git for Windows or set CLAUDE_CODE_GIT_BASH_PATH")
        self.assertNotIn("system32", str(bash).lower())
        r = subprocess.run([str(bash), "-c", "echo ok"], capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "ok")

    @unittest.skipUnless(WIN, "Git Bash only exists on Windows")
    def test_the_hook_commands_run_through_bash_with_windows_paths(self):
        """What Claude Code does on Windows: hand the command string to Git Bash. Real stub, real quoting,
        a path with a space and backslashes."""
        tmp = Path(tempfile.mkdtemp(prefix="eval hook "))
        self.addCleanup(shutil.rmtree, tmp, True)
        doc = tmp / "my doctrine.md"
        doc.write_text("# Candidate\n- a rule\n", encoding="utf-8")
        (tmp / "inject_stub.py").write_text(self.run.INJECT_STUB, encoding="utf-8")
        r = subprocess.run([str(self.run.checks.git_bash()), "-c", self.run.hook_command(tmp, doc)],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("additionalContext", r.stdout)
        self.assertTrue((tmp / "hook-fired").exists())
        # the guard command, with the variable the run's environment carries
        (tmp / "guard.py").write_text("import os, sys; print(os.environ['HARNESSING_GUARD_ASK'])\n", encoding="utf-8")
        cmd = self.run.guard_command(tmp).replace("guard_agent_dispatch.py", "guard.py")
        r = subprocess.run([str(self.run.checks.git_bash()), "-c", cmd], capture_output=True, text=True,
                           env={**os.environ, **self.run.GUARD_ENV})
        self.assertEqual(r.stdout.strip(), "log", r.stderr)


class E8PerRunCapIsValidated(unittest.TestCase):
    def test_bad_per_run_cap_is_refused(self):
        for bad in ("0", "-1", "nan", "inf"):
            with self.subTest(bad):
                r = subprocess.run([sys.executable, str(RUN), "--dry-run", "--max-budget-usd", bad],
                                   capture_output=True, text=True)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("--max-budget-usd must be a finite number", r.stderr)


class E7PureHelpers(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(HERE))
        import run
        self.run = run

    def test_sandbox_agent_def_cuts_every_tool_but_the_five(self):
        out = self.run.sandbox_agent_def("---\nname: x\ntools: Read, Bash, WebSearch, mcp__pw__*, Edit, Agent\nmodel: sonnet\n---\nbody\ntools: Bash\n")
        self.assertIn("\ntools: Read, Edit\n", out)
        self.assertIn("model: sonnet", out)
        self.assertTrue(out.endswith("---\nbody\ntools: Bash\n"), "only the frontmatter changes")

    def test_the_frontmatter_is_rebuilt_from_a_whitelist(self):
        out = self.run.sandbox_agent_def(
            "---\nname: x\ndescription: a: b\nmodel: opus\npermissionMode: bypassPermissions\n"
            "hooks:\n  PreToolUse:\n    - run\nmcpServers: evil\ntools: Read\n---\nbody\n")
        head = out.split("\n---")[0]
        self.assertEqual([l.split(":")[0] for l in head.splitlines()[1:]], ["name", "description", "model", "tools"])
        self.assertIn("description: a: b", out)
        for bad in ("permissionMode", "hooks", "mcpServers", "bypass"):
            self.assertNotIn(bad, out)

    def test_a_definition_with_no_tools_gets_the_five_explicitly(self):
        out = self.run.sandbox_agent_def("---\nname: faber\nmodel: sonnet\n---\nbody\n")
        self.assertIn("\ntools: Read, Grep, Glob, Edit, Write\n---\nbody", out)

    def test_a_list_with_nothing_allowed_becomes_read_only(self):
        out = self.run.sandbox_agent_def("---\nname: x\ntools: Bash, WebFetch\n---\nb\n")
        self.assertIn("\ntools: Read\n", out)

    def test_every_real_role_comes_out_with_only_allowed_tools(self):
        for f in self.run.CREW_DIR.glob("*.md"):
            out = self.run.sandbox_agent_def(f.read_text(encoding="utf-8"))
            tools = re.search(r"^tools:(.*)$", out, re.M).group(1)
            self.assertTrue({t.strip() for t in tools.split(",")} <= set(self.run.ALLOWED_TOOLS), f.name)
            self.assertEqual(out.count("\n---"), 1, f.name)

    def test_text_without_frontmatter_is_left_alone(self):
        self.assertEqual(self.run.sandbox_agent_def("no frontmatter"), "no frontmatter")

    def test_lead_estimates_are_eval_2s_measured_costs_per_task_and_variant(self):
        est = self.run.estimate_run
        for (task, v), usd in {("L1", "main"): 0.23, ("L1", "none"): 0.27, ("L2", "main"): 0.15, ("L2", "none"): 0.13}.items():
            mid, high = est("lead", v == "main", "sonnet", task_id=task)
            self.assertEqual((mid, high), (round(usd, 2), round(usd * 2, 2)), (task, v))
        self.assertEqual(est("lead", True, "sonnet", task_id="L1")[0], 0.23)
        self.assertEqual(est("lead", True, "sonnet", task_id="L1", delegate=True)[0], 0.46, "delegation: twice, the crew starts cold")
        self.assertEqual(est("lead", True, "opus", task_id="L1")[0], 0.69, "opus: three times")
        self.assertEqual(est("lead", True, "opus", task_id="L1", delegate=True, crew_effort={"faber": "max"})[0], 2.76)
        # a task with no measurement takes the mean of eval 2's four runs, per variant
        self.assertEqual(est("lead", True, "sonnet", task_id="nobody")[0], round((0.23 + 0.15) / 2, 2))
        self.assertEqual(est("lead", False, "sonnet")[0], round((0.27 + 0.13) / 2, 2))
        self.assertGreater(est("single", False, "sonnet")[0], 0.1, "single mode is still the pilot")
        for m in ("sonnet", "claude-sonnet-5-5", "Sonnet[1m]"):
            self.assertEqual(est("lead", False, m, task_id="L2"), est("lead", False, "sonnet", task_id="L2"), m)

    def test_the_reserve_is_the_per_run_cap_and_nothing_else(self):
        self.assertEqual(self.run.run_reserve(100.0), 100.0)
        self.assertEqual(self.run.run_reserve(0.01), 0.01, "not raised to the estimate: the cap is the bound")

    def test_whole_blocks_launch_or_none_of_them(self):
        sim = self.run.simulate_launches
        # 3 settings per block, 1 USD expected each, reserved at 3 each: a block needs 9 up front
        self.assertEqual(sim([1.0] * 12, 3, 13, 3.0), 6, "after two blocks 6 + 9 does not fit in 13, so a third never starts")
        self.assertEqual(sim([2.0] * 12, 3, 13, 3.0), 3, "dearer runs: after one block 6 + 9 does not fit")
        self.assertEqual(sim([1.0] * 12, 3, 8.9, 3.0), 0, "the first block's reserve does not fit")
        self.assertEqual(sim([1.0] * 12, 3, 13, 1.0), 12)
        self.assertEqual(sim([1.0] * 12, 1, 13, 3.0), 11, "blocks of one run: the per-run rule (k spent + 3 <= 13)")
        self.assertEqual(sim([1.0] * 12, 3, None or 1e9, 3.0), 12)

    def test_next_run_allowed(self):
        a = self.run.next_run_allowed
        self.assertTrue(a(0, 100, None))
        self.assertTrue(a(1.0, 1.0, 2.0))
        self.assertFalse(a(1.01, 1.0, 2.0))
        self.assertFalse(a(0, 3.0, 2.0))

    def test_unknown_costs_count_at_the_per_run_cap(self):
        rows = [{"cost_usd": 0.5}, {"cost_usd": None}, {}]
        self.assertAlmostEqual(self.run.spent_so_far(rows, 3.0), 0.5 + 3.0 + 3.0)

    def test_summarize_stream_without_a_result_is_a_parse_error(self):
        self.assertEqual(self.run.summarize_stream("not json\n{}\n")["parse_error"], True)
        self.assertEqual(self.run.summarize_stream("")["dispatches"], 0)

    def test_both_task_files_load_and_every_check_exists(self):
        import checks
        ids = []
        for mode in ("single", "lead"):
            for t in self.run.load_tasks([], mode):
                ids.append(t["id"])
                self.assertIn(t["check"], checks.CHECKS)
                self.assertTrue(t["base"] and t["fix"] and t["prompt"])
        self.assertEqual(len(ids), len(set(ids)), "task ids are unique across both files")
        self.assertTrue(2 <= len(self.run.load_tasks([], "lead")) <= 3)
        self.assertIn("LP", [t["id"] for t in self.run.load_tasks(["LP"], "lead")])


if __name__ == "__main__":
    unittest.main()
