#!/usr/bin/env python3
"""
Move an instance made before brainia 8.0.0 to the installed layout: the notes at the root,
the framework in .framework/, no vault/ folder.

  python3 scripts/migrate_layout.py            dry run: say what would change, write nothing
  python3 scripts/migrate_layout.py --apply    do it
  ... --root <folder>                          the instance to migrate (default: this one)
  ... --allow-dirty                            rewrite notes that have uncommitted changes

What it does:
  - moves the framework's own files and area packs to .framework/; .claude/, AGENTS.md,
    CLAUDE.md and .gitignore stay at the root;
  - lifts what vault/ holds to the root and 06-templates/ to templates/, by renaming;
  - rewrites, in your notes, vault/x paths to x and the relative links whose target or own
    place moved. URLs, fenced code, other folders called vault and ordinary prose are left
    alone, and listed when they look relevant;
  - re-points the write guard in .claude/settings*.json and keeps .gitignore covering what
    it covered;
  - lists, never edits, files outside the instance that name its vault/.

It stops before writing anything, dry run and --apply alike, when a name is used both in vault/
and at the root, when a link would change what it leads to, when a .gitignore rule cannot keep
its meaning, or when something holds a file that has to move. An interrupted run is finished by running it again:
what it set out to do is written first to .brainia-migrating-layout, and until that file is
gone the instance counts as not migrated. Nothing of yours is ever deleted.
A light folder (no BRAINIA-VERSION) keeps its vault/. Standard library only, Python 3.8+.
"""
import argparse
import bisect
import fnmatch
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout  # noqa: E402
import migrate_areas  # noqa: E402
import session_capture  # noqa: E402  (map.md is read one way only)
from fileops import (JUNK, TEMP, Stop, cause, decided_elsewhere, decode, dirty_files,  # noqa: E402
                     discard, fence, frontmatter_end, held, is_link, list_files, normalized,
                     temp_path, write_bytes)

FRAMEWORK = layout.FRAMEWORK
MARKER = layout.MARKER
VERSION = "BRAINIA-VERSION"
GUARD = "guard-vault-writes.py"
# Framework folders moved whole, so that a person's areas/ can take the name. Everything in
# them is a pack; anything that is not stops the run.
PACK_DIRS = ("areas", "fronts")
# Copied first and removed only after the settings point at the copy, so that no registered
# command ever names a file that is not there.
COPIED_DIRS = ("hooks", "scripts")
# Framework files no list names.
UNLISTED = ("TO-DO.md", ".brainia-update.local", "tmp/session-capture.json")
# What must be 8.0 or newer before moving: an older one would look for the brain elsewhere.
AWARE = (("hooks/" + GUARD, b"layout"), ("scripts/session_capture.py", b"layout"),
         ("scripts/area.py", b"layout"), ("scripts/validate-agent-surface.sh", b"layout"),
         ("brainia-update.sh", b"installed_path"), ("scripts/layout.py", b"def locate"),
         ("scripts/fileops.py", b"def write_bytes"))
# The vault's own names, for telling this brain's vault/x from another folder called vault.
STANDARD = ("me", "areas", "projects", "cross", "inbox", "map.md", "entities.md")
# A hook command naming the guard in the instance: $CLAUDE_PROJECT_DIR, the instance's own
# path, ./ or nothing, then hooks/. Either separator, as JSON spells a backslash.
_SEP = r"(?:/|\\\\)"
# Windows and macOS take any capitals for the same name.
INSENSITIVE = sys.platform in ("win32", "darwin")
MENTION = re.compile(r"(?<![\w-])vault[/\\]|(?<![\w-])06-templates(?![\w-])", re.I)
# The same, in a file that is only listed: also a path that ends at the folder.
NAMES_VAULT = re.compile(r"(?<![\w-])vault[/\\]|[/\\]vault(?![\w-])|(?<![\w-])06-templates(?![\w-])",
                         re.I)
PATHLIKE = re.compile(r"[\w.-]+(?:/[\w.-]+)+")
INSTRUCTION_NAMES = ("agents.md", "agents.override.md", "claude.md", "claude.local.md",
                     "gemini.md", ".cursorrules")
NOT_OURS_TO_WALK = ("node_modules", "venv", "dist", "build", "target", "vendor", "__pycache__")
PLAIN = re.compile(r"(?<![\w./\\~:%$@+-])(vault|06-templates)/(?=([^\s/`\"'()\[\]|,;:]*))")


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _rel(root, path):
    return path.relative_to(root).as_posix()


def _fold(name):
    return unicodedata.normalize("NFC", name).casefold()


def _is(name, expected):
    """name is expected, as this filesystem compares names."""
    return _fold(name) == expected if INSENSITIVE else name == expected


# --------------------------------------------------------------------------
# Where things go
# --------------------------------------------------------------------------

class Places:
    """Old place -> new place, both as lists of names under the instance root (a path that
    leaves the root keeps its leading ..)."""

    def __init__(self, root, framework_files):
        self.root = root
        self.files = set(framework_files)
        packs = [f"{d}/{f}" for d in PACK_DIRS if (root / d).is_dir() for f in list_files(root / d)]
        # What a written path may name that will not be there any more.
        self.gone = self.files | set(packs)

    def new(self, parts):
        if not parts or parts[0] == "..":
            return parts
        if _is(parts[0], "vault"):
            return parts[1:]
        if _is(parts[0], "06-templates"):
            return ["templates"] + parts[1:]
        if parts[0] in PACK_DIRS or "/".join(parts) in self.files:
            return [FRAMEWORK] + parts
        return parts

    def normal(self, parts):
        """parts with . and .. applied; a way back into the instance through its own name
        is the instance."""
        out = []
        for name in parts:
            if name in ("", "."):
                continue
            if name == ".." and out and out[-1] != "..":
                out.pop()
            else:
                out.append(name)
            if len(out) == 2 and out[0] == ".." and out[1] == self.root.name:
                out = []
        return out


def _relative(target, folder):
    common = 0
    while common < min(len(target), len(folder)) and target[common] == folder[common] != "..":
        common += 1
    return [".."] * (len(folder) - common) + target[common:]


class Rewriter:
    def __init__(self, places):
        self.places = places
        self.root = places.root
        vault = self.root / "vault"
        self.known = set(STANDARD) | ({p.name for p in vault.iterdir()} if vault.is_dir() else set())
        self.known |= {n[:-3] for n in self.known if n.endswith(".md")}
        spelled = re.escape(str(self.root).replace("\\", "/")).replace("/", r"[/\\]")
        self.projects = {}
        if (vault / "map.md").is_file():
            self.projects = session_capture.read_projects(vault, self.root.parent)
        self.absolute = re.compile(rf"^({spelled}[/\\])(vault[/\\]|06-templates(?=[/\\]|$))",
                                   re.I if os.name == "nt" else 0)

    def path(self, token, folder, certain=True):
        """token as it has to read once the files moved, folder being where its file is now
        (parts under the root). certain: a link, which names a file whether or not it is
        there; anything else is only rewritten as a relative path when it leads somewhere."""
        found = self.absolute.match(token)
        if found:
            moved = "" if found.group(2).lower().startswith("vault") else "templates"
            return found.group(1) + moved + token[found.end():]
        if migrate_areas.SCHEME.match(token) or token.startswith("//"):
            return token
        cut = min([i for i in (token.find("#"), token.find("?")) if i >= 0] or [len(token)])
        body, tail = token[:cut], token[cut:]
        pieces = re.split(r"([/\\])", body)
        names = pieces[::2]
        if len(names) < 2:
            return token
        if names[0] in (".", ".."):
            return self._relative_link(token, body, names, list(folder), certain) + tail \
                if body else token
        return self._literal(token, pieces, names, list(folder), tail)

    def _relative_link(self, token, body, names, folder, certain):
        old = self.places.normal(folder + names)
        here = self.places.new(folder + ["-"])[:-1]
        target = self.places.new(old)
        if self.places.normal(here + names) == target:
            return body
        if not certain and not os.path.exists(self.root.joinpath(*folder, *names)):
            return body
        out = _relative(target, here) or ["."]
        if names[0] == "." and out[0] != "..":
            out = ["."] + out
        slash = "\\" if "\\" in body and "/" not in body else "/"
        return slash.join(out) + (slash if body.endswith(("/", "\\")) else "")

    def _literal(self, token, pieces, names, folder, tail):
        start = 1 if names[0] in ("", self.root.name) else 0
        if start >= len(names) - 1 or not (_is(names[start], "vault")
                                           or _is(names[start], "06-templates")):
            return token
        rest = names[start + 1]
        if _is(names[start], "vault") and not (rest in self.known or rest[:1] in ("<", "{", "*")):
            return token
        # A folder of that name beside the citing file is that project's own.
        if len(folder) > 1 and names[0] not in ("", self.root.name) \
                and os.path.exists(self.root.joinpath(*folder, *names)):
            return token
        if _is(names[start], "06-templates"):
            pieces[start * 2] = "templates"
        else:
            del pieces[start * 2:start * 2 + 2]
        return "".join(pieces) + tail

    def line(self, line, folder, count):
        def sub(match, certain=True):
            whole, target = match.group(0), match.group("t")
            inner, wrap = target, ("", "")
            if inner.startswith("<") and inner.endswith(">") and "/" in inner[1:-1]:
                inner, wrap = inner[1:-1], ("<", ">")
            escaped = "\\" if inner.endswith("\\") and "|" in line else ""
            inner = inner[:-1] if escaped else inner
            new = wrap[0] + self.path(inner, folder, certain) + escaped + wrap[1]
            if new == target:
                return whole
            count[0] += 1
            start = match.start("t") - match.start(0)
            return whole[:start] + new + whole[start + len(target):]

        # Every pattern here stops at the next opening mark, so a long line stays linear.
        line = re.sub(r"\[\[(?P<t>[^\[\]|#\n]+)", sub, line)
        line = re.sub(r"\]\(\s*(?P<t><[^<>\n]*>|[^)\s]+)", sub, line)
        line = re.sub(r"^ {0,3}\[[^\]\n]+\]:[ \t]+(?P<t><[^>\n]*>|\S+)", sub, line)
        line = re.sub(r"`(?P<t>[^`\n]+)`",
                      lambda m: sub(m, False) if _is_path(m.group("t")) else m.group(0), line)
        if line.lstrip().startswith("|"):
            cells = line.split("|")
            for i in range(1, len(cells) - 1):
                cell = cells[i].strip(" \t")
                if cell and not any(c in cell for c in "`[]") and _is_path(cell):
                    new = self.path(cell, folder, False)
                    if new != cell:
                        count[0] += 1
                        cells[i] = cells[i].replace(cell, new, 1)
            line = "|".join(cells)
        return line

    def plain(self, line, count):
        """vault/<something of this vault> and 06-templates/ written in prose."""
        hits = [m for m in PLAIN.finditer(line)
                if m.group(1) == "06-templates" or m.group(2).rstrip(".") in self.known]
        if not hits:
            return line
        skip = decided_elsewhere(line)
        starts = [a for a, _ in skip]
        out, end = [], 0
        for m in hits:
            i = bisect.bisect_right(starts, m.start()) - 1
            if i >= 0 and m.start() < skip[i][1]:
                continue
            out += [line[end:m.start()], "" if m.group(1) == "vault" else "templates/"]
            end = m.end()
            count[0] += 1
        return "".join(out) + line[end:]

    def foreign(self, line, folder):
        """True when a vault/ written in this line may be another project's own: the line
        speaks of a repository or names a folder beside the instance, or the project this
        note belongs to has a vault/ of its own."""
        if re.search(r"\brepo(?:s|sitory|sitories|sitorio)?\b", line, re.I):
            return True
        for name in re.findall(r"(?<![\w./\\-])([\w-][\w.-]*)/[\w.-]", line):
            if name != self.root.name and name not in self.known and name != "06-templates" \
                    and not (self.root / name).exists() and (self.root.parent / name).is_dir():
                return True
        if folder[:2] == ["vault", "projects"] and len(folder) > 2:
            project = self.projects.get(folder[2])
            return bool(project) and any((Path(f) / "vault").is_dir() for f in project.folders)
        return False

    def text(self, text, folder):
        """(new text, number of changes, lines that still name the old folders)."""
        lines = text.splitlines(keepends=True)
        count, mentions, out = [0], [], []
        end = frontmatter_end(lines)
        opened = None  # (the run that opened a fenced block, its blockquote depth)
        blank, listed, indented = True, False, False

        def value(match):
            token = match.group(0)
            if "/" not in token and "\\" not in token:
                return token
            new = self.path(token, folder, False)
            if new != token:
                count[0] += 1
            return new

        for number, line in enumerate(lines):
            if 0 < number < end:
                if "/" in line or "\\" in line:
                    # Each path is rewritten once: taking a ../ off twice is damage.
                    parts = re.split(r"(\[\[[^\[\]\n]*\]\]|\]\([^)\n]*\))", line)
                    line = "".join(self.line(part, folder, count) if i % 2 else
                                   re.sub(r"""[^\s\[\]{}(),'"`|]+""", value, part)
                                   for i, part in enumerate(parts))
            else:
                depth, mark, rest = fence(line)
                if opened and depth < opened[1]:
                    opened = None  # the blockquote holding the block ended
                if opened:
                    if mark and depth == opened[1] and mark.startswith(opened[0]) and not rest.strip():
                        opened = None
                elif mark and not (mark[0] == "`" and "`" in rest):
                    opened = (mark, depth)
                elif not line.strip():
                    blank = True
                else:
                    # Four spaces after a blank line, outside a list, is a block of code.
                    wide = len(line.expandtabs(4)) - len(line.expandtabs(4).lstrip(" "))
                    indented = wide >= 4 and not listed and (blank or indented)
                    if not indented:
                        if re.match(r"\s*(?:[-*+]|\d{1,9}[.)])\s", line):
                            listed = True
                        elif not wide and blank:
                            listed = False
                        if "/" in line or "\\" in line:
                            line = self.line(line, folder, count)
                            if not self.foreign(line, folder):
                                line = self.plain(line, count)
                    blank = False
            if MENTION.search(line) or self.names_a_moved_file(line, folder):
                mentions.append((number + 1, line.strip()[:120]))
            out.append(line)
        return "".join(out), count[0], mentions

    def names_a_moved_file(self, line, folder):
        """True for a path, as written, of a framework file that will not be there."""
        for token in PATHLIKE.findall(line):
            token = token[2:] if token.startswith("./") else token.rstrip(".")
            if token in self.places.gone and not os.path.exists(
                    self.root.joinpath(*[p for p in folder if p != "vault"], token)):
                return True
        return False

    def file(self, path):
        """(new bytes, changes, mentions) for a note, or None when it cannot be decoded."""
        read = decode(path.read_bytes())
        if read is None:
            return None
        text, encoding, bom = read
        folder = list(path.relative_to(self.root).parts[:-1])
        new, count, mentions = self.text(text, folder)
        return (bom + new.encode(encoding) if new != text else path.read_bytes()), count, mentions


def _is_path(text):
    """A code span or table cell that is one path, not a command or a sentence."""
    return bool(re.match(r"^(\.{1,2}[/\\]|[/\\]?([\w.<>{}*%-]+[/\\])?(vault|06-templates)[/\\])", text)
                or re.match(r"^[A-Za-z]:[/\\]|^/", text) and ("vault" in text or "06-templates" in text))


# --------------------------------------------------------------------------
# Settings and .gitignore
# --------------------------------------------------------------------------

def _guard_pattern(root):
    spelled = re.escape(root.as_posix()).replace("/", _SEP)
    prefix = rf"(?:\$\{{?CLAUDE_PROJECT_DIR\}}?{_SEP}|{spelled}{_SEP}|\.{_SEP}|(?<![\w./\\$}}-]))"
    return re.compile(rf"({prefix})hooks({_SEP}){re.escape(GUARD)}", re.I if os.name == "nt" else 0)


def _commands(data):
    """Every hook command in a settings object."""
    hooks = data.get("hooks") if isinstance(data, dict) else None
    for blocks in (hooks.values() if isinstance(hooks, dict) else ()):
        for block in blocks if isinstance(blocks, list) else ():
            for handler in (block.get("hooks") or []) if isinstance(block, dict) else ():
                if isinstance(handler, dict) and isinstance(handler.get("command"), str):
                    yield handler["command"]


def repointed(root, path):
    """The bytes of a settings file with the guard's path moved to .framework/, everything
    else byte for byte; None when it names no guard."""
    raw = path.read_bytes()
    if GUARD.encode() not in raw:
        return None
    pattern = _guard_pattern(root)
    move = lambda m: f"{m.group(1)}{FRAMEWORK}{m.group(2)}hooks{m.group(2)}{GUARD}"
    try:
        text = raw.decode("utf-8")
        before = json.loads(text.lstrip("\ufeff"))
        new = pattern.sub(move, text)
        after = json.loads(new.lstrip("\ufeff"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise Stop(f"{_rel(root, path)} names the write guard and cannot be read ({exc}); "
                   "fix it, then run this again")
    moved = f"{FRAMEWORK}/hooks/{GUARD}"
    for command in _commands(after):
        rest = command.replace("\\", "/")
        if GUARD in rest and rest.count(moved) != rest.count(GUARD):
            raise Stop(f"{_rel(root, path)} runs the write guard in a way this cannot re-point: "
                       f"{command}\nPoint it at $CLAUDE_PROJECT_DIR/{moved} once that exists, "
                       "or remove the entry, then run this again. Nothing was moved")
    if len(list(_commands(before))) != len(list(_commands(after))):
        raise Stop(f"{_rel(root, path)} would not survive the edit; change its guard path by hand")
    return new.encode("utf-8")


def _outside_guard_users(root):
    """Settings files this cannot edit that run the guard by this instance's path."""
    config = os.environ.get("CLAUDE_CONFIG_DIR")
    config = Path(config).expanduser() if config else Path.home() / ".claude"
    wanted = f"{root.as_posix()}/hooks/{GUARD}".casefold()
    found = []
    for folder in (config, root.parent / ".claude"):
        for name in ("settings.json", "settings.local.json"):
            try:
                text = (folder / name).read_text(encoding="utf-8-sig", errors="replace")
            except OSError:
                continue
            if wanted in re.sub(r"[\\/]+", "/", text).casefold():
                found.append(str(folder / name))
    return found


def _matches(name, segment):
    return fnmatch.fnmatchcase(_fold(name), _fold(segment)) if INSENSITIVE \
        else fnmatch.fnmatchcase(name, segment)


def _parts(pattern):
    """(negation, segments without leading **/, whether a slash ties it to its folder)."""
    negated = "!" if pattern.startswith("!") else ""
    body = pattern[len(negated):]
    anchored = "/" in body.rstrip("/")
    segments = body.lstrip("/").split("/")
    while len(segments) > 1 and segments[0] == "**":
        segments = segments[1:]
    return negated, segments, anchored


def _translated(pattern):
    """The line a .gitignore rule needs for the new places, beside the one there is, or None."""
    negated, segments, anchored = _parts(pattern)
    first, rest = segments[0], "/".join(segments[1:])
    if first == "vault" and rest in ("", "*", "**"):
        if negated:
            return None
        raise Stop(f".gitignore ignores the whole vault ({pattern}), and after the move no one "
                   "line can say that. Decide what git should ignore, change that line, then "
                   "run this again. Nothing was moved")
    if not anchored:
        slash = "/" if pattern.endswith("/") else ""
        return f"{negated}/templates{slash}" if first == "06-templates" else None
    if len(segments) == 1 or segments[1:] == [""] and first != "06-templates":
        return None  # a name at any depth: it means the same where it goes
    for old, new in (("vault", ""), ("06-templates", "templates/")):
        if _matches(old, first):
            return f"{negated}/{new}{rest}" if new or rest else None
    if not pattern.lstrip("!/").startswith("**/") \
            and first in PACK_DIRS + COPIED_DIRS + ("docs", "global-hooks", "tmp"):
        return f"{negated}/{FRAMEWORK}/{'/'.join(segments)}"
    return None


def _localized(pattern, above):
    """A rule of a folder above the instance, as the instance would write it; None when it
    cannot reach inside."""
    negated, segments, anchored = _parts(pattern)
    if not anchored or pattern.lstrip("!").startswith("**/"):
        return pattern
    for name in above:
        if not segments or not _matches(name, segments[0]):
            return None
        segments = segments[1:]
    return f"{negated}/{'/'.join(segments)}" if segments and segments != [""] else None


def _sample(segments):
    text = "/".join(segments)
    text = re.sub(r"\[[!^]?(.)[^\]]*\]", r"\1", text)
    text = text.replace("**", "zz").replace("*", "zz").replace("?", "z")
    text = re.sub(r"\\(.)", r"\1", text)
    return text + "zz" if text.endswith("/") else text


def _probes(pattern):
    """Files under vault/ or 06-templates/ that are not there, to ask git what it would do
    with one."""
    _, segments, anchored = _parts(pattern)
    if not anchored:
        tail = _sample(segments)
        return [f"vault/{tail}", f"vault/zz/{tail}", f"06-templates/{tail}"]
    for old in ("vault", "06-templates"):
        if len(segments) > 1 and _matches(old, segments[0]):
            return [f"{old}/{_sample(segments[1:])}"]
    return []


def _rules(data):
    lines = (l.rstrip("\r ") for l in data.decode("utf-8-sig", "replace").split("\n"))
    return [l for l in lines if l and not l.startswith("#")]


def ignore_additions(raw, more=(), literal=()):
    """.gitignore as it has to read for the new layout. Order is part of what a rule means,
    so each rule's translation goes right after it, never at the end. more: rules of the
    folders above, which the file's own rules override, so theirs go first. literal: names to
    ignore one by one. Doing it twice changes nothing."""
    eol = b"\r\n" if b"\r\n" in raw else b"\n"
    bom = b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b""
    lines = raw[len(bom):].split(b"\n")
    ended = lines[-1] == b""
    lines = [l.rstrip(b"\r") for l in (lines[:-1] if ended else lines)]
    have = {l.rstrip(b" ") for l in lines}

    def encoded(line):
        return line.encode("utf-8", "surrogateescape")

    out = [t for t in map(encoded, filter(None, map(_translated, more))) if t not in have]
    for i, line in enumerate(lines):
        out.append(line)
        rule = line.rstrip(b" ").decode("utf-8", "surrogateescape")
        wanted = _translated(rule) if rule and not rule.startswith("#") else None
        if wanted and encoded(wanted) not in lines[i + 1:i + 2]:
            out.append(encoded(wanted))
    tail = [f"/{FRAMEWORK}/areas/.activated.json", f"/{MARKER}", *literal]
    out += [t for t in map(encoded, tail) if t not in out]
    if out == lines:
        return raw
    return bom + eol.join(out) + eol


def _private_additions(raw, more=()):
    """.git/info/exclude the same way. more: translations of the rules of the whole machine,
    which this file's own override."""
    eol = b"\r\n" if b"\r\n" in raw else b"\n"
    ended = raw.endswith(b"\n")
    lines = [l.rstrip(b"\r") for l in (raw[:-1] if ended else raw).split(b"\n")] if raw else []
    out = [t.encode("utf-8", "surrogateescape") for t in more[0]] if more else []
    out = [t for t in out if t not in lines]
    prefix = more[1] if more else ""
    for i, line in enumerate(lines):
        out.append(line)
        rule = line.rstrip(b" ").decode("utf-8", "surrogateescape")
        local = _localized(rule, prefix) if rule and not rule.startswith("#") else None
        wanted = _translated(local) if local else None
        if wanted:
            wanted = _from_top(wanted, prefix).encode("utf-8", "surrogateescape")
            if wanted not in lines[i + 1:i + 2]:
                out.append(wanted)
    return raw if out == lines else eol.join(out) + eol


def _from_top(rule, segments):
    """A rule written for the instance, as the repository's own lists have to spell it."""
    negated = "!" if rule.startswith("!") else ""
    body = rule[len(negated):]
    if not segments or "/" not in body.rstrip("/"):
        return rule
    return f"{negated}/{'/'.join(segments)}/{body.lstrip('/')}"


def _in_git(root):
    return any((folder / ".git").exists() for folder in (root, *root.parents))


def _read(path):
    try:
        return path.read_bytes()
    except OSError:
        return b""


def _mirror_ignores(files, exclude, everyone, ignorecase, names):
    """Which of names git would ignore in a repository holding only these ignore files."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        top = Path(tmp) / "r"
        top.mkdir()
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        subprocess.run(["git", "init", "-q", "."], cwd=top, env=env, capture_output=True, check=True)
        for rel, data in files.items():
            (top / rel).parent.mkdir(parents=True, exist_ok=True)
            (top / rel).write_bytes(data)
        (top / ".git" / "info").mkdir(exist_ok=True)
        (top / ".git" / "info" / "exclude").write_bytes(exclude)
        other = Path(tmp) / "everyone"
        other.write_bytes(everyone)
        r = subprocess.run(
            ["git", "-c", f"core.excludesFile={other.as_posix()}", "-c", f"core.ignorecase={ignorecase}",
             "check-ignore", "--no-index", "-z", "--stdin"], cwd=top, env=env, capture_output=True,
            input="\0".join(names).encode("utf-8", "surrogateescape"))
        if r.returncode not in (0, 1):
            raise Stop(f"git check-ignore failed: {r.stderr.decode('utf-8', 'replace').strip()}")
        return set(r.stdout.decode("utf-8", "surrogateescape").split("\0"))


def _ignore_plan(root, places):
    """What to do to .gitignore and .git/info/exclude so that every rule keeps meaning what it
    means, for the files that are there and for later ones. Git is asked, in two bare copies
    of the rules: as they are, and as they will be. Stop when they disagree."""
    raw = _read(root / ".gitignore")
    if not _in_git(root):
        return {"ignore": [], "literal": [], "exclude": []}

    def ask(*args):
        r = subprocess.run(["git", *args], cwd=root, capture_output=True)
        return r.stdout.decode("utf-8", "surrogateescape").strip()

    top = Path(ask("rev-parse", "--show-toplevel") or root)
    prefix = ask("rev-parse", "--show-prefix")
    segments = [s for s in prefix.split("/") if s]
    ignorecase = ask("config", "--bool", "core.ignorecase") or "false"
    exclude = _read(Path(root) / ask("rev-parse", "--git-path", "info/exclude"))
    configured = ask("config", "--path", "core.excludesFile")
    home = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    everyone = _read(Path(configured).expanduser() if configured else home / "git" / "ignore")

    # A rule of a folder above, rewritten for here; the private lists stay private.
    above, parents, patterns = [], {}, list(_rules(raw))
    for depth in range(len(segments)):
        folder = "/".join(segments[:depth])
        data = _read(top / folder / ".gitignore")
        if data:
            parents[f"{folder}/.gitignore" if folder else ".gitignore"] = data
            above += filter(None, (_localized(l, segments[depth:]) for l in _rules(data)))
    mine = list(filter(None, (_localized(l, segments) for l in _rules(exclude))))
    machine = list(filter(None, (_localized(l, segments) for l in _rules(everyone))))
    patterns += above + mine + machine
    hidden = [_from_top(t, segments) for t in map(_translated, machine) if t]

    present = _all_files(root)
    probes = _new_files(root, patterns)
    names = sorted(set(present) | set(probes))
    moved = {n: "/".join(places.new(n.split("/"))) for n in names}

    nested = {f: _read(root / f) for f in present
              if f.split("/")[-1] == ".gitignore" and f != ".gitignore"}
    before = dict(parents)
    before.update({prefix + f: d for f, d in nested.items()})
    before[prefix + ".gitignore"] = raw
    old = _mirror_ignores(before, exclude, everyone, ignorecase, [prefix + n for n in names])

    def now(literal):
        after = dict(parents)
        after.update({prefix + "/".join(places.new(f.split("/"))): d for f, d in nested.items()})
        after[prefix + ".gitignore"] = ignore_additions(raw, above, literal)
        return _mirror_ignores(after, _private_additions(exclude, (hidden, segments)), everyone,
                               ignorecase, [prefix + moved[n] for n in names])

    new = now([])
    literal = [_literal_line(moved[n]) for n in present
               if prefix + n in old and prefix + moved[n] not in new]
    if literal:
        new = now(literal)
    wrong = []
    for name in names:
        was, will = prefix + name in old, prefix + moved[name] in new
        probe = name not in present
        # A new note must get the same answer; of other new files, none may come into view.
        both = not probe or name.endswith(".md") or probes[name].startswith("!")
        if was and not will:
            wrong.append(f"{probes.get(name, name)}: {name} is ignored today and {moved[name]} would not be")
        elif will and not was and name not in places.gone and both:
            wrong.append(f"{probes.get(name, name)}: {name} is not ignored today and {moved[name]} would be")
    if wrong:
        raise Stop("some .gitignore rules cannot keep their meaning after the move: "
                   + "; ".join(wrong[:10]) + ". Change those rules so they say it for both "
                   "places, then run this again. Nothing was written")
    return {"ignore": above, "literal": literal, "exclude": hidden}


def _new_files(root, patterns):
    """{file under vault/ or 06-templates/ that is not there: the rule it stands for}: a name
    for each rule, in each folder there is or a rule names, since a later rule may take back
    what an earlier one said about a folder."""
    folders = {"vault/", "vault/zz/", "06-templates/"}
    for tree in ("vault", "06-templates"):
        for base, dirs, _ in os.walk(root / tree):
            dirs[:] = [d for d in dirs if d not in (".git", "node_modules")
                       and not is_link(Path(base) / d)]
            folders |= {f"{_rel(root, Path(base) / d)}/" for d in dirs}
    tails = {"zz-new-note.md": "a new note"}
    probes = {}
    for pattern in patterns:
        _, segments, anchored = _parts(pattern)
        parts = [p for p in segments if p]
        for probe in _probes(pattern):
            probes.setdefault(probe, pattern)
            folders.add(probe.rpartition("/")[0] + "/")
        if not parts:
            continue
        tail = _sample(parts[-1:]) + ("/zz-new-note.md" if pattern.endswith("/") else "")
        tails.setdefault(tail, pattern)
    for folder in sorted(folders):
        for tail, pattern in tails.items():
            probes.setdefault(folder + tail, pattern)
    return probes


def _literal_line(name):
    return "/" + re.sub(r"([*?\[\]\\]| $)", r"\\\1", name)


# --------------------------------------------------------------------------
# Planning
# --------------------------------------------------------------------------

def _listed(root, name):
    text = (root / "brainia-update.sh").read_text(encoding="utf-8")
    block = re.search(rf"^{name}=\((.*?)^\)", text, re.M | re.S)
    return [p for e in re.findall(r'"([^"]+)"', block.group(1) if block else "") for p in e.split()]


def _framework_files(root):
    """Which files of this instance are the framework's own, outside the pack folders:
    listed by its updater, their backups, and the few no list names. A person's own file
    in docs/ or scripts/ is not among them, one that differs only in capitals included."""
    listed = [p for p in _listed(root, "FRAMEWORK_FILES") + _listed(root, "RETIRED_FILES")
              if layout.installed_path(p).startswith(FRAMEWORK + "/")]
    if len(listed) < 10:
        raise Stop("brainia-update.sh here has no readable file list; run "
                   "`bash brainia-update.sh --force`, then this again")
    found = []
    for rel in sorted(set(listed + list(UNLISTED))):
        if rel.split("/")[0] in PACK_DIRS:
            continue
        path = root / rel
        if (path.is_file() or is_link(path)) and layout.exact(root, rel):
            found.append(rel)
        if path.parent.is_dir() and not is_link(path.parent):
            found += [_rel(root, b) for b in sorted(path.parent.iterdir())
                      if b.name.startswith(path.name + ".backup-") and b.is_file()]
    # The updater's copies of the root files are the framework's, though the files stay.
    found += [b.name for b in sorted(root.iterdir()) if b.is_file()
              and b.name.startswith(tuple(f"{n}.backup-" for n in layout.ROOT_FILES))]
    return found


def _is_pack(path):
    """An area pack, not a note that happens to sit beside the packs."""
    name = path.name
    if not name.endswith(".md"):
        return False
    if name.startswith("_") or name in migrate_areas.SHIPPED_PACKS:
        return True
    try:
        head = path.read_bytes()[:4000]
    except OSError:
        return False
    return re.search(rb"(?m)^(area_id|front_id)[ \t]*:", head) is not None


def _strays(folder):
    """What in a pack folder is not a pack."""
    stray = []
    for f in list_files(folder):
        parts = f.split("/")
        name = parts[-1]
        if len(parts) == 1 and (_is_pack(folder / f) or name == ".activated.json") \
                or name in JUNK or ".backup-" in name or "__pycache__" in parts \
                or len(parts) > 3 and parts[1] in ("skills", "profiles") \
                or len(parts) == 3 and parts[1] in ("skills", "profiles"):
            continue
        stray.append(f)
    return stray


def _real(path):
    return os.path.normcase(os.path.realpath(path))


def _links(root):
    """Every link and junction of the instance, without entering any."""
    for base, dirs, files in os.walk(root):
        links = [d for d in dirs if is_link(Path(base) / d)]
        dirs[:] = [d for d in dirs if d not in links and d not in (".git", "node_modules")]
        for name in links + files:
            path = Path(base) / name
            if name in links or is_link(path):
                yield path


def _check_links(root, places):
    """Stop when moving a link, or what it leads to, would change where it leads."""
    real_root = _real(root)
    for link in _links(root):
        try:
            written = os.readlink(link)
        except OSError as exc:
            raise Stop(f"{_rel(root, link)} is a link that cannot be read ({exc})")
        written = written[4:] if written.startswith("\\\\?\\") else written
        target = _real(link)
        old = os.path.relpath(target, real_root).split(os.sep) \
            if os.path.splitdrive(target)[0] == os.path.splitdrive(real_root)[0] else None
        new = places.new(old) if old else old
        if os.path.isabs(written):
            broken = new != old
        else:
            want = os.path.join(real_root, *new) if old else target
            here = places.new(_rel(root, link).split("/"))[:-1]
            got = os.path.join(real_root, *here, written)
            broken = os.path.normcase(os.path.normpath(got)) != \
                os.path.normcase(os.path.normpath(want))
        # A framework folder keeps its path in the eyes of places and is emptied all the same.
        if old and new == old and os.path.isdir(target):
            inside = os.path.normcase("/".join(old) + "/")
            broken = broken or any(os.path.normcase(f).startswith(inside) for f in places.gone)
        if broken:
            raise Stop(f"{_rel(root, link)} is a link to {written} and would lead elsewhere "
                       "once moved. Replace or remove it, then run this again. Nothing was "
                       "written")


def _difference(one, other, names):
    """How two folders of one name differ, in a few words."""
    mine, theirs = set(list_files(one)), set(list_files(other))
    parts = []
    for title, found in ((f"only in {names[0]}", mine - theirs), (f"only in {names[1]}", theirs - mine),
                         ("different in both", {f for f in mine & theirs
                                                if (one / f).is_file() and (other / f).is_file()
                                                and (one / f).read_bytes() != (other / f).read_bytes()})):
        if found:
            parts.append(f"{title}: {', '.join(sorted(found)[:5])}"
                         + (f" and {len(found) - 5} more" if len(found) > 5 else ""))
    return "; ".join(parts) or "they hold the same files"


def _empty_folder_in_the_way(source, entry):
    """A folder the framework leaves behind in entry where source brings a file."""
    for base, dirs, _ in os.walk(entry):
        for name in dirs:
            there = source / (Path(base) / name).relative_to(entry)
            if os.path.lexists(there) and (is_link(there) or not there.is_dir()):
                return True
    return False


def _check_held(root, paths):
    """Stop when something that has to move or be replaced cannot be."""
    stuck = []
    for path in paths:
        if not os.path.lexists(path):
            continue
        items = [path]
        if path.is_dir() and not is_link(path):
            for base, dirs, files in os.walk(path):
                items += [Path(base) / n for n in dirs + files]
        for item in items:
            why = held(item)
            if why:
                stuck.append(f"{_rel(root, item)} ({why})")
    if stuck:
        raise Stop("these cannot be moved now: " + "; ".join(stuck[:10])
                   + (f" and {len(stuck) - 10} more" if len(stuck) > 10 else "")
                   + ". Close what holds them (an editor, a viewer, a terminal inside one of "
                   "these folders, a sync client) or fix the permissions, then run this again. "
                   "Nothing was written")


def _all_files(root):
    """Every file and link of the instance, as paths under it, git's and tools' aside."""
    found = []
    for base, dirs, files in os.walk(root):
        links = [d for d in dirs if is_link(Path(base) / d)]
        dirs[:] = [d for d in dirs if d not in links and d not in (".git", "node_modules", "__pycache__")]
        found += [(Path(base) / n).relative_to(root).as_posix() for n in files + links
                  if not n.endswith(TEMP)]
    return sorted(found)


def _other_mentions(root, places, rewriter, notes):
    """Lines naming the old places in the files of the instance this does not rewrite."""
    found = []
    ours = places.gone | set(layout.ROOT_FILES) | {MARKER}
    ours |= {p for p in _listed(root, "FRAMEWORK_FILES") if p.startswith(".claude/")}
    for rel in _all_files(root):
        path = root / rel
        if rel in ours or path in notes or rel.startswith(FRAMEWORK + "/") or ".backup-" in rel \
                or is_link(path) or not path.is_file() or path.stat().st_size > 1000000:
            continue
        read = decode(path.read_bytes())
        if read is None or "\0" in read[0]:
            continue
        folder = rel.split("/")[:-1]
        found += [f"{rel}:{n}: {line.strip()[:120]}" for n, line in enumerate(read[0].splitlines(), 1)
                  if NAMES_VAULT.search(line) or rewriter.names_a_moved_file(line, folder)]
    return found


def _tracked(root, places):
    """The files git tracks that are about to move, as pairs of old and new path."""
    if not _in_git(root):
        return []
    r = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True)
    if r.returncode:
        raise Stop(f"cannot ask git what it tracks: {r.stderr.decode('utf-8', 'replace').strip()}")
    pairs = []
    for old in r.stdout.decode("utf-8", "surrogateescape").split("\0"):
        new = "/".join(places.new(old.split("/")))
        if old and new != old:
            pairs.append([old, new])
    return pairs


def _hidden_from_git(root, pairs):
    """Those pairs whose new path an ignore rule matches: git add would pass them by."""
    names = [new for _, new in pairs]
    if not names:
        return []
    r = subprocess.run(["git", "check-ignore", "--no-index", "-z", "--stdin"], cwd=root,
                       capture_output=True,
                       input="\0".join(names).encode("utf-8", "surrogateescape"))
    if r.returncode not in (0, 1):
        raise Stop(f"git check-ignore failed: {r.stderr.decode('utf-8', 'replace').strip()}")
    ignored = set(r.stdout.decode("utf-8", "surrogateescape").split("\0"))
    return [p for p in pairs if p[1] in ignored]


def _keep_tracked(root, journal, report):
    """What git tracked stays tracked: the files a rule ignores are staged at their new place,
    or the commit that follows would only delete them."""
    pairs = [p for p in _hidden_from_git(root, journal["tracked"]) if os.path.lexists(root / p[1])]
    for option, side in (("--add", 1), ("--remove", 0)):
        if not pairs:
            return
        data = "".join(p[side] + "\0" for p in pairs).encode("utf-8", "surrogateescape")
        r = subprocess.run(["git", "update-index", option, "-z", "--stdin"], cwd=root,
                           input=data, capture_output=True)
        if r.returncode:
            raise Stop("git could not stage the files an ignore rule matches "
                       f"({r.stderr.decode('utf-8', 'replace').strip()})")
    report += [f"{new}: tracked though an ignore rule matches it, so it is staged here; "
               "commit what is staged" for _, new in pairs]


def plan(root):
    """What a run will do, as the journal it writes before doing it."""
    for tree in ("vault", "06-templates", FRAMEWORK, "docs", "global-hooks", "tmp",
                 ".claude-plugin") + PACK_DIRS + COPIED_DIRS:
        if is_link(root / tree):
            raise Stop(f"{tree}/ is a link: moving what it holds would reach outside this "
                       "folder. Replace it with the real folder, then run this again. Nothing "
                       "was written")
        if (root / tree).exists() and not (root / tree).is_dir():
            raise Stop(f"{tree} is a file where a folder was expected. Nothing was written")
    vault = root / "vault"
    if not vault.is_dir():
        raise Stop(f"{vault} is not a folder. Nothing was written")
    for child in sorted(vault.iterdir()):
        if _fold(child.name) == "06-templates":
            inside = list_files(child) if child.is_dir() else []
            differ = [f for f in inside if (root / "06-templates" / f).is_file()
                      and (child / f).read_bytes() != (root / "06-templates" / f).read_bytes()]
            raise Stop(f"vault/{child.name}/ is a second templates folder beside 06-templates/ "
                       f"(it holds {', '.join(inside[:8]) or 'nothing'}"
                       + (f"; these differ from the ones in 06-templates/: {', '.join(differ[:8])}"
                          if differ else "")
                       + "). Move what you want to keep into 06-templates/, then run this again. "
                       "Nothing was written")
    for name in (".git", FRAMEWORK, MARKER):
        if any(_fold(p.name) == _fold(name) for p in vault.iterdir()):
            raise Stop(f"vault/{name} exists: {'vault/ is a git repository of its own' if name == '.git' else 'that name is taken'}. "
                       "Move it out of the way, then run this again. Nothing was written")

    unlike = [n for n, _ in AWARE if not layout.exact(root, n)]
    if unlike:
        raise Stop(f"{', '.join(unlike)} is spelled with other capitals than brainia ships; rename "
                   "it, then run this again. Nothing was written")
    files = _framework_files(root)
    packs = [d for d in PACK_DIRS if (root / d).is_dir() and layout.exact(root, d)]
    for folder in packs:
        stray = _strays(root / folder)
        if stray:
            raise Stop(f"{folder}/ holds more than area packs ({', '.join(stray[:5])}): the "
                       f"framework's {folder}/ moves to {FRAMEWORK}/ and these look like notes. "
                       "Move them into vault/, then run this again. Nothing was written")
    places = Places(root, files)
    outside = _outside_guard_users(root)
    keep = [f"hooks/{GUARD}"] if outside else []
    copied = [f for f in files if f.split("/")[0] in COPIED_DIRS]
    last = [VERSION]
    framework_moves = [(d, f"{FRAMEWORK}/{d}") for d in packs]
    framework_moves += [(f, f"{FRAMEWORK}/{f}") for f in files
                        if f.split("/")[0] not in COPIED_DIRS and f not in last]
    for source, destination in framework_moves + [(f, f"{FRAMEWORK}/{f}") for f in copied + last]:
        target = root / destination
        if os.path.lexists(target) and not (source in copied and target.is_file()
                                            and target.read_bytes() == (root / source).read_bytes()):
            raise Stop(f"{destination} already exists and {source} has to go there. Move one "
                       "of the two aside, then run this again. Nothing was written")
        for above in target.relative_to(root).parents:
            if os.path.lexists(root / above) and not (root / above).is_dir():
                raise Stop(f"{above.as_posix()} is a file where a folder has to be. Nothing was "
                           "written")

    # What stays at the root once the framework left: a name the vault needs must be free.
    leaving = set(files) - set(keep)
    lifted = [(f"vault/{p.name}", p.name) for p in sorted(vault.iterdir())]
    if (root / "06-templates").is_dir():
        lifted.append(("06-templates", "templates"))
    taken = {}
    for entry in root.iterdir():
        taken.setdefault(_fold(entry.name), []).append(entry)
    needed = {}
    clashes = []
    for source, name in lifted:
        if _fold(name) in needed:
            clashes.append(f"{needed[_fold(name)]} and {source} would both be {name}")
        needed[_fold(name)] = source
        for entry in taken.get(_fold(name), []):
            if entry.name in packs or entry.name == "06-templates":
                continue
            if Path(source).name in JUNK:
                continue
            # A framework file of that name leaves before anything is lifted (README.md).
            if entry.name in leaving - {VERSION} and not entry.is_dir():
                continue
            if entry.is_dir() and not is_link(entry) and (root / source).is_dir() and all(
                    f"{entry.name}/{f}" in leaving or "__pycache__/" in f or f.endswith(".pyc")
                    or f.split("/")[-1] in JUNK for f in list_files(entry)) \
                    and not _empty_folder_in_the_way(root / source, entry):
                continue
            how = ""
            if entry.is_dir() and (root / source).is_dir() and not is_link(entry) \
                    and not is_link(root / source):
                how = f" ({_difference(root / source, entry, (source, entry.name))})"
            clashes.append(f"{source} and {entry.name} at the root{how}")
    if clashes:
        raise Stop("these names are used twice: " + "; ".join(clashes) + ". Rename or merge "
                   "one of each pair, then run this again. Nothing was written")
    _check_links(root, places)

    if is_link(root / ".gitignore"):
        raise Stop(".gitignore is a link; replace it with the real file, then run this again")
    ignores = _ignore_plan(root, places)  # may Stop
    settings = [f".claude/{n}" for n in ("settings.json", "settings.local.json")
                if (root / ".claude" / n).is_file() and repointed(root, root / ".claude" / n)]
    if settings and is_link(root / ".claude"):
        raise Stop(".claude/ is a link; re-point its guard by hand. Nothing was written")

    rewriter = Rewriter(places)
    rewrites, mentions, notes = {}, [], []
    for name in ("settings.json", "settings.local.json"):
        path = root / ".claude" / name
        if path.is_file() and re.search(rb"(?<![\w-])scripts[/\\]", path.read_bytes()):
            notes.append(f".claude/{name}: something there still names scripts/, which is now "
                         f"{FRAMEWORK}/scripts/; only the write guard is re-pointed")
    mine = set(_notes(root, files))
    for path in sorted(mine):
        result = rewriter.file(path)
        if result is None:
            notes.append(f"{_rel(root, path)}: not UTF-8 or UTF-16 text, left as it is")
            continue
        data, count, found = result
        if count:
            rewrites[_rel(root, path)] = [_sha(path.read_bytes()), _sha(data), count]
        mentions += [f"{_rel(root, path)}:{n}: {line}" for n, line in found]
    mentions += _other_mentions(root, places, rewriter, mine)

    for entry in sorted(root.iterdir()):
        name = entry.name
        if name.startswith(".") or name in layout.ROOT_FILES or name in packs \
                or name in ("vault", "06-templates", VERSION, "tmp") or name in leaving:
            continue
        inside = list_files(entry) if entry.is_dir() and not is_link(entry) else [""]
        own = [f for f in inside if f"{name}/{f}".rstrip("/") not in leaving
               and "__pycache__" not in f]
        if own:
            notes.append(f"{name}{'/' if entry.is_dir() else ''}: not the framework's, stays "
                         f"where it is" + (f" ({', '.join(own[:3])})" if own[0] else ""))
    if outside:
        notes.append(f"{', '.join(outside)} runs hooks/{GUARD} by its full path, so that file "
                     f"is kept. Point it at {root.as_posix()}/{FRAMEWORK}/hooks/{GUARD}, then "
                     "delete it")
    _check_held(root, [vault, root / "06-templates", root / VERSION, root / ".gitignore"]
                + [root / s for s, _ in framework_moves] + [root / f for f in copied + settings]
                + [root / f for f in rewrites])
    return {"version": 2, "phase": "framework", "copies": copied, "keep": keep,
            "settings": settings, "rewrites": rewrites, "framework": framework_moves,
            "lift": lifted, "files": files, **ignores, "tracked": _tracked(root, places),
            "notes": notes, "mentions": mentions}


def _notes(root, files):
    """The person's files whose paths this may rewrite."""
    found = []
    ours = set(_listed(root, "FRAMEWORK_FILES")) | set(_listed(root, "RETIRED_FILES"))
    for tree in ("vault", "06-templates", ".claude/skills", ".claude/agents") + PACK_DIRS:
        folder = root / tree
        if not folder.is_dir():
            continue
        for f in list_files(folder):
            path = folder / f
            if not f.lower().endswith(".md") or is_link(path) or not path.is_file():
                continue
            # A shipped file is left as released. A shipped pack that still writes into vault/
            # is not that release: a person's edit that an update kept.
            if f"{tree}/{f}" not in ours or tree in PACK_DIRS \
                    and re.search(rb"(?m)^writes_to[ \t]*:.*vault/", path.read_bytes()[:4000]):
                found.append(path)
    local = root / "CLAUDE.local.md"
    if local.is_file() and not is_link(local):
        found.append(local)
    return found


# --------------------------------------------------------------------------
# Doing it
# --------------------------------------------------------------------------

def _copy(source, destination):
    data = source.read_bytes()
    if destination.is_file() and destination.read_bytes() == data:
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    write_bytes(destination, data)
    os.chmod(destination, stat.S_IMODE(os.stat(source).st_mode))


def _lift(root, source, destination, notes):
    """Rename source to destination, merging into a folder already there, never over a file."""
    if not os.path.lexists(source):
        return
    if not os.path.lexists(destination):
        destination.parent.mkdir(parents=True, exist_ok=True)
        os.rename(source, destination)
        return
    folders = all(p.is_dir() and not is_link(p) for p in (source, destination))
    if folders:
        if not any(destination.iterdir()):
            os.rmdir(destination)
            os.rename(source, destination)
            return
        for child in sorted(source.iterdir()):
            _lift(root, child, destination / child.name, notes)
        os.rmdir(source)
        return
    same = source.name in JUNK or source.is_file() and destination.is_file() \
        and not is_link(source) and not is_link(destination) \
        and not os.path.samefile(source, destination) \
        and source.read_bytes() == destination.read_bytes()
    if not same:
        raise Stop(f"{_rel(root, source)} and {_rel(root, destination)} both exist and differ "
                   "(something wrote during the move). Merge them into "
                   f"{_rel(root, destination)}, delete the other, then run this again")
    discard(source)


def _prune(folder):
    """Remove the folder and those below it that hold nothing but caches and OS litter."""
    if not folder.is_dir() or is_link(folder):
        return
    for child in sorted(folder.iterdir()):
        if child.is_dir() and not is_link(child):
            _prune(child)
        elif child.name in JUNK or folder.name == "__pycache__" and child.suffix == ".pyc":
            discard(child)
    if not any(folder.iterdir()):
        discard(folder)


def _sweep(root):
    """Remove the temporary files an interrupted write left: each only when the file it was
    going to replace is there, or inside .framework/, where everything is a copy."""
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d != ".git" and not is_link(Path(base) / d)]
        temps = [f for f in files if f.endswith(TEMP)]
        if not temps:
            continue
        beside = {temp_path(Path(base) / f).name for f in files if not f.endswith(TEMP)}
        for name in temps:
            if name in beside or FRAMEWORK in Path(base).relative_to(root).parts:
                discard(Path(base) / name)


def _write_ignore(root, journal):
    """Write the two lists as the plan worked them out."""
    path = root / ".gitignore"
    targets = [(path, ignore_additions(_read(path), journal["ignore"], journal["literal"]))]
    if _in_git(root):
        r = subprocess.run(["git", "rev-parse", "--git-path", "info/exclude"], cwd=root,
                           capture_output=True, text=True)
        prefix = subprocess.run(["git", "rev-parse", "--show-prefix"], cwd=root,
                                capture_output=True, text=True).stdout.strip()
        private = root / r.stdout.strip()
        segments = [s for s in prefix.split("/") if s]
        targets.append((private, _private_additions(_read(private), (journal["exclude"], segments))))
    for target, new in targets:
        if new != _read(target):
            target.parent.mkdir(parents=True, exist_ok=True)
            write_bytes(target, new)


def apply(root, journal, report):
    """Do what the journal says, from wherever a previous run stopped. Two stretches: first
    the framework leaves, then what the person has comes to the root. The journal says which
    one is under way, because after the first a root path says nothing about whose it is."""
    _sweep(root)
    if journal["phase"] == "framework":
        _move_framework(root, journal, report)
        journal["phase"] = "lift"
        write_bytes(root / MARKER, json.dumps(journal, indent=1).encode("utf-8"))
    _lift_all(root, journal, report)


def _move_framework(root, journal, report):
    # This script last: once its copy is there, everything it imports is there too.
    for rel in sorted(journal["copies"], key=lambda f: f == "scripts/migrate_layout.py"):
        if (root / rel).is_file():
            _copy(root / rel, root / FRAMEWORK / rel)
        elif not (root / FRAMEWORK / rel).is_file():
            report.append(f"{rel}: gone before it could be moved")
    _write_ignore(root, journal)
    for rel in journal["settings"]:
        path = root / rel
        data = repointed(root, path) if path.is_file() else None
        if data is not None and data != path.read_bytes():
            write_bytes(path, data)

    # Every rewrite happens before any file moves, so a note that is no longer at its old
    # path was rewritten already, and one that is there is told apart by its content.
    rewriter = Rewriter(Places(root, journal["files"]))
    for rel, (before, after, _) in sorted(journal["rewrites"].items()):
        path = root / rel
        if not path.is_file():
            continue
        have = _sha(path.read_bytes())
        if have == after:
            continue
        result = rewriter.file(path) if have == before else None
        if result is None or _sha(result[0]) != after:
            report.append(f"{rel}: changed since the run began, so its links were not rewritten; "
                          "check the ones that name vault/ or start with ../")
            continue
        write_bytes(path, result[0])

    for source, destination in journal["framework"]:
        # Once the destination exists the source name may already be the person's.
        if not os.path.lexists(root / destination) and os.path.lexists(root / source):
            (root / destination).parent.mkdir(parents=True, exist_ok=True)
            os.rename(root / source, root / destination)

    # The originals, this script first: without it the next run uses the complete copy.
    for rel in sorted(journal["copies"], key=lambda f: (f != "scripts/migrate_layout.py", f)):
        path, copy = root / rel, root / FRAMEWORK / rel
        if not path.is_file() or rel in journal["keep"]:
            continue
        if not copy.is_file() or path.read_bytes() != copy.read_bytes():
            report.append(f"{rel}: differs from {FRAMEWORK}/{rel}, so both were kept")
            continue
        discard(path)
    for folder in COPIED_DIRS + ("docs", "global-hooks", ".claude-plugin"):
        _prune(root / folder)


def _lift_all(root, journal, report):
    vault = root / "vault"
    for source, destination in journal["lift"]:
        if source.startswith("vault/"):
            _lift(root, root / source, root / destination, report)
    if vault.is_dir() and not is_link(vault):
        # What was written into vault/ since the plan is the person's too.
        for child in sorted(vault.iterdir()):
            _lift(root, child, root / child.name, report)
        discard(vault)
    _lift(root, root / "06-templates", root / "templates", report)

    if (root / VERSION).is_file():
        target = root / FRAMEWORK / VERSION
        target.parent.mkdir(parents=True, exist_ok=True)
        os.replace(root / VERSION, target)
    _keep_tracked(root, journal, report)
    discard(root / MARKER)


# --------------------------------------------------------------------------
# Reporting
# --------------------------------------------------------------------------

def _instruction_files(top, root):
    """Every agent instruction file under top, the instance aside."""
    home = os.path.realpath(Path.home())
    wide = top.parent == top or os.path.realpath(top) == home  # not a whole disk or home
    for base, dirs, files in os.walk(top):
        dirs[:] = [] if wide else sorted(
            d for d in dirs if d not in NOT_OURS_TO_WALK and not is_link(Path(base) / d)
            and (not d.startswith(".") or d in (".claude", ".cursor", ".gemini", ".kiro", ".github"))
            and _real(Path(base) / d) != _real(root))
        for name in sorted(files):
            if name.casefold() in INSTRUCTION_NAMES:
                yield Path(base) / name


def _outside_mentions(root):
    """Instruction files beyond this folder that name a vault/, and links into this one."""
    folders = [root.parent]
    vault = root / "vault" if (root / "vault" / "map.md").is_file() else root
    for project in session_capture.read_projects(vault, root.parent).values():
        folders += [Path(f) for f in project.folders]
    found, seen = [], set()
    inside = _real(root / "vault") + os.sep
    if root.parent.is_dir():
        for entry in sorted(root.parent.iterdir()):
            if is_link(entry) and (_real(entry) + os.sep).startswith(inside):
                found.append(f"{entry}: a link into vault/, which will not be there")
    for folder in folders:
        if not folder.is_dir() or folder.resolve() == root:
            continue
        for path in _instruction_files(folder, root):
            key = _real(path)
            if key in seen or not path.is_file():
                continue
            seen.add(key)
            try:
                lines = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
            except OSError:
                continue
            found += [f"{path}:{n}: {line.strip()[:120]}" for n, line in enumerate(lines, 1)
                      if NAMES_VAULT.search(line)]
    return found


def _listing(title, lines, root, name, most=40):
    """Print the lines; a long list goes whole to a file the output names."""
    if not lines:
        return
    print(f"{title} ({len(lines)}):")
    for line in lines[:most]:
        print(f"  {line}")
    if len(lines) > most:
        folder = root / FRAMEWORK / "tmp" if (root / FRAMEWORK / VERSION).is_file() \
            else Path(tempfile.gettempdir())
        path = folder / f"brainia-{name}.txt"
        folder.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(line + "\n" for line in lines), encoding="utf-8", errors="replace")
        print(f"  ... and {len(lines) - most} more. All of them: {path}")


def _journal(data):
    """The journal a run left, or ValueError when it is not one."""
    def relative(value):
        return isinstance(value, str) and value and not os.path.isabs(value) \
            and not value.startswith(("/", "\\")) and ".." not in value.split("/")

    def require(true, what):
        if not true:
            raise ValueError(f"its {what} is missing or wrong")

    journal = json.loads(data)
    require(isinstance(journal, dict) and journal.get("version") == 2, "version")
    require(journal.get("phase") in ("framework", "lift"), "phase")
    for key in ("copies", "keep", "settings", "files"):
        require(isinstance(journal.get(key), list) and all(map(relative, journal[key])), key)
    for key in ("ignore", "literal", "exclude", "notes", "mentions"):
        require(isinstance(journal.get(key), list)
                and all(isinstance(v, str) for v in journal[key]), key)
    for key in ("framework", "lift", "tracked"):
        require(isinstance(journal.get(key), list) and all(
            isinstance(p, list) and len(p) == 2 and all(map(relative, p)) for p in journal[key]), key)
    rewrites = journal.get("rewrites")
    require(isinstance(rewrites, dict) and all(
        relative(k) and isinstance(v, list) and len(v) == 3 and isinstance(v[2], int)
        for k, v in rewrites.items()), "rewrites")
    return journal


def _describe(root, journal, applied):
    will = "" if applied else "would be "
    changes = sum(c for _, _, c in journal["rewrites"].values())
    print(f"{len(journal['copies']) + len(journal['framework'])} framework item(s) {will}moved "
          f"to {FRAMEWORK}/, {len(journal['lift'])} item(s) {will}lifted out of vault/ and "
          f"06-templates/, {len(journal['rewrites'])} note(s) {will}rewritten ({changes} change(s))")
    if not applied:
        for source, destination in journal["framework"]:
            print(f"  move     {source} -> {destination}")
        for source in journal["copies"]:
            print(f"  move     {source} -> {FRAMEWORK}/{source}")
        for source, destination in journal["lift"]:
            print(f"  lift     {source} -> {destination}")
        for rel, (_, _, count) in sorted(journal["rewrites"].items()):
            print(f"  rewrite  {rel} ({count})")
        for rel in journal["settings"]:
            print(f"  re-point the write guard in {rel}")
    _listing("left alone, for you to check", journal["notes"], root, "left-alone")
    _listing("still naming the old places", journal["mentions"], root, "still-naming")


def _holds(root):
    """True when git tracks something of the instance, in its own repository or one above."""
    if not _in_git(root):
        return False
    r = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True)
    return bool(r.stdout)


def _ignored_untracked(root, names):
    r = subprocess.run(["git", "check-ignore", "-z", "--stdin"], cwd=root, capture_output=True,
                       input="\0".join(names).encode("utf-8", "surrogateescape"))
    return set(r.stdout.decode("utf-8", "surrogateescape").split("\0"))


def _next_steps(root):
    framework = root / FRAMEWORK
    print("Now:\n  - restart any agent session open in this folder, so it reads the new hook path;")
    print("  - session capture and any scheduled task point at the old place: if you use them, run\n"
          f'      python "{framework / "install.py"}" --instance "{root}" --session-capture\n'
          f'    and point the task at "{framework / "scripts" / "session_capture.py"}";')
    print('  - then commit: git add -A . && git commit -m "Move the instance to the 8.0 layout"')


def run(root, do_apply=False, allow_dirty=False):
    if layout.is_source(root):
        raise Stop(f"{root} is the framework's own clone, not an instance")
    marker = root / MARKER
    if os.path.lexists(marker):
        try:
            journal = _journal(marker.read_bytes())
        except (OSError, ValueError, TypeError) as exc:
            raise Stop(f"{marker} cannot be read ({exc}). It records an unfinished migration: "
                       "restore the folder from git, or ask for help before writing anything")
        print(f"brainia folder: {root}\nfinishing a migration that did not finish")
        if not do_apply:
            _describe(root, journal, applied=False)
            print("dry run: nothing was written. Run again with --apply to finish it.")
            return 0
    else:
        if not (root / VERSION).is_file():
            if (root / FRAMEWORK / VERSION).is_file():
                print("nothing to migrate")
                if os.path.lexists(root / "vault"):
                    print("note: there is a vault/ folder here; nothing reads it any more. Move "
                          "what it holds to the root and delete it")
                return 0
            raise Stop(f"{root} has no {VERSION}: it is not a full brainia instance. A light "
                       "vault keeps its vault/ folder and needs no migration")
        if not os.path.lexists(root / "vault"):
            print("nothing to migrate: there is no vault/ folder")
            return 0
        old = [name for name, sign in AWARE
               if not (root / name).is_file() or sign not in (root / name).read_bytes()]
        major = (root / VERSION).read_text(encoding="utf-8-sig").strip().split(".")[0]
        if old or not major.isdigit() or int(major) < 8:
            raise Stop("update the framework first: run `bash brainia-update.sh --force`, then "
                       f"this again ({', '.join(old) or VERSION} is older than 8.0)")
        if migrate_areas.pending(root):
            raise Stop("fronts are still waiting to become areas. Run that migration first: "
                       f"`{migrate_areas.command(False, root)}` to preview, then "
                       f"`{migrate_areas.command(True, root)}`")
        print(f"brainia folder: {root}")
        journal = plan(root)
        if not do_apply:
            _describe(root, journal, applied=False)
        dirty = [] if allow_dirty else dirty_files([root / r for r in journal["rewrites"]])
        if dirty:
            unheld = _ignored_untracked(root, [_rel(root, p) for p in dirty])
            for path in dirty:
                rel = _rel(root, path)
                print(f"  {'ignored by git' if rel in unheld else 'uncommitted'}: {rel}")
            message = ("these notes would be rewritten and have changes git does not hold. "
                       "Commit them, or pass --allow-dirty")
            if unheld:
                message += (". git ignores the ones marked so and a plain commit will not take "
                            "them: copy them elsewhere if you want a way back, then pass "
                            "--allow-dirty")
            if do_apply:
                raise Stop(message + ". Nothing was written")
            print("note: --apply will refuse: " + message)
        if not _holds(root):
            print("note: git holds nothing of this folder, so there is no way back from this; "
                  "copy the folder first if you want one")
        kept = [o for o, _ in _hidden_from_git(root, [[o, o] for o, _ in journal["tracked"]])]
        _listing("tracked though an ignore rule matches them; they stay tracked, staged at the "
                 "new place", kept, root, "tracked-ignored")
        _listing("outside this folder, yours to update", _outside_mentions(root), root, "outside")
        if not do_apply:
            print("dry run: nothing was written. Run again with --apply to do it.")
            return 0
        write_bytes(marker, json.dumps(journal, indent=1).encode("utf-8"))

    report = []
    try:
        apply(root, journal, report)
    except OSError as exc:
        _listing("so far", report, root, "so-far")
        raise Stop(f"stopped part way: {exc}. Nothing is lost. {cause(exc)}, then run "
                   f"`{layout.command(root, 'migrate_layout.py', '--apply')}` to finish")
    except Stop as exc:
        raise Stop(f"{exc}. To finish: `{layout.command(root, 'migrate_layout.py', '--apply')}`")
    _describe(root, journal, applied=True)
    _listing("check by hand", report, root, "by-hand")
    _listing("outside this folder, yours to update", _outside_mentions(root), root, "outside")
    _next_steps(root)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="migrate_layout.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="write the changes (default: dry run)")
    parser.add_argument("--root", help="the instance (default: the one holding this script)")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="rewrite notes that have uncommitted changes")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    root = Path(args.root).expanduser() if args.root else layout.locate(__file__).root
    try:
        root = root.resolve()
        # A folder this process stands in cannot be renamed on Windows.
        if any(_real(os.getcwd()).startswith(_real(root / n)) for n in ("vault", "06-templates")):
            os.chdir(root)
        return run(root, args.apply, args.allow_dirty)
    except Stop as exc:
        print(f"error: {exc}.", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"error: {exc}. {cause(exc)}, then run this again.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
