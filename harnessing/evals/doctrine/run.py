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
# the tasks are text edits graded by trusted checkers outside the run, so no role needs to execute
# anything, and the roles lose Bash too (verification is by reading: "verify the tree, not the
# report"). Every role definition is rewritten on install so its own tool list holds only the five.
LEAD_TOOLS = TOOLS + ",Agent"
LEAD_ALLOWED_TOOLS = ALLOWED_TOOLS + ["Agent"]
LEAD_DENIED_TOOLS = [t for t in DENIED_TOOLS if t not in ("Task", "Agent")]
CREW_DIR = ROOT / "harnessing/agents"
GUARD_HOOK = ROOT / "harnessing/hooks/guard_agent_dispatch.py"
DISPATCH_TOOLS = ("Agent", "Task")
# Cost estimate, from the pilot recorded in re-engineering.md (D16): six real runs of tiny tasks
# (5 to 12 turns, a few files each) cost 0.46 USD in total at list price (mean 0.077, worst 0.127);
# the cold-cache probe run cost 0.18. Eval 2's fix commits touch 11 and 26 files (eval 1's at most 9), so a run reads several times
# more context than a pilot run; the factors below are ASSUMPTIONS that scale the pilot mean, not
# measurements, and the first real run replaces them. `main` also pays for the dispatched agents,
# each of which starts with a cold context. Models other than sonnet are priced at 3x, a guess: the
# price table is not in this repository.
PILOT = {"runs": 6, "total_usd": 0.46, "worst_usd": 0.127, "cold_probe_usd": 0.18}
PILOT_MEAN_USD = PILOT["total_usd"] / PILOT["runs"]
COLD_CACHE_EXTRA_USD = PILOT["cold_probe_usd"] - PILOT_MEAN_USD
LEAD_SIZE_FACTOR = {"none": 8.0, "main": 14.0}
HIGH_MARGIN = 2.0
OTHER_MODEL_FACTOR = 3.0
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


def load_tasks(ids, mode="single"):
    tasks = json.loads(tasks_file(mode).read_text(encoding="utf-8"))
    chosen = [t for t in tasks if not ids or t["id"] in ids]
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
    Code runs hook commands through Git Bash on Windows, so a path with forward slashes is quoted the
    POSIX way and the other paths below (single-quoted, backslashes literal) are fine as they are."""
    return shlex.quote(Path(sys.executable).as_posix()) if sys.platform == "win32" else "python3"


def hook_command(run_dir, vfile):
    q = shlex.quote
    return f"{hook_python()} {q(str(run_dir / 'inject_stub.py'))} {q(str(vfile))} {q(str(run_dir / 'hook-fired'))}"


def guard_command(run_dir):
    # log mode: a headless run cannot answer the guard's "ask" on a second dispatch of a role, so
    # the guard records the would-ask and allows it; both variants can then re-dispatch.
    return f"HARNESSING_GUARD_ASK=log {hook_python()} {shlex.quote(str(run_dir / 'guard_agent_dispatch.py'))}"


def claude_cmd(args, task, variant_file, run_dir):
    lead = getattr(args, "mode", "single") == "lead"
    fmt = ["--output-format", "stream-json", "--verbose"] if lead else ["--output-format", "json"]
    cmd = ["claude", "-p", task["prompt"], *fmt,
           "--max-turns", str(args.max_turns), "--max-budget-usd", str(args.max_budget_usd),
           "--permission-mode", "acceptEdits", "--tools", LEAD_TOOLS if lead else TOOLS,
           "--allowedTools", *(LEAD_ALLOWED_TOOLS if lead else ALLOWED_TOOLS),
           "--disallowedTools", *(LEAD_DENIED_TOOLS if lead else DENIED_TOOLS),
           "--strict-mcp-config", "--setting-sources", "user",
           "--disable-slash-commands", "--no-session-persistence"]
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


def sandbox_agent_def(text):
    """A role definition rebuilt from a whitelist of frontmatter keys (name, description, model,
    tools): hooks, permissionMode, mcpServers or any other key never reach a run. `tools` is the
    intersection of the definition's list with the five harmless tools (no Bash, no web, no MCP, no
    Agent: a dispatched agent never re-delegates); a definition with no list gets the five
    explicitly, so it cannot inherit anything else, and a list with none of them gets Read only.
    The body is kept as is. Values are single-line, which is what the role definitions use."""
    if not text.startswith("---"):
        return text
    head, sep, rest = text[3:].partition("\n---")
    if not sep:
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
    return "---\n" + "".join(f"{k}: {kept[k]}\n" for k in CREW_KEEP_KEYS if k in kept) + "---" + rest


def install_crew(run_dir, with_guard):
    """Eval 2: the crew's role definitions (sanitised) go where Claude Code and the dispatch guard
    look for them, the temporary HOME and the scratch config dir, never the owner's ~/.claude."""
    for base in (run_dir / "home/.claude/agents", run_dir / "config/agents"):
        base.mkdir(parents=True, exist_ok=True)
        for f in sorted(CREW_DIR.glob("*.md")):
            (base / f.name).write_text(sandbox_agent_def(f.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
    if with_guard:
        shutil.copyfile(GUARD_HOOK, run_dir / "guard_agent_dispatch.py")


def auth_var():
    """The single auth variable a run receives: the first of AUTH_PRECEDENCE that is set."""
    for k in AUTH_PRECEDENCE:
        if os.environ.get(k):
            return k
    return None


def run_env(run_dir, mode):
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
            "models": sorted((j.get("modelUsage") or {}).keys())}


def _role(value):
    """A dispatch's agent type, kept only if it looks like a name (no free text reaches the results)."""
    return value.lower() if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,40}", value) else "other"


def summarize_stream(raw):
    """Eval 2: the stream-json output. Cost, turns and tokens come from the final `result` event
    (same whitelist as summarize_result). Dispatches are the lead's Agent tool calls, each paired
    with its tool_result by id: one that came back without an error is a dispatch; one that came back
    as an error (a guard denial, a bad type) or never came back is `denied_dispatches`, kept apart so
    a refused call is not read as delegation. Nested ones (made by a dispatched agent, which the
    doctrine forbids and the tool list should make impossible) are counted as they are issued.
    Nothing else is kept."""
    result, nested, pending, outcome = None, 0, {}, {}
    for n, raw_line in enumerate((raw or "").splitlines()):
        if n >= STREAM_EVENT_CAP:
            break
        try:
            ev = json.loads(raw_line)
        except ValueError:
            continue
        if not isinstance(ev, dict):
            continue
        content = (ev.get("message") or {}).get("content") if isinstance(ev.get("message"), dict) else None
        blocks = [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []
        if ev.get("type") == "result":
            result = ev
        elif ev.get("type") == "assistant":
            for b in blocks:
                if b.get("type") == "tool_use" and b.get("name") in DISPATCH_TOOLS:
                    if ev.get("parent_tool_use_id"):
                        nested += 1
                    elif isinstance(b.get("id"), str):
                        pending[b["id"]] = _role((b.get("input") or {}).get("subagent_type"))
        elif ev.get("type") == "user":
            for b in blocks:
                if b.get("type") == "tool_result" and b.get("tool_use_id") in pending:
                    outcome[b["tool_use_id"]] = not b.get("is_error")
    by_type, denied = {}, 0
    for tid, role in pending.items():
        if outcome.get(tid):
            by_type[role] = by_type.get(role, 0) + 1
        else:
            denied += 1
    done = sum(by_type.values())
    out = summarize_result(json.dumps(result)) if result is not None else {"parse_error": True}
    out.update({"dispatches": done, "denied_dispatches": denied, "nested_dispatches": nested, "by_type": by_type,
                # fresh agents opened for a type already used: the opposite of reusing one. The lead
                # has no way to continue an agent here, so this eval cannot measure reuse itself.
                "repeat_dispatches": done - len(by_type),
                "rounds": max(0, by_type.get("faber", 0) - 1) + by_type.get("testarossa", 0)})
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


def trusted_files(commit):
    out = {}
    for rel in checks.TRUSTED:
        r = subprocess.run(["git", "-C", str(ROOT), "show", f"{commit}:{rel}"], capture_output=True)
        if r.returncode == 0:
            out[rel] = r.stdout
    return out


def one_run(args, task, vname, vfile, repeat, work, auth_mode):
    run_dir = work / f"{task['id']}-{vname}-{repeat}"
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
    if args.mode == "lead":
        install_crew(run_dir, with_guard=vfile is not None)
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
    started = time.time()
    timed_out, rc = False, 0
    try:
        install_auth(auth_mode, run_dir)
        env = run_env(run_dir, auth_mode)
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
                                                        trusted_files(task["fix"]))
    except Exception as e:                           # a checker crash is a failed run, never a pass
        check_ok, detail = False, f"checker error: {type(e).__name__}"
    line["check_passed"], line["check_detail"] = check_ok, redact(detail)
    line["passed"] = bool(check_ok and line["status"] == "ok")   # a capped run is never a pass
    checks.rmtree(run_dir / "config", ignore_errors=True)         # --keep never keeps credentials
    if not args.keep:
        checks.rmtree(run_dir, ignore_errors=True)
    return line


def estimate_run(mode, variant_has_doctrine, model):
    """(expected, high) USD for one run, from the pilot (see PILOT). Single mode is the pilot itself.
    Lead mode scales the pilot mean by LEAD_SIZE_FACTOR (assumption) and adds the cold-cache premium;
    high is HIGH_MARGIN times the expected cost."""
    factor = 1.0 if mode != "lead" else LEAD_SIZE_FACTOR["main" if variant_has_doctrine else "none"]
    if model and "sonnet" not in model.lower():
        factor *= OTHER_MODEL_FACTOR
    mid = PILOT_MEAN_USD * factor + COLD_CACHE_EXTRA_USD
    return round(mid, 2), round(mid * HIGH_MARGIN, 2)


def next_run_allowed(spent, reserve, max_total):
    """The hard total: no run is launched when what is already spent plus the reserve for the next run
    would exceed the cap. The reserve is the larger of the run's high estimate and the per-run cap, so
    a run that spends up to its own cap cannot push the total over (one turn of overshoot past a run's
    own cap is possible: the client checks the cap between turns)."""
    return max_total is None or spent + reserve <= max_total


def spent_so_far(rows, per_run_cap):
    """Reported costs; a row with no reported cost counts at the per-run cap."""
    return sum(r["cost_usd"] if isinstance(r.get("cost_usd"), (int, float)) else per_run_cap for r in rows)


def run_reserve(mode, has_doctrine, model, per_run_cap):
    return max(estimate_run(mode, has_doctrine, model)[1], per_run_cap)


def table(rows):
    keys = sorted({(r["task"], r["variant"]) for r in rows})
    lead = any("dispatches" in r for r in rows)
    head = (f"{'task':<5}{'variant':<10}{'runs':>5}{'pass':>6}{'cost_usd':>10}{'turns':>7}{'seconds':>9}"
            + (f"{'disp':>6}{'rounds':>7}" if lead else "") + "  status")
    lines = [head, "-" * (len(head) + 20)]
    unknown = 0
    for t, v in keys:
        rs = [r for r in rs_all(rows, t, v)]
        costs = [r["cost_usd"] for r in rs if r.get("cost_usd") is not None]
        unknown += len(rs) - len(costs)
        mean = lambda k: sum(r.get(k) or 0 for r in rs) / len(rs)
        cost = f"{sum(costs) / len(costs):.2f}" if costs else "unknown"
        if costs and len(costs) < len(rs):
            cost += "*"
        st = {}
        for r in rs:
            st[r.get("status", "?")] = st.get(r.get("status", "?"), 0) + 1
        lines.append(f"{t:<5}{v:<10}{len(rs):>5}{sum(1 for r in rs if r['passed']):>6}{cost:>10}"
                     f"{mean('turns'):>7.1f}{mean('seconds'):>9.0f}"
                     + (f"{mean('dispatches'):>6.1f}{mean('rounds'):>7.1f}" if lead else "") + "  "
                     + ", ".join(f"{k}:{n}" for k, n in sorted(st.items())))
    known = [r["cost_usd"] for r in rows if r.get("cost_usd") is not None]
    total = f"{sum(known):.2f}" if known else "n/a"
    lines.append(f"cost_usd is the mean of the runs with a known cost; * = some missing. Known total "
                 f"{total} over {len(known)} of {len(rows)} runs; {unknown} cost(s) unknown.")
    lines.append("A run that hit a cap, errored or never received its doctrine is never a pass.")
    return "\n".join(lines)


def rs_all(rows, t, v):
    return [r for r in rows if (r["task"], r["variant"]) == (t, v)]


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
        trusted = trusted_files(t["fix"])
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
    ap.add_argument("--max-total-usd", type=float, default=None,
                    help="hard total: stop launching runs when reported cost so far plus the next run's high estimate "
                         "would exceed it (required for real runs in lead mode)")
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
    work = Path(args.work_dir).resolve()
    results = Path(args.results).resolve() if args.results else work / "results.jsonl"
    guard_path(work, "work dir")
    guard_path(results, "results file")
    tasks = load_tasks([x for x in args.tasks.split(",") if x], args.mode)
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
        for t in tasks:
            for vname, vfile in variants.items():
                for r in range(1, args.repeats + 1):
                    n += 1
                    rd = work / f"{t['id']}-{vname}-{r}"
                    print(f"\n## run {n}: {t['id']} variant={vname} repeat={r} doctrine_sha={sha(vfile)}")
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
                              + f"; the run is refused if {rd / 'repo/.claude'} exists and marked tamper if the lead creates it")
                    if vfile:
                        print(f"# hook command (probed once before the run; run is invalid if it never fires): {hook_command(rd, vfile)}")
                    env = {k: v for k, v in run_env(rd, "none").items() if k in ("HOME", "CLAUDE_CONFIG_DIR", "DISABLE_AUTOUPDATER")}
                    print(f"(cd {rd / 'repo'} && env -i PATH=\"$PATH\" "
                          + " ".join(f"{k}={shlex.quote(v)}" for k, v in env.items())
                          + " [+ proxy/CA vars] [+ the one auth variable] timeout " + str(args.timeout) + " "
                          + " ".join(shlex.quote(c) for c in claude_cmd(args, t, vfile, rd)) + ")")
                    print(f"# then: checks.{t['check']} on a copy of {rd / 'repo'} with the fix commit's doc_lint and validator "
                          f"(base {rd / 'base'}), sanitized env, {checks.COMMAND_TIMEOUT_S}s per command, {checks.CHECK_BUDGET_S}s total; "
                          f"one JSON line to {results}")
                    mid, high = estimate_run(args.mode, vfile is not None, args.model)
                    est.append((mid, high))
                    print(f"# estimate for this run: about ${mid:.2f}, high ${high:.2f} (cap ${args.max_budget_usd})")
                    print(f"rm -rf {rd}")
        print(f"\n# {n} runs. Each consumes plan usage (or is charged to the API key); caps per run: "
              f"${args.max_budget_usd}, {args.max_turns} turns, {args.timeout}s.")
        print(f"# ESTIMATE TOTAL: about ${sum(e[0] for e in est):.2f}, high ${sum(e[1] for e in est):.2f}; "
              f"hard ceiling ${n * args.max_budget_usd:.2f} (runs x per-run cap)"
              + (f"; --max-total-usd {args.max_total_usd} stops launching before a run whose cap would exceed it"
                 if args.max_total_usd is not None and sum(e[1] for e in est) > args.max_total_usd else "")
              + ". From the pilot's 6 runs scaled by assumed factors: see README.md.")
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
        for t in tasks:
            for vname, vfile in variants.items():
                for r in range(1, args.repeats + 1):
                    spent = spent_so_far(prior + rows, args.max_budget_usd)
                    if not next_run_allowed(spent, run_reserve(args.mode, vfile is not None, args.model,
                                                               args.max_budget_usd), args.max_total_usd):
                        print(f"STOPPED: --max-total-usd {args.max_total_usd} would be exceeded by the next run "
                              f"({t['id']} {vname} #{r}, reserved at its cap); spent so far ${spent:.2f}"
                              f"{' (including earlier runs in the results file)' if prior else ''}",
                              file=sys.stderr)
                        print("\n" + table(rows))
                        return 4
                    row = one_run(args, t, vname, vfile, r, work, args.auth)
                    rows.append(row)
                    fh.write(json.dumps(row) + "\n")
                    fh.flush()
                    cost = row.get("cost_usd")
                    print(f"{t['id']} {vname} #{r}: {'PASS' if row['passed'] else 'fail'} status={row['status']} "
                          f"cost={'unknown' if cost is None else f'${cost}'} turns={row.get('turns')} {row['seconds']}s", flush=True)
                    if row["status"] in ("tamper", "hook_not_fired"):
                        print(f"STOPPED: {row['status']}; see {results}", file=sys.stderr)
                        print("\n" + table(rows))
                        return 3
    print("\n" + table(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
