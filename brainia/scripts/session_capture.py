#!/usr/bin/env python3
"""
Brainia session capture: archive what was said in a project, with no model call.

The "why" of a decision is usually said aloud in an agent session and dies with it.
This script keeps it, mechanically. For every Claude Code session that ran inside a
working folder of a project listed in vault/map.md it writes:

  1. <working folder>/.brainia/sessions/<YYYY-MM-DD>-claude-<short id>.md
     The user and assistant text turns only, one per transcript record, each with its role
     and its own local timestamp (YYYY-MM-DDTHH:MM:SS), and `days:` in the front matter.
     Tool calls, tool results, thinking and attachments are dropped. Common secret shapes are
     redacted before anything is written. `.brainia/` carries its own .gitignore (`*`),
     so it stays invisible to git, in repos the person does not own too. No tracked file
     and no project .gitignore is ever edited.
  2. vault/projects/<slug>/activity.md
     One factual line per active day: the date, the commit count from git (omitted when
     the folder is not a repo, `?` until a run with time left computes it), the local stamp
     of the day's last turn (`last`) and the paths of every archive with turns on that day,
     relative to the container. No interpretation and no summary. The hub is never touched.
     A row of map.md with no vault folder gets archives and nothing in the vault.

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

Incremental: a state file (tmp/session-capture.json in the instance, which every instance
already ignores) remembers each transcript's size, mtime and archive, so a run only parses
what changed. It is not trusted blindly: a deleted archive or activity.md is rebuilt, a
pending commit count is filled, and the fingerprint of map.md includes whether each working
folder exists, so a folder created later gets its earlier sessions. Only transcripts modified in the last 30 days are looked at (Claude Code deletes
older ones by default). Deleting the state file is safe: the next run reprocesses and
rewrites identical files.

Idempotent and safe to run concurrently: every file is rewritten whole through a temp file
and an atomic replace, and only when its bytes would change.

Triggers: a Claude Code SessionStart hook (`--hook`: prints nothing, never fails, always
exits 0, stops after a time budget and leaves the rest to the next run) and an OS scheduled
task running the same script, which also catches what an earlier run missed.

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
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
INSTANCE = SCRIPT_DIR.parent
STATE_REL = Path("tmp") / "session-capture.json"
WINDOW_DAYS = 30
HOOK_BUDGET_SECONDS = 10.0
MAX_TURN_CHARS = 12000  # one record's text; a merged turn is not cut
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
STATE_VERSION = 2


# --------------------------------------------------------------------------
# Redaction
# --------------------------------------------------------------------------

REDACTED = "[redacted]"

_PRIVATE_KEY = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|\Z)",
    re.S)
_KNOWN_PREFIXES = re.compile(
    r"\b(?:"
    r"sk-[A-Za-z0-9_-]{16,}"                      # OpenAI / Anthropic style
    r"|(?:sk|rk|pk)_(?:live|test)_[A-Za-z0-9]{12,}"  # Stripe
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
    r"(?i)\b(authorization[\"']?\s*[:=]\s*)(?:\"[^\"\r\n]*\"|'[^'\r\n]*'|[^\r\n,;&]+)")
_COOKIE_HEADER = re.compile(
    r"(?i)\b((?:set-)?cookie[\"']?\s*:\s*)(?:\"[^\"\r\n]*\"|'[^'\r\n]*'|[^\r\n]+)")
_BEARER = re.compile(r"(?i)\b(bearer\s+)[A-Za-z0-9._~+/=-]{16,}")
_ASSIGNMENT = re.compile(
    r"(?i)\b((?:[A-Za-z0-9_.-]*(?:password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key"
    r"|private[_-]?key|credentials?)[A-Za-z0-9_.-]*|pass)[\"']?\s*[:=]\s*)"
    r"(\"[^\"\r\n]{3,}\"|'[^'\r\n]{3,}'|[^\s\"',;&]{4,})")
# Prose: "the password is X", "la contraseña es X". The next token goes.
_PROSE_PASSWORD = re.compile(
    r"(?i)\b((?:password|passwd|passphrase|contrase[ñn]a|secret)\s+(?:is|was|es|era)\s+)\S+")
_URL_CREDENTIALS = re.compile(r"(?i)\b([a-z][a-z0-9+.-]*://)[^/\s:@]+:[^@\s/]+@")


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
    text = _PROSE_PASSWORD.sub(lambda m: m.group(1) + REDACTED, text)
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


def _vault_dir(cell, vault):
    """vault/projects/<name> as a Path for a `Vault path` cell, else None."""
    parts = [x for x in cell.strip().strip("`").strip().replace("\\", "/").split("/") if x]
    if len(parts) == 3 and parts[0] == "vault" and parts[1] == "projects" \
            and SLUG_RE.match(parts[2]):
        return Path(vault) / "projects" / parts[2]
    return None


def read_projects(vault, container):
    """{slug: Project} from the table in vault/map.md. A row with an invalid slug, or
    whose working folders are `none`, contributes nothing."""
    map_md = Path(vault) / "map.md"
    try:
        text = map_md.read_text(encoding="utf-8-sig")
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


# --------------------------------------------------------------------------
# Claude Code transcripts
# --------------------------------------------------------------------------

_REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)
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
        text = _REMINDER.sub("", text)
        if text.lstrip().startswith(_SKIP_USER_PREFIXES):
            return ""
    return text.strip()


def read_session(path):
    """(session id, start datetime, cwd, turns) of one transcript. turns is a list of
    [role, datetime or None, text], one per record with text."""
    session_id = Path(path).stem
    start = None
    cwd = None
    turns = []
    for rec in _iter_records(path):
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


STAMP_FORMAT = "%Y-%m-%dT%H:%M:%S"


def local_stamp(dt):
    """Local time of the machine, to the second: the one clock the archives, the
    activity note and the hub's `Distilled through` all use."""
    return dt.astimezone().strftime(STAMP_FORMAT)


def local_day(dt):
    return local_stamp(dt)[:10]


def turn_days(turns, start):
    """{local day: stamp of the last turn of that day} for a list of turns."""
    days = {}
    for _role, ts, _text in turns:
        stamp = local_stamp(ts or start)
        if stamp > days.get(stamp[:10], ""):
            days[stamp[:10]] = stamp
    return days


def render_archive(session_id, start, cwd, turns):
    days = turn_days(turns, start)
    out = ["---", "type: session-archive", "tool: claude-code", f"session: {session_id}",
           f"started: {local_stamp(start)}", f"days: {', '.join(days[d] for d in sorted(days))}",
           "time: local to the machine that archived", f"cwd: {cwd or 'unknown'}", "---", "",
           f"# Session {session_id[:8]}", ""]
    for role, ts, text in turns:
        out += [f"### {role} {local_stamp(ts or start)}", "", redact(text), ""]
    return "\n".join(out)


# --------------------------------------------------------------------------
# Files
# --------------------------------------------------------------------------

def atomic_write(path, data, only_if_changed=True):
    """Write whole through a temp file and an atomic replace. Returns True if it wrote."""
    path = Path(path)
    if only_if_changed:
        try:
            if path.read_bytes() == data:
                return False
        except OSError:
            pass
    path.parent.mkdir(parents=True, exist_ok=True)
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
_STAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}")
PENDING = "?"  # a commit count not computed yet (out of time); a later run fills it


def commit_count(folder, day, deadline=None):
    """Commits in `folder` on a local calendar day. None: not a repo (or no git), so the
    count is left out. PENDING: out of time or git too slow, so a later run fills it."""
    timeout = 10
    if deadline is not None:
        timeout = min(timeout, deadline - time.time())
        if timeout <= 0:
            return PENDING
    d0 = datetime.strptime(day, "%Y-%m-%d")
    d1 = d0 + timedelta(days=1)
    try:
        r = subprocess.run(
            ["git", "-C", str(folder), "log", "--all", "--format=%H",
             f"--since={d0:%Y-%m-%d} 00:00:00", f"--until={d1:%Y-%m-%d} 00:00:00", "--", "."],
            capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return PENDING
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    return len([ln for ln in r.stdout.splitlines() if ln.strip()])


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
    return {m.group(1): m.group(1) + "T00:00:00"} if m else {}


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
    the stamp of the last such turn and the day's commit count. A count is recomputed only
    for a day this run touched, a new day, or a day whose count is still pending. Returns
    True when the note changed."""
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

    lines = []
    for day in sorted(by_day, reverse=True):
        if day in touched_days or day not in existing or existing[day] == PENDING:
            n = None
            for folder in folders:
                c = commit_count(folder, day, deadline)
                if c == PENDING:
                    n = PENDING
                    break
                if c is not None:
                    n = (n or 0) + c
        else:
            n = existing[day] if existing[day] is None or existing[day] == PENDING \
                else int(existing[day])
        if n is None:
            count = ""
        elif n == PENDING:
            count = f"{PENDING} commits | "
        else:
            count = f"{n} commit{'' if n == 1 else 's'} | "
        last = max(stamp for _f, stamp in by_day[day])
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
    return atomic_write(note, body.encode("utf-8"))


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
    """Capture every changed in-scope session. Returns a dict of counts."""
    instance = Path(instance)
    vault = instance / "vault"
    stats = {"seen": 0, "changed": 0, "archived": 0, "skipped": 0, "stopped": False}
    projects = read_projects(vault, container)
    if not projects:
        return stats
    state_path = instance / STATE_REL
    state = load_state(state_path)
    fingerprint = registry_fingerprint(projects)
    files_state = state.get("files", {}) if state.get("registry") == fingerprint else {}
    now = time.time() if now is None else now

    touched = {}  # slug -> set of days
    new_files = {}
    candidates = candidate_transcripts(config_dir, now)
    stats["seen"] = len(candidates)
    for path, mtime, size in candidates:
        key = str(path)
        if _done(files_state.get(key), mtime, size):
            new_files[key] = files_state[key]
            continue
        if deadline is not None and time.time() > deadline:
            stats["stopped"] = True
            continue  # not recorded: the next run picks it up
        stats["changed"] += 1
        try:
            cwd = transcript_cwd(path)
            hit = match_project(cwd, projects) if cwd else None
            if hit is None:
                stats["skipped"] += 1
                new_files[key] = [mtime, size, ""]
                continue
            slug, folder = hit
            if not Path(folder).is_dir():
                stats["skipped"] += 1
                new_files[key] = [mtime, size, ""]
                continue
            session_id, start, cwd, turns = read_session(path)
            if not turns:
                new_files[key] = [mtime, size, ""]
                continue
            if start is None:
                start = datetime.fromtimestamp(mtime, tz=timezone.utc)
            sessions = ensure_archive_dir(folder)
            archive = sessions / f"{local_day(start)}-claude-{session_id[:8]}.md"
            atomic_write(archive, render_archive(session_id, start, cwd, turns).encode("utf-8"))
            touched.setdefault(slug, set()).update(turn_days(turns, start))
            stats["archived"] += 1
            new_files[key] = [mtime, size, str(archive)]
        except OSError:
            continue  # unreadable now: not recorded, so the next run tries again

    # The activity notes. A project's note is rebuilt when this run touched it, when it is
    # missing although archives exist (the state cannot know a file was deleted) or when it
    # still holds a commit count that ran out of time.
    for slug, project in projects.items():
        if project.vault_dir is None:
            continue  # `no vault`: the archives are kept, nothing is written in the vault
        if slug in touched or activity_pending(project.vault_dir):
            try:
                update_activity(project.vault_dir, container, slug, project.folders,
                                touched.get(slug, set()), deadline)
            except OSError:
                # The archives are written; forget the files so a later run retries.
                for key in list(new_files):
                    new_files.pop(key, None)

    try:
        atomic_write(state_path, (json.dumps(
            {"version": STATE_VERSION, "registry": fingerprint, "files": new_files},
            indent=1, sort_keys=True) + "\n").encode("utf-8"))
    except OSError:
        pass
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
                   "instance, like scripts/front.py.")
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
          f"{stats['skipped']} outside registered projects")
    return 0


if __name__ == "__main__":
    sys.exit(main())
