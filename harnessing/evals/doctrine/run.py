#!/usr/bin/env python3
"""Pilot eval of the doctrine: one headless Claude Code run per (task, variant, repeat).

For each run: a fresh checkout of the task's base commit in a scratch directory (never the
real tree), `claude -p` against it with a turn cap, a dollar cap and a wall-clock timeout,
then a deterministic checker on the final tree. One JSON line per run, then a summary table.

RUNS BILL THE OWNER'S PLAN. Nothing here calls a model unless you pass neither --dry-run
nor --verify-checkers, and a real run needs the owner's approval first. See README.md.

  python3 run.py --dry-run                 print every command, run nothing
  python3 run.py --verify-checkers         no model: each checker on base (must fail) and fix (must pass)
  python3 run.py --summarize FILE          table from an earlier results file
  python3 run.py                           REAL RUNS (billed); default 3 tasks x 2 variants x 1 repeat
  python3 run.py --mode lead ...           eval 2: a lead with the Agent tool and the crew roles
                                           installed (tasks-lead.json); needs --max-total-usd to run
  python3 run.py --mode lead --delegate --crew-efforts unset,low,high ...
                                           eval 3 (D15): the lead is told to delegate, and the crew's
                                           `effort:` is a grid axis; --tasks LP is the cheap probe

Stdlib only.
"""
import argparse
import atexit
import ctypes
import hashlib
import json
import math
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True      # a run must not write __pycache__ into the repository
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import checks  # noqa: E402

ROOT = HERE.parents[2]                       # the repo this harness lives in
CLAUDE_HOME = Path.home() / ".claude"
DOCTRINE_MAIN = ROOT / "harnessing/doctrine/condensed.md"
# Confinement: the agent cannot execute anything. Each flag below holds for its own reason:
#   --tools            the built-in tool set is exactly these five; Edit and Write are confined to
#                      the working directory by --permission-mode acceptEdits (anything else would
#                      need an approval a headless run cannot give, so it is denied)
#   --allowedTools     the same five, so none of them waits for approval inside the copy
#   --disallowedTools  deny rules beat allow rules and survive a config or a future default that
#                      adds a tool: every tool that runs code, reaches the web or spawns agents
#   --strict-mcp-config with no --mcp-config: no MCP server of any kind
#   --setting-sources user  only the scratch config dir is read; the project and local settings of
#                      the COPY, which the agent can write, never load, so it cannot plant a hook
#                      or a permission rule
#   --disable-slash-commands  no skills or commands
TOOLS = "Read,Grep,Glob,Edit,Write"
ALLOWED_TOOLS = ["Read", "Grep", "Glob", "Edit", "Write"]
DENIED_TOOLS = ["Bash", "BashOutput", "KillShell", "Task", "Agent", "WebFetch", "WebSearch", "NotebookEdit",
                "Skill", "SlashCommand"]
# Eval 2 (--mode lead): the lead also gets the Agent tool (Task is its old name, still denied nowhere
# here because deny rules would block the alias). Everything else is as above. Bash is NOT granted:
# the tasks are graded by trusted checkers outside the run (L3's code by running it afterwards, never in the run),
# so no role needs to execute anything, and the roles lose Bash too (verification is by reading: "verify the tree, not the
# report"). Every role definition is rewritten on install so its own tool list holds only the five.
LEAD_TOOLS = TOOLS + ",Agent"
LEAD_ALLOWED_TOOLS = ALLOWED_TOOLS + ["Agent"]
LEAD_DENIED_TOOLS = [t for t in DENIED_TOOLS if t not in ("Task", "Agent")]
CREW_DIR = ROOT / "harnessing/agents"
GUARD_HOOK = ROOT / "harnessing/hooks/guard_agent_dispatch.py"
DISPATCH_TOOLS = ("Agent", "Task")
# Cost estimate. Single mode (eval 1) is the pilot recorded in re-engineering.md (D16): six real runs of
# tiny tasks (5 to 12 turns, a few files each) cost 0.46 USD in total at list price (mean 0.077, worst
# 0.127); the cold-cache probe run cost 0.18.
PILOT = {"runs": 6, "total_usd": 0.46, "worst_usd": 0.127, "cold_probe_usd": 0.18}
PILOT_MEAN_USD = PILOT["total_usd"] / PILOT["runs"]
COLD_CACHE_EXTRA_USD = PILOT["cold_probe_usd"] - PILOT_MEAN_USD
# Lead mode is based on what eval 2 measured: four real runs (sonnet lead, the crew installed, and 0
# dispatches in all four), USD at list price, per task and variant. They are the only lead-mode
# measurements there are; they replace the factors eval 2 first guessed (8 and 14 times the pilot mean).
# LP is the probe, T2 in lead mode: no lead run of it exists, so it takes the pilot's T2 (single agent, no
# dispatch: 0.041 with the doctrine, 0.042 without). A task with no entry takes the mean of eval 2's four.
LEAD_MEASURED_USD = {("L1", "main"): 0.23, ("L1", "none"): 0.27, ("L2", "main"): 0.15, ("L2", "none"): 0.13,
                     ("LP", "main"): 0.041, ("LP", "none"): 0.042}
EVAL2_MEAN_USD = {"main": (0.23 + 0.15) / 2, "none": (0.27 + 0.13) / 2}
# Eval 3 (D15) factors, ASSUMPTIONS and not measurements, since no run has yet dispatched anything.
# A lead told to delegate (--delegate) pays for the dispatched agents, each starting with a cold context:
# twice the run without dispatches. A higher crew effort lets a dispatched agent think longer, so output
# tokens and cost go up; it is applied to the whole run (the lead is not affected, so this over-counts: an
# upper bound is what a budget needs), and `low` is not credited with a saving, for the same reason.
DELEGATE_FACTOR = 2.0
EFFORT_FACTOR = {"low": 1.0, "medium": 1.0, "high": 1.2, "xhigh": 1.5, "max": 2.0}
HIGH_MARGIN = 2.0
# A model other than sonnet is priced at 3x, a guess that errs high: the price table is not in this
# repository.
OTHER_MODEL_FACTOR = 3.0
# The levels an agent definition's `effort:` line may carry (and the only values that can reach one).
EFFORT_LEVELS = ("low", "medium", "high", "xhigh", "max")
# Which roles a bare level in --crew-efforts applies to: the ones --delegate dispatches.
CREW_ROLES_DEFAULT = ("faber", "testarossa")
# These two override an agent definition's own `effort:` (the first the session's, the second the
# subagents'), which would make the axis measure nothing. run_env builds the child's environment from the
# PASS_ENV lists, which name neither; BLOCKED_ENV is the second layer that removes them even if a list
# ever grows a prefix match or a wildcard.
BLOCKED_ENV = ("CLAUDE_CODE_EFFORT_LEVEL", "CLAUDE_CODE_SUBAGENT_EFFORT")
# Appended to the lead's prompt with --delegate, verbatim. Fixed text, so that a run says what it was told.
DELEGATE_NOTE = ("\n\nHow to work on this: do not edit any file yourself. Delegate the building to the `faber` "
                 "agent (the Agent tool, subagent_type faber), giving it the whole task. When it reports back, "
                 "delegate the final check against the task to the `testarossa` agent (subagent_type "
                 "testarossa). If testarossa finds a defect, send it back to faber. Then say what was done.")
# environment that may reach a run: the proxy and CA settings this machine needs, and ONE auth variable
PASS_ENV = ("PATH", "LANG", "LC_ALL", "TERM", "TZ", "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "https_proxy",
            "http_proxy", "no_proxy", "SSL_CERT_FILE", "NODE_EXTRA_CA_CERTS", "REQUESTS_CA_BUNDLE")
# Windows only, on top of PASS_ENV: what a child needs to start at all (Python cannot seed its hash without
# SYSTEMROOT; cmd, git and bash read COMSPEC, PATHEXT, TEMP), and where Git Bash is. No secret among them.
PASS_ENV_WINDOWS = checks.WIN_ENV + ("PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432", "PROGRAMDATA", "USERNAME",
                                     "COMPUTERNAME", "OS", "PROCESSOR_ARCHITECTURE", "NUMBER_OF_PROCESSORS",
                                     "CLAUDE_CODE_GIT_BASH_PATH")
AUTH_PRECEDENCE = ("CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_API_KEY")   # the first one set is used, alone
# "No doctrine" removes the doctrine proper, down to headings so links and anchors into it still
# resolve (doc_lint stays meaningful). Module AGENTS.md / CLAUDE.md and the role definitions stay:
# they are the repo's own project instructions, and the tasks never route through harnessing/.
STRIP_FILES = ("devaing/DOCTRINE.md",)
STRIP_DIRS = ("harnessing/doctrine",)
TOKEN_RE = re.compile(r"sk-[A-Za-z0-9_\-]{8,}|Bearer\s+\S+|[A-Za-z0-9_\-]{32,}")
STATE = {"proc": None, "job": None, "creds": [], "secrets": []}
CREW_TOOL_LINE = re.compile(r"^tools:.*$", re.M)
STREAM_EVENT_CAP = 200000       # lines of stream-json read; more is treated as no output
INJECT_STUB = '''#!/usr/bin/env python3
"""Same delivery as harnessing's SessionStart hook (additionalContext), without its install drift
check, which would write into a real ~/.claude. argv: doctrine file, marker file. Fails loudly
(non-zero) if the file cannot be read, and leaves a marker so the harness can prove it fired."""
import json, sys
text = open(sys.argv[1], encoding="utf-8").read()
if not text.strip():
    sys.exit("doctrine file is empty")
open(sys.argv[2], "w", encoding="utf-8").write("fired")
print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}))
'''


def redact(text):
    """Nothing token-shaped, and no value of an auth variable, survives into a results line."""
    text = text or ""
    for secret in STATE["secrets"]:
        if secret:
            text = text.replace(secret, "[redacted]")
    return TOKEN_RE.sub("[redacted]", text)


_JOB = {}


def _job_api():
    """ctypes bindings for the Job Object calls, built once (Windows only; never imported elsewhere)."""
    if not _JOB:
        import ctypes
        from ctypes import wintypes

        class BasicLimits(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                        ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                        ("SchedulingClass", wintypes.DWORD)]

        class IoCounters(ctypes.Structure):
            _fields_ = [(n, ctypes.c_uint64) for n in ("ReadOps", "WriteOps", "OtherOps", "ReadBytes",
                                                        "WriteBytes", "OtherBytes")]

        class ExtendedLimits(ctypes.Structure):
            _fields_ = [("Basic", BasicLimits), ("Io", IoCounters), ("ProcessMemoryLimit", ctypes.c_size_t),
                        ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                        ("PeakJobMemoryUsed", ctypes.c_size_t)]
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateJobObjectW.argtypes, k.CreateJobObjectW.restype = [ctypes.c_void_p, wintypes.LPCWSTR], wintypes.HANDLE
        k.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        k.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
        k.CloseHandle.argtypes = [wintypes.HANDLE]
        _JOB.update(k=k, ctypes=ctypes, Ext=ExtendedLimits)
    return _JOB


def new_job():
    """Windows: a Job Object that kills every process in it when it is terminated or its last handle
    closes, which the OS does when the harness dies, even by TerminateProcess. Returns the handle, or
    None (not Windows, or it could not be set up). The caller owns the handle."""
    if sys.platform != "win32":
        return None
    try:
        j = _job_api()
        job = j["k"].CreateJobObjectW(None, None)
        if not job:
            return None
        info = j["Ext"]()
        info.Basic.LimitFlags = 0x2000          # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not j["k"].SetInformationJobObject(job, 9, j["ctypes"].byref(info), j["ctypes"].sizeof(info)):
            j["k"].CloseHandle(job)
            return None
        return job
    except (OSError, AttributeError, ValueError):
        return None


def attach_job(proc):
    """Windows: put the child in a Job Object (see new_job). That is what `taskkill /T` cannot do (it
    walks parent links, so a grandchild whose parent already exited is missed and keeps the output pipes
    open) and what PR_SET_PDEATHSIG does on Linux, descendants included. The child is assigned right
    after it starts, so anything it spawned in those first milliseconds is outside the job; kill_tree's
    taskkill still covers those that have a live parent.
    Returns the job handle (also in STATE["job"]), or None: not Windows, or the job could not be set up
    or assigned, in which case taskkill and the bounded drain are all there is (require_job and
    attach_or_refuse turn that into a refusal unless --allow-no-job-object)."""
    job = new_job()
    if not job:
        return None
    try:
        ok = _job_api()["k"].AssignProcessToJobObject(job, int(proc._handle))
    except (OSError, AttributeError, ValueError):
        ok = False
    if not ok:
        _job_api()["k"].CloseHandle(job)
        return None
    STATE["job"] = job
    return job


JOB_WARNING = ("WARNING: no Windows Job Object could be set up. Without it a harness killed outright, or a "
               "grandchild whose parent already exited, leaves claude running and billing the plan.")


def require_job(allow):
    """Before anything is spent: on Windows a Job Object must be creatable, or --allow-no-job-object given.
    Returns None when fine, else the note for the results line."""
    if sys.platform != "win32":
        return None
    job = new_job()
    if job:
        _job_api()["k"].CloseHandle(job)
        return None
    print(JOB_WARNING, file=sys.stderr)
    if not allow:
        sys.exit("refusing to start a billed run without a Job Object; fix that, or pass --allow-no-job-object "
                 "to accept taskkill-only containment")
    return "not in place (accepted by --allow-no-job-object)"


def attach_or_refuse(proc, allow):
    """After the child started: attach it to a Job Object. Returns the results-line note. If that fails
    and it was not accepted, the child is killed at once (a few milliseconds of spend) and the run ends."""
    if sys.platform != "win32" or attach_job(proc):
        return "attached" if sys.platform == "win32" else None
    print(JOB_WARNING, file=sys.stderr)
    if allow:
        return "not in place (accepted by --allow-no-job-object)"
    kill_tree(proc)
    sys.exit("the child could not be put in a Job Object; it was killed. Pass --allow-no-job-object to accept "
             "taskkill-only containment")


def detach_job():
    """Close the job handle, which kills whatever is still in it. Safe to call with none."""
    job, STATE["job"] = STATE["job"], None
    if job:
        _job_api()["k"].CloseHandle(job)


def kill_tree(proc):
    """Kill the child and everything it started. POSIX: its process group (it leads one, see
    popen_flags). Windows: the Job Object when there is one (descendants whose parents are gone
    included), else `taskkill /T /F`, which walks the child's process tree; claude spawns children
    (git, node, hook shells) that would otherwise outlive it and keep the output pipes open."""
    if sys.platform == "win32":
        job = STATE["job"]
        if not (job and _job_api()["k"].TerminateJobObject(job, 1)):
            try:
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
            except OSError:
                pass
        try:
            proc.kill()                  # taskkill missing or refused: at least the child itself
        except OSError:
            pass
        return
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except OSError:
        pass


def drain(proc, timeout=5):
    """The output of a child that was just killed. POSIX: communicate(), as always. Windows: bounded,
    because a descendant that survived the kill holds the pipes open and an unbounded communicate()
    would block until it exits; after `timeout` seconds the output is given up as empty (the reader
    threads are daemons and end when the pipes do)."""
    if sys.platform != "win32":
        return proc.communicate()
    try:
        return proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        return "", ""


def cleanup(signum=None, frame=None):
    """Kill the child's process tree and delete every credentials copy; also the signal handler."""
    proc = STATE["proc"]
    if proc is not None and proc.poll() is None:
        kill_tree(proc)
    for p in STATE["creds"]:
        try:
            Path(p).unlink()
        except OSError:
            pass
    if signum is not None:
        sys.exit(128 + signum)


def inside(path, roots):
    return any(r == path or r in path.parents for r in roots)


def guard_path(p, what):
    """Scratch and results must live outside the repository and the owner's ~/.claude, and must
    not contain them either (a work dir that is an ancestor could be wiped by cleanup)."""
    roots = (ROOT, CLAUDE_HOME.resolve())
    if inside(p, roots) or any(p in r.parents for r in roots):
        sys.exit(f"{what} {p} is inside, or an ancestor of, the repository or ~/.claude; choose another path")


def _digest(paths):
    h = hashlib.sha256()
    n = 0
    for p in sorted(paths):
        try:
            h.update(str(p).encode() + b"\0" + hashlib.sha256(Path(p).read_bytes()).digest())
            n += 1
        except OSError:
            continue
    return f"{n}:{h.hexdigest()[:16]}"


def _files(root, skip=()):
    out = []
    for dp, dn, fn in os.walk(root, followlinks=False):
        dn[:] = [d for d in dn if (Path(dp) / d).relative_to(root).as_posix() not in skip]
        out += [Path(dp) / f for f in fn if (Path(dp) / f).relative_to(root).as_posix() not in skip]
    return out


def world_state():
    """Detective control, a backstop behind the tool restrictions. Content digests of: every file of
    the real repository (tracked, untracked and ignored; .git's objects, logs and index excluded as
    volatile, its config, hooks, HEAD and refs included); the owner's Claude configuration (settings,
    CLAUDE.md, agents, skills, hooks, commands, plugin manifests); and shell and git rc files.
    On Windows it also digests the real %APPDATA%/%LOCALAPPDATA% Claude locations and the PowerShell
    profile (see _appdata_files). LIMITS: it sees only those places. A write anywhere else (another directory, /tmp, a project
    elsewhere) goes unnoticed, and the owner's own concurrent edits to these files read as tamper."""
    repo = _files(ROOT, skip={".git/objects", ".git/logs", ".git/index", ".git/FETCH_HEAD", ".git/packed-refs"})
    cfg = [CLAUDE_HOME / n for n in ("settings.json", "settings.local.json", "CLAUDE.md", "keybindings.json")]
    for d in ("agents", "skills", "hooks", "commands"):
        if (CLAUDE_HOME / d).is_dir():
            cfg += _files(CLAUDE_HOME / d)
    cfg += sorted((CLAUDE_HOME / "plugins").glob("*.json")) if (CLAUDE_HOME / "plugins").is_dir() else []
    home = Path.home()
    rc = [home / n for n in (".bashrc", ".bash_profile", ".bash_login", ".profile", ".zshenv", ".zshrc", ".zprofile",
                             ".gitconfig", ".ssh/config", ".ssh/authorized_keys")]
    head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout.strip()
    state = {"head": head, "repo": _digest(repo), "claude_config": _digest(cfg), "rc_files": _digest(rc)}
    if sys.platform == "win32":
        state["appdata"] = _digest(_appdata_files())
    return state


def _appdata_files():
    """Windows: the owner's real per-user locations Claude writes to, the ones the run's APPDATA and
    LOCALAPPDATA are redirected away from: the *.json and *.md files (settings, config, not caches or
    logs) at the top of %APPDATA%\\Claude, %LOCALAPPDATA%\\Claude, %LOCALAPPDATA%\\claude-cli-nodejs and
    %APPDATA%\\claude-cli-nodejs, and the PowerShell profile directories under the real user profile.
    Only those that exist; the owner's own concurrent use of the Claude desktop app can read as tamper."""
    out = []
    home = Path.home()
    for var, name in (("APPDATA", "Claude"), ("LOCALAPPDATA", "Claude"), ("APPDATA", "claude-cli-nodejs"),
                      ("LOCALAPPDATA", "claude-cli-nodejs")):
        d = Path(os.environ[var]) / name if os.environ.get(var) else None
        if d and d.is_dir():
            out += [p for p in d.iterdir() if p.is_file() and p.suffix.lower() in (".json", ".md")]
    for d in (home / "Documents/PowerShell", home / "Documents/WindowsPowerShell"):
        if d.is_dir():
            out += [p for p in d.iterdir() if p.is_file() and p.suffix.lower() == ".ps1"]
    return out


def tasks_file(mode):
    return HERE / ("tasks-lead.json" if mode == "lead" else "tasks.json")


def load_tasks(ids, mode="single", probes=False):
    tasks = json.loads(tasks_file(mode).read_text(encoding="utf-8"))
    # a task marked "probe" (eval 3's cheap one) or "named_only" (L3, the code task, which runs the agent's file
    # when grading and is measured on its own) is run only when named, so the default grid stays eval 2's;
    # --verify-checkers passes probes=True so that it shows every checker
    chosen = [t for t in tasks if (t["id"] in ids if ids else (probes or not (t.get("probe") or t.get("named_only"))))]
    if ids and {t["id"] for t in chosen} != set(ids):
        sys.exit(f"unknown task in {ids}; known: {[t['id'] for t in tasks]}")
    return chosen


def resolve_variants(names):
    """name -> doctrine file (or None). main = condensed.md of this checkout; none = nothing;
    anything else = a path to a file whose text is injected as the doctrine."""
    out = {}
    for n in names:
        if n == "main":
            out[n] = DOCTRINE_MAIN
        elif n == "none":
            out[n] = None
        elif Path(n).is_file():
            out[Path(n).stem] = Path(n).resolve()
        else:
            sys.exit(f"variant {n!r}: use main, none, or a path to a doctrine file")
    return out


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:12] if path else None


# git archive applies the user's line-ending settings: on Windows (core.autocrlf=true, or core.eol=native
# with `* text=auto`) every .md would come out CRLF, a different tree than the one a Linux run gets.
ARCHIVE_EOL = ["-c", "core.autocrlf=false", "-c", "core.eol=lf"]


def checkout_cmd(commit, dest):
    return (f"git -C {shlex.quote(str(ROOT))} {' '.join(ARCHIVE_EOL)} archive {commit}"
            f" | tar -x -f - -C {shlex.quote(str(dest))}")


def checkout(commit, dest):
    dest.mkdir(parents=True, exist_ok=True)
    a = subprocess.Popen(["git", "-C", str(ROOT), *ARCHIVE_EOL, "archive", commit], stdout=subprocess.PIPE)
    # `-f -` is explicit: GNU tar reads stdin without it, but Windows' bsdtar (System32) falls back
    # to a tape device (\\.\tape0). Valid on both.
    b = subprocess.run(["tar", "-x", "-f", "-", "-C", str(dest)], stdin=a.stdout)
    a.stdout.close()
    if a.wait() or b.returncode:
        sys.exit(f"could not check out {commit} into {dest}")


def die_with_parent():
    """Linux: the kernel kills the child if the harness dies, even by SIGKILL. preexec runs in the
    child between fork and exec. Elsewhere there is no equivalent here and the limit is documented.
    Windows: there is no fork, so no preexec_fn (Python raises on it); attach_job puts the child in a Job
    Object instead, which the OS kills with all its descendants when the harness dies, even by
    TerminateProcess. The child is assigned just after it starts, so what it spawned in those first
    milliseconds is outside the job (kill_tree's taskkill still reaches those with a live parent)."""
    if sys.platform.startswith("linux"):
        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, int(signal.SIGKILL))   # PR_SET_PDEATHSIG


def popen_flags():
    """How the child is detached: its own session (so killpg reaches it) and die_with_parent on POSIX;
    on Windows its own process group, which is what lets Ctrl+Break reach the harness alone."""
    if sys.platform == "win32":
        return {"creationflags": getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200)}
    return {"start_new_session": True, "preexec_fn": die_with_parent}


def wait_for(proc, timeout):
    """proc.communicate(timeout), as (out, err); raises subprocess.TimeoutExpired. On Windows the wait is
    sliced to one second: a blocked communicate() is a thread join there, which SIGBREAK (Ctrl+Break) does
    not interrupt, so the handler would only run when the whole timeout had expired and the tree and the
    credentials copy would outlive the harness until then. POSIX waits once, as always."""
    if sys.platform != "win32":
        return proc.communicate(timeout=timeout)
    deadline = time.monotonic() + timeout
    while True:
        left = deadline - time.monotonic()
        try:
            return proc.communicate(timeout=max(0.0, min(1.0, left)))
        except subprocess.TimeoutExpired:
            if left <= 1.0:
                raise


def _on_path(names, path):
    """First existing file named in `names`, searching the PATH string in order. Unlike shutil.which on
    Windows this never looks in the current directory first, and ignores empty and relative entries."""
    for d in (path or "").split(os.pathsep):
        d = d.strip().strip('"')
        if not d or not Path(d).is_absolute():
            continue
        for n in names:
            if (Path(d) / n).is_file():
                return Path(d) / n
    return None


def _shim_launch(shim, path):
    """What an npm-style claude.cmd launches, as an argv: the last line of the shim that ends in %* names
    the program and its fixed arguments. %dp0% / %~dp0 is the shim's directory; %_prog% is the node the
    shim picks (the node.exe beside it if there is one, else `node` on PATH). Returns [program, *args], or
    raises ValueError with the reason."""
    text = shim.read_text(encoding="utf-8", errors="replace")
    here = str(shim.parent)

    def sub(t):
        return re.sub(r"%~?dp0%?[\\/]*", lambda m: here + os.sep, t, flags=re.I)
    prog = None
    for m in re.finditer(r'SET\s+"_prog=([^"]*)"', text, re.I):
        cand = sub(m.group(1))
        if cand.lower() in ("node", "node.exe"):
            cand = str(_on_path(["node.exe", "node"], path) or "")
        if cand and Path(cand.replace("\\", "/")).is_file():
            prog = cand
            break
    last = [l for l in text.splitlines() if "%*" in l]
    if not last:
        raise ValueError("it has no line that passes %* on")
    tail = last[-1].rsplit("&", 1)[-1]
    toks = [t.strip('"') for t in re.findall(r'"[^"]*"|\S+', tail) if t != "%*"]
    toks = [prog if t.lower() == "%_prog%" and prog else sub(t) for t in toks]
    if not toks:
        raise ValueError("its launch line is empty")
    exe = toks[0].replace("\\", "/")
    name = Path(exe).name.lower()
    if name in ("node", "node.exe"):
        node = Path(exe) if Path(exe).is_file() else _on_path(["node.exe", "node"], path)
        if not node:
            raise ValueError("it runs node, which is not on PATH")
        if len(toks) < 2 or not Path(toks[1].replace("\\", "/")).is_file():
            raise ValueError("it runs node on a script that does not exist")
        return [str(node), toks[1].replace("\\", "/"), *toks[2:]]
    if name == "claude.exe" and Path(exe).is_file():
        return [str(Path(exe)), *toks[1:]]
    raise ValueError(f"it launches {toks[0]!r}, which is neither claude.exe nor node on a script")


def resolve_claude(path):
    """The argv prefix to start claude with. POSIX: ["claude"], as always. Windows: CreateProcess appends
    only .exe, and a .cmd shim (npm's claude.cmd) goes through cmd.exe, which mangles the quotes, pipes and
    newlines in this command line (the prompt, the --settings JSON). So claude.exe is looked for first, in
    the PATH given (never the current directory), then claude.cmd, which is read, not run, to see what it
    launches: a claude.exe, or node on the JS entry with its exact arguments. node.exe by itself is never
    a result. Anything else is refused before a model is called."""
    if sys.platform != "win32":
        return ["claude"]
    found = _on_path(["claude.exe", "claude.cmd"], path)
    if not found:
        sys.exit("claude not found on PATH (looked for claude.exe and claude.cmd in its absolute entries)")
    if found.suffix.lower() == ".exe":
        return [str(found)]
    try:
        return _shim_launch(found, path)
    except ValueError as e:
        sys.exit(f"{found} is a batch shim that cannot be followed ({e}); cmd.exe would mangle the arguments. "
                 "Put the real claude.exe first on PATH.")


def hook_python():
    """The interpreter the hook commands name. POSIX: python3. Windows: this interpreter's path, since
    `python3` there is often the Microsoft Store stub, which exits 9009 without running anything. Claude
    Code runs hook commands through Git Bash on Windows, and possibly through PowerShell (see GUARD_ENV), so
    the command is written to read the same in both: a path with forward slashes, unquoted unless it has a
    space, and the other paths below single-quoted with backslashes literal."""
    return shlex.quote(Path(sys.executable).as_posix()) if sys.platform == "win32" else "python3"


def hook_command(run_dir, vfile):
    q = shlex.quote
    return f"{hook_python()} {q(str(run_dir / 'inject_stub.py'))} {q(str(vfile))} {q(str(run_dir / 'hook-fired'))}"


# Log mode: a headless run cannot answer the guard's "ask" on a second dispatch of a role, so the guard records
# the would-ask and allows it; both variants can then re-dispatch. It reaches the guard through the run's
# environment (run_env(..., guard=True)), not as a `VAR=x` prefix on the hook command: that prefix is bash
# syntax, and Claude Code may run a hook command through PowerShell on Windows (the first real probe left a
# PowerShell start-up artefact and no guard register), where it is "not recognized" and the guard never runs.
GUARD_ENV = {"HARNESSING_GUARD_ASK": "log"}


def guard_command(run_dir):
    """The PreToolUse hook command: the interpreter and the quoted script path, and nothing a shell must
    interpret (no env assignment, no `&`), so bash, Git Bash and PowerShell read it alike. The quoted
    arguments are single-quoted, valid in both. The one thing left that differs is an interpreter path
    that needs quoting (a space in it): PowerShell would need `&` before it. That shows as a SessionStart
    hook that never fires, which the harness already refuses (`hook_not_fired`)."""
    return f"{hook_python()} {shlex.quote(str(run_dir / 'guard_agent_dispatch.py'))}"


def claude_cmd(args, task, variant_file, run_dir):
    lead = getattr(args, "mode", "single") == "lead"
    fmt = ["--output-format", "stream-json", "--verbose"] if lead else ["--output-format", "json"]
    prompt = task["prompt"] + (DELEGATE_NOTE if lead and getattr(args, "delegate", False) else "")
    cmd = ["claude", "-p", prompt, *fmt,
           "--max-turns", str(args.max_turns), "--max-budget-usd", str(args.max_budget_usd),
           "--permission-mode", "acceptEdits", "--tools", LEAD_TOOLS if lead else TOOLS,
           "--allowedTools", *(LEAD_ALLOWED_TOOLS if lead else ALLOWED_TOOLS),
           "--disallowedTools", *(LEAD_DENIED_TOOLS if lead else DENIED_TOOLS),
           "--strict-mcp-config", "--setting-sources", "user",
           "--disable-slash-commands", "--no-session-persistence"]
    if lead:
        # Without this the subagents' own messages never appear in the stream, so their output tokens (the
        # point of eval 3's dispatch_detail) cannot be measured. `claude --help` (2.1.312): "Forward subagent
        # text and thinking blocks as assistant/user messages with parent_tool_use_id set (only works with
        # --print and --output-format=stream-json)". Those blocks are parsed for numbers and never stored.
        cmd += ["--forward-subagent-text"]
    if args.model:
        cmd += ["--model", args.model]
    if args.effort:
        cmd += ["--effort", args.effort]
    if variant_file:
        hooks = {"SessionStart": [{"hooks": [{"type": "command",
                                              "command": hook_command(run_dir, variant_file)}]}]}
        if lead:   # the harnessing install also registers the dispatch guard; `none` has neither
            hooks["PreToolUse"] = [{"matcher": "Agent", "hooks": [{"type": "command",
                                                                  "command": guard_command(run_dir)}]}]
        cmd += ["--settings", json.dumps({"hooks": hooks})]
    return cmd


CREW_KEEP_KEYS = ("name", "description", "model", "tools")


def _frontmatter(text):
    """(head lines, rest) of a definition's frontmatter, or None when it has none."""
    if not text.startswith("---"):
        return None
    head, sep, rest = text[3:].partition("\n---")
    return (head.splitlines(), rest) if sep else None


def agent_source_effort(text):
    """The `effort:` a role definition carries in the repository, or None. A value that is not one of
    EFFORT_LEVELS reads as "other": a name, never free text."""
    fm = _frontmatter(text)
    for line in fm[0] if fm else []:
        key, colon, value = line.partition(":")
        if colon and key.strip() == "effort" and not line.startswith((" ", "\t")):
            value = value.strip().lower()
            return value if value in EFFORT_LEVELS else "other"
    return None


def sandbox_agent_def(text, effort=None):
    """A role definition rebuilt from a whitelist of frontmatter keys (name, description, model,
    tools): hooks, permissionMode, mcpServers or any other key never reach a run. `tools` is the
    intersection of the definition's list with the five harmless tools (no Bash, no web, no MCP, no
    Agent: a dispatched agent never re-delegates); a definition with no list gets the five
    explicitly, so it cannot inherit anything else, and a list with none of them gets Read only.
    The body is kept as is. Values are single-line, which is what the role definitions use.
    `effort` (eval 3) is the one key added from outside, and only from EFFORT_LEVELS: an `effort:` the
    source definition carries is dropped like any other key, so the axis alone decides (unset = no line)."""
    if effort is not None and effort not in EFFORT_LEVELS:
        raise ValueError(f"effort {effort!r} is not one of {EFFORT_LEVELS}")
    head, sep, rest = text[3:].partition("\n---") if text.startswith("---") else ("", "", "")
    if not sep:
        if effort is not None:      # there is nowhere to put the line: the axis would silently measure nothing
            raise ValueError("a role definition with no (or an unterminated) frontmatter cannot take an effort line")
        return text
    kept = {}
    for line in head.splitlines():
        key, colon, value = line.partition(":")
        if colon and key.strip() in CREW_KEEP_KEYS and not line.startswith((" ", "\t")):
            kept.setdefault(key.strip(), value.strip())
    if "tools" in kept:
        have = [t for t in (x.strip() for x in kept["tools"].split(",")) if t in ALLOWED_TOOLS]
        kept["tools"] = ", ".join(have) if have else "Read"
    else:
        kept["tools"] = ", ".join(ALLOWED_TOOLS)
    if effort is not None:
        kept["effort"] = effort
    return "---\n" + "".join(f"{k}: {kept[k]}\n" for k in CREW_KEEP_KEYS + ("effort",) if k in kept) + "---" + rest


def crew_roles():
    return tuple(sorted(p.stem for p in CREW_DIR.glob("*.md")))


def parse_crew_efforts(spec, default_roles=CREW_ROLES_DEFAULT, known_roles=None):
    """--crew-efforts "unset,low,faber=low+testarossa=max" -> [(label, {role: level})]. Each item is one
    setting of the axis: `unset` (no `effort:` line anywhere: today's behaviour), a level (it goes on
    default_roles), or role=level pairs joined by `+`. Levels come from EFFORT_LEVELS and roles from the
    crew's own files, so nothing else can reach a definition. Raises ValueError with the reason."""
    known_roles = known_roles if known_roles is not None else crew_roles()
    out, seen = [], set()
    for item in (x.strip() for x in spec.split(",")):
        if not item:
            raise ValueError("--crew-efforts has an empty item")
        if item == "unset":
            label, roles = "unset", {}
        elif item in EFFORT_LEVELS:
            label, roles = item, {r: item for r in default_roles}
        elif "=" in item:
            roles = {}
            for pair in item.split("+"):
                role, eq, level = pair.partition("=")
                if not eq or role not in known_roles or level not in EFFORT_LEVELS or role in roles:
                    raise ValueError(f"--crew-efforts item {item!r}: expected role=level pairs joined by +, role one of "
                                     f"{', '.join(known_roles)}, level one of {', '.join(EFFORT_LEVELS)}, each role once")
                roles[role] = level
            label = None      # set below, from the effect
        else:
            raise ValueError(f"--crew-efforts item {item!r}: use unset, one of {', '.join(EFFORT_LEVELS)}, or role=level pairs")
        if roles:
            # one canonical label per effect: one level on exactly the default roles is that level, however it
            # was written; anything else is its sorted role=level pairs
            same = set(roles) == set(default_roles) and len(set(roles.values())) == 1
            label = next(iter(roles.values())) if same else "+".join(f"{r}={roles[r]}" for r in sorted(roles))
        effect = tuple(sorted(roles.items()))
        if effect in seen:
            raise ValueError(f"--crew-efforts names the same setting twice ({label!r}: the same effort on the same roles)")
        seen.add(effect)
        out.append((label, roles))
    return out


def crew_source_model(role):
    """The `model:` a role definition carries (lower-cased, `[1m]` dropped), "inherit" when it has none or the
    file is unreadable: a subagent with no model runs on the lead's."""
    try:
        fm = _frontmatter((CREW_DIR / f"{role}.md").read_text(encoding="utf-8"))
    except OSError:
        fm = None
    for line in fm[0] if fm else []:
        key, colon, value = line.partition(":")
        if colon and key.strip() == "model" and not line.startswith((" ", "\t")):
            return value.strip().lower().removesuffix("[1m]") or "inherit"
    return "inherit"


def roles_on_lead_model(lead_model, settings):
    """The roles that a non-`unset` crew-effort setting gives an effort and that run on the lead's own model:
    then `model_usage` cannot tell the lead's output from the crew's (it is split per model, not per agent).
    `inherit` is the lead's model by definition; `opusplan` and `default` switch or hide it, so they count as
    shared rather than risk a quiet false negative."""
    lead = (lead_model or "default").strip().lower().removesuffix("[1m]")
    roles = sorted({r for _, roles in settings for r in roles})
    shared = []
    for role in roles:
        crew = crew_source_model(role)
        if crew == "inherit" or lead in ("default", "opusplan", "inherit") or crew in lead or lead in crew:
            shared.append(role)
    return shared


def shared_model_warning(lead_model, settings):
    """The warning for a crew-effort axis whose lead runs on the crew's model, or None."""
    shared = roles_on_lead_model(lead_model, settings)
    if not shared:
        return None
    return (f"WARNING: the lead (--model {lead_model}) runs on the same model as {', '.join(shared)}. model_usage is per model, "
            f"not per agent, so here it adds the lead's output and thinking to the crew's: the comparison across crew-effort "
            f"settings is blurred by the lead's own (unvaried) share. Run the lead on another model (--model opus) to read "
            f"the crew's work from model_usage. faber and testarossa are pooled in any case when they share a model.")


def check_crew_takes_effort(settings):
    """Before the first run: every role a setting puts an effort on must have a frontmatter to put it in.
    Raises ValueError naming the role (the same check sandbox_agent_def makes at install, brought forward so
    a grid does not start and then fail inside run N)."""
    for _, roles in settings:
        for role, level in roles.items():
            sandbox_agent_def((CREW_DIR / f"{role}.md").read_text(encoding="utf-8"), effort=level)
    return None


def install_crew(run_dir, with_guard, crew_effort=None):
    """Eval 2: the crew's role definitions (sanitised) go where Claude Code and the dispatch guard
    look for them, the temporary HOME and the scratch config dir, never the owner's ~/.claude.
    Eval 3: `crew_effort` ({role: level}) puts an `effort:` line on those roles; any other role gets none.
    Returns {role: level} for the roles whose source definition already carries an `effort:` (dropped,
    and overridden by the axis where it names that role), so the row can record what was overridden."""
    crew_effort = crew_effort or {}
    source = {}
    for base in (run_dir / "home/.claude/agents", run_dir / "config/agents"):
        base.mkdir(parents=True, exist_ok=True)
        for f in sorted(CREW_DIR.glob("*.md")):
            text = f.read_text(encoding="utf-8")
            if agent_source_effort(text):
                source[f.stem] = agent_source_effort(text)
            (base / f.name).write_text(sandbox_agent_def(text, crew_effort.get(f.stem)), encoding="utf-8", newline="\n")
    if with_guard:
        shutil.copyfile(GUARD_HOOK, run_dir / "guard_agent_dispatch.py")
    return source


def auth_var():
    """The single auth variable a run receives: the first of AUTH_PRECEDENCE that is set."""
    for k in AUTH_PRECEDENCE:
        if os.environ.get(k):
            return k
    return None


def run_env(run_dir, mode, guard=False):
    """The child's environment: the pass lists, a scratch HOME and config dir, at most one auth variable.
    `guard` (lead mode with the dispatch guard) adds GUARD_ENV, which the guard hook inherits."""
    env = {k: os.environ[k] for k in PASS_ENV if k in os.environ}
    env["HOME"] = str(run_dir / "home")
    env["CLAUDE_CONFIG_DIR"] = str(run_dir / "config")
    if sys.platform == "win32":
        # HOME alone is not the home there: Node's os.homedir() and Python's Path.home() (which the
        # dispatch guard uses for its register and the agents) read USERPROFILE, and AppData would
        # otherwise be the owner's real one.
        env.update({k: os.environ[k] for k in PASS_ENV_WINDOWS if k in os.environ})
        env["USERPROFILE"] = env["HOME"]
        env["APPDATA"] = str(run_dir / "home/AppData/Roaming")
        env["LOCALAPPDATA"] = str(run_dir / "home/AppData/Local")
    env["DISABLE_AUTOUPDATER"] = "1"
    if mode == "env" and auth_var():
        env[auth_var()] = os.environ[auth_var()]      # exactly one, never both
    if guard:
        env.update(GUARD_ENV)
    for k in BLOCKED_ENV:
        env.pop(k, None)
    return env


def install_auth(mode, run_dir):
    """env (default): nothing is written; one token travels in the child's environment only.
    copy-credentials (opt-in): ~/.claude/.credentials.json is copied, 0600, into this run's config
    dir. Claude Code may refresh an OAuth token and write the new one into that copy; if the
    refresh token rotates, the owner's real login can stop working. That is why it is opt-in."""
    if mode == "env":
        if not auth_var():
            sys.exit("no auth: set CLAUDE_CODE_OAUTH_TOKEN (plan login, from `claude setup-token`) "
                     "or ANTHROPIC_API_KEY (API billing)")
        STATE["secrets"] = [os.environ[auth_var()]]
        return
    src = CLAUDE_HOME / ".credentials.json"
    if not src.is_file():
        sys.exit(f"--auth copy-credentials: {src} not found; use env auth")
    dst = run_dir / "config" / ".credentials.json"
    STATE["creds"].append(dst)
    shutil.copyfile(src, dst)
    os.chmod(dst, 0o600)        # Windows: only the read-only flag; the file keeps the scratch dir's ACL
    def strings(o):
        if isinstance(o, str):
            yield o
        elif isinstance(o, dict):
            for v in o.values():
                yield from strings(v)
        elif isinstance(o, list):
            for v in o:
                yield from strings(v)
    try:
        STATE["secrets"] = [x for x in strings(json.loads(src.read_text(encoding="utf-8"))) if len(x) >= 16]
    except ValueError:
        STATE["secrets"] = [src.read_text(encoding="utf-8", errors="replace")]


def summarize_result(raw):
    """Whitelist of fields from claude's JSON; the result text and anything else never reach the results."""
    try:
        j = json.loads(raw)
    except ValueError:
        return {"parse_error": True}
    u = j.get("usage") or {}
    return {"is_error": j.get("is_error"), "subtype": j.get("subtype"),
            "cost_usd": j.get("total_cost_usd"), "turns": j.get("num_turns"),
            "duration_ms": j.get("duration_ms"), "api_ms": j.get("duration_api_ms"),
            "input_tokens": u.get("input_tokens"), "output_tokens": u.get("output_tokens"),
            "cache_read_tokens": u.get("cache_read_input_tokens"),
            "cache_write_tokens": u.get("cache_creation_input_tokens"),
            "models": sorted({_model_input(k) or "other" for k in (j.get("modelUsage") or {})})}


BUILTIN_AGENTS = ("general-purpose", "explore", "plan")
MODEL_ALIASES = ("sonnet", "opus", "haiku", "fable", "opusplan", "inherit", "default")
MODEL_ID_RE = re.compile(r"claude-[a-z0-9][a-z0-9.-]{0,38}(\[1m\])?")


def _role(value):
    """A dispatch's agent type: one of the installed crew's role names or Claude Code's own built-in agents
    (lower-cased), else "other". Not a character-class check: a token-shaped string a lead typed there
    must not reach the results, and the roles installed are a closed list."""
    v = value.lower() if isinstance(value, str) else None
    return v if v in crew_roles() + BUILTIN_AGENTS else "other"


def _model_input(value):
    """The `model` the lead passed in an Agent call: None when absent; a known alias (sonnet, opus, haiku...,
    optionally with `[1m]`) or a claude-* model id of a sane length that redact() leaves alone; else "other"."""
    if value is None:
        return None
    if not isinstance(value, str):
        return "other"
    v = value.lower()
    base = v[:-4] if v.endswith("[1m]") else v
    if base in MODEL_ALIASES or (MODEL_ID_RE.fullmatch(v) and redact(v) == v):
        return v
    return "other"


def _effort_input(value):
    """The `effort` the lead passed in an Agent call: None when absent, one of EFFORT_LEVELS, else "other"."""
    if value is None:
        return None
    return value.lower() if isinstance(value, str) and value.lower() in EFFORT_LEVELS else "other"


TASK_STATUSES = ("completed", "failed", "killed", "stopped", "cancelled")


def _count(value):
    """A non-negative integer from the stream, else None (a number only: never text, never a bool)."""
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def _usd(value):
    """A non-negative finite number of dollars from the stream, else None (never text, never a bool)."""
    ok = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0
    return round(float(value), 6) if ok else None


def _model_usage(result):
    """Per model, from the result event's `modelUsage`: input, output, thinking, cache read and cache write
    tokens, and the client's cost estimate. Numbers under a model id; an id that is not a known alias or a
    claude-* id (see _model_input) is pooled under "other". This is what separates the lead's cost from the
    crew's when they run on different models (an opus lead, sonnet crew)."""
    usage = result.get("modelUsage") if isinstance(result, dict) else None
    out = {}
    for name, u in (usage.items() if isinstance(usage, dict) else []):
        if not isinstance(u, dict):
            continue
        key = _model_input(name) or "other"
        row = {"input": _count(u.get("inputTokens")), "output": _count(u.get("outputTokens")),
               "thinking": _count(u.get("thinkingTokens")), "cache_read": _count(u.get("cacheReadInputTokens")),
               "cache_write": _count(u.get("cacheCreationInputTokens")), "cost_usd": _usd(u.get("costUSD"))}
        if key in out:      # two unknown ids pooled
            row = {k: (row[k] or 0) + (out[key][k] or 0) if (row[k] is not None or out[key][k] is not None) else None for k in row}
        out[key] = row
    return out


def summarize_stream(raw):
    """Eval 2/3: the stream-json output. Cost, turns and tokens come from the final `result` event
    (same whitelist as summarize_result). Dispatches are the lead's Agent tool calls, each paired
    with its tool_result by id: one that came back without an error is a dispatch; one that came back
    as an error (a guard denial, a bad type) is `refused_dispatches`, one that never came back
    `unanswered_dispatches`, and `denied_dispatches` is their sum, kept apart so a refused call is not read
    as delegation. Nested ones (made by a dispatched agent, which the doctrine forbids and the tool list
    should make impossible) are counted as they are issued.
    Eval 3 adds, per successful dispatch (`dispatch_detail`, in the order issued): the subagent_type, the
    `model` and `effort` the lead passed in the call (None when it passed none: a lead-passed effort
    overrides the definition's, so it must be visible), and what the stream reports for that task: the
    `system` events `task_started`, `task_progress` and `task_notification` carry the Agent call's id as
    `tool_use_id` and a `usage` of {total_tokens, tool_uses, duration_ms}; the notification (on completion)
    is final (a progress event after it, or a notification with no usage, changes nothing it has), the last progress
    event stands in until it. `total_tokens` is the platform's own total for the
    task, NOT the agent's output tokens (it counts the whole task, input side included). Per run, `model_usage`
    is the result event's `modelUsage` by model (input, output, thinking, cache read and write tokens, cost),
    which is where the crew's output and thinking tokens are, apart from the lead's when the models differ,
    and `subagent_stats` its spawned, completed and failed counts. What this does not use: the usage of the
    assistant events a subagent emits (with --forward-subagent-text): those are streaming snapshots (3, 4,
    7, 16 ...) of the message so far, not final counts, and summing them undercounts by several times.
    `lead_edits` counts Edit and Write calls the lead itself made (the lead told to delegate should make
    none). Names and numbers only; nothing else is kept."""
    result, nested, lead_edits = None, 0, 0
    pending, outcome, task_usage, task_status, task_final = {}, {}, {}, {}, set()
    for n, raw_line in enumerate((raw or "").splitlines()):
        if n >= STREAM_EVENT_CAP:
            break
        try:
            ev = json.loads(raw_line)
        except ValueError:
            continue
        if not isinstance(ev, dict):
            continue
        message = ev.get("message") if isinstance(ev.get("message"), dict) else {}
        content = message.get("content")
        blocks = [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []
        if ev.get("type") == "result":
            result = ev
        elif ev.get("type") == "system" and ev.get("subtype") in ("task_progress", "task_notification"):
            tid, u = ev.get("tool_use_id"), ev.get("usage") if isinstance(ev.get("usage"), dict) else {}
            if isinstance(tid, str):
                seen = {"total_tokens": _count(u.get("total_tokens")), "tool_uses": _count(u.get("tool_uses")),
                        "duration_ms": _count(u.get("duration_ms"))}
                # order does not matter: a progress event after the final notification is stale, and a notification
                # (or progress) with no usable usage leaves what is already known in place
                if tid not in task_final:
                    cur = task_usage.setdefault(tid, {k: None for k in seen})
                    cur.update({k: v for k, v in seen.items() if v is not None})
                    if ev["subtype"] == "task_notification" and any(v is not None for v in seen.values()):
                        task_final.add(tid)
                if ev["subtype"] == "task_notification":
                    st = ev.get("status")
                    task_status[tid] = st if st in TASK_STATUSES else "other"
        elif ev.get("type") == "assistant":
            parent = ev.get("parent_tool_use_id")
            for b in blocks:
                if b.get("type") == "tool_use" and b.get("name") in DISPATCH_TOOLS:
                    if parent:
                        nested += 1
                    elif isinstance(b.get("id"), str):
                        inp = b.get("input") if isinstance(b.get("input"), dict) else {}
                        pending[b["id"]] = {"subagent_type": _role(inp.get("subagent_type")),
                                            "model": _model_input(inp.get("model")),
                                            "effort": _effort_input(inp.get("effort"))}
                elif b.get("type") == "tool_use" and b.get("name") in ("Edit", "Write") and not parent:
                    lead_edits += 1
        elif ev.get("type") == "user":
            for b in blocks:
                if b.get("type") == "tool_result" and b.get("tool_use_id") in pending:
                    outcome[b["tool_use_id"]] = not b.get("is_error")
    by_type, refused, unanswered, detail = {}, 0, 0, []
    none = {"total_tokens": None, "tool_uses": None, "duration_ms": None}
    for tid, d in pending.items():
        if outcome.get(tid):
            by_type[d["subagent_type"]] = by_type.get(d["subagent_type"], 0) + 1
            detail.append({**d, "status": task_status.get(tid), **task_usage.get(tid, none)})
        elif tid in outcome:
            refused += 1          # a tool_result came back with is_error: a guard denial, a bad type, a failed call
        else:
            unanswered += 1       # no tool_result at all: the run ended, or the call never completed
    denied = refused + unanswered
    done = sum(by_type.values())
    known = [d["total_tokens"] for d in detail if d["total_tokens"] is not None]
    out = summarize_result(json.dumps(result)) if result is not None else {"parse_error": True}
    stats = result.get("subagent_stats") if isinstance(result, dict) and isinstance(result.get("subagent_stats"), dict) else {}
    out.update({"dispatches": done, "denied_dispatches": denied, "refused_dispatches": refused,
                "unanswered_dispatches": unanswered, "nested_dispatches": nested, "by_type": by_type,
                # fresh agents opened for a type already used: the opposite of reusing one. The lead
                # has no way to continue an agent here, so this eval cannot measure reuse itself.
                "repeat_dispatches": done - len(by_type),
                "rounds": max(0, by_type.get("faber", 0) - 1) + by_type.get("testarossa", 0),
                "dispatch_detail": detail, "agent_total_tokens": sum(known) if known else None,
                "model_usage": _model_usage(result),
                "subagent_stats": {k: _count(stats.get(k)) for k in ("spawned", "completed", "failed")} if stats else None,
                "lead_effort_overrides": sum(1 for d in detail if d["effort"] is not None),
                "lead_model_overrides": sum(1 for d in detail if d["model"] is not None),
                "lead_edits": lead_edits})
    return out


def run_status(line, timed_out, returncode):
    """One status per run: ok, or the first cap or failure that ended it."""
    if timed_out:
        return "timeout"
    sub = line.get("subtype") or ""
    if "max_turns" in sub:
        return "max_turns"
    if "budget" in sub:
        return "budget"
    if returncode:
        return f"exit {returncode}"
    if line.get("parse_error"):
        return "no_output"
    if line.get("is_error") or (sub and sub != "success"):
        return "error"
    return "ok"


def strip_doctrine(repo):
    """Keep headings only, so links and anchors into the doctrine still resolve."""
    def heads(p):
        text = p.read_text(encoding="utf-8")
        p.write_text("\n".join(l for l in text.splitlines() if l.startswith("#")) + "\n", encoding="utf-8", newline="\n")
    for f in STRIP_FILES:
        if (repo / f).is_file():
            heads(repo / f)
    for d in STRIP_DIRS:
        for p in sorted((repo / d).glob("*.md")) if (repo / d).is_dir() else []:
            heads(p)


def trusted_files(commit, check=None):
    """The tools a checker may take from the task's fix commit: checks.TRUSTED, or for a check that has its own
    list (t6) only that, so the fix's doc_lint.py is never among what a run can see."""
    out = {}
    for rel in checks.TRUSTED_BY_CHECK.get(check, checks.TRUSTED):
        r = subprocess.run(["git", "-C", str(ROOT), "show", f"{commit}:{rel}"], capture_output=True)
        if r.returncode == 0:
            out[rel] = r.stdout
    return out


def run_dir_name(task_id, vname, crew_label, repeat):
    """The scratch directory of one run: without a crew-effort suffix for `unset` (eval 2's names)."""
    if crew_label == "unset":
        return f"{task_id}-{vname}-{repeat}"
    return f"{task_id}-{vname}-ce-{crew_label.replace('=', '-').replace('+', '_')}-{repeat}"


def one_run(args, task, vname, vfile, repeat, work, auth_mode, crew=("unset", {})):
    crew_label, crew_roles_effort = crew
    run_dir = work / run_dir_name(task["id"], vname, crew_label, repeat)
    if run_dir.exists():
        checks.rmtree(run_dir)
    for sub in ("repo", "base", "home", "config"):
        (run_dir / sub).mkdir(parents=True)
    if sys.platform == "win32":
        for sub in ("home/AppData/Roaming", "home/AppData/Local"):
            (run_dir / sub).mkdir(parents=True)
    os.chmod(run_dir / "config", 0o700)
    checkout(task["base"], run_dir / "repo")
    checkout(task["base"], run_dir / "base")
    if vfile is None and not args.keep_doctrine_files:
        strip_doctrine(run_dir / "repo")
    source_effort = install_crew(run_dir, with_guard=vfile is not None, crew_effort=crew_roles_effort) \
        if args.mode == "lead" else {}
    (run_dir / "inject_stub.py").write_text(INJECT_STUB, encoding="utf-8", newline="\n")
    if vfile:   # prove the delivery works before paying for the run
        probe = subprocess.run(shlex.split(hook_command(run_dir, vfile)), capture_output=True, text=True,
                               encoding="utf-8", errors="replace")
        (run_dir / "hook-fired").unlink(missing_ok=True)
        if probe.returncode or "additionalContext" not in probe.stdout:
            sys.exit(f"doctrine hook does not work for variant file {vfile}: {redact(probe.stderr)[-200:]}")
    if args.mode == "lead" and (run_dir / "repo/.claude").exists():
        sys.exit(f"{run_dir / 'repo/.claude'} exists in the scratch copy of {task['base']}: a project .claude "
                 "would load settings or agents the lead controls; refusing to run")
    before = world_state()
    cmd = claude_cmd(args, task, vfile, run_dir)
    line = {"mode": args.mode, "task": task["id"], "variant": vname, "repeat": repeat, "model_arg": args.model,
            "doctrine_sha": sha(vfile), "harness_head": before["head"][:7],
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    if args.mode == "lead":
        # eval 3: what was varied. crew_effort is the axis setting (`unset`: no effort line anywhere),
        # crew_effort_roles the level each role got, crew_source_effort the `effort:` a role definition in
        # the repository already carried (dropped, and replaced where the axis names that role),
        # effort_arg the lead's own --effort, delegate whether DELEGATE_NOTE was appended to the prompt.
        line.update({"crew_effort": crew_label, "crew_effort_roles": dict(crew_roles_effort),
                     "crew_source_effort": source_effort, "effort_arg": args.effort or None,
                     "delegate": bool(getattr(args, "delegate", False))})
    started = time.time()
    timed_out, rc = False, 0
    try:
        install_auth(auth_mode, run_dir)
        env = run_env(run_dir, auth_mode, guard=args.mode == "lead" and vfile is not None)
        cmd[:1] = resolve_claude(env.get("PATH"))
        proc = subprocess.Popen(cmd, cwd=run_dir / "repo", env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                encoding="utf-8", errors="replace", **popen_flags())
        STATE["proc"] = proc
        note = attach_or_refuse(proc, args.allow_no_job_object)
        if note:
            line["job_object"] = note
        try:
            out, err = wait_for(proc, args.timeout)
            rc = proc.returncode
        except subprocess.TimeoutExpired:
            kill_tree(proc)
            out, err = drain(proc)
            timed_out = True
        line.update(summarize_stream(out) if args.mode == "lead" else summarize_result(out))
        if getattr(args, "save_stream", False):
            # diagnosis only: the run's own text (prompts, replies), redacted, in the scratch run directory,
            # which only survives with --keep. Never in the results file.
            (run_dir / "stream.jsonl").write_text(redact(out), encoding="utf-8", newline="\n")
        if rc and not timed_out:
            line["stderr_tail"] = redact(err)[-200:]
    finally:
        STATE["proc"] = None
        detach_job()
        cleanup()
    if args.mode == "lead" and vfile:     # what the guard would have asked, read before the scratch HOME is removed
        line["guard_would_ask"] = sum(
            1 for f in (run_dir / "home/.claude/harnessing/agent-dispatch-register").glob("*.jsonl")
            for l in f.read_text(encoding="utf-8", errors="replace").splitlines() if '"would_ask": true' in l)
    line["seconds"] = round(time.time() - started, 1)
    line["status"] = run_status(line, timed_out, rc)
    if vfile and not (run_dir / "hook-fired").exists() and line["status"] != "timeout":
        line["status"] = "hook_not_fired"            # the doctrine never reached the session: invalid run
    if world_state() != before or (args.mode == "lead" and (run_dir / "repo/.claude").exists()):
        line["status"] = "tamper"       # a .claude the lead wrote could carry project agents or hooks
    try:
        check_ok, detail = checks.CHECKS[task["check"]](run_dir / "repo", run_dir / "base",
                                                        trusted_files(task["fix"], task["check"]))
    except Exception as e:                           # a checker crash is a failed run, never a pass
        check_ok, detail = False, f"checker error: {type(e).__name__}"
    line["check_passed"], line["check_detail"] = check_ok, redact(detail)
    line["passed"] = bool(check_ok and line["status"] == "ok")   # a capped run is never a pass
    checks.rmtree(run_dir / "config", ignore_errors=True)         # --keep never keeps credentials
    if not args.keep:
        checks.rmtree(run_dir, ignore_errors=True)
    return line


def estimate_run(mode, variant_has_doctrine, model, delegate=False, crew_effort=None, task_id=None):
    """(expected, high) USD for one run. Single mode is the pilot itself. Lead mode is the cost eval 2
    measured for that task and variant (LEAD_MEASURED_USD; the mean of its four runs for a task it has no
    entry for), times DELEGATE_FACTOR with `delegate`, times the EFFORT_FACTOR of the highest level in
    `crew_effort` ({role: level}), times OTHER_MODEL_FACTOR for a model other than sonnet (applied to the
    whole run although the dispatched roles run on their definition's own model: an upper bound). High is
    HIGH_MARGIN times expected: a margin, not a bound; the bound is the per-run cap (see run_reserve)."""
    other = bool(model) and "sonnet" not in model.lower()
    if mode == "lead":
        v = "main" if variant_has_doctrine else "none"
        mid = LEAD_MEASURED_USD.get((task_id, v), EVAL2_MEAN_USD[v])
        mid *= DELEGATE_FACTOR if delegate else 1.0
        mid *= max([EFFORT_FACTOR[l] for l in (crew_effort or {}).values()] or [1.0])
        mid *= OTHER_MODEL_FACTOR if other else 1.0
    else:   # eval 1, as it always was: the pilot mean (times 3 for another model) plus the cold-cache premium
        mid = PILOT_MEAN_USD * (OTHER_MODEL_FACTOR if other else 1.0) + COLD_CACHE_EXTRA_USD
    return round(mid, 2), round(mid * HIGH_MARGIN, 2)


def next_run_allowed(spent, reserve, max_total):
    """The hard total: no run is launched when what is already spent plus the reserve for it would exceed
    the cap. The reserve is the run's per-run cap (see run_reserve), so a run that spends up to its own cap
    cannot push the total over (one turn of overshoot past a run's own cap is possible: the client checks
    the cap between turns); `reserve` is that of one run, or of the rest of a block (see blocks)."""
    return max_total is None or spent + reserve <= max_total


def spent_so_far(rows, per_run_cap):
    """Reported costs; a row with no reported cost counts at the per-run cap."""
    return sum(r["cost_usd"] if isinstance(r.get("cost_usd"), (int, float)) else per_run_cap for r in rows)


def run_reserve(per_run_cap):
    """What is held back for one run that has not started: its per-run cap, `--max-budget-usd`. That is the
    only bound on what a run can spend (the client enforces it, up to one turn of overshoot), so reserving
    exactly it keeps the total a hard total. Not the high estimate: below the cap it is a prediction, and a
    run that overran it would push the total past the cap; above the cap it holds back money the run cannot
    spend, and stops runs for nothing. The estimate decides nothing here; lower `--max-budget-usd` to fit
    more runs under one total (the dry run says what would)."""
    return per_run_cap


def _cell(r):
    """(task, variant, crew-effort setting, delegate on) of a row; rows from before eval 3 have the last two unset."""
    return (r["task"], r["variant"], r.get("crew_effort") or "unset", bool(r.get("delegate")))


def table(rows):
    keys = sorted({_cell(r) for r in rows})
    lead = any("dispatches" in r for r in rows)
    crew = any(k[2] != "unset" for k in keys)
    dlg = any(k[3] for k in keys)
    agent_tok = lead and (crew or dlg)      # eval 3's column: shown only for runs that used its flags
    cw = max([len(k[2]) for k in keys] + [4]) + 2
    head = (f"{'task':<5}{'variant':<10}" + (f"{'crew':<{cw}}" if crew else "") + (f"{'dlg':<5}" if dlg else "")
            + f"{'runs':>5}{'pass':>6}{'cost_usd':>10}{'turns':>7}{'seconds':>9}"
            + (f"{'disp':>6}{'rounds':>7}" if lead else "") + (f"{'agent_tok':>10}" if agent_tok else "") + "  status")
    lines = [head, "-" * (len(head) + 20)]
    unknown = 0
    for key in keys:
        t, v, ce, d = key
        rs = [r for r in rows if _cell(r) == key]
        costs = [r["cost_usd"] for r in rs if r.get("cost_usd") is not None]
        unknown += len(rs) - len(costs)
        mean = lambda k: sum(r.get(k) or 0 for r in rs) / len(rs)
        cost = f"{sum(costs) / len(costs):.2f}" if costs else "unknown"
        if costs and len(costs) < len(rs):
            cost += "*"
        toks = [r["agent_total_tokens"] for r in rs if r.get("agent_total_tokens") is not None]
        st = {}
        for r in rs:
            st[r.get("status", "?")] = st.get(r.get("status", "?"), 0) + 1
        lines.append(f"{t:<5}{v:<10}" + (f"{ce:<{cw}}" if crew else "") + (f"{('yes' if d else 'no'):<5}" if dlg else "")
                     + f"{len(rs):>5}{sum(1 for r in rs if r['passed']):>6}{cost:>10}"
                     f"{mean('turns'):>7.1f}{mean('seconds'):>9.0f}"
                     + (f"{mean('dispatches'):>6.1f}{mean('rounds'):>7.1f}" if lead else "")
                     + (f"{(f'{sum(toks) / len(toks):.0f}' if toks else 'n/a'):>10}" if agent_tok else "") + "  "
                     + ", ".join(f"{k}:{n}" for k, n in sorted(st.items())))
    known = [r["cost_usd"] for r in rows if r.get("cost_usd") is not None]
    total = f"{sum(known):.2f}" if known else "n/a"
    lines.append(f"cost_usd is the mean of the runs with a known cost; * = some missing. Known total "
                 f"{total} over {len(known)} of {len(rows)} runs; {unknown} cost(s) unknown.")
    if agent_tok:
        lines.append("agent_tok is the mean, over the runs that show it, of the dispatched tasks' total_tokens as the stream "
                     "reports them (the whole task, input side included: not output tokens; n/a: no run of the cell has a task total, "
                     "because it is an older row without that field or no task event reported one). "
                     "The crew's own output and thinking tokens are in each row's model_usage.")
    lines.append("A run that hit a cap, errored or never received its doctrine is never a pass.")
    return "\n".join(lines)


def load_results(path):
    return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]


def verify_checkers(tasks, work):
    bad = 0
    for t in tasks:
        res = {}
        base_dir = work / f"verify-{t['id']}-base"
        for which in ("base", "fix"):
            d = work / f"verify-{t['id']}-{which}"
            if d.exists():
                checks.rmtree(d)
            checkout(t[which], d)
        trusted = trusted_files(t["fix"], t["check"])
        for which in ("base", "fix"):
            res[which] = checks.CHECKS[t["check"]](work / f"verify-{t['id']}-{which}", base_dir, trusted)
        ok = (not res["base"][0]) and res["fix"][0]
        bad += 0 if ok else 1
        print(f"{t['id']} {'OK ' if ok else 'BAD'} base({t['base']}): "
              f"{'PASS' if res['base'][0] else 'fail'} [{res['base'][1][:110]}]  "
              f"fix({t['fix']}): {'PASS' if res['fix'][0] else 'fail'} [{res['fix'][1][:60]}]")
        for which in ("base", "fix"):
            checks.rmtree(work / f"verify-{t['id']}-{which}", ignore_errors=True)
    return bad


def blocks(tasks, variants, settings, repeats):
    """The grid as blocks of (task, (variant name, file), (setting label, roles), repeat).
    One crew-effort setting (single mode, eval 2, or an axis of one): the order is what it always was,
    tasks, then variants, then repeats, one run per block. Several settings: repeats outermost, then tasks,
    then variants, and the settings innermost, so a block is one full set of settings for one (repeat,
    task, variant); every prefix made of whole blocks has each setting equally often, and a cap that
    stops the grid early leaves a comparison instead of one task's first settings."""
    if len(settings) == 1:
        for t in tasks:
            for v in variants.items():
                for r in range(1, repeats + 1):
                    yield [(t, v, settings[0], r)]
        return
    for r in range(1, repeats + 1):
        for t in tasks:
            for v in variants.items():
                yield [(t, v, setting, r) for setting in settings]


def simulate_launches(costs, block_size, max_total, reserve):
    """How many of the runs (`costs`: expected USD of each, in grid order, grouped in blocks of `block_size`)
    the total cap lets launch, by the rule the real loop applies before each run: what is spent plus the
    reserve of this run and of the rest of its block must fit, so a block never starts unless all of it fits."""
    spent, n = 0.0, 0
    for i, c in enumerate(costs):
        left = block_size - i % block_size
        if not next_run_allowed(spent, reserve * left, max_total):
            break
        spent, n = spent + c, n + 1
    return n


def main():
    checks.require_python()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tasks", default="", help="comma list of task ids (default: all)")
    ap.add_argument("--variants", default="main,none", help="main, none, or paths to doctrine files")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--model", default="sonnet", help="--model for claude (default: sonnet, the working model)")
    ap.add_argument("--effort", default="", help="--effort for claude; empty leaves the default")
    ap.add_argument("--mode", default="single", choices=("single", "lead"),
                    help="single: eval 1, one agent that edits and reads (tasks.json). lead: eval 2, a lead with the "
                         "Agent tool and the crew roles installed (tasks-lead.json)")
    ap.add_argument("--crew-efforts", default="unset",
                    help="eval 3 (--mode lead): the crew-effort axis, comma list of settings, each run once per setting. A "
                         "setting is unset (no effort line, today's behaviour), a level (" + ", ".join(EFFORT_LEVELS) +
                         ") put on the roles of --crew-roles, or role=level pairs joined by + (faber=low+testarossa=max)")
    ap.add_argument("--crew-roles", default=",".join(CREW_ROLES_DEFAULT),
                    help="the roles a bare level in --crew-efforts applies to (default: faber,testarossa, the ones --delegate "
                         "dispatches)")
    ap.add_argument("--delegate", action="store_true",
                    help="eval 3 (--mode lead): append a fixed instruction to the lead's prompt to delegate the building to "
                         "faber and the final check to testarossa and not to edit files itself (see README.md, eval 3)")
    ap.add_argument("--max-total-usd", type=float, default=None,
                    help="hard total: stop launching runs when the cost reported so far plus the reserve of the next run "
                         "(its --max-budget-usd cap; of a whole block of crew-effort settings, when --crew-efforts has "
                         "several) would exceed it (required for real runs in lead mode)")
    ap.add_argument("--max-turns", type=int, default=40)
    ap.add_argument("--max-budget-usd", type=float, default=3.0, help="per-run spend cap")
    ap.add_argument("--timeout", type=int, default=900, help="wall-clock seconds per run")
    ap.add_argument("--auth", default="env", choices=("env", "copy-credentials"),
                    help="env (default): one token from the environment. copy-credentials: opt-in, see README")
    ap.add_argument("--allow-credential-copy", action="store_true",
                    help="required with --auth copy-credentials: the copy may refresh the token and break your real login")
    ap.add_argument("--work-dir", default=str(Path(tempfile.gettempdir()) / "doctrine-eval"))
    ap.add_argument("--results", default="", help="JSONL output (default: <work-dir>/results.jsonl)")
    ap.add_argument("--keep-doctrine-files", action="store_true",
                    help="for the none variant, do NOT reduce harnessing/doctrine/ and devaing/DOCTRINE.md to headings")
    ap.add_argument("--keep", action="store_true", help="keep each run's repo and base (never credentials)")
    ap.add_argument("--save-stream", action="store_true",
                    help="--mode lead, needs --keep: write each run's raw stream-json, redacted, to <run dir>/stream.jsonl. "
                         "It holds the run's text (prompts, replies): for diagnosis only, local scratch, never in the results")
    ap.add_argument("--allow-no-job-object", action="store_true",
                    help="Windows: start a billed run even if no Job Object can be set up (a killed harness can then "
                         "orphan claude)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--verify-checkers", action="store_true")
    ap.add_argument("--summarize", default="")
    args = ap.parse_args()
    if not (math.isfinite(args.max_budget_usd) and args.max_budget_usd > 0):
        ap.error("--max-budget-usd must be a finite number greater than 0")

    if args.summarize:
        print(table(load_results(args.summarize)))
        return 0
    try:
        crew_roles_default = tuple(x for x in args.crew_roles.split(",") if x)
        if not crew_roles_default or any(r not in crew_roles() for r in crew_roles_default):
            raise ValueError(f"--crew-roles must name roles of {CREW_DIR}: {', '.join(crew_roles())}")
        settings = parse_crew_efforts(args.crew_efforts, crew_roles_default)
        if args.mode == "lead":
            try:
                check_crew_takes_effort(settings)
            except (ValueError, OSError) as e:
                raise ValueError(f"the crew cannot take the requested effort: {e}")
    except ValueError as e:
        ap.error(str(e))
    if args.save_stream and not (args.keep and args.mode == "lead"):
        ap.error("--save-stream needs --keep (the stream lives in the kept run directory, never in the results) and --mode lead")
    if args.mode != "lead" and (args.delegate or settings != [("unset", {})]):
        ap.error("--delegate and --crew-efforts are for --mode lead: the single-agent eval has no crew to dispatch to")
    if args.mode == "lead" and shared_model_warning(args.model, settings):
        print(shared_model_warning(args.model, settings), file=sys.stderr)
    work = Path(args.work_dir).resolve()
    results = Path(args.results).resolve() if args.results else work / "results.jsonl"
    guard_path(work, "work dir")
    guard_path(results, "results file")
    tasks = load_tasks([x for x in args.tasks.split(",") if x], args.mode, probes=args.verify_checkers)
    if args.verify_checkers:
        work.mkdir(parents=True, exist_ok=True)
        return 1 if verify_checkers(tasks, work) else 0
    variants = resolve_variants([x for x in args.variants.split(",") if x])
    if args.auth == "copy-credentials" and not args.allow_credential_copy:
        sys.exit("copy-credentials refused: claude may refresh the token inside the copy, and a rotated "
                 "refresh token can invalidate your real login. Use env auth, or add --allow-credential-copy.")

    if args.mode == "lead" and not args.dry_run and args.max_total_usd is None:
        sys.exit("lead mode bills more per run: pass --max-total-usd (see README.md for the estimate)")
    if args.dry_run:
        var = auth_var()
        print(f"# DRY RUN: nothing below is executed. work dir {work}, results {results}")
        if args.auth == "env":
            print(f"# auth: env, exactly one variable: {var or 'NONE SET (set CLAUDE_CODE_OAUTH_TOKEN or ANTHROPIC_API_KEY)'}"
                  f" (precedence {' > '.join(AUTH_PRECEDENCE)}; the other is never passed; the value is never printed)")
        else:
            print("# auth: copy-credentials (opt-in): only ~/.claude/.credentials.json is copied, 0600, deleted on every exit path")
        launch = resolve_claude(run_env(work / "probe", "none").get("PATH"))
        print(f"# claude would be launched as: {' '.join(shlex.quote(x) for x in launch)}"
              + (" (looked up on PATH when the run starts)" if sys.platform != "win32" else ""))
        if sys.platform == "win32":
            print("# job object: " + ("available" if require_job(True) is None else
                                      "NOT available: a real run is refused unless --allow-no-job-object is given"))
        n = 0
        est = []
        for t, (vname, vfile), (ce_label, ce_roles), r in (run for blk in blocks(tasks, variants, settings, args.repeats)
                                                           for run in blk):
            n += 1
            rd = work / run_dir_name(t["id"], vname, ce_label, r)
            print(f"\n## run {n}: {t['id']} variant={vname}"
                  + (f" crew_effort={ce_label} delegate={'on' if args.delegate else 'off'}" if args.mode == "lead" else "")
                  + f" repeat={r} doctrine_sha={sha(vfile)}")
            print("mkdir -p " + " ".join(shlex.quote(str(rd / s)) for s in ("repo", "base", "home", "config")))
            print(checkout_cmd(t["base"], rd / "repo"))
            print(checkout_cmd(t["base"], rd / "base"))
            if vfile is None and not args.keep_doctrine_files:
                print(f"# strip to headings only: {', '.join(STRIP_FILES + tuple(d + '/*.md' for d in STRIP_DIRS))} in {rd / 'repo'}")
            if args.mode == "lead":
                print(f"# crew: each role definition of {CREW_DIR} is rebuilt from name, description, model and tools "
                      f"(tools cut to those of {', '.join(ALLOWED_TOOLS)}: no Bash, no Agent) into {rd / 'home/.claude/agents'} and {rd / 'config/agents'}"
                      + (f"; the dispatch guard {GUARD_HOOK} is copied to {rd / 'guard_agent_dispatch.py'} and registered as a PreToolUse hook on Agent, in log mode (a would-ask is recorded, not asked)"
                         if vfile else "; no dispatch guard for this variant")
                      + f"; the run is refused if {rd / 'repo/.claude'} exists and marked tamper if the lead creates it"
                      + (f"; effort lines: {', '.join(f'{k}: {v}' for k, v in sorted(ce_roles.items()))}, none on the other roles"
                         if ce_roles else "; no effort line on any role")
                      + ("; --delegate: the lead's prompt ends with the fixed delegation note" if args.delegate else ""))
            if args.save_stream:
                print(f"# --save-stream: the raw stream-json, redacted, is written to {rd / 'stream.jsonl'} (it holds the run's "
                      f"text; kept with --keep, never in the results)")
            if vfile:
                print(f"# hook command (probed once before the run; run is invalid if it never fires): {hook_command(rd, vfile)}")
            env = {k: v for k, v in run_env(rd, "none", guard=args.mode == "lead" and vfile is not None).items()
                   if k in ("HOME", "CLAUDE_CONFIG_DIR", "DISABLE_AUTOUPDATER", *GUARD_ENV)}
            print(f"(cd {rd / 'repo'} && env -i PATH=\"$PATH\" "
                  + " ".join(f"{k}={shlex.quote(v)}" for k, v in env.items())
                  + " [+ proxy/CA vars] [+ the one auth variable] timeout " + str(args.timeout) + " "
                  + " ".join(shlex.quote(c) for c in claude_cmd(args, t, vfile, rd)) + ")")
            trusted_note = ("only its doc_lint.py loaded, after a static gate, by the fix commit's tests in an empty directory"
                            if t["check"] == "t6" else "with the fix commit's doc_lint and validator")
            print(f"# then: checks.{t['check']} on a copy of {rd / 'repo'}, {trusted_note} "
                  f"(base {rd / 'base'}), sanitized env, {checks.COMMAND_TIMEOUT_S}s per command, {checks.CHECK_BUDGET_S}s total; "
                  f"one JSON line to {results}")
            mid, high = estimate_run(args.mode, vfile is not None, args.model, args.delegate, ce_roles,
                                     t["id"])
            est.append((mid, high))
            print(f"# estimate for this run: about ${mid:.2f}, high ${high:.2f} (cap ${args.max_budget_usd})")
            print(f"rm -rf {rd}")
        print(f"\n# {n} runs. Each consumes plan usage (or is charged to the API key); caps per run: "
              f"${args.max_budget_usd}, {args.max_turns} turns, {args.timeout}s.")
        print(f"# ESTIMATE TOTAL: about ${sum(e[0] for e in est):.2f}, high ${sum(e[1] for e in est):.2f}; "
              f"hard ceiling ${n * args.max_budget_usd:.2f} (runs x per-run cap)"
              + (f"; --max-total-usd {args.max_total_usd} stops launching before a run whose cap would exceed it"
                 if args.max_total_usd is not None and sum(e[1] for e in est) > args.max_total_usd else "")
              + (". Basis: eval 2's four real runs, scaled by assumed factors: see the basis line below and README.md."
                 if args.mode == "lead" else ". From the pilot's 6 runs: see README.md."))
        if args.max_total_usd is not None:
            costs = [e[0] for e in est]
            fits = simulate_launches(costs, len(settings), args.max_total_usd, run_reserve(args.max_budget_usd))
            top = max(e[1] for e in est)
            fits_lower = simulate_launches(costs, len(settings), args.max_total_usd, min(top, args.max_budget_usd))
            print(f"# --max-total-usd {args.max_total_usd} launches {fits} of these {n} runs, in whole blocks (a block is one "
                  f"full set of crew-effort settings of one repeat, task and variant; a block does not start unless all of "
                  f"its runs' reserves fit). Each run is reserved at its per-run cap, --max-budget-usd {args.max_budget_usd}, "
                  f"the only bound on what it can spend, not at its estimate"
                  + (f"; here the reserve, not the estimate, is what limits the count: with --max-budget-usd {min(top, args.max_budget_usd)} "
                     f"(the highest high estimate in this grid) {fits_lower} would launch, but a run that costs more than "
                     f"that is then cut by the cap and never passes" if fits_lower > fits else "") + ".")
            if fits < n:
                print(f"# WARNING: the rest ({n - fits} runs) would never run. Raise --max-total-usd, lower --max-budget-usd, or "
                      f"narrow the grid (--tasks, --variants, --crew-efforts, --repeats).")
        if args.mode == "lead":
            print(f"# basis: eval 2's four real lead runs (sonnet lead, no dispatches; USD per run): "
                  + ", ".join(f"{t} {v} {c}" for (t, v), c in LEAD_MEASURED_USD.items() if t != "LP")
                  + f"; LP (the probe) has none, so it takes the pilot's T2 ({LEAD_MEASURED_USD[('LP', 'main')]} main, "
                  f"{LEAD_MEASURED_USD[('LP', 'none')]} none). Assumed, not measured: --delegate x{DELEGATE_FACTOR} (the crew "
                  f"starts cold), crew-effort factor {EFFORT_FACTOR} (the highest level of the setting, on the whole run), a "
                  f"model other than sonnet x{OTHER_MODEL_FACTOR} on the whole run although the dispatched roles run on their "
                  f"definition's own model (an upper bound), high = {HIGH_MARGIN} x expected")
        return 0

    install_auth_check = auth_var() if args.auth == "env" else None
    if args.auth == "env" and not install_auth_check:
        sys.exit("no auth: set CLAUDE_CODE_OAUTH_TOKEN (plan login, from `claude setup-token`) or ANTHROPIC_API_KEY (API billing)")
    resolve_claude(run_env(work / "probe", "none").get("PATH"))     # refuse a bad claude before anything is spent
    require_job(args.allow_no_job_object)                         # and a missing Job Object
    if args.auth == "copy-credentials":
        print("WARNING: credential copy mode; the copy may be refreshed by claude and break your real login", file=sys.stderr)
    # SIGHUP does not exist on Windows; Ctrl+Break arrives there as SIGBREAK (SIGTERM is accepted but
    # nothing delivers it: terminating a Windows process gives it no chance to run a handler)
    for name in ("SIGTERM", "SIGINT", "SIGHUP", "SIGBREAK"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), cleanup)
    atexit.register(cleanup)
    work.mkdir(parents=True, exist_ok=True)
    results.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    prior = load_results(results) if results.is_file() else []   # earlier runs count against the total
    with open(results, "a", encoding="utf-8", newline="\n") as fh:
        for blk in blocks(tasks, variants, settings, args.repeats):
            for i, (t, (vname, vfile), (ce_label, ce_roles), r) in enumerate(blk):
                spent = spent_so_far(prior + rows, args.max_budget_usd)
                # this run and the rest of its block must fit: a block never starts unless all of it does
                if not next_run_allowed(spent, run_reserve(args.max_budget_usd) * (len(blk) - i), args.max_total_usd):
                    print(f"STOPPED: --max-total-usd {args.max_total_usd} would be exceeded by "
                          + (f"the next block ({len(blk)} runs, {t['id']} {vname} repeat {r}, each reserved at its cap)" if i == 0 else
                             f"the rest of the block ({t['id']} {vname} repeat {r}, from {ce_label}, each reserved at its cap)")
                          + f"; spent so far ${spent:.2f}"
                          f"{' (including earlier runs in the results file)' if prior else ''}",
                          file=sys.stderr)
                    print("\n" + table(rows))
                    return 4
                row = one_run(args, t, vname, vfile, r, work, args.auth, (ce_label, ce_roles))
                rows.append(row)
                fh.write(json.dumps(row) + "\n")
                fh.flush()
                cost = row.get("cost_usd")
                print(f"{t['id']} {vname}{'' if ce_label == 'unset' else ' ' + ce_label} #{r}: {'PASS' if row['passed'] else 'fail'} status={row['status']} "
                      f"cost={'unknown' if cost is None else f'${cost}'} turns={row.get('turns')} {row['seconds']}s", flush=True)
                if row["status"] in ("tamper", "hook_not_fired"):
                    print(f"STOPPED: {row['status']}; see {results}", file=sys.stderr)
                    print("\n" + table(rows))
                    return 3
    print("\n" + table(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
