#!/usr/bin/env python3
"""
Tests for guard_agent_dispatch.py, install.py's skill-linking, and
inject_doctrine.py's drift check.

No test convention exists in this repo yet (no unittest/pytest usage found anywhere
under harnessing/ or devaing/'s own scripts) -- this is one stdlib-only unittest
file for the whole hooks+installer surface, extended rather than duplicated as
each piece was added, run directly:

  python harnessing/hooks/test_guard_agent_dispatch.py

Every test that touches "the machine" points HOME/USERPROFILE (or Path.home()
via mock) at a temporary directory first, and run_hook() gives the hook a temporary
HOME holding the repo's own role definitions (harnessing/agents/*.md). Nothing here
reads or writes the real ~/.claude, so the suite passes on a machine with no agents
installed.
"""
import contextlib
import difflib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HOOK_DIR = Path(__file__).resolve().parent
HARNESSING_DIR = HOOK_DIR.parent
sys.path.insert(0, str(HOOK_DIR))
sys.path.insert(0, str(HARNESSING_DIR))

import guard_agent_dispatch as guard  # noqa: E402
import install as harnessing_install  # noqa: E402

INJECT_DOCTRINE = HOOK_DIR / "inject_doctrine.py"
CONDENSED = HARNESSING_DIR / "doctrine" / "condensed.md"
INSTALL_PY = HARNESSING_DIR / "install.py"


_SAVED_HOME = {}
_MODULE_HOME = []


def setUpModule():
    """In-process tests (Path.home() in guard.declared_model) get an empty HOME too."""
    home = tempfile.mkdtemp(prefix="guard-module-home-")
    _MODULE_HOME.append(home)
    for k in ("HOME", "USERPROFILE"):
        _SAVED_HOME[k] = os.environ.get(k)
        os.environ[k] = home


def tearDownModule():
    for k, v in _SAVED_HOME.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    for h in _MODULE_HOME:
        shutil.rmtree(h, ignore_errors=True)


def publish(module: Path, rel: str, text: str) -> None:
    """List `text` in a module's manifest as a version of `rel` it once published."""
    with open(module / "shipped.sha256", "a", encoding="utf-8") as f:
        f.write(f"{harnessing_install.digest(text.encode('utf-8'))} {rel}\n")


def old_version(rel: str) -> bytes:
    """A version of a harnessing file that git history holds and differs from today's."""
    def git(*args):
        return subprocess.run(["git", *args], cwd=HARNESSING_DIR, capture_output=True, check=True).stdout
    now = (HARNESSING_DIR / rel).read_bytes().replace(b"\r", b"")
    for commit in git("log", "--format=%H", "--", rel).decode().split():
        data = git("show", f"{commit}:harnessing/{rel}")
        if data.replace(b"\r", b"") != now:
            return data
    raise RuntimeError(f"git history holds no other version of {rel}")


def agent_input(session_id="sess-1", description="Faber: issue 98 distributors",
                 prompt="You are Faber, the builder.", model="sonnet", tool_name="Agent",
                 subagent_type="general-purpose"):
    return json.dumps({
        "session_id": session_id,
        "tool_name": tool_name,
        "tool_input": {
            "description": description,
            "prompt": prompt,
            "model": model,
            "subagent_type": subagent_type,
        },
    })


@contextlib.contextmanager
def definition_dir(**agents: str):
    """A throwaway project holding .claude/agents/<name>.md definitions, yielded
    as a cwd. Each keyword is an agent name and the model its frontmatter
    declares; pass an empty string for a definition that declares none.
    """
    tmp = Path(tempfile.mkdtemp())
    try:
        d = tmp / ".claude" / "agents"
        d.mkdir(parents=True)
        for name, model in agents.items():
            model_line = f"model: {model}\n" if model else ""
            (d / f"{name}.md").write_text(
                f"---\nname: {name}\ndescription: a test definition\n{model_line}---\n\nBody.\n",
                encoding="utf-8",
            )
        yield str(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def run_hook(stdin_text: str, register_dir: Path, extra_env: dict | None = None) -> subprocess.CompletedProcess:
    """Run the hook as a real subprocess (the actual invocation contract), pointed
    at an isolated register directory via monkeypatched REGISTER_DIR -- done by
    running a tiny wrapper script rather than patching the user's real
    ~/.claude/harnessing directory.
    """
    wrapper = f"""
import sys
sys.path.insert(0, {str(HOOK_DIR)!r})
import guard_agent_dispatch as guard
from pathlib import Path
guard.REGISTER_DIR = Path({str(register_dir)!r})
sys.exit(guard.main())
"""
    # A hermetic HOME holding the repo's own role definitions: declared_model() reads
    # ~/.claude/agents, so a test must not depend on what the machine running it has installed.
    home = Path(tempfile.mkdtemp(prefix="guard-home-"))
    try:
        agents = home / ".claude" / "agents"
        agents.mkdir(parents=True)
        for f in (HARNESSING_DIR / "agents").glob("*.md"):
            shutil.copy(f, agents / f.name)
        env = {k: v for k, v in os.environ.items() if k not in ("HOME", "USERPROFILE")}
        env["HOME"] = env["USERPROFILE"] = str(home)
        env.pop("HARNESSING_GUARD_ASK", None)
        env.update(extra_env or {})
        # Claude Code writes the payload as UTF-8 bytes, whatever the locale.
        r = subprocess.run([sys.executable, "-c", wrapper],
                           input=stdin_text.encode("utf-8"), capture_output=True, env=env)
        return subprocess.CompletedProcess(r.args, r.returncode,
                                           r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace"))
    finally:
        shutil.rmtree(home, ignore_errors=True)


class TestRoleExtraction(unittest.TestCase):
    def test_description_prefix(self):
        self.assertEqual(guard.extract_role("Faber: build the thing", ""), "Faber")

    def test_case_insensitive_and_instance_suffix(self):
        self.assertEqual(guard.extract_role("faber2: another fix", ""), "Faber")
        self.assertEqual(guard.extract_role("TESTAROSSA1: verify it", ""), "Testarossa")

    def test_falls_back_to_prompt(self):
        role = guard.extract_role("some unrelated description",
                                   "You are MarcoPolo, doing reconnaissance.")
        self.assertEqual(role, "MarcoPolo")

    def test_role_read_from_agent_type(self):
        role = guard.extract_role("", "", "faber")
        self.assertEqual(role, "Faber")

    def test_agent_type_wins_over_a_description_that_names_nothing(self):
        role = guard.extract_role("build the thing", "generic prompt", "marcopolo")
        self.assertEqual(role, "MarcoPolo")

    def test_non_role_agent_type_is_ignored(self):
        self.assertIsNone(guard.extract_role("", "", "general-purpose"))

    def test_unrecognised_role_returns_none(self):
        self.assertIsNone(guard.extract_role("code-reviewer: look at this", "You are a helpful reviewer."))

    def test_no_role_anywhere_returns_none(self):
        self.assertIsNone(guard.extract_role("fix the bug", "Please fix this bug in the code."))


class TestDecide(unittest.TestCase):
    def test_faber_without_model_denies(self):
        decision, reason = guard.decide("Faber", {}, [])
        self.assertEqual(decision, "deny")
        self.assertIn("Faber", reason)
        self.assertIn("model", reason)

    def test_faber_with_model_allows(self):
        decision, reason = guard.decide("Faber", {"model": "sonnet"}, [])
        self.assertIsNone(decision)
        self.assertIsNone(reason)

    def test_role_agent_type_supplies_the_model(self):
        """A dispatch through an agent type whose definition carries a model does
        not have to repeat it on the call. Read from a temporary project rather
        than from the machine's real ~/.claude, so the test says the same thing
        on a machine where nothing is installed."""
        with definition_dir(faber="sonnet") as cwd:
            decision, reason = guard.decide("Faber", {"subagent_type": "faber"}, [], cwd)
        self.assertIsNone(decision)

    def test_generic_agent_type_without_model_still_denies(self):
        decision, reason = guard.decide("Faber", {"subagent_type": "general-purpose"}, [])
        self.assertEqual(decision, "deny")
        self.assertIn("subagent_type", reason)

    def test_gaudi_without_model_denies(self):
        """Gaudi runs on the top of the range and says so, in its definition or on
        the call. A bare "Gaudi: ..." with neither reaches the top by omission,
        which is exactly what the check refuses."""
        decision, reason = guard.decide("Gaudi", {}, [])
        self.assertEqual(decision, "deny")

    def test_gaudi_with_explicit_model_allows(self):
        decision, reason = guard.decide("Gaudi", {"model": "opus"}, [])
        self.assertIsNone(decision)

    def test_second_dispatch_same_role_asks(self):
        prior = [{"role": "Faber", "description": "first task", "timestamp": "2026-09-15T10:00:00+00:00"}]
        decision, reason = guard.decide("Faber", {"model": "sonnet"}, prior)
        self.assertEqual(decision, "ask")
        self.assertIn("Faber", reason)
        self.assertIn("first task", reason)
        self.assertIn("2026-09-15T10:00:00+00:00", reason)

    def test_different_role_in_register_does_not_ask(self):
        prior = [{"role": "MarcoPolo", "description": "recon", "timestamp": "2026-09-15T10:00:00+00:00"}]
        decision, reason = guard.decide("Faber", {"model": "sonnet"}, prior)
        self.assertIsNone(decision)

    def test_second_marcopolo_dispatch_does_not_ask(self):
        """One per question is MarcoPolo's shape, so a second one is not a smell."""
        prior = [{"role": "MarcoPolo", "description": "recon on the sync", "timestamp": "2026-09-15T10:00:00+00:00"}]
        decision, reason = guard.decide("MarcoPolo", {"model": "sonnet"}, prior)
        self.assertIsNone(decision)

    def test_marcopolo_without_model_still_denies(self):
        """Exempt from the reuse check, never from the model check."""
        prior = [{"role": "MarcoPolo", "description": "recon", "timestamp": "2026-09-15T10:00:00+00:00"}]
        decision, reason = guard.decide("MarcoPolo", {}, prior)
        self.assertEqual(decision, "deny")

    def test_second_gaudi_dispatch_asks(self):
        prior = [{"role": "Gaudi", "description": "design the migration", "timestamp": "2026-09-15T10:00:00+00:00"}]
        decision, reason = guard.decide("Gaudi", {"model": "opus"}, prior)
        self.assertEqual(decision, "ask")
        self.assertIn("design the migration", reason)

    def test_second_testarossa_dispatch_asks(self):
        prior = [{"role": "Testarossa", "description": "verify slice 5", "timestamp": "2026-09-15T10:00:00+00:00"}]
        decision, reason = guard.decide("Testarossa", {"model": "sonnet"}, prior)
        self.assertEqual(decision, "ask")


class TestModelDetermination(unittest.TestCase):
    """The check that covers every dispatch, not only the five roles. The unnamed
    catch-all is where the bill lands: `general-purpose` was 32% of a week's usage
    on this machine while the whole named crew was 4%."""

    def test_explicit_model_determines(self):
        self.assertTrue(guard.determines_model({"model": "sonnet"}, ""))

    def test_explicit_inherit_does_not_determine(self):
        """`inherit` is not a missing value, it is a request for the lead's model."""
        self.assertFalse(guard.determines_model({"model": "inherit"}, ""))
        self.assertFalse(guard.determines_model({"model": "  INHERIT  "}, ""))

    def test_blank_model_does_not_determine(self):
        self.assertFalse(guard.determines_model({"model": "   "}, ""))
        self.assertFalse(guard.determines_model({}, ""))

    def test_definition_supplies_the_model(self):
        with definition_dir(scribe="haiku") as cwd:
            self.assertTrue(guard.determines_model({"subagent_type": "scribe"}, cwd))

    def test_definition_declaring_inherit_does_not_determine(self):
        """106 of the 163 plugin definitions installed on this machine say this,
        so a fan-out of personas runs every one on the lead's model."""
        with definition_dir(reviewer="inherit") as cwd:
            self.assertFalse(guard.determines_model({"subagent_type": "reviewer"}, cwd))

    def test_definition_without_a_model_line_does_not_determine(self):
        with definition_dir(silent="") as cwd:
            self.assertFalse(guard.determines_model({"subagent_type": "silent"}, cwd))

    def test_call_overrides_a_definition_that_inherits(self):
        with definition_dir(reviewer="inherit") as cwd:
            self.assertTrue(guard.determines_model(
                {"subagent_type": "reviewer", "model": "sonnet"}, cwd))

    def test_plugin_scoped_type_is_looked_up_by_its_bare_name(self):
        with definition_dir(**{"ce-security-reviewer": "sonnet"}) as cwd:
            self.assertTrue(guard.determines_model(
                {"subagent_type": "compound-engineering:ce-security-reviewer"}, cwd))

    def test_builtin_type_has_no_definition(self):
        self.assertIsNone(guard.declared_model("general-purpose", ""))
        self.assertIsNone(guard.declared_model("Explore", ""))

    def test_a_name_that_is_not_a_name_is_refused_rather_than_resolved(self):
        self.assertIsNone(guard.declared_model("../../etc/passwd", ""))
        self.assertIsNone(guard.declared_model("", ""))

    def test_frontmatter_parsing(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            no_fm = tmp / "plain.md"
            no_fm.write_text("model: sonnet\n", encoding="utf-8")
            self.assertIsNone(guard._frontmatter_model(no_fm),
                              "a model line outside frontmatter is not frontmatter")

            quoted = tmp / "quoted.md"
            quoted.write_text('---\nname: q\nmodel: "haiku"\n---\nbody\n', encoding="utf-8")
            self.assertEqual(guard._frontmatter_model(quoted), "haiku")

            after = tmp / "after.md"
            after.write_text("---\nname: a\n---\n\nmodel: opus\n", encoding="utf-8")
            self.assertIsNone(guard._frontmatter_model(after),
                              "the body is not the frontmatter")

            self.assertIsNone(guard._frontmatter_model(tmp / "missing.md"))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_unnamed_dispatch_without_model_denies(self):
        decision, reason = guard.decide(None, {"subagent_type": "general-purpose"}, [])
        self.assertEqual(decision, "deny")
        self.assertIn("general-purpose", reason)
        self.assertIn("model", reason)

    def test_unnamed_dispatch_with_model_allows(self):
        decision, reason = guard.decide(None, {"subagent_type": "general-purpose", "model": "sonnet"}, [])
        self.assertIsNone(decision)

    def test_fork_inherits_by_definition_and_is_exempt(self):
        decision, reason = guard.decide(None, {"subagent_type": "fork"}, [])
        self.assertIsNone(decision)

    def test_reason_names_the_inherit_case_differently(self):
        _, inherited = guard.decide(None, {"subagent_type": "ce-x", "model": "inherit"}, [])
        _, omitted = guard.decide(None, {"subagent_type": "ce-x"}, [])
        self.assertIn("inherit", inherited)
        self.assertIn("determines no model", omitted)


class TestRegisterIO(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_missing_file_returns_empty(self):
        self.assertEqual(guard.load_register(self.tmp / "nope.jsonl"), [])

    def test_append_then_load_round_trips(self):
        path = self.tmp / "s.jsonl"
        guard.append_register(path, {"role": "Faber", "description": "x", "timestamp": "t"})
        guard.append_register(path, {"role": "Gaudi", "description": "y", "timestamp": "t2"})
        entries = guard.load_register(path)
        self.assertEqual([e["role"] for e in entries], ["Faber", "Gaudi"])

    def test_corrupt_register_fails_open(self):
        path = self.tmp / "corrupt.jsonl"
        path.write_text("{not json\n{\"role\": \"Faber\", \"description\": \"ok line\", \"timestamp\": \"t\"}\n",
                         encoding="utf-8")
        entries = guard.load_register(path)
        # the corrupt line is skipped, the valid one still comes through
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["role"], "Faber")

    def test_totally_unreadable_register_fails_open(self):
        # a directory where a file is expected raises OSError on read_text
        path = self.tmp / "adir.jsonl"
        path.mkdir()
        self.assertEqual(guard.load_register(path), [])


class TestEndToEnd(unittest.TestCase):
    """Runs the hook as the real subprocess Claude Code would invoke, stdin in,
    stdout/exit code out, against an isolated register directory."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_faber_without_model_is_denied(self):
        stdin = agent_input(model=None)
        # simulate an omitted model by dropping the key entirely
        payload = json.loads(stdin)
        del payload["tool_input"]["model"]
        result = run_hook(json.dumps(payload), self.tmp)
        self.assertEqual(result.returncode, 0)
        out = json.loads(result.stdout)
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertIn("model", out["hookSpecificOutput"]["permissionDecisionReason"])

    def test_faber_with_model_is_allowed_silently(self):
        result = run_hook(agent_input(model="sonnet"), self.tmp)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "")

    def test_gaudi_on_top_of_range_is_allowed(self):
        result = run_hook(agent_input(description="Gaudi: design the migration",
                                       prompt="You are Gaudi, the architect.",
                                       model="opus"), self.tmp)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "")

    def test_second_faber_dispatch_same_session_asks_and_names_first(self):
        run_hook(agent_input(session_id="sess-a", description="Faber: issue 98 distributors", model="sonnet"), self.tmp)
        result = run_hook(agent_input(session_id="sess-a", description="Faber: issue 101 quotations", model="sonnet"), self.tmp)
        out = json.loads(result.stdout)
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "ask")
        self.assertIn("issue 98 distributors", out["hookSpecificOutput"]["permissionDecisionReason"])

    def test_log_mode_records_the_would_ask_and_allows(self):
        log = {"HARNESSING_GUARD_ASK": "log"}
        run_hook(agent_input(session_id="sess-l", description="Faber: issue 98", model="sonnet"), self.tmp, log)
        result = run_hook(agent_input(session_id="sess-l", description="Faber: issue 101", model="sonnet"), self.tmp, log)
        self.assertEqual(result.stdout.strip(), "", "log mode never asks")
        entries = guard.load_register(self.tmp / "sess-l.jsonl")
        self.assertEqual([e.get("would_ask") for e in entries], [None, True])

    def test_log_mode_still_denies_an_undetermined_model(self):
        result = run_hook(agent_input(session_id="sess-m", description="Faber: x", model=""), self.tmp,
                          {"HARNESSING_GUARD_ASK": "log"})
        self.assertEqual(json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_any_other_value_keeps_the_ask(self):
        for v in ("", "ask", "0"):
            run_hook(agent_input(session_id=f"s{v}", description="Faber: a", model="sonnet"), self.tmp, {"HARNESSING_GUARD_ASK": v})
            r = run_hook(agent_input(session_id=f"s{v}", description="Faber: b", model="sonnet"), self.tmp, {"HARNESSING_GUARD_ASK": v})
            self.assertEqual(json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"], "ask", v)

    def test_repeated_marcopolo_is_silent_and_still_recorded(self):
        for n in (1, 2, 3):
            result = run_hook(agent_input(session_id="sess-mp",
                                          description=f"MarcoPolo: question {n}",
                                          prompt="You are MarcoPolo, doing reconnaissance.",
                                          model="sonnet"), self.tmp)
            self.assertEqual(result.stdout.strip(), "", f"dispatch {n} should be silent")
        entries = guard.load_register(self.tmp / "sess-mp.jsonl")
        self.assertEqual([e["role"] for e in entries], ["MarcoPolo"] * 3)

    def test_same_role_different_session_does_not_ask(self):
        run_hook(agent_input(session_id="sess-a", description="Faber: issue 98 distributors", model="sonnet"), self.tmp)
        result = run_hook(agent_input(session_id="sess-b", description="Faber: issue 101 quotations", model="sonnet"), self.tmp)
        self.assertEqual(result.stdout.strip(), "")

    def test_dispatch_through_role_agent_type_needs_no_model(self):
        stdin = agent_input(description="build the slice", prompt="do the work",
                             subagent_type="faber")
        payload = json.loads(stdin)
        del payload["tool_input"]["model"]
        result = run_hook(json.dumps(payload), self.tmp)
        self.assertEqual(result.stdout.strip(), "", "should be allowed silently")
        entries = guard.load_register(self.tmp / "sess-1.jsonl")
        self.assertEqual(entries[0]["role"], "Faber")
        self.assertEqual(entries[0]["subagent_type"], "faber")

    def test_unrecognised_role_without_a_model_is_denied(self):
        """The hole this check was added to close: no role, no model, so it ran on
        the lead's model and nothing said a word."""
        result = run_hook(agent_input(description="code-reviewer: look at this diff",
                                       prompt="You are a meticulous code reviewer.",
                                       model=None), self.tmp)
        self.assertEqual(result.returncode, 0)
        out = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(out["permissionDecision"], "deny")

    def test_unrecognised_role_with_a_model_is_allowed_and_not_recorded(self):
        """It is allowed because it says what it costs, and it is not written to
        the register because the register is an account of roles, and this is not
        one."""
        result = run_hook(agent_input(description="code-reviewer: look at this diff",
                                       prompt="You are a meticulous code reviewer.",
                                       model="sonnet"), self.tmp)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "")
        self.assertEqual(guard.load_register(self.tmp / "sess-1.jsonl"), [])

    def test_non_ascii_payload_is_read_as_utf8_whatever_the_locale(self):
        """Under a non-UTF-8 stdin encoding (Windows' ANSI code page) a payload
        with non-ASCII text used to fail to decode, and the guard failed open.
        Claude Code's JSON carries the characters raw, not as \\u escapes."""
        payload = json.dumps(json.loads(agent_input(description="Faber: Ángel revisa Á", model=None)),
                             ensure_ascii=False)
        result = run_hook(payload, self.tmp,
                          {"PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"})
        self.assertEqual(json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_malformed_stdin_fails_open(self):
        result = subprocess.run(
            [sys.executable, "-c", f"import sys; sys.path.insert(0, {str(HOOK_DIR)!r}); "
                                    f"import guard_agent_dispatch as g; sys.exit(g.main())"],
            input="{not valid json", capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "")

    def test_unwritable_register_still_allows(self):
        # point REGISTER_DIR at a path that can't be created (a file standing where
        # a directory is expected), and confirm the call is still allowed.
        blocker = self.tmp / "blocker"
        blocker.write_text("x", encoding="utf-8")
        bad_register_dir = blocker / "agent-dispatch-register"
        result = run_hook(agent_input(model="sonnet"), bad_register_dir)
        self.assertEqual(result.returncode, 0)
        # allowed (no deny/ask JSON), even though the register write failed
        if result.stdout.strip():
            out = json.loads(result.stdout)
            self.assertNotEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")


class TestSkillLinking(unittest.TestCase):
    """install.py's install-as-a-link machinery: _skill_state, _install_one_skill,
    _remove_installed_skill. Real filesystem, temp directories only -- never the
    real ~/.claude.
    """

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="linktest_"))
        self.module = self.tmp / "module"
        self.src = self.module / "skills" / "myskill"
        self.src.mkdir(parents=True)
        (self.src / "SKILL.md").write_text("v1", encoding="utf-8")
        self.dest = self.tmp / "dest" / "myskill"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _content(self, path):
        return (path / "SKILL.md").read_text(encoding="utf-8")

    def test_link_created_from_absent(self):
        step = harnessing_install._install_one_skill("myskill", self.src, self.dest, check=False)
        self.assertEqual(step.status, "written")
        self.assertTrue(self.dest.is_symlink() or harnessing_install._is_junction(self.dest))
        self.assertEqual(self._content(self.dest), "v1")
        # and it is live: editing the source is visible with no reinstall
        (self.src / "SKILL.md").write_text("v2", encoding="utf-8")
        self.assertEqual(self._content(self.dest), "v2")

    def test_check_on_absent_reports_and_writes_nothing(self):
        step = harnessing_install._install_one_skill("myskill", self.src, self.dest, check=True)
        self.assertEqual(step.status, "missing")
        self.assertFalse(self.dest.exists())

    def test_second_run_is_ok_linked_and_resolving(self):
        harnessing_install._install_one_skill("myskill", self.src, self.dest, check=False)
        step = harnessing_install._install_one_skill("myskill", self.src, self.dest, check=False)
        self.assertEqual(step.status, "ok")
        self.assertIn("linked and resolving", step.detail)

    def test_existing_copy_current_content_is_replaced_with_a_link(self):
        self.dest.mkdir(parents=True)
        (self.dest / "SKILL.md").write_text("v1", encoding="utf-8")  # matches src
        state, _ = harnessing_install._skill_state(self.dest, self.src)
        self.assertEqual(state, "copied_current")

        check_step = harnessing_install._install_one_skill("myskill", self.src, self.dest, check=True)
        self.assertEqual(check_step.status, "missing")
        self.assertIn("copied and current", check_step.detail)
        self.assertTrue(self.dest.is_dir() and not self.dest.is_symlink())  # --check wrote nothing

        step = harnessing_install._install_one_skill("myskill", self.src, self.dest, check=False)
        self.assertEqual(step.status, "updated")
        self.assertTrue(self.dest.is_symlink() or harnessing_install._is_junction(self.dest))

    def test_existing_copy_stale_content_is_replaced_with_a_link(self):
        self.dest.mkdir(parents=True)
        (self.dest / "SKILL.md").write_text("an old copy, repo moved on", encoding="utf-8")
        publish(self.module, "skills/myskill/SKILL.md", "an old copy, repo moved on")
        state, _ = harnessing_install._skill_state(self.dest, self.src)
        self.assertEqual(state, "copied_stale")

        check_step = harnessing_install._install_one_skill("myskill", self.src, self.dest, check=True)
        self.assertIn("copied and stale", check_step.detail)

        step = harnessing_install._install_one_skill("myskill", self.src, self.dest, check=False)
        self.assertEqual(step.status, "updated")
        self.assertEqual(self._content(self.dest), "v1")

    def test_source_missing_leaves_existing_copy_untouched(self):
        self.dest.mkdir(parents=True)
        (self.dest / "SKILL.md").write_text("whatever was copied here", encoding="utf-8")
        shutil.rmtree(self.src)
        step = harnessing_install._install_one_skill("myskill", self.src, self.dest, check=False)
        self.assertEqual(step.status, "missing")
        self.assertIn("leaving", step.detail)
        self.assertTrue(self.dest.is_dir() and not self.dest.is_symlink())
        self.assertEqual(self._content(self.dest), "whatever was copied here")

    def test_source_missing_leaves_existing_link_untouched(self):
        harnessing_install._install_one_skill("myskill", self.src, self.dest, check=False)
        shutil.rmtree(self.src)
        step = harnessing_install._install_one_skill("myskill", self.src, self.dest, check=False)
        self.assertEqual(step.status, "missing")
        # the (now dangling) link must still be there -- never removed just because
        # this run's source vanished
        self.assertTrue(self.dest.is_symlink() or harnessing_install._is_junction(self.dest))

    def test_dangling_link_is_detected_and_relinked_once_source_returns(self):
        harnessing_install._install_one_skill("myskill", self.src, self.dest, check=False)
        shutil.rmtree(self.src)
        state, _ = harnessing_install._skill_state(self.dest, self.src)
        self.assertEqual(state, "dangling")
        check_step = harnessing_install._install_one_skill("myskill", self.src, self.dest, check=True)
        self.assertEqual(check_step.status, "missing")
        self.assertIn("dangling", check_step.detail)

        # point dest at a different (new) source path -- a real relink, not a
        # junction/symlink resolving again purely because the old path reappeared
        new_src = self.tmp / "moved" / "module" / "skills" / "myskill"
        new_src.mkdir(parents=True)
        (new_src / "SKILL.md").write_text("v-new", encoding="utf-8")
        step = harnessing_install._install_one_skill("myskill", new_src, self.dest, check=False)
        self.assertEqual(step.status, "updated")  # replacing a dangling link, not a fresh install
        self.assertEqual(self._content(self.dest), "v-new")

    def test_obstruction_is_never_removed(self):
        self.dest.parent.mkdir(parents=True)
        self.dest.write_text("not a skill, just a stray file", encoding="utf-8")
        for check in (True, False):
            step = harnessing_install._install_one_skill("myskill", self.src, self.dest, check=check)
            self.assertEqual(step.status, "missing")
            self.assertIn("not touching it", step.detail)
        self.assertTrue(self.dest.is_file())
        self.assertEqual(self.dest.read_text(encoding="utf-8"), "not a skill, just a stray file")

    def test_fallback_to_copy_when_no_link_can_be_made(self):
        with mock.patch.object(harnessing_install, "_make_link", side_effect=OSError("no privilege")):
            step = harnessing_install._install_one_skill("myskill", self.src, self.dest, check=False)
            again = harnessing_install._install_one_skill("myskill", self.src, self.dest, check=False)
        self.assertEqual(step.status, "written")
        self.assertIn("linking failed -- no privilege", step.detail)
        self.assertFalse(harnessing_install._is_junction(self.dest) or self.dest.is_symlink())
        self.assertEqual(self._content(self.dest), "v1")
        self.assertEqual(again.status, "ok")

    def test_any_character_a_folder_can_hold_links(self):
        src = self.tmp / "R&D q'q cl\u00f4ne (x) %y% ^z" / "skills" / "myskill"
        src.mkdir(parents=True)
        (src / "SKILL.md").write_text("v1", encoding="utf-8")
        dest = self.tmp / "a&b's \u4e2d" / "myskill"
        step = harnessing_install._install_one_skill("myskill", src, dest, check=False)
        self.assertNotIn("linking failed", step.detail)
        self.assertTrue(os.path.samefile(dest, src))
        harnessing_install._remove_installed_skill(dest)

    def test_a_link_to_another_clone_is_adopted_only_when_asked(self):
        other = self.tmp / "old clone" / "module"
        theirs = other / "skills" / "myskill"
        theirs.mkdir(parents=True)
        (theirs / "SKILL.md").write_text("theirs", encoding="utf-8")
        (other / ".claude-plugin").mkdir()
        (other / ".claude-plugin" / "plugin.json").write_text('{"name": "harnessing"}', encoding="utf-8")
        self.dest.parent.mkdir()
        harnessing_install._make_link(theirs, self.dest)

        repair = harnessing_install._install_one_skill("myskill", self.src, self.dest, check=False)
        self.assertEqual(repair.status, "ok")
        self.assertTrue(os.path.samefile(self.dest, theirs))
        asked = harnessing_install._install_one_skill("myskill", self.src, self.dest, check=False, adopt=True)
        self.assertEqual(asked.status, "updated")
        self.assertTrue(os.path.samefile(self.dest, self.src))
        self.assertEqual(self._content(theirs), "theirs")

    def test_a_persons_own_link_is_not_touched(self):
        mine = self.tmp / "mine"
        mine.mkdir()
        self.dest.parent.mkdir()
        harnessing_install._make_link(mine, self.dest)
        for check in (True, False):
            step = harnessing_install._install_one_skill("myskill", self.src, self.dest, check=check, adopt=True)
            self.assertEqual(step.status, "missing")
            self.assertIn("obstructed", step.detail)
        self.assertTrue(os.path.samefile(self.dest, mine))


class TestInstallSkillsIntegration(unittest.TestCase):
    """install_skills()/--check against a fake HOME, end to end: confirms the
    real machine ends up with links, not copies, and that --check distinguishes
    the five states in its own output.
    """

    def setUp(self):
        self.fake_home = Path(tempfile.mkdtemp(prefix="fakehome_link_"))
        (self.fake_home / ".claude").mkdir(parents=True)
        self.env = dict(os.environ)
        self.env["HOME"] = str(self.fake_home)
        self.env["USERPROFILE"] = str(self.fake_home)
        # The doctrine pointer goes to a throwaway project, never to the cwd the suite
        # happens to run from (that was harnessing/ or harnessing/hooks/, tracked files).
        self.project = Path(tempfile.mkdtemp(prefix="fakeproject_link_"))

    def tearDown(self):
        shutil.rmtree(self.fake_home, ignore_errors=True)
        shutil.rmtree(self.project, ignore_errors=True)

    def _run(self, *args):
        return subprocess.run([sys.executable, str(INSTALL_PY), "--path", str(self.project), *args],
                               env=self.env, cwd=str(self.project), capture_output=True, text=True)

    def test_fresh_install_produces_links_not_copies(self):
        r = self._run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for name in harnessing_install.SKILL_NAMES:
            dest = self.fake_home / ".claude" / "skills" / name
            self.assertTrue(dest.is_symlink() or harnessing_install._is_junction(dest),
                             f"{name} should be installed as a link, not a copy")

    def test_check_reports_all_five_distinct_states(self):
        # absent
        r = self._run("--check")
        self.assertIn("would link", r.stdout)

        # linked and resolving
        self._run()
        r = self._run("--check")
        self.assertIn("linked and resolving", r.stdout)

        # copied and current, then stale
        name = harnessing_install.SKILL_NAMES[0]
        dest = self.fake_home / ".claude" / "skills" / name
        src = harnessing_install.SKILLS_DIR / name
        harnessing_install._remove_installed_skill(dest)
        dest.mkdir(parents=True)
        for f in src.glob("*.md"):
            shutil.copyfile(f, dest / f.name)
        r = self._run("--check")
        self.assertIn("copied and current", r.stdout)

        (dest / "SKILL.md").write_bytes(old_version(f"skills/{name}/SKILL.md"))
        r = self._run("--check")
        self.assertIn("copied and stale", r.stdout)

        # dangling and obstructed are exercised against temp directories in
        # TestSkillLinking -- forcing "dangling" here would mean deleting a real
        # skill directory out of this checkout, which is not a trade worth making
        # just to repeat coverage this suite already has. Nothing above touched
        # anything outside self.fake_home and self.project, which tearDown removes.

    def test_the_source_tree_is_never_written_to(self):
        """Pointed at the harnessing source tree (the documented bootstrap's cwd), the
        installer writes no doctrine pointer there, and --check does not ask for one."""
        before = sorted(p.name for p in HARNESSING_DIR.iterdir())
        for target in (HARNESSING_DIR, HOOK_DIR, HARNESSING_DIR.parent):
            r = subprocess.run([sys.executable, str(INSTALL_PY), "--path", str(target), "--skip-skills",
                                 "--skip-agents", "--skip-hook"], env=self.env, cwd=str(target),
                                capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("buistack source tree itself", r.stdout)
        self.assertEqual(before, sorted(p.name for p in HARNESSING_DIR.iterdir()))
        self.assertFalse((HOOK_DIR / "CLAUDE.md").exists())
        for name in ("CLAUDE.md", "AGENTS.md", "GEMINI.md"):
            self.assertFalse((HARNESSING_DIR.parent / name).exists(), name)
        self.assertNotIn("harnessing:start", (HARNESSING_DIR / "CLAUDE.md").read_text(encoding="utf-8"))

    def test_a_missing_path_is_reported_not_raised(self):
        missing = self.project / "does-not-exist"
        r = self._run("--path", str(missing), "--skip-skills", "--skip-agents", "--skip-hook")
        self.assertNotIn("Traceback", r.stderr)
        self.assertIn("not an existing directory", r.stdout)
        self.assertFalse(missing.exists())

    def test_an_unmarked_doctrine_section_is_not_duplicated(self):
        (self.project / "CLAUDE.md").write_text("# mine\n\n## harnessing doctrine\n\nhand written\n", encoding="utf-8")
        before = (self.project / "CLAUDE.md").read_text(encoding="utf-8")
        r = self._run("--skip-skills", "--skip-agents", "--skip-hook")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(before, (self.project / "CLAUDE.md").read_text(encoding="utf-8"))
        self.assertIn("without markers", r.stdout)


class TestRoleAgentsInstall(unittest.TestCase):
    """install_role_agents() against a fake HOME. Only this operation runs, so
    nothing here writes a doctrine pointer or touches settings.json.
    """
    ONLY_AGENTS = ("--skip-doctrine", "--skip-hook", "--skip-skills")

    def setUp(self):
        self.fake_home = Path(tempfile.mkdtemp(prefix="fakehome_agents_"))
        (self.fake_home / ".claude").mkdir(parents=True)
        self.env = dict(os.environ)
        self.env["HOME"] = str(self.fake_home)
        self.env["USERPROFILE"] = str(self.fake_home)

    def tearDown(self):
        shutil.rmtree(self.fake_home, ignore_errors=True)

    def _run(self, *args):
        return subprocess.run([sys.executable, str(INSTALL_PY), *self.ONLY_AGENTS, *args],
                               env=self.env, capture_output=True, text=True)

    def _dest(self, name):
        return self.fake_home / ".claude" / "agents" / f"{name}.md"

    def test_check_on_absent_reports_and_writes_nothing(self):
        r = self._run("--check")
        self.assertEqual(r.returncode, 1)
        self.assertIn("would write", r.stdout)
        self.assertFalse((self.fake_home / ".claude" / "agents").exists())

    def test_fresh_install_writes_all_four_verbatim(self):
        r = self._run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for name in harnessing_install.ROLE_AGENT_NAMES:
            src = harnessing_install.AGENTS_DIR / f"{name}.md"
            self.assertEqual(self._dest(name).read_text(encoding="utf-8"),
                              src.read_text(encoding="utf-8"))

    def test_every_definition_declares_a_name_and_a_model(self):
        """A definition missing either key loads wrong or not at all, and the
        model is the whole point of routing a role through its agent type."""
        for name in harnessing_install.ROLE_AGENT_NAMES:
            text = (harnessing_install.AGENTS_DIR / f"{name}.md").read_text(encoding="utf-8")
            self.assertTrue(text.lstrip().startswith("---"), f"{name}: no frontmatter block")
            front = text.split("---", 2)[1]
            self.assertIn(f"name: {name}", front)
            self.assertRegex(front, r"model: \S+")

    def test_second_run_is_ok_and_changes_nothing(self):
        self._run()
        before = self._dest("faber").stat().st_mtime_ns
        r = self._run()
        self.assertEqual(r.returncode, 0)
        self.assertIn("current at", r.stdout)
        self.assertEqual(self._dest("faber").stat().st_mtime_ns, before)

    def test_stale_copy_is_refreshed(self):
        self._run()
        self._dest("faber").write_bytes(old_version("agents/faber.md"))
        r = self._run("--check")
        self.assertIn("would update", r.stdout)
        self._run()
        self.assertEqual(self._dest("faber").read_text(encoding="utf-8"),
                          (harnessing_install.AGENTS_DIR / "faber.md").read_text(encoding="utf-8"))

    def test_a_directory_in_the_way_is_left_alone(self):
        self._dest("faber").parent.mkdir(parents=True)
        self._dest("faber").mkdir()
        r = self._run()
        self.assertEqual(r.returncode, 1)
        self.assertIn("is not a file", r.stdout)
        self.assertTrue(self._dest("faber").is_dir())


class TestDoctrinePointer(unittest.TestCase):
    """The installed block orders the full read unless the condensed text is already in
    context. The condition is a phrase the agent looks for, so it has to be the heading
    condensed.md really has, and the order has to survive for agents without the hook.
    """

    def setUp(self):
        self.project = Path(tempfile.mkdtemp(prefix="pointer_proj_"))
        self.block = harnessing_install.doctrine_pointer_block(self.project)

    def tearDown(self):
        shutil.rmtree(self.project, ignore_errors=True)

    def test_the_condition_names_the_condensed_text_by_its_real_heading(self):
        heading = CONDENSED.read_text(encoding="utf-8").splitlines()[0]
        self.assertTrue(heading.startswith("# "), heading)
        self.assertIn(f'unless the text headed "{heading[2:]}" is already in your context', self.block)

    def test_the_full_read_is_the_default_order(self):
        self.assertRegex(self.block, r"\nRead `[^`]*/universal\.md` before doing anything in this session, unless ")

    def test_an_older_installed_block_is_replaced_not_duplicated(self):
        start, end = harnessing_install.MARKER_START, harnessing_install.MARKER_END
        older = (f"{start}\n## harnessing doctrine\n\nRead `old/universal.md` before doing anything "
                 f"in this session. It governs how work gets dispatched to an agent.\n{end}")
        claude_md = self.project / "CLAUDE.md"
        claude_md.write_text(f"# mine\n\n{older}\n\nafter\n", encoding="utf-8")

        steps = harnessing_install.install_doctrine_pointer(self.project, {"claude": True}, check=False)

        self.assertEqual([s.status for s in steps], ["updated"])
        self.assertEqual(claude_md.read_text(encoding="utf-8"),
                          "# mine\n\n" + self.block.rstrip("\n") + "\n\nafter\n")

    def test_the_line_endings_of_the_file_are_kept(self):
        start, end = harnessing_install.MARKER_START, harnessing_install.MARKER_END
        claude_md = self.project / "CLAUDE.md"
        installed = f"{start}\nolder\n{end}"
        cases = {
            "LF": ("# mine\n\n", "\n\nafter\n", "\n"),
            "CRLF": ("# mine\r\n\r\n", "\r\n\r\nafter\r\n", "\r\n"),
            "mostly LF": ("# mine\n\none\r\n", "\n\nafter\n", "\n"),
            "no final newline": ("# mine\r\n", "\r\nafter", "\r\n"),
        }
        for name, (before, after, nl) in cases.items():
            with self.subTest(name, case="replaced"):
                claude_md.write_bytes((before + installed.replace("\n", nl) + after).encode("utf-8"))
                harnessing_install.install_doctrine_pointer(self.project, {"claude": True}, check=False)
                wanted = before + self.block.rstrip("\n").replace("\n", nl) + after
                self.assertEqual(claude_md.read_bytes(), wanted.encode("utf-8"))
            with self.subTest(name, case="second run changes nothing"):
                steps = harnessing_install.install_doctrine_pointer(self.project, {"claude": True}, check=False)
                self.assertEqual([s.status for s in steps], ["ok"])
                self.assertEqual(claude_md.read_bytes(), wanted.encode("utf-8"))
            with self.subTest(name, case="appended"):
                claude_md.write_bytes(before.encode("utf-8"))
                harnessing_install.install_doctrine_pointer(self.project, {"claude": True}, check=False)
                self.assertEqual(claude_md.read_bytes(), (before + nl + self.block.replace("\n", nl)).encode("utf-8"))

    def test_a_block_that_differs_only_in_line_endings_is_current(self):
        claude_md = self.project / "CLAUDE.md"
        text = ("a\r\n" * 40 + self.block).encode("utf-8")   # LF block in a CRLF file
        claude_md.write_bytes(text)
        steps = harnessing_install.install_doctrine_pointer(self.project, {"claude": True}, check=False)
        self.assertEqual([s.status for s in steps], ["ok"])
        self.assertEqual(claude_md.read_bytes(), text)


class TestHookRegistration(unittest.TestCase):
    """install_hook() against a fake HOME: a hook whose registered command leads nowhere is
    reported and repaired, and nothing else in settings.json is lost on the way.
    """

    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="hookreg_home_"))
        (self.home / ".claude").mkdir()
        self.settings = self.home / ".claude" / "settings.json"
        patcher = mock.patch.object(Path, "home", return_value=self.home)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(shutil.rmtree, self.home, ignore_errors=True)
        harnessing_install.install_hook(check=False)
        self.good = self._load()

    def _load(self):
        return json.loads(self.settings.read_text(encoding="utf-8"))

    def _save(self, data, nl="\n"):
        self.settings.write_bytes(json.dumps(data, indent=2).replace("\n", nl).encode("utf-8"))

    def _register(self, event, old, new):
        data = json.loads(json.dumps(self.good))
        hook = data["hooks"][event][0]["hooks"][0]
        self.assertIn(old, hook["command"])
        hook["command"] = hook["command"].replace(old, new)
        self._save(data)
        return data

    def _status(self, event, check):
        return next(s for s in harnessing_install.install_hook(check=check) if s.name == f"{event} hook")

    def test_a_dead_path_in_the_command_is_reported_and_repaired(self):
        for event, old, new in (("SessionStart", "doctrine/condensed.md", "gone/condensed.md"),
                                ("SessionStart", "/hooks/harnessing_", "/gone/harnessing_"),
                                ("PreToolUse", "/hooks/harnessing_", "/gone/harnessing_")):
            with self.subTest(event=event, path=new):
                broken = self._register(event, old, new)
                step = self._status(event, check=True)
                self.assertEqual(step.status, "missing")
                self.assertIn("gone", step.detail)
                self.assertEqual(self._load(), broken, "--check must write nothing")
                self.assertEqual(self._status(event, check=False).status, "updated")
                self.assertEqual(self._load(), self.good)
                self.assertEqual(self._status(event, check=True).status, "ok")

    def test_a_live_path_to_another_clone_is_left_alone(self):
        other = self.home / "other clone" / "doctrine"
        other.mkdir(parents=True)
        shutil.copyfile(CONDENSED, other / "condensed.md")
        changed = self._register("SessionStart", CONDENSED.as_posix(), (other / "condensed.md").as_posix())
        self.assertEqual(self._status("SessionStart", check=False).status, "ok")
        self.assertEqual(self._load(), changed)

    def test_running_the_installer_points_the_hook_at_this_clone(self):
        other = self.home / "other clone" / "doctrine"
        other.mkdir(parents=True)
        shutil.copyfile(CONDENSED, other / "condensed.md")
        self._register("SessionStart", CONDENSED.as_posix(), (other / "condensed.md").as_posix())
        harnessing_install.install_hook(check=False, adopt=True)
        self.assertEqual(self._load(), self.good)

    def test_what_is_not_ours_stays_byte_for_byte(self):
        mine = ('{"matcher": "Bash", "hooks": [ {"type":"command",'
                '"command":"my-audit --watch harnessing_guard_agent_dispatch.py"} ]}')
        for before in ('{\n\t"x": "\u00f1 \\u00f1", "n": 1.50,\n\t"hooks": {"PreToolUse": [' + mine + ']}\n}\n',
                       '{\n    "hooks": {\n        "Stop": []\n    },\n    "allow": ["a", "b"]\n}',
                       '{"hooks":{},"x":"\u00f1"}', '{}'):
            with self.subTest(before):
                self.settings.write_bytes(before.encode("utf-8"))
                harnessing_install.install_hook(check=False)
                after = self.settings.read_bytes().decode("utf-8")
                changes = {op[0] for op in difflib.SequenceMatcher(None, before, after, autojunk=False).get_opcodes()}
                self.assertLessEqual(changes, {"equal", "insert"}, after)
                ours = [c for blocks in self._load()["hooks"].values() for b in blocks for h in b["hooks"]
                        for c in [h["command"]] if c.startswith("python ")]
                self.assertEqual(len(ours), 2, after)
                self.assertEqual({s.status for s in harnessing_install.install_hook(check=True)}, {"ok"})

    def test_settings_of_another_shape_are_reported_and_left(self):
        for before in ("[]", "null", '{"hooks": null}', '{"hooks": []}', '{"hooks": {"SessionStart": null}}',
                       '{"hooks": {"SessionStart": {}}}', "not json", "\u00ff"):
            with self.subTest(before):
                self.settings.write_bytes(before.encode("latin-1"))
                steps = harnessing_install.install_hook(check=False)
                self.assertEqual([s.status for s in steps], ["missing"], steps)
                self.assertRegex(steps[0].detail, "shape Claude Code reads|not valid JSON")
                self.assertEqual(self.settings.read_bytes(), before.encode("latin-1"))

    def test_a_path_that_cannot_be_resolved_is_not_called_dead(self):
        inside = self.home.as_posix()
        for path in ("$NOT_SET_ANYWHERE/condensed.md", "somewhere/condensed.md",
                     f"{inside}/$NOT_SET_ANYWHERE/condensed.md", f"{inside}/${{NOT_SET_ANYWHERE}}/condensed.md",
                     f"{inside}/%NOT_SET_ANYWHERE%/condensed.md"):
            with self.subTest(path):
                self._register("SessionStart", CONDENSED.as_posix(), path)
                self.assertEqual(self._status("SessionStart", check=True).status, "ok")

    def test_a_repair_keeps_the_other_hooks_of_the_block(self):
        data = self._register("SessionStart", "doctrine/condensed.md", "gone/condensed.md")
        theirs = {"type": "command", "command": "echo theirs"}
        data["hooks"]["SessionStart"][0]["hooks"].append(theirs)
        data["hooks"]["SessionStart"].append({"matcher": "startup", "hooks": [theirs]})
        self._save(data)
        self._status("SessionStart", check=False)
        ours = self.good["hooks"]["SessionStart"][0]["hooks"][0]
        self.assertEqual(self._load()["hooks"]["SessionStart"],
                          [{"hooks": [ours, theirs]}, {"matcher": "startup", "hooks": [theirs]}])

    def test_a_working_registration_survives_the_repair_of_a_dead_one(self):
        other = self.home / "other clone"
        other.mkdir()
        shutil.copyfile(CONDENSED, other / "condensed.md")
        data = self._register("SessionStart", CONDENSED.as_posix(), (other / "condensed.md").as_posix())
        working = data["hooks"]["SessionStart"][0]
        dead = json.loads(json.dumps(self.good["hooks"]["SessionStart"][0]).replace("doctrine/condensed.md", "gone/condensed.md"))
        data["hooks"]["SessionStart"].append(dead)
        self._save(data)
        self.assertEqual(self._status("SessionStart", check=True).status, "missing")
        self._status("SessionStart", check=False)
        self.assertEqual(self._load()["hooks"]["SessionStart"], [working])

    def test_a_hook_that_only_mentions_the_script_is_not_ours(self):
        data = self._register("SessionStart", "doctrine/condensed.md", "gone/condensed.md")
        theirs = {"hooks": [{"type": "command", "command": "cat harnessing_inject_doctrine.py.bak"}]}
        data["hooks"]["SessionStart"].append(theirs)
        self._save(data)
        self._status("SessionStart", check=False)
        self.assertEqual(self._load()["hooks"]["SessionStart"],
                          [self.good["hooks"]["SessionStart"][0], theirs])

    def test_settings_keep_their_line_endings(self):
        for nl in ("\n", "\r\n"):
            with self.subTest(repr(nl)):
                data = self._register("SessionStart", "doctrine/condensed.md", "gone/condensed.md")
                self._save(data, nl)
                self._status("SessionStart", check=False)
                raw = self.settings.read_bytes()
                self.assertEqual(raw.count(b"\r\n") if nl == "\r\n" else raw.count(b"\n") - raw.count(b"\r\n"),
                                  raw.count(b"\n"))


class TestDriftCheck(unittest.TestCase):
    """inject_doctrine.py's drift check: repairs hooks+links silently, reports
    (never fixes) doctrine-pointer drift, fails open. All against fake homes.
    """

    def setUp(self):
        self.fake_home = Path(tempfile.mkdtemp(prefix="drift_home_"))
        (self.fake_home / ".claude").mkdir(parents=True)
        self.project = Path(tempfile.mkdtemp(prefix="drift_proj_"))

    def tearDown(self):
        shutil.rmtree(self.fake_home, ignore_errors=True)
        shutil.rmtree(self.project, ignore_errors=True)

    def _run_hook(self, cwd_for_stdin=None, condensed=CONDENSED):
        env = dict(os.environ)
        env["HOME"] = str(self.fake_home)
        env["USERPROFILE"] = str(self.fake_home)
        stdin = json.dumps({"cwd": str(cwd_for_stdin)}) if cwd_for_stdin else ""
        r = subprocess.run([sys.executable, str(INJECT_DOCTRINE), str(condensed)], input=stdin,
                            capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def _install_pointer_for_real(self):
        env = dict(os.environ)
        env["HOME"] = str(self.fake_home)
        env["USERPROFILE"] = str(self.fake_home)
        r = subprocess.run([sys.executable, str(INSTALL_PY), "--path", str(self.project)],
                            cwd=str(self.project), env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_bare_home_repairs_hooks_and_links_reports_missing_pointer(self):
        out = self._run_hook(self.project)
        self.assertIn("systemMessage", out)
        self.assertIn("repaired", out["systemMessage"])
        self.assertIn("no doctrine pointer reaches", out["systemMessage"])
        self.assertIn("harnessing install drift", out["hookSpecificOutput"]["additionalContext"])
        self.assertTrue((self.fake_home / ".claude" / "hooks" / "harnessing_guard_agent_dispatch.py").is_file())
        self.assertTrue((self.fake_home / ".claude" / "skills" / "harnessing-init").is_dir())

    def test_nothing_drifted_is_silent(self):
        self._run_hook(self.project)  # first pass repairs hooks/links
        self._install_pointer_for_real()
        out = self._run_hook(self.project)
        self.assertNotIn("systemMessage", out)
        self.assertEqual(out["hookSpecificOutput"]["additionalContext"], CONDENSED.read_text(encoding="utf-8"))

    def test_stale_doctrine_pointer_is_reported_never_rewritten(self):
        self._run_hook(self.project)
        self._install_pointer_for_real()
        claude_md = self.project / "CLAUDE.md"
        original = claude_md.read_text(encoding="utf-8")
        corrupted = original.replace("harnessing doctrine", "harnessing doctrine (hand-edited)")
        claude_md.write_text(corrupted, encoding="utf-8")

        out = self._run_hook(self.project)
        self.assertIn("systemMessage", out)
        self.assertIn("out of date", out["systemMessage"])
        self.assertIn("install.py", out["systemMessage"])
        self.assertIn("--path", out["systemMessage"])
        self.assertEqual(claude_md.read_text(encoding="utf-8"), corrupted,
                          "the hook must never rewrite the doctrine pointer itself")

    def test_missing_hook_registration_is_silently_repaired(self):
        self._run_hook(self.project)
        self._install_pointer_for_real()
        settings_path = self.fake_home / ".claude" / "settings.json"
        settings = json.loads(settings_path.read_text(encoding="utf-8"))
        del settings["hooks"]["PreToolUse"]
        settings_path.write_text(json.dumps(settings), encoding="utf-8")

        out = self._run_hook(self.project)
        self.assertIn("systemMessage", out)
        self.assertIn("PreToolUse", out["systemMessage"])
        self.assertIn("repaired", out["systemMessage"])
        settings_after = json.loads(settings_path.read_text(encoding="utf-8"))
        self.assertIn("PreToolUse", settings_after["hooks"])

        out2 = self._run_hook(self.project)
        self.assertNotIn("systemMessage", out2, "repair must be idempotent: nothing left to fix")

    def test_fails_open_when_install_py_is_not_alongside_condensed(self):
        lonely = Path(tempfile.mkdtemp(prefix="lonely_"))
        try:
            lonely_doctrine = lonely / "doctrine"
            lonely_doctrine.mkdir()
            lonely_condensed = lonely_doctrine / "condensed.md"
            lonely_condensed.write_text("some doctrine text", encoding="utf-8")
            out = self._run_hook(self.project, condensed=lonely_condensed)
            self.assertNotIn("systemMessage", out)
            self.assertEqual(out["hookSpecificOutput"]["additionalContext"], "some doctrine text")
        finally:
            shutil.rmtree(lonely, ignore_errors=True)

    def test_malformed_stdin_fails_open(self):
        env = dict(os.environ)
        env["HOME"] = str(self.fake_home)
        env["USERPROFILE"] = str(self.fake_home)
        r = subprocess.run([sys.executable, str(INJECT_DOCTRINE), str(CONDENSED)], input="{not json",
                            capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0)
        out = json.loads(r.stdout)
        self.assertEqual(out["hookSpecificOutput"]["hookEventName"], "SessionStart")


class TestNothingIsLost(unittest.TestCase):
    """What a person wrote survives, a source tree is never written to, two runs do not
    interleave and a run cut short is finished by the next one. In process, against a
    fake home.
    """

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="keep_"))
        self.home = self.tmp / "home"
        (self.home / ".claude").mkdir(parents=True)
        for patcher in (mock.patch.object(Path, "home", return_value=self.home),):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.addCleanup(self._drop)
        self.skills = self.home / ".claude" / "skills"
        self.agents = self.home / ".claude" / "agents"

    def _drop(self):
        for folder in (self.skills, self.agents, self.home / ".claude" / "hooks"):
            if folder.is_symlink() or harnessing_install._is_junction(folder):
                harnessing_install._remove_installed_skill(folder)
            elif folder.is_dir():
                for entry in folder.iterdir():
                    if entry.is_symlink() or harnessing_install._is_junction(entry):
                        harnessing_install._remove_installed_skill(entry)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _steps(self, steps):
        return {s.name: s for s in steps}

    def _files(self, root: Path) -> dict:
        return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}

    def _backups(self) -> str:
        return "".join(p.read_text(encoding="utf-8") for p in
                       (self.home / ".buistack" / "backups").rglob("*") if p.is_file())

    def test_a_persons_own_skill_and_agent_are_left_alone(self):
        own = self.skills / "office-hours"
        own.mkdir(parents=True)
        (own / "SKILL.md").write_text("my own office hours", encoding="utf-8")
        (own / "clients.md").write_text("mine", encoding="utf-8")
        lone = self.skills / "harnessing-audit"
        lone.mkdir()
        (lone / "SKILL.md").write_text("mine too", encoding="utf-8")
        self.agents.mkdir()
        (self.agents / "janus.md").write_text("my janus", encoding="utf-8")
        before = (self._files(own), self._files(lone))

        for check in (True, False):
            steps = self._steps(harnessing_install.install_skills(check)
                                + harnessing_install.install_role_agents(check))
            for name in ("office-hours", "harnessing-audit", "agent janus"):
                self.assertEqual(steps[name].status, "missing", name)
                self.assertIn("obstructed", steps[name].detail)
        self.assertEqual((self._files(own), self._files(lone)), before)
        self.assertEqual((self.agents / "janus.md").read_text(encoding="utf-8"), "my janus")

    def test_an_edited_copy_is_backed_up_before_it_is_replaced(self):
        src = harnessing_install.SKILLS_DIR / "office-hours"
        dest = self.skills / "office-hours"
        dest.mkdir(parents=True)
        shutil.copyfile(src / "SKILL.md", dest / "SKILL.md")
        second = self.tmp / "src" / "skills" / "two"
        second.mkdir(parents=True)
        (second / "SKILL.md").write_text("shipped", encoding="utf-8")
        (second / "body.md").write_text("shipped body", encoding="utf-8")
        copy = self.skills / "two"
        shutil.copytree(second, copy)
        (copy / "body.md").write_text("what I changed", encoding="utf-8")

        step = harnessing_install._install_one_skill("two", second, copy, check=False)
        self.assertEqual(step.status, "updated")
        self.assertIn("backups", step.detail)
        self.assertIn("what I changed", self._backups())
        self.assertEqual((copy / "body.md").read_text(encoding="utf-8"), "shipped body")

    def test_a_skills_or_agents_folder_inside_a_clone_is_refused(self):
        clone = self.tmp / "other" / "harnessing"
        (clone / ".claude-plugin").mkdir(parents=True)
        (clone / ".claude-plugin" / "plugin.json").write_text('{"name": "harnessing"}', encoding="utf-8")
        for folder, src in ((self.skills, "skills"), (self.agents, "agents")):
            shutil.copytree(HARNESSING_DIR / src, clone / src)
            harnessing_install._link_skill(clone / src, folder)
        (clone / "agents" / "faber.md").write_bytes(old_version("agents/faber.md"))
        before = self._files(clone)

        for check in (True, False):
            steps = harnessing_install.install_skills(check) + harnessing_install.install_role_agents(check)
            self.assertEqual([s.status for s in steps], ["missing", "missing"])
            self.assertTrue(all("source folder" in s.detail for s in steps))
        self.assertEqual(self._files(clone), before)
        for name in harnessing_install.SKILL_NAMES:
            self.assertFalse(harnessing_install._is_junction(clone / "skills" / name)
                             or (clone / "skills" / name).is_symlink(), name)

    def test_a_hooks_folder_inside_a_clone_is_refused(self):
        clone = self.tmp / "other" / "harnessing"
        (clone / ".claude-plugin").mkdir(parents=True)
        (clone / ".claude-plugin" / "plugin.json").write_text('{"name": "harnessing"}', encoding="utf-8")
        (clone / "hooks").mkdir()
        harnessing_install._link_skill(clone / "hooks", self.home / ".claude" / "hooks")

        for check in (True, False):
            steps = harnessing_install.install_hook(check)
            self.assertEqual([s.status for s in steps], ["missing"])
            self.assertIn("source folder", steps[0].detail)
        self.assertEqual(self._files(clone), {".claude-plugin/plugin.json": b'{"name": "harnessing"}'})

    def test_a_second_run_changes_nothing_and_a_dead_one_leaves_no_lock(self):
        holder = subprocess.Popen(
            [sys.executable, "-c",
             "import sys; sys.path.insert(0, sys.argv[1]); import install; "
             "held = install.install_lock(); print(held.__enter__(), flush=True); sys.stdin.read()",
             str(HARNESSING_DIR)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
            env=dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home)))
        try:
            self.assertEqual(holder.stdout.readline().strip(), "True")
            steps = harnessing_install.install_skills(False) + harnessing_install.install_hook(False)
            self.assertTrue(all("another install is running" in s.detail for s in steps), steps)
            self.assertFalse(self.skills.exists())
        finally:
            holder.kill()
            holder.communicate()
        self.assertEqual({s.status for s in harnessing_install.install_skills(False)}, {"written"})

    def test_a_state_folder_that_is_a_file_is_reported_and_the_rest_runs(self):
        (self.home / ".buistack").write_text("something else", encoding="utf-8")
        r = subprocess.run([sys.executable, str(INSTALL_PY), "--skip-doctrine"], capture_output=True, text=True,
                           env=dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home)))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertIn("doctrine record: failed", r.stdout)
        self.assertTrue((self.skills / "office-hours" / "SKILL.md").is_file())
        self.assertTrue((self.agents / "faber.md").is_file())

    def test_a_run_cut_between_removal_and_link_is_finished_by_the_next_one(self):
        src = harnessing_install.SKILLS_DIR / "office-hours"
        dest = self.skills / "office-hours"
        shutil.copytree(src, dest)
        real = harnessing_install._link_skill

        def cut(source, where):
            if source == src:
                raise KeyboardInterrupt
            return real(source, where)

        with mock.patch.object(harnessing_install, "_link_skill", side_effect=cut), \
             mock.patch.object(harnessing_install, "_can_link", return_value=True):
            with self.assertRaises(KeyboardInterrupt):
                harnessing_install.install_skills(False)
        self.assertEqual(self._steps(harnessing_install.install_skills(True))["office-hours"].status, "missing")
        self.assertEqual(self._steps(harnessing_install.install_skills(False))["office-hours"].status, "written")

    def test_one_item_that_fails_does_not_stop_the_others(self):
        real = harnessing_install._link_skill

        def link(src, dest):
            if src.name == "harnessing-init":
                raise PermissionError("held open")
            return real(src, dest)

        with mock.patch.object(harnessing_install, "_link_skill", side_effect=link):
            steps = self._steps(harnessing_install.install_skills(False))
        self.assertEqual(steps["harnessing-init"].status, "missing")
        self.assertIn("held open", steps["harnessing-init"].detail)
        self.assertEqual({steps[n].status for n in ("harnessing-audit", "office-hours")}, {"written"})

    def test_a_junction_is_seen_without_path_is_junction(self):
        """Before Python 3.12. Taking it for a folder would delete the source through it."""
        target = self.tmp / "target"
        target.mkdir()
        (target / "SKILL.md").write_text("x", encoding="utf-8")
        link = self.skills / "j"
        self.skills.mkdir()
        harnessing_install._link_skill(target, link)
        with mock.patch.object(Path, "is_junction", side_effect=AttributeError, create=True):
            self.assertTrue(link.is_symlink() or harnessing_install._is_junction(link))
            self.assertFalse(harnessing_install._is_junction(target))

    def test_an_edited_hook_script_is_left_and_settings_are_backed_up(self):
        hooks = self.home / ".claude" / "hooks"
        hooks.mkdir()
        mine = hooks / "harnessing_guard_agent_dispatch.py"
        mine.write_text("# my change", encoding="utf-8")
        settings = self.home / ".claude" / "settings.json"
        settings.write_text('{"mine": 1}', encoding="utf-8")
        steps = self._steps(harnessing_install.install_hook(False))
        self.assertEqual(steps["PreToolUse hook"].status, "missing")
        self.assertEqual(mine.read_text(encoding="utf-8"), "# my change")
        self.assertEqual(steps["SessionStart hook"].status, "written")
        self.assertIn('{"mine": 1}', self._backups())


    def test_a_replaced_doctrine_block_is_backed_up(self):
        start, end = harnessing_install.MARKER_START, harnessing_install.MARKER_END
        project = self.tmp / "project"
        project.mkdir()
        (project / "CLAUDE.md").write_text(f"{start}\nmy note inside the block\n{end}\n", encoding="utf-8")
        step = harnessing_install.install_doctrine_pointer(project, {"claude": True}, check=False)[0]
        self.assertIn("saved at", step.detail)
        self.assertIn("my note inside the block", self._backups())


class TestAnyHomeAndAnyConsole(unittest.TestCase):
    """The command devaing prints has to leave something behind on a machine with no agent
    folder, and a path a console cannot show must not fail the run.
    """

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="any_"))
        self.home = self.tmp / "h\u00f4me \u4e2d"
        self.project = self.tmp / "proj \u00e9"
        self.home.mkdir()
        self.project.mkdir()
        self.env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home),
                        PYTHONIOENCODING="ascii")
        self.env.pop("BUISTACK_INSTALL_LOCKED", None)
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def _run(self, *args):
        return subprocess.run([sys.executable, str(INSTALL_PY), "--path", str(self.project), *args],
                              env=self.env, cwd=str(self.project), capture_output=True,
                              encoding="utf-8", errors="replace")

    def test_no_agent_folder_still_records_where_the_doctrine_is(self):
        r = self._run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        record = (self.home / ".buistack" / "doctrine-path").read_text(encoding="utf-8")
        self.assertTrue((Path(record) / "dispatch.md").is_file())

    def test_a_console_that_cannot_show_the_path_does_not_fail_the_install(self):
        (self.home / ".claude").mkdir()
        try:
            for args in ((), ("--check",)):
                r = self._run(*args)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertNotIn("Traceback", r.stderr)
        finally:
            skills = self.home / ".claude" / "skills"
            for entry in skills.iterdir() if skills.is_dir() else []:
                if entry.is_symlink() or harnessing_install._is_junction(entry):
                    harnessing_install._remove_installed_skill(entry)


if __name__ == "__main__":
    unittest.main()
