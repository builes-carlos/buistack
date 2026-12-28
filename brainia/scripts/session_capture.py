#!/usr/bin/env python3
"""
Brainia session capture: archive what was said in a project, with no model call.

The "why" of a decision is usually said aloud in an agent session and dies with it.
This script keeps it, mechanically. For every Claude Code session that ran inside a
working folder of a project listed in vault/map.md it writes:

  1. <working folder>/.brainia/sessions/<YYYY-MM-DD>-claude-<short id>.md
     The user and assistant text turns only, one per transcript record, each with its role
     and its own timestamp (ISO 8601, local time with its UTC offset: compare as instants),
     and `days:` in the front matter.
     Tool calls, tool results, thinking and attachments are dropped. Common secret shapes are
     redacted before anything is written (every pattern is bounded, see `redact`). `.brainia/` carries its own .gitignore (`*`),
     so it stays invisible to git, in repos the person does not own too. No tracked file
     and no project .gitignore is ever edited.
  2. vault/projects/<slug>/activity.md
     One factual line per active day: the date, the commit count from git (of the folder's
     repo, or of the repos nested in a folder that holds several; omitted when there is
     none, `?` until a run with time left computes it), the stamp
     of the day's last turn (`last`) and the paths of every archive with turns on that day,
     relative to the container. No interpretation and no summary. The hub is never touched.
     The count comes from `git log`, one call per repo, a commit seen in two places counted
     once. A working folder that is not a repo of its own counts the repos nested in it, three
     levels down at most, vendored and build folders and linked worktrees (`.git` is a file
     there) skipped; inside a parent repo only the commits touching the folder count. It is
     recomputed on every run for the most recent 7 activity days, so a commit made after the
     day's last turn is still counted; out of time, a known count is kept. The file is rebuilt
     from the archives on every run that touches the project, and when it is missing or holds
     a `?`, so a re-run adds no duplicate.
     A row of map.md with no vault folder gets archives and nothing in the vault; the plain
     (not --hook) summary says how many rows that is.

Reading the archives is lazy and happens only when someone asks (see brain-first in
AGENTS.md and docs/vault-structure.md). Capture spends no tokens.

Which sessions count: the working directory is read from inside the transcript records
(not from the lossy folder name Claude Code gives the transcript) and must fall inside a
working folder of a project in map.md. Unregistered folders are skipped entirely, and no
row is ever added to map.md here: a slug taken from a folder name could put a client's
real name into the vault.

Sources: Claude Code transcripts, <config>/projects/*/*.jsonl, <config> being
CLAUDE_CONFIG_DIR or ~/.claude. Codex is not supported: where it was checked, its sessions
(<codex home>/sessions/YYYY/MM/DD/) were .jsonl.zst files, which the standard library cannot
decompress before Python 3.14, and no plain .jsonl existed to verify a reader against.
Sessions of any other agent are not covered either.

Incremental: a state file (.framework/tmp/session-capture.json in the instance, which every instance
already ignores) remembers each transcript's size, mtime and archive, so a run only parses
what changed. It is not trusted blindly: a deleted archive or activity.md is rebuilt, a
pending commit count is filled, and the fingerprint of map.md includes whether each working
folder exists, so a folder created later gets its earlier sessions. It is saved as the run goes, and
one transcript that raises an error is recorded as failed and skipped until it changes.
A change in map.md reprocesses everything.
Only transcripts modified in the last 30 days are looked at (Claude Code deletes
older ones by default); the archives outlive the transcripts. Deleting the state file is safe: the next run reprocesses and
rewrites identical files.

Idempotent and safe to run concurrently: every file is rewritten whole through a temp file
and an atomic replace, and only when its bytes would change.

Triggers: a Claude Code SessionStart hook (`--hook`: prints nothing, never fails, always
exits 0, stops after a budget of about ten seconds, checked while it reads and renders a
transcript, before each `git log` and between transcripts, and leaves the rest to the next
run; it prints nothing because hook output becomes context and costs tokens) and an OS scheduled
task running the same script, which also catches what an earlier run missed. SessionEnd is
not used: it is unreliable.

Pure standard library, Python 3.8+. Works on Windows and POSIX.

Usage:
  python scripts/session_capture.py [--container <dir>] [--config-dir <dir>]
  python scripts/session_capture.py --hook      # SessionStart: silent, always exit 0
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.dont_write_bytecode = True
SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import layout  # noqa: E402

INSTANCE = layout.locate(__file__).root
STATE_REL = Path("tmp") / "session-capture.json"
WINDOW_DAYS = 30
HOOK_BUDGET_SECONDS = 10.0
MAX_TURN_CHARS = 12000  # one record's text; a merged turn is not cut
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
STATE_VERSION = 3
CREATE_NO_WINDOW = 0x08000000  # keeps a console from flashing when run under pythonw
RECENT_DAYS = 7  # activity days whose commit count is refreshed on every run
REPO_DEPTH = 3  # how far down a folder of several repos is searched
GIT_WORKERS = 8  # concurrent `git log` in the whole process, so a folder of many repos stays quick
_GIT_SLOTS = threading.BoundedSemaphore(GIT_WORKERS)  # the pools nest, this is what caps them
# Vendored and build directories, never searched for repos (the list area-sync skips).
SKIP_DIRS = {"node_modules", ".git", "dist", "build", ".next", "target", "venv", ".venv",
             "vendor", "__pycache__", ".brainia"}


class OutOfTime(Exception):
    """The run's time budget is spent; what is unfinished is left for the next run."""


def check_budget(deadline):
    if deadline is not None and time.time() > deadline:
        raise OutOfTime()


# --------------------------------------------------------------------------
# Redaction
# --------------------------------------------------------------------------

REDACTED = "[redacted]"

# Every pattern below is bounded or linear: a quantifier that can repeat over an unbounded
# run is never followed by something that can fail and make the engine retry from each
# position (a measured case: an unbounded leading `[A-Za-z0-9_.-]*` took 13 s on 12k
# characters of "a-a-a-"). The keyword comes first and the rest is a short, capped tail.
_PRIVATE_KEY = re.compile(
    r"-----BEGIN [A-Z0-9 ]{0,30}PRIVATE KEY-----.*?(?:-----END [A-Z0-9 ]{0,30}PRIVATE KEY-----|\Z)",
    re.S)
_KNOWN_PREFIXES = re.compile(
    r"\b(?:"
    r"sk-[A-Za-z0-9_-]{16,}"                      # OpenAI / Anthropic style
    r"|(?:sk|rk|pk)_(?:live|test)_[A-Za-z0-9]{12,}"  # Stripe
    r"|whsec_[A-Za-z0-9+/=]{16,}"                 # Stripe webhook signing secret
    r"|gh[pousr]_[A-Za-z0-9]{20,}"                # GitHub
    r"|github_pat_[A-Za-z0-9_]{20,}"
    r"|glpat-[A-Za-z0-9_-]{16,}"                  # GitLab
    r"|xox[abprs]-[A-Za-z0-9-]{10,}"              # Slack
    r"|(?:AKIA|ASIA)[0-9A-Z]{16}"                 # AWS access key id
    r"|AIza[0-9A-Za-z_-]{30,}"                    # Google API key
    r"|npm_[A-Za-z0-9]{30,}"
    r"|hf_[A-Za-z0-9]{30,}"
    r"|SG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}"  # SendGrid
    # A JWT: the header always starts eyJ ({"). Short segments and an empty signature count.
    r"|eyJ[A-Za-z0-9_-]{2,}\.[A-Za-z0-9_-]{2,}\.[A-Za-z0-9_-]*"
    r")")
# A long bare hex string is a key or a digest of a secret. A 40-hex git SHA is not touched.
_LONG_HEX = re.compile(r"\b[0-9a-fA-F]{64,}\b")
_SLACK_HOOK = re.compile(r"https://hooks\.slack\.com/services/[A-Za-z0-9/_-]+")
_DISCORD_HOOK = re.compile(
    r"https://(?:(?:ptb|canary)\.)?discord(?:app)?\.com/api/(?:v\d+/)?webhooks/\d+/[A-Za-z0-9_-]+")
# The whole value of these headers, quoted or to the end of the line.
_AUTH_HEADER = re.compile(
    r"(?i)\b(authorization[\"']?\s{0,20}[:=]\s{0,20})(?:\"[^\"\r\n]*\"|'[^'\r\n]*'|[^\r\n,;&]+)")
_COOKIE_HEADER = re.compile(
    r"(?i)\b((?:set-)?cookie[\"']?\s{0,20}:\s{0,20})(?:\"[^\"\r\n]*\"|'[^'\r\n]*'|[^\r\n]+)")
_BEARER = re.compile(r"(?i)\b(bearer\s{1,20})[A-Za-z0-9._~+/=-]{16,}")
# `name = value` or `name: value`, the value quoted or a run of non-separators. A name is a
# keyword (password, secret, token... with a short suffix such as `_FILE`-less `_TOKEN2`) or
# one of the bare endings `key` (OPENAI_KEY, AccountKey, Ocp-Apim-Subscription-Key, api_key)
# and `pass`. The prefix before the keyword is left in the text, which is what keeps this linear.
_ASSIGNMENT = re.compile(
    r"(?i)((?:(?:password|passwd|pwd|secret|token|credentials?|contrase[\u00f1n]a)[A-Za-z0-9_.-]{0,40}"
    r"|key|(?<![A-Za-z])pass)[\"']?\s{0,20}[:=]\s{0,20})"
    r"(\"[^\"\r\n]{3,}\"|'[^'\r\n]{3,}'|[^\s\"',;&]{4,})")
# Prose: "the password is X", "my password is: X", "the api key is X", "la contrase\u00f1a es X".
# The next token goes.
_PROSE_SECRET = re.compile(
    r"(?i)\b((?:password|passwd|passphrase|contrase[\u00f1n]a|secret|token|(?:api|access|private|secret)[ _-]?key)"
    r"\s{1,20}(?:is|was|es|era)(?:\s{0,20}:)?\s{1,20})\S+")
_URL_CREDENTIALS = re.compile(
    r"(?i)\b([a-z][a-z0-9+.-]{0,20}://)[^/\s:@]{1,200}:[^@\s/]{1,200}@")


def redact(text):
    """Replace common secret shapes with a marker. Mechanical and deliberately
    over-eager: a false positive costs a word, a miss costs a leaked credential."""
    text = _PRIVATE_KEY.sub(REDACTED, text)
    text = _URL_CREDENTIALS.sub(lambda m: m.group(1) + REDACTED + "@", text)
    text = _SLACK_HOOK.sub(REDACTED, text)
    text = _DISCORD_HOOK.sub(REDACTED, text)
    text = _AUTH_HEADER.sub(lambda m: m.group(1) + REDACTED, text)
    text = _COOKIE_HEADER.sub(lambda m: m.group(1) + REDACTED, text)
    text = _KNOWN_PREFIXES.sub(REDACTED, text)
    text = _BEARER.sub(lambda m: m.group(1) + REDACTED, text)
    text = _ASSIGNMENT.sub(lambda m: m.group(1) + REDACTED, text)
    text = _PROSE_SECRET.sub(lambda m: m.group(1) + REDACTED, text)
    text = _LONG_HEX.sub(REDACTED, text)
    return text


# --------------------------------------------------------------------------
# map.md
# --------------------------------------------------------------------------

def norm(path):
    """A comparable form of a path: normalised, absolute, case folded on Windows."""
    return os.path.normcase(os.path.normpath(os.path.abspath(str(path))))


class Project(object):
    """One row of map.md: its working folders and, when the row has one, the folder in
    the vault. vault_dir is None for `no vault` and for a path outside vault/projects/."""
    def __init__(self, folders, vault_dir):
        self.folders = folders
        self.vault_dir = vault_dir


_MD_LINK = re.compile(r"^\[[^\]]*\]\(([^)]*)\)$")


def _vault_dir(cell, vault):
    """vault/projects/<name> as a Path for a `Vault path` cell, else None. The cell may be
    relative to the vault (`projects/<name>/`) or to the instance
    (`vault/projects/<name>/`), bare, in backticks or the target of a markdown link."""
    cell = cell.strip().strip("`").strip()
    link = _MD_LINK.match(cell)
    if link:
        cell = link.group(1).strip()
    parts = [x for x in cell.replace("\\", "/").split("/") if x and x != "."]
    if parts[:1] == ["vault"]:
        parts = parts[1:]
    if len(parts) == 2 and parts[0] == "projects" and SLUG_RE.match(parts[1]):
        return Path(vault) / "projects" / parts[1]
    return None


def read_projects(vault, container):
    """{slug: Project} from the table in vault/map.md. A row with an invalid slug, or
    whose working folders are `none`, contributes nothing."""
    map_md = Path(vault) / "map.md"
    try:
        text = map_md.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return {}
    projects = {}
    in_table = False  # only the table whose header is `Slug | Working folders | ...`
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            in_table = False
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 2:
            continue
        if cells[0].strip("`").strip().lower() == "slug":
            in_table = "folder" in cells[1].lower()
            continue
        if not in_table:
            continue
        slug = cells[0].strip("`").strip()
        if not SLUG_RE.match(slug):
            continue  # separator or an unsafe slug
        folders = []
        for raw in re.split(r"<br\s*/?>|[;,]", cells[1]):
            raw = raw.strip().strip("`").strip()
            if not raw or raw.lower() == "none":
                continue
            p = Path(raw)
            folders.append(p if p.is_absolute() else Path(container) / p)
        if folders:
            vault_dir = _vault_dir(cells[3], vault) if len(cells) > 3 else None
            if slug in projects:
                projects[slug].folders.extend(folders)
                projects[slug].vault_dir = projects[slug].vault_dir or vault_dir
            else:
                projects[slug] = Project(folders, vault_dir)
    return projects


def match_project(cwd, projects):
    """(slug, working folder) whose folder contains cwd, the deepest one if several do."""
    c = norm(cwd)
    best = None
    for slug, project in projects.items():
        for folder in project.folders:
            f = norm(folder)
            if c == f or c.startswith(f.rstrip(os.sep) + os.sep):
                if best is None or len(f) > len(best[2]):
                    best = (slug, folder, f)
    return (best[0], best[1]) if best else None


def _above_a_folder(cwd, projects):
    """True when cwd contains a registered working folder: which project such a session
    was about cannot be known, so it is skipped and only counted."""
    c = norm(cwd).rstrip(os.sep) + os.sep
    return any(norm(f).startswith(c) for p in projects.values() for f in p.folders)


# --------------------------------------------------------------------------
# Claude Code transcripts
# --------------------------------------------------------------------------

_REMINDER_OPEN, _REMINDER_CLOSE = "<system-reminder>", "</system-reminder>"
_SKIP_USER_PREFIXES = ("<local-command-stdout>", "<local-command-caveat>")


def _iter_records(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if isinstance(rec, dict):
                yield rec


def transcript_cwd(path):
    """The working directory of the session, read from its records, or None."""
    for rec in _iter_records(path):
        cwd = rec.get("cwd")
        if isinstance(cwd, str) and cwd:
            return cwd
    return None


def _parse_ts(value):
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _strip_reminders(text):
    """Remove <system-reminder>...</system-reminder> blocks. A scan with find(), linear
    even on a text full of unclosed openers (a lazy regex is quadratic there)."""
    out, pos = [], 0
    while True:
        i = text.find(_REMINDER_OPEN, pos)
        j = text.find(_REMINDER_CLOSE, i + len(_REMINDER_OPEN)) if i >= 0 else -1
        if i < 0 or j < 0:
            out.append(text[pos:])
            return "".join(out)
        out.append(text[pos:i])
        pos = j + len(_REMINDER_CLOSE)


def _text_of(rec):
    """The text blocks of a user or assistant record, joined; '' when there are none."""
    msg = rec.get("message")
    content = msg.get("content") if isinstance(msg, dict) else None
    if isinstance(content, str):
        parts = [content]
    elif isinstance(content, list):
        parts = [b.get("text") for b in content
                 if isinstance(b, dict) and b.get("type") == "text"
                 and isinstance(b.get("text"), str)]
    else:
        parts = []
    text = "\n\n".join(parts)
    if rec.get("type") == "user":
        text = _strip_reminders(text)
        if text.lstrip().startswith(_SKIP_USER_PREFIXES):
            return ""
    return text.strip()


def read_session(path, deadline=None):
    """(session id, start datetime, cwd, turns) of one transcript. turns is a list of
    [role, datetime or None, text], one per record with text. Raises OutOfTime."""
    session_id = Path(path).stem
    start = None
    cwd = None
    turns = []
    for n, rec in enumerate(_iter_records(path)):
        if n % 200 == 0:
            check_budget(deadline)
        ts = _parse_ts(rec.get("timestamp"))
        if start is None and ts is not None:
            start = ts
        if cwd is None and isinstance(rec.get("cwd"), str):
            cwd = rec["cwd"]
        kind = rec.get("type")
        if kind not in ("user", "assistant"):
            continue
        if (rec.get("isMeta") or rec.get("isSidechain") or rec.get("isCompactSummary")
                or rec.get("isVisibleInTranscriptOnly")):
            continue
        text = _text_of(rec)
        if not text:
            continue
        if len(text) > MAX_TURN_CHARS:
            # Per record, before merging: a long agent run is many records, and cutting
            # the merged turn would drop its end, where the conclusion usually sits.
            text = text[:MAX_TURN_CHARS] + f"\n[... truncated {len(text) - MAX_TURN_CHARS} characters]"
        # One turn per record, never merged: each keeps its own timestamp, which is what
        # the lazy distillation compares against ("the turns after the last one read").
        turns.append([kind, ts, text])
    return session_id, start, cwd, turns


def local_stamp(dt):
    """The moment to the second, in the machine's local time WITH its UTC offset, ISO 8601
    (2026-12-18T15:40:12-05:00). The offset makes it an instant: a DST fall-back or a move
    to another time zone cannot put a later turn before an earlier stamp, provided stamps
    are compared as instants and never as strings. Grouping by day uses the local date."""
    return dt.astimezone().isoformat(timespec="seconds")


def instant(stamp):
    """The datetime a stamp denotes (it carries its offset)."""
    return datetime.fromisoformat(stamp)


def local_day(dt):
    return local_stamp(dt)[:10]


def turn_days(turns, start):
    """{local day: stamp of the last turn of that day} for a list of turns."""
    days = {}
    for _role, ts, _text in turns:
        stamp = local_stamp(ts or start)
        day = stamp[:10]
        if day not in days or instant(stamp) > instant(days[day]):
            days[day] = stamp
    return days


def render_archive(session_id, start, cwd, turns, deadline=None):
    days = turn_days(turns, start)
    out = ["---", "type: session-archive", "tool: claude-code", f"session: {session_id}",
           f"started: {local_stamp(start)}", f"days: {', '.join(days[d] for d in sorted(days))}",
           "time: ISO 8601 with UTC offset; compare as instants, not as strings",
           f"cwd: {cwd or 'unknown'}", "---", "", f"# Session {session_id[:8]}", ""]
    for n, (role, ts, text) in enumerate(turns):
        if n % 50 == 0:
            check_budget(deadline)
        out += [f"### {role} {local_stamp(ts or start)}", "", redact(text), ""]
    return "\n".join(out)


# --------------------------------------------------------------------------
# Files
# --------------------------------------------------------------------------

def atomic_write(path, data, only_if_changed=True, parents=True):
    """Write whole through a temp file and an atomic replace. Returns True if it wrote."""
    path = Path(path)
    if only_if_changed:
        try:
            if path.read_bytes() == data:
                return False
        except OSError:
            pass
    path.parent.mkdir(parents=parents, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}-{uuid.uuid4().hex[:8]}.tmp")
    try:
        tmp.write_bytes(data)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
    return True


def ensure_archive_dir(folder):
    """<folder>/.brainia/sessions/, with a .gitignore of `*` inside .brainia/ (which
    ignores itself too) so git never sees any of it."""
    brainia = Path(folder) / ".brainia"
    sessions = brainia / "sessions"
    sessions.mkdir(parents=True, exist_ok=True)
    ignore = brainia / ".gitignore"
    if not ignore.exists():
        atomic_write(ignore, b"*\n")
    return sessions


# --------------------------------------------------------------------------
# State
# --------------------------------------------------------------------------

def load_state(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict) or data.get("version") != STATE_VERSION:
        return {}
    return data


def registry_fingerprint(projects):
    """What the table says plus what is on disk: a working folder that did not exist when
    its sessions were first seen (so they were skipped) and does now changes this."""
    rows = sorted(
        (slug, sorted((norm(f), Path(f).is_dir()) for f in p.folders),
         str(p.vault_dir) if p.vault_dir else None)
        for slug, p in projects.items())
    return hashlib.sha1(json.dumps(rows).encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------
# Activity note
# --------------------------------------------------------------------------

_LINE = re.compile(r"^- (\d{4}-\d{2}-\d{2}) \| (?:(\d+|\?) commits? \| )?")
_DAYS = re.compile(r"^days: (.*)$", re.M)
_STAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}(?::\d{2})?")
PENDING = "?"  # a commit count not computed yet (out of time); a later run fills it


def repos_in(folder, deadline=None):
    """Where to run `git log` for a working folder. A repo (or worktree) of its own is that
    one folder. Otherwise: the folder itself (a parent repo may hold it, and `-- .` limits
    that log to it) plus the primary repos nested down to REPO_DEPTH. A nested linked
    worktree (`.git` is a file there) is skipped. Raises OutOfTime."""
    folder = Path(folder)
    if (folder / ".git").exists():
        return [folder]
    found = [folder]
    level = [folder]
    for _ in range(REPO_DEPTH):
        below = []
        for parent in level:
            check_budget(deadline)
            try:
                with os.scandir(str(parent)) as entries:
                    names = sorted(e.name for e in entries if e.name not in SKIP_DIRS
                                   and e.is_dir(follow_symlinks=False))
            except OSError:
                continue
            for name in names:
                child = parent / name
                git = child / ".git"
                if git.is_dir():
                    found.append(child)
                elif not git.exists():
                    below.append(child)
        level = below
    return found


def _git_log_days(folder, since, deadline=None):
    """{commit hash: local calendar day} of the commits made in `folder` since a local day,
    from a single `git log`. None when it is not a repo (or no git), PENDING when out of
    time or git is too slow. The window opens at 00:00 local of `since`."""
    with _GIT_SLOTS:  # the time left is read once a slot is free
        timeout = 10
        if deadline is not None:
            timeout = min(timeout, deadline - time.time())
            if timeout <= 0:
                return PENDING
        kwargs = {"creationflags": CREATE_NO_WINDOW} if os.name == "nt" else {}
        try:
            r = subprocess.run(
                ["git", "-C", str(folder), "log", "--all", "--format=%H %cI",
                 f"--since={since} 00:00:00", "--", "."],
                capture_output=True, text=True, timeout=timeout, **kwargs)
        except subprocess.TimeoutExpired:
            return PENDING
        except (OSError, subprocess.SubprocessError):
            return None
    if r.returncode != 0:
        return None
    days = {}
    for ln in r.stdout.splitlines():
        commit, _, stamp = ln.strip().partition(" ")
        if stamp:
            try:
                days[commit] = local_day(datetime.fromisoformat(stamp))
            except (ValueError, OverflowError, OSError):
                pass
    return days


def commit_counts(folders, wanted, deadline=None):
    """{day: count, or None for no repo, or PENDING} for the wanted days, one `git log`
    per repo (see repos_in). A commit seen from two places (two clones, two folders of one
    repo) is counted once."""
    out = {d: None for d in wanted}
    if not wanted:
        return out
    pending = {d: PENDING for d in wanted}
    since = min(wanted)
    try:
        repos = list(dict.fromkeys(r for f in folders for r in repos_in(f, deadline)))
    except OutOfTime:
        return pending
    with ThreadPoolExecutor(max_workers=GIT_WORKERS) as pool:
        logs = list(pool.map(lambda repo: _git_log_days(repo, since, deadline), repos))
    if PENDING in logs:
        return pending
    logs = [log for log in logs if log is not None]
    if logs:
        commits = {}
        for log in logs:
            commits.update(log)
        days = list(commits.values())
        out = {d: days.count(d) for d in wanted}
    return out


def commit_count(folder, day, deadline=None):
    """One day's count in one folder (see commit_counts)."""
    return commit_counts([folder], {day}, deadline)[day]


def _display_path(path, container):
    p = Path(path)
    try:
        return p.relative_to(container).as_posix()
    except ValueError:
        pass
    try:
        rel = os.path.relpath(str(p), str(container))
    except ValueError:  # another drive on Windows
        return p.as_posix()
    return Path(rel).as_posix()


def archive_days(path):
    """{day: stamp of its last turn} from an archive's front matter; the file name's
    date stands in for an archive without one."""
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            head = fh.read(4096)
    except OSError:
        return {}
    m = _DAYS.search(head)
    stamps = _STAMP.findall(m.group(1)) if m else []
    if stamps:
        return {st[:10]: st for st in stamps}
    m = re.match(r"^(\d{4}-\d{2}-\d{2})-", Path(path).name)
    return {m.group(1): m.group(1) + "T00:00:00+00:00"} if m else {}


def activity_note(vault_dir):
    return Path(vault_dir) / "activity.md"


def activity_pending(vault_dir):
    """True when the note is missing or holds a commit count still to be filled."""
    try:
        text = activity_note(vault_dir).read_text(encoding="utf-8")
    except OSError:
        return True
    return any((_LINE.match(ln) or [None, None, None])[2] == PENDING for ln in text.splitlines())


def update_activity(vault_dir, container, slug, folders, touched_days, deadline=None):
    """Regenerate <vault_dir>/activity.md from the archives on disk. A line is a day with
    the archives that have turns on it (a session resumed the next day is on both days),
    the stamp of the last such turn and the day's commit count. A count is recomputed for
    a day this run touched, a new day, a pending one and the most recent RECENT_DAYS days.
    Returns True when the note changed."""
    note = activity_note(vault_dir)
    existing = {}
    try:
        for ln in note.read_text(encoding="utf-8").splitlines():
            m = _LINE.match(ln)
            if m:
                existing[m.group(1)] = m.group(2)
    except OSError:
        pass

    by_day = {}  # day -> [(archive path, last stamp that day)]
    for folder in folders:
        sessions = Path(folder) / ".brainia" / "sessions"
        if not sessions.is_dir():
            continue
        for f in sorted(sessions.glob("*.md")):
            for day, stamp in archive_days(f).items():
                by_day.setdefault(day, []).append((f, stamp))
    if not by_day:
        return False

    # Counts: for a day this run touched, a new day, a pending one, and the most recent
    # RECENT_DAYS (a commit made after the day's last turn must still be counted), all from
    # one `git log` per folder. Out of time, a known count is kept and an unknown one is `?`.
    newest = sorted(by_day, reverse=True)
    refresh = {d for d in by_day
               if d in touched_days or d not in existing or existing[d] == PENDING
               or d in newest[:RECENT_DAYS]}
    counts = commit_counts(folders, refresh, deadline)

    lines = []
    for day in newest:
        n = existing.get(day)
        if n is not None and n != PENDING:
            n = int(n)
        if day in refresh:
            c = counts[day]
            if not (c == PENDING and n is not None and n != PENDING):
                n = c
        if n is None:
            count = ""
        elif n == PENDING:
            count = f"{PENDING} commits | "
        else:
            count = f"{n} commit{'' if n == 1 else 's'} | "
        last = max((stamp for _f, stamp in by_day[day]), key=instant)
        paths = ", ".join(f"`{_display_path(f, container)}`" for f, _s in by_day[day])
        lines.append(f"- {day} | {count}last {last} | {paths}")

    body = "\n".join([
        "---", "type: activity", f"project: {slug}", "---", "",
        f"# Activity: {slug}", "",
        "<!-- Generated by scripts/session_capture.py, one line per active day, newest first. "
        "`last` is the local time of the day's last session turn; the archives hold the "
        "words. A count of `?` is filled by a later run. No summary. Rewritten on every "
        "run; do not edit. -->", "",
        *lines, ""])
    note.parent.mkdir(exist_ok=True)  # the project's folder, never the ones above it
    return atomic_write(note, body.encode("utf-8"), parents=False)


# --------------------------------------------------------------------------
# The run
# --------------------------------------------------------------------------

def candidate_transcripts(config_dir, now):
    """Claude Code transcripts modified inside the window, as (path, mtime, size)."""
    cutoff = now - WINDOW_DAYS * 86400
    out = []
    root = Path(config_dir) / "projects"
    try:
        folders = [p for p in root.iterdir() if p.is_dir()]
    except OSError:
        return out
    for folder in folders:
        try:
            files = list(folder.glob("*.jsonl"))
        except OSError:
            continue
        for f in files:
            try:
                st = f.stat()
            except OSError:
                continue
            if st.st_mtime >= cutoff:
                out.append((f, st.st_mtime, st.st_size))
    return sorted(out, key=lambda t: t[1])


def _done(entry, mtime, size):
    """True when the state says this transcript is handled at this size and mtime and the
    archive it produced (if any) is still there: a deleted archive is rebuilt."""
    if not isinstance(entry, list) or len(entry) < 3 or entry[:2] != [mtime, size]:
        return False
    return not entry[2] or Path(entry[2]).is_file()


def run(instance, container, config_dir, deadline=None, now=None):
    """Capture every changed in-scope session. Returns a dict of counts.

    State is saved as it goes, not only at the end, so a run that is killed (a hook timeout)
    keeps its progress. `dirty` in the state holds the days whose archives are written but
    whose activity line is not yet, so that a kill between the two loses nothing."""
    instance = Path(instance)
    where = layout.of(instance)
    vault = where.vault

    def writable():
        """False while a migration is moving the brain, or once it has moved since this run
        looked: nothing may be written at a place that would bring an old folder back."""
        return not (os.path.lexists(instance / layout.MARKER)
                    or os.path.lexists(instance / ".brainia-migrating")) \
            and layout.of(instance).vault == vault and (vault / "map.md").is_file()
    stats = {"seen": 0, "changed": 0, "archived": 0, "skipped": 0, "above": 0, "failed": 0,
             "rows": 0, "no_vault": 0, "stopped": False}
    projects = read_projects(vault, container)
    if not projects or not writable():
        return stats
    stats["rows"] = len(projects)
    stats["no_vault"] = sum(1 for p in projects.values() if p.vault_dir is None)
    state_path = where.framework / STATE_REL
    state = load_state(state_path)
    fingerprint = registry_fingerprint(projects)
    files = dict(state.get("files", {})) if state.get("registry") == fingerprint else {}
    now = time.time() if now is None else now

    touched = {}  # slug -> days whose activity line still has to be written
    for slug, days in (state.get("dirty") or {}).items():
        if slug in projects and projects[slug].vault_dir is not None and isinstance(days, list):
            touched[slug] = {d for d in days if isinstance(d, str)}

    def save(keep=None):
        data = {"version": STATE_VERSION, "registry": fingerprint,
                "files": files if keep is None else {k: v for k, v in files.items() if k in keep},
                "dirty": {k: sorted(v) for k, v in touched.items() if v}}
        try:
            if writable():
                atomic_write(state_path, (json.dumps(data, indent=1, sort_keys=True) + "\n").encode("utf-8"))
        except OSError:
            pass

    candidates = candidate_transcripts(config_dir, now)
    stats["seen"] = len(candidates)
    for path, mtime, size in candidates:
        key = str(path)
        if _done(files.get(key), mtime, size):
            continue
        if deadline is not None and time.time() > deadline:
            stats["stopped"] = True
            break  # not recorded: the next run picks it up
        stats["changed"] += 1
        try:
            cwd = transcript_cwd(path)
            hit = match_project(cwd, projects) if cwd else None
            if hit is None or not Path(hit[1]).is_dir():
                stats["skipped"] += 1
                if cwd and hit is None and _above_a_folder(cwd, projects):
                    stats["above"] += 1
                files[key] = [mtime, size, ""]
                if stats["changed"] % 25 == 0:
                    save()
                continue
            slug, folder = hit
            session_id, start, cwd, turns = read_session(path, deadline)
            if not turns:
                files[key] = [mtime, size, ""]
                continue
            if start is None:
                start = datetime.fromtimestamp(mtime, tz=timezone.utc)
            sessions = ensure_archive_dir(folder)
            archive = sessions / f"{local_day(start)}-claude-{session_id[:8]}.md"
            atomic_write(archive,
                         render_archive(session_id, start, cwd, turns, deadline).encode("utf-8"))
            if projects[slug].vault_dir is not None:  # else there is no note to write
                touched.setdefault(slug, set()).update(turn_days(turns, start))
            stats["archived"] += 1
            files[key] = [mtime, size, str(archive)]
            save()
        except OutOfTime:
            stats["stopped"] = True
            break
        except OSError:
            continue  # unreadable now (locked, vanished): not recorded, so the next run retries
        except Exception as exc:
            # One bad transcript (an overflowing timestamp, a odd record) must not block the
            # ones after it for ever: record it as failed, at this size and mtime, and go on.
            # It is tried again only when the transcript changes.
            stats["failed"] += 1
            files[key] = [mtime, size, "", f"failed: {type(exc).__name__}"]
            save()

    # The activity notes: for what this run touched, for what an earlier run left dirty, for
    # a note that is missing and for the commit counts of the latest days.
    out_of_time = deadline is not None and time.time() > deadline
    def write_note(slug):
        project = projects[slug]
        # A project's folder may be new; the vault's own folders are never created here.
        if not (writable() and (vault / "projects").is_dir()):
            return None
        try:
            update_activity(project.vault_dir, container, slug, project.folders,
                            touched.get(slug, set()), deadline)
        except OSError:
            return None  # stays dirty: a later run retries
        return slug

    # `no vault`: the archives are kept and nothing is written in the vault. The projects go
    # side by side, so a run waits for the slowest `git log` and not for the sum of them.
    due = [slug for slug, project in projects.items()
           if project.vault_dir is not None and (touched.get(slug) or not out_of_time)]
    with ThreadPoolExecutor(max_workers=GIT_WORKERS) as pool:
        for slug in list(pool.map(write_note, due)):
            touched.pop(slug, None)

    save(keep={str(p) for p, _m, _s in candidates})
    return stats


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def default_config_dir():
    env = os.environ.get("CLAUDE_CONFIG_DIR")
    return Path(env).expanduser() if env else Path.home() / ".claude"


def build_parser():
    p = argparse.ArgumentParser(
        prog="session_capture.py",
        description="Archive agent sessions of registered projects, with no model call.")
    p.add_argument("--container", help="The container root. Default: the parent of this "
                   "instance, like scripts/area.py.")
    p.add_argument("--config-dir", help="Claude Code's config folder. Default: "
                   "CLAUDE_CONFIG_DIR, else ~/.claude.")
    p.add_argument("--hook", action="store_true",
                   help="SessionStart mode: print nothing, never fail, always exit 0.")
    return p


def main(argv=None):
    hook = "--hook" in (sys.argv[1:] if argv is None else argv)
    if hook:
        # Hook stdout becomes the session's context and would cost tokens every time.
        devnull = open(os.devnull, "w")
        sys.stdout = devnull
        sys.stderr = devnull
        try:
            sys.stdin.read()
        except Exception:
            pass
        try:
            args = build_parser().parse_args(argv)
            run(INSTANCE,
                Path(args.container).expanduser() if args.container else INSTANCE.parent,
                Path(args.config_dir).expanduser() if args.config_dir else default_config_dir(),
                deadline=time.time() + HOOK_BUDGET_SECONDS)
        except BaseException:
            pass
        return 0

    args = build_parser().parse_args(argv)
    container = Path(args.container).expanduser() if args.container else INSTANCE.parent
    config_dir = Path(args.config_dir).expanduser() if args.config_dir else default_config_dir()
    stats = run(INSTANCE, container, config_dir)
    print(f"session capture: {stats['seen']} transcript(s) in the window, "
          f"{stats['changed']} new or changed, {stats['archived']} archived, "
          f"{stats['skipped']} outside registered projects ({stats['above']} of them above "
          f"a registered folder), {stats['failed']} failed; {stats['no_vault']} of "
          f"{stats['rows']} registered project(s) have no usable vault path (archived only, "
          "no activity note)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
