#!/usr/bin/env python3
"""
Move an instance made before brainia 7.0.0 from "fronts" to "areas".

  python3 scripts/migrate_areas.py             dry run: say what would change, write nothing
  python3 scripts/migrate_areas.py --apply     do it
  ... --root <folder>                          the folder to migrate (default: this instance).
                                               A light folder has no scripts/: run this file
                                               from a clone of buistack and name the folder.
  ... --allow-dirty                            rewrite files that have uncommitted changes

What it does:
  - moves vault/fronts/ to vault/areas/ (fronts/ beside map.md when the folder is the vault),
    and your own or edited packs from fronts/ to areas/;
  - never follows a link or junction inside the folder, and refuses when the old and the
    new place are the same one;
  - rewrites references to the old paths in your notes and templates (wikilinks, markdown
    links, backticked paths, table cells and frontmatter values that are paths), a
    vault/fronts/ path written in plain text or in a comment, and the frontmatter keys
    front:, front_id: and active_fronts:. Ordinary prose, URLs, fenced code and other
    folders called fronts are left alone, and listed when they look relevant, as are your
    scripts and tool settings that name them. With nothing left to migrate it writes nothing.

It rewrites first and moves vault/fronts/ last, so an interrupted run leaves that folder in
place: the validator keeps failing and running this again finishes the job. Nothing is copied:
every file is rewritten in place and then renamed. A sign of the old names in a file no run
rewrites is named with the edit to make by hand, and --apply exits 1 until it is made.
Standard library only, Python 3.8+.
"""
import argparse
import bisect
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

sys.dont_write_bytecode = True

OLD, NEW = "fronts", "areas"
KEYS = {"front": "area", "front_id": "area_id", "active_fronts": "active_areas"}
# The packs 6.x shipped, with every version of each: the first 16 hex digits of the SHA-1 of
# the content with LF line endings. A pack that matches is nobody's edit.
SHIPPED = {
    "_profile-template.md": "4dd81fbc9f5fe34a bcb6310fd359cc1a d1bca4eb597342cd",
    "_template.md": "58d896611efd8793 cace7252789bdac9 dbbbfc6e931f475e f27bedc32490f9fe",
    "biz.md": "b2e79f5c34d3b0b8 de5799b5597db09f",
    "career.md": "2c908593ea1772e5 b6a5f556d1bcdb93",
    "code.md": "09fa9ec8b798a948 10fef778e3ce7fdd 84517bab974167a1 8d94cd4b4c7af149 98ffaee5ff44b17f 9e24e0b945c03010 a738bdf2da274c6b",
    "finances.md": "5924ce5151440230 d094a373657f4531",
    "health.md": "2be173d8cde4d2f4 4169f7555aa827d5",
    "learning.md": "04e0a07555ed01cc 9e286ce376ccd759",
    "people.md": "68b6bfc9a678188d b0c0ce8baeb0d23c",
    "personal.md": "3e26f9020d1cfc40 55098d20202a67a1",
    "strategy.md": "561c9f6ec6cab635 795122548ccbac7b",
    "work.md": "4db297463a2dc275 52fc458d1191406b 5c8abba80e0ad221 b58061430db1fc5f",
}
SHIPPED_PACKS = frozenset(SHIPPED)
# Retired before 7.0.0 and left in fronts/ by the updater when edited: not moved.
OLD_RETIRED = re.compile(r"^(code|work)/(profiles|skills)/")
JUNK = frozenset({".DS_Store", "Thumbs.db", "desktop.ini"})
STATE = ".activated.json"
SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]+:")
# What a file being rewritten is called until it replaces the original, and what says a run
# is under way, so that one which stops half way stays pending.
TEMP = ".brainia-migrating.tmp"
MARKER = ".brainia-migrating"
# vault/fronts written in plain text (an HTML comment included), with nothing path-like before it.
PLAIN = re.compile(r"(?<![\w./\\~:%$@+-])vault/fronts(?![\w-]|\.\w)")
MENTION = re.compile(r"(?<![\w-])fronts[/\\]|/front-sync\b|vault[/\\]fronts(?![\w-])", re.I)
# The same in any other file, where a quoted "fronts" is how code spells the folder.
OUTSIDE = re.compile(rb"(?i)(?<![\w-])fronts[/\\]|/front-sync\b|vault[/\\]+fronts(?![\w-])|[\"']fronts[\"']")
SKIPPED_FOLDERS = frozenset({".git", ".brainia", "node_modules", "__pycache__", ".venv", "venv", ".trash"})
BACKUP = re.compile(r"\.backup-\d{8}-\d{6}$|\.bak$|~$")
# The only sentence of the shipped 6.x templates that names the folder.
TEMPLATE_SIGN = b"in vault/fronts/people/"
# Neither can cross a colon or a closing quote, so a long line stays linear.
YAML_KEY = re.compile(r"""(?:"[^"\n]*"|'[^'\n]*'|\w[\w .()/+&'-]*):(?:\s|$)""")
QUOTE = re.compile(r"""[ \t]*(?:- +)?(?:(?:"[^"\n]*"|'[^'\n]*'|[^:"'\n]*):[ \t]+)?(["'])""")
CLOSES = {'"': re.compile(r'[^"\\]*(?:\\.[^"\\]*)*"'), "'": re.compile(r"[^']*(?:''[^']*)*'(?!')")}
OLD_KEY = re.compile(r"^(front|front_id|active_fronts)(?=[ \t]*:)")


class Stop(Exception):
    """A reason to end the run before (or without further) writing."""


# --------------------------------------------------------------------------
# Layout
# --------------------------------------------------------------------------

def vault_of(root):
    """The vault folder under root, or None when root is not a brainia folder."""
    if (root / "vault").is_dir():
        return root / "vault"
    if (root / "map.md").is_file():
        return root
    return None


def is_link(path):
    """A symlink, a Windows junction or another reparse point that stands for a different path.
    Cloud placeholders (OneDrive, iCloud) are reparse points too, and are ordinary files."""
    try:
        info = os.lstat(path)
    except OSError:
        return False
    # Bit 29 of a reparse tag marks a name surrogate: symlinks and mount points have it.
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_reparse_tag", 0) & 0x20000000)


def _files(folder):
    """Every file and link under folder, as paths relative to it. Links are not entered."""
    found = []
    for base, dirs, files in os.walk(folder):
        links = [d for d in dirs if is_link(Path(base) / d)]
        dirs[:] = [d for d in dirs if d not in links]
        for name in files + links:
            found.append((Path(base) / name).relative_to(folder).as_posix())
    return sorted(found)


def _same_place(one, other):
    """True when two folders are one, or one holds the other, however the links spell it."""
    if not (os.path.exists(one) and os.path.exists(other)):
        return False
    if os.path.samefile(one, other):
        return True
    a, b = (os.path.normcase(os.path.realpath(p)) + os.sep for p in (one, other))
    return a.startswith(b) or b.startswith(a)


def _norm(data):
    return data.replace(b"\r\n", b"\n")


def unedited(path):
    """True when path is a shipped pack exactly as some release had it, whatever its line endings."""
    if path.name not in SHIPPED or is_link(path) or not path.is_file():
        return False
    data = _norm(path.read_bytes())
    data = data[3:] if data.startswith(b"\xef\xbb\xbf") else data
    return hashlib.sha1(data).hexdigest()[:16] in SHIPPED[path.name].split()


def _frontmatter_end(lines):
    """The index of the line closing the frontmatter, or 0 when the file has none: a note may
    open with a --- rule, and what follows it is prose, not YAML."""
    if not lines or lines[0].rstrip() != "---":
        return 0
    quote, keyed, needed_quote = None, False, False
    for number in range(1, len(lines)):
        line = lines[number].rstrip()
        if line == "---":
            # Lines that only a quoted value could explain, in a quote that never closed.
            return 0 if not keyed or quote and needed_quote else number
        key = YAML_KEY.match(line)
        comment = line.lstrip().startswith("#")
        if not keyed and line and not comment:
            if not key:
                return 0
            keyed = True
        fits = bool(key) or not line or line[0] in " \t#]}" or line == "-" or line.startswith("- ")
        if quote:
            if line.startswith(("```", "~~~")):
                return 0
            needed_quote = needed_quote or not fits
            if CLOSES[quote].match(line):
                quote = None
        elif not fits:
            return 0
        elif not comment:
            opened = QUOTE.match(line)
            if opened and not CLOSES[opened.group(1)].match(line, opened.end()):
                quote = opened.group(1)
    return 0


def _fence(line):
    """(blockquote depth, the ``` or ~~~ run or None, what follows it). Linear on any line."""
    rest, depth = line.rstrip("\r\n").lstrip(" \t"), 0
    while rest.startswith(">"):
        rest, depth = rest[1:].lstrip(" \t"), depth + 1
    item = re.match(r"(?:[-*+]|\d{1,9}[.)])[ \t]+", rest)
    rest = rest[item.end():] if item else rest
    mark = re.match(r"```+|~~~+", rest)
    if not mark:
        return depth, None, ""
    return depth, mark.group(0), rest[mark.end():]


def _signed(path, data):
    """True when data, as the content of this profile or template, still uses the old names."""
    if path.name != "MY-PROFILE.md":
        return TEMPLATE_SIGN in data
    read = decode(data)
    lines = read[0].splitlines() if read else []
    keys = {l.split(":")[0].rstrip() for l in lines[1:_frontmatter_end(lines)] if ":" in l}
    return "active_fronts" in keys and "active_areas" not in keys


def _not_migrated(root, vault):
    """Signs of an instance that never had a vault/fronts/ folder and still uses the old names,
    each as (file, short description, the edit that clears it)."""
    sentence = TEMPLATE_SIGN.decode()
    signs = [(vault / "me" / "MY-PROFILE.md", "active_fronts:", "active_fronts:", "active_areas:")]
    signs += [(root / "06-templates" / name, f"vault/{OLD}/", sentence, sentence.replace(OLD, NEW))
              for name in ("entity-template.md", "people-profile-template.md")]
    found = []
    for path, what, old, new in signs:
        if path.is_file() and _signed(path, path.read_bytes()):
            rel = path.relative_to(root).as_posix()
            found.append((path, f"{rel} ({what})", f'{rel}: change "{old}" to "{new}"'))
    return found


def by_hand(root, plan=None):
    """The pending signs a run will not clear, as (description, edit): the plan does not rewrite
    that file, or the sentence survives the rewrite. Without a plan it makes one, and only when
    nothing but such signs is pending: otherwise the run is what says."""
    root = Path(root)
    vault = vault_of(root)
    signs = _not_migrated(root, vault) if vault is not None else []
    if plan is None:
        if not signs or pending(root) != [what for _, what, _ in signs]:
            return []
        plan = Plan(root)
    return [(what, edit) for path, what, edit in signs
            if _signed(path, plan.writes[path][0] if path in plan.writes else path.read_bytes())]


def pending(root):
    """What still sits in the old place, as short descriptions. Empty when migrated."""
    root = Path(root)
    vault = vault_of(root)
    found = []
    if vault is not None and os.path.lexists(vault / OLD):
        found.append((vault / OLD).relative_to(root).as_posix() + "/")
    if vault != root and is_link(root / OLD):
        found.append(f"{OLD}/ (a link)")
    elif vault != root and (root / OLD).is_dir():
        mine = [f for f in _files(root / OLD)
                if not OLD_RETIRED.match(f) and Path(f).name not in JUNK]
        if mine:
            found.append(f"{OLD}/ ({', '.join(mine[:3])}{', ...' if len(mine) > 3 else ''})")
    if os.path.lexists(root / MARKER):
        found.append(f"{MARKER} (a run that did not finish)")
    if not found and vault is not None:
        found = [what for _, what, _ in _not_migrated(root, vault)]
    return found


def command(apply=False):
    return "python3 scripts/migrate_areas.py" + (" --apply" if apply else "")


# --------------------------------------------------------------------------
# Rewriting
# --------------------------------------------------------------------------

class Rewriter:
    def __init__(self, root, vault):
        self.root = root
        self.vault = [] if vault == root else ["vault"]
        self.tree = self.vault + [OLD]
        self.known = set(SHIPPED_PACKS) | {n[:-3] for n in SHIPPED_PACKS}
        for folder in {vault / OLD, vault / NEW, root / OLD, root / NEW}:
            if folder.is_dir():
                for child in folder.iterdir():
                    self.known.add(child.name)
                    if child.suffix == ".md":
                        self.known.add(child.stem)

    def _old_location(self, parts):
        """The folder of a file as it was before any move, so relative links resolve the
        same on a resumed run."""
        for tree in (self.tree, [OLD]):
            new = tree[:-1] + [NEW]
            if parts[:len(new)] == new:
                return tree + parts[len(new):]
        return parts

    def path(self, token, folder, wiki=False):
        """token with the old segment renamed when it points into the moved tree (or the
        packs folder), else unchanged. folder is the citing file's folder, relative to root."""
        if SCHEME.match(token) or token.startswith("//"):
            return token
        cut = min([i for i in (token.find("#"), token.find("?")) if i >= 0] or [len(token)])
        body, tail = token[:cut], token[cut:]
        pieces = re.split(r"([/\\])", body)
        names = [unquote(p) for p in pieces[::2]]
        # Obsidian resolves wikilinks whatever their case, so [[Fronts/x]] is a live link.
        folded = wiki and OLD not in names and OLD in [n.lower() for n in names]
        if folded:
            as_written = list(names)
            names = [n.lower() if n.lower() in (OLD, "vault") else n for n in names]
        if len(names) < 2 or OLD not in names:
            return token
        relative = names[0] in (".", "..")
        absolute = names[0] == ""
        numbered = [(n, i) for i, n in enumerate(names)]
        # A container-relative path names the instance folder first (Brain/vault/fronts/x).
        rooted = None
        for i in range(len(names) - 1):
            if names[i] == self.root.name and names[i + 1] in ("vault", OLD):
                rooted = numbered[i + 1:]
                break
        here = [(n, None) for n in self._old_location(list(folder))]
        vault = [(n, None) for n in self.vault]
        if rooted is not None:
            candidates = [rooted]
        elif relative:
            candidates = [here + numbered]
        elif absolute:
            candidates = [vault + numbered[1:], numbered[1:]]
        else:
            # A plain relative path that exists as written beside the citing file is its own.
            here_only = folder not in ([], self.vault) and \
                self._old_location(list(folder))[:len(self.tree)] != self.tree
            if not wiki and here_only and os.path.exists(self.root.joinpath(*folder, *names)):
                return token
            candidates = [here + numbered, vault + numbered, numbered]
        for candidate in candidates:
            out = []
            for name, index in candidate:
                if name in ("", "."):
                    continue
                if name == "..":
                    if not out:
                        break
                    out.pop()
                else:
                    out.append((name, index))
            resolved = [n for n, _ in out]
            for tree in (self.tree, [OLD]):
                if resolved[:len(tree)] != tree:
                    continue
                index = out[len(tree) - 1][1]
                if index is None:
                    continue  # the folder comes from the base, not from the link: another reading
                rest = resolved[len(tree):]
                if OLD_RETIRED.match("/".join(rest) + "/"):
                    return token
                spelled = wiki or relative or rooted is not None or "vault" in names[:index]
                if not spelled and rest:
                    first = rest[0]
                    if not (first in self.known or first[:1] in "<{*"):
                        return token
                if folded:
                    # Only when it surely names a file of the moved tree and nothing else.
                    beside = list(folder) != self.vault and _exists_ci(self.root, list(folder) + as_written)
                    if beside or not (rest and any(_exists_ci(self.root, t + rest)
                                                   for t in (tree, tree[:-1] + [NEW]))):
                        return token
                pieces[index * 2] = NEW
                return "".join(pieces) + tail
        return token

    def line(self, line, folder, count):
        def sub(match, wiki=False):
            whole, target = match.group(0), match.group("t")
            inner, wrap = target, ("", "")
            if inner.startswith("<") and inner.endswith(">") and "/" in inner[1:-1]:
                inner, wrap = inner[1:-1], ("<", ">")
            escaped = "\\" if wiki and inner.endswith("\\") else ""
            inner = inner[:-1] if escaped else inner
            new = wrap[0] + self.path(inner, folder, wiki) + escaped + wrap[1]
            if new == target:
                return whole
            count[0] += 1
            start = match.start("t") - match.start(0)
            return whole[:start] + new + whole[start + len(target):]

        # Every pattern here stops at the next opening mark, so a long line stays linear.
        line = re.sub(r"\[\[(?P<t>[^\[\]|#\n]+)", lambda m: sub(m, True), line)
        line = re.sub(r"\]\(\s*(?P<t><[^<>\n]*>|[^)\s]+)", sub, line)
        line = re.sub(r"^ {0,3}\[[^\]\n]+\]:[ \t]+(?P<t><[^>\n]*>|\S+)", sub, line)
        line = re.sub(r"`(?P<t>[^`\n]+)`", lambda m: sub(m) if _is_path(m.group("t")) else m.group(0), line)
        if line.lstrip().startswith("|"):
            cells = line.split("|")
            for i in range(1, len(cells) - 1):
                cell = cells[i].strip(" \t")
                if cell and not any(c in cell for c in "`[]") and _is_path(cell):
                    new = self.path(cell, folder)
                    if new != cell:
                        count[0] += 1
                        cells[i] = cells[i].replace(cell, new, 1)
            line = "|".join(cells)
        return line

    def plain(self, line, count):
        # In a folder that is itself the vault, vault/ is this tree only if that is its name.
        if not self.vault and self.root.name != "vault":
            return line
        hits = [m.span() for m in PLAIN.finditer(line)]
        if not hits:
            return line
        skip = _decided_elsewhere(line)
        starts = [a for a, _ in skip]
        out, end = [], 0
        for a, b in hits:
            i = bisect.bisect_right(starts, a) - 1
            if i >= 0 and a < skip[i][1]:
                continue
            out += [line[end:a], f"vault/{NEW}"]
            end = b
            count[0] += 1
        return "".join(out) + line[end:]

    def text(self, text, folder):
        """(new text, number of changes, lines that still mention the old paths)."""
        lines = text.splitlines(keepends=True)
        count, mentions, out = [0], [], []
        end = _frontmatter_end(lines)
        keys = {l.split(":")[0] for l in lines[1:end] if ":" in l}
        fence = None  # (the run that opened it, its blockquote depth)
        if not end and lines and lines[0].rstrip() == "---":
            close = next((n for n in range(1, len(lines)) if lines[n].rstrip() == "---"), 0)
            for number in range(1, close):
                m = OLD_KEY.match(lines[number])
                if m:
                    mentions.append((number + 1, f"{m.group(1)}: not renamed, cannot tell whether "
                                                 "this --- block is frontmatter"))

        def value(match):
            token = match.group(0)
            if OLD not in token or not ("/" in token or "\\" in token):
                return token
            new = self.path(token, folder)
            if new != token:
                count[0] += 1
            return new

        for number, line in enumerate(lines):
            # A line without the old word cannot change, however long it is.
            old_word = "front" in line.lower()
            if 0 < number < end:
                m = OLD_KEY.match(line)
                if m and KEYS[m.group(1)] not in keys:
                    line = KEYS[m.group(1)] + line[m.end():]
                    count[0] += 1
                elif m:
                    mentions.append((number + 1, f"both {m.group(1)}: and {KEYS[m.group(1)]}: are present"))
                if old_word:
                    line = self.line(line, folder, count)
                    line = re.sub(r"""[^\s\[\]{}(),'"`|]+""", value, line)
            else:
                depth, mark, rest = _fence(line)
                if fence and depth < fence[1]:
                    fence = None  # the blockquote holding the block ended
                if fence:
                    if mark and depth == fence[1] and mark.startswith(fence[0]) and not rest.strip():
                        fence = None
                elif mark and not (mark[0] == "`" and "`" in rest):
                    fence = (mark, depth)
                elif old_word:
                    line = self.plain(self.line(line, folder, count), count)
            if old_word and MENTION.search(line):
                mentions.append((number + 1, line.strip()[:120]))
            out.append(line)
        return "".join(out), count[0], mentions


def _decided_elsewhere(line):
    """The merged spans of a line the plain-text rule leaves to others: code spans, wikilinks,
    link targets, reference definitions and URLs."""
    spans = []
    runs = [(m.start(), m.end() - m.start()) for m in re.finditer("`+", line)]
    by_length = {}
    for start, length in runs:
        by_length.setdefault(length, []).append(start)
    end = 0
    for start, length in runs:
        same = by_length[length]
        closing = bisect.bisect_right(same, start)
        if start >= end and closing < len(same):
            end = same[closing] + length
            spans.append((start, end))
    for pattern in (r"\[\[[^\[\]\n]*\]\]", r"\]\([^)\n\]]*(?:\](?!\()[^)\n\]]*)*\)"):
        spans += [m.span() for m in re.finditer(pattern, line)]
    if re.match(r" {0,3}\[[^\]\n]+\]:", line):
        spans.append((0, len(line)))
    if "://" in line:
        spans += [m.span() for m in re.finditer(r"[^\s`]+", line) if "://" in m.group(0)]
    merged = []
    for a, b in sorted(spans):
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return merged


def _exists_ci(root, parts):
    """True when parts, or parts + .md, name something under root in any case."""
    here = root
    for number, part in enumerate(parts):
        if part in ("", "."):
            continue
        if part == "..":
            here = here.parent
            continue
        wanted = {part.lower()} | ({part.lower() + ".md"} if number == len(parts) - 1 else set())
        try:
            here = next(c for c in sorted(here.iterdir()) if c.name.lower() in wanted)
        except (OSError, StopIteration):
            return False
    return True


def _is_path(text):
    """A code span or table cell that is one path, not a command or a sentence."""
    return bool(re.match(r"^(\.{0,2}[/\\])*([\w.<>{}*%-]+[/\\])?(vault[/\\])?fronts([/\\#?]|$)", text)) \
        and ("/" in text or "\\" in text)


def read_text(path):
    """(text, encoding, bom) or None when the file cannot be decoded."""
    return decode(path.read_bytes())


def decode(raw):
    for bom, encoding in ((b"\xef\xbb\xbf", "utf-8"), (b"\xff\xfe", "utf-16-le"),
                          (b"\xfe\xff", "utf-16-be"), (b"", "utf-8")):
        if raw.startswith(bom):
            try:
                return raw[len(bom):].decode(encoding), encoding, bom
            except UnicodeDecodeError:
                return None


def discard(path):
    """Delete a file or an empty folder, read-only or not (Windows refuses a read-only one)."""
    delete = os.rmdir if os.path.isdir(path) and not is_link(path) else os.unlink
    try:
        delete(path)
    except PermissionError:
        if is_link(path):
            raise
        os.chmod(path, stat.S_IMODE(os.stat(path).st_mode) | stat.S_IWRITE)
        delete(path)


def temp_path(path):
    """What path is written as before it replaces the original: a short name in the same folder,
    inside any name limit however long path's own name is."""
    digest = hashlib.sha1(path.name.encode("utf-8", "surrogatepass")).hexdigest()[:12]
    return path.with_name(digest + TEMP)


def write_bytes(path, data):
    """Replace a file in one step, so an interrupted run never leaves half a file. The file
    keeps its mode, a read-only one included."""
    temp = temp_path(path)
    mode = stat.S_IMODE(os.stat(path).st_mode) if path.exists() else None
    windows, unlocked = os.name == "nt", False
    if os.path.lexists(temp):
        discard(temp)
    try:
        temp.write_bytes(data)
        if mode is not None and not windows:
            os.chmod(temp, mode)
        elif mode is not None and not mode & stat.S_IWRITE:
            os.chmod(path, mode | stat.S_IWRITE)  # Windows replaces no read-only file
            unlocked = True
        os.replace(temp, path)
        if mode is not None and windows:
            os.chmod(path, mode)
    except OSError:
        if unlocked:
            os.chmod(path, mode)
        raise
    finally:
        if os.path.lexists(temp):
            discard(temp)


# --------------------------------------------------------------------------
# Planning
# --------------------------------------------------------------------------

class Plan:
    def __init__(self, root):
        self.root = root
        self.vault = vault_of(root)
        self.writes = {}      # path -> (bytes, number of changes)
        self.moves = []       # (source, destination)
        self.planned = set()  # the destinations of moves
        self.drops = []       # (source, identical destination)
        self.stock = []       # (unedited old pack, the new pack that replaces it)
        self.stale = []       # temporary files an interrupted run left
        self.state = None     # merged .activated.json, or None
        self.notes = []       # reported and left alone
        self.collisions = []
        self.problems = []    # links that cannot be moved safely
        self.rewriter = Rewriter(root, self.vault)
        self._plan_rewrites()
        self._plan_packs()
        self._plan_tree()
        self._scan_others()

    def rel(self, path):
        return path.relative_to(self.root).as_posix()

    def _listed(self, name):
        """The paths a list in this instance's brainia-update.sh names."""
        script = self.root / "brainia-update.sh"
        if not script.is_file():
            return set()
        block = re.search(rf"^{name}=\((.*?)^\)", script.read_text(encoding="utf-8"), re.M | re.S)
        return {p for e in re.findall(r'"([^"]+)"', block.group(1) if block else "") for p in e.split()}

    def _candidates(self):
        root, vault, seen = self.root, self.vault, []
        folders = [vault, root / "06-templates", root / NEW, root / ".claude" / "skills"]
        if vault != root:
            folders.append(root / OLD)
        retired = self._listed("RETIRED_FILES")
        # The framework's own files are the updater's. Some name the old folder on purpose.
        ours = self._listed("FRAMEWORK_FILES")
        for folder in folders:
            # The vault is followed wherever it lives; no other link is.
            if not folder.is_dir() or folder != vault and is_link(folder):
                if folder != root / OLD and is_link(folder):
                    self.notes.append(f"{self.rel(folder)}: a link, not looked inside")
                continue
            for f in _files(folder):
                path = folder / f
                rel = self.rel(path)
                if is_link(path):
                    self._note_link(path)
                    continue
                if not path.is_file() or path.suffix.lower() != ".md" or rel in ours \
                        or rel.startswith(".claude/skills/") and rel in retired:
                    continue
                if folder == root / OLD and (OLD_RETIRED.match(f) or
                                             unedited(path) and (root / NEW / f).is_file()):
                    continue
                seen.append(path)
        seen += [root / n for n in ("AGENTS.md", "CLAUDE.md", "CLAUDE.local.md")
                 if vault != root and n not in ours and (root / n).is_file() and not is_link(root / n)]
        return sorted(set(seen))

    def _note_link(self, path):
        target = os.path.normcase(os.path.realpath(path)) + os.sep
        old = [os.path.normcase(os.path.realpath(p)) + os.sep for p in (self.vault / OLD, self.root / OLD)
               if not is_link(p)]
        if path in (self.vault / OLD, self.root / OLD):
            return
        if any(target.startswith(o) for o in old):
            self.notes.append(f"{self.rel(path)}: a link into {OLD}/, point it at {NEW}/ yourself")
        else:
            self.notes.append(f"{self.rel(path)}: a link, not followed; what it leads to is not rewritten")

    def _scan_others(self):
        """List, never rewrite, the person's other files that name the old paths: scripts,
        editor and agent settings."""
        root = self.root
        ours = self._listed("FRAMEWORK_FILES") | self._listed("RETIRED_FILES") | {".gitignore", "brainia-update.sh"}
        done = set(self._candidates_seen) | {source for source, _ in self.stock}
        seen = 0
        for base, dirs, files in os.walk(root):
            base = Path(base)
            dirs[:] = [d for d in sorted(dirs) if d not in SKIPPED_FOLDERS and not is_link(base / d)
                       # A repository of its own below this folder is a project, not the instance.
                       and (base / d == self.vault or not (base / d / ".git").exists())]
            for name in sorted(files):
                path = base / name
                rel = self.rel(path)
                if path in done or rel in ours or BACKUP.search(name) or name.endswith(TEMP) or is_link(path) \
                        or rel.startswith(f"{OLD}/") and OLD_RETIRED.match(rel[len(OLD) + 1:]):
                    continue
                seen += 1
                if seen > 20000:
                    self.notes.append("more than 20000 files here: the rest were not searched")
                    return
                try:
                    if path.stat().st_size > 2_000_000:
                        continue
                    data = path.read_bytes()
                except OSError:
                    continue
                if b"\0" in data[:8000] or b"front" not in data.lower():
                    continue
                lines = [(n, l) for n, l in enumerate(data.split(b"\n"), 1) if OUTSIDE.search(l)]
                for number, line in lines[:5]:
                    self.notes.append(f"{rel}:{number}: {line.strip()[:120].decode('utf-8', 'replace')}")
                if len(lines) > 5:
                    self.notes.append(f"{rel}: {len(lines) - 5} more line(s)")

    def _plan_rewrites(self):
        self._candidates_seen = self._candidates()
        for path in self._candidates_seen:
            read = read_text(path)
            if read is None:
                self.notes.append(f"{self.rel(path)}: not UTF-8 or UTF-16 text, left as it is")
                continue
            text, encoding, bom = read
            folder = list(path.relative_to(self.root).parts[:-1])
            new, count, mentions = self.rewriter.text(text, folder)
            if new != text:
                self.writes[path] = (bom + new.encode(encoding), count)
            for number, line in mentions:
                self.notes.append(f"{self.rel(path)}:{number}: {line}")
        ignore = self.root / ".gitignore"
        if ignore.is_file() and not is_link(ignore):
            raw = ignore.read_bytes()
            old, new = f"{OLD}/{STATE}".encode(), f"{NEW}/{STATE}".encode()
            lines = raw.split(b"\n")
            if old in (l.strip() for l in lines) and new not in (l.strip() for l in lines):
                eol = b"\r\n" if b"\r\n" in raw else b"\n"
                end = b"" if raw.endswith(b"\n") else eol
                self.writes[ignore] = (raw + end + new + eol, 1)
        folders = [self.vault, self.root / "06-templates", self.root / OLD, self.root / NEW,
                   self.root / ".claude" / "skills"]
        left = {self.root / f for f in os.listdir(self.root)}
        left.update(folder / f for folder in folders if folder.is_dir() and
                    (folder == self.vault or not is_link(folder)) for f in _files(folder))
        # Only with the original beside it: a temporary file is never the only copy removed.
        temps = [p for p in left if p.name.endswith(TEMP) and not is_link(p)]
        beside = {temp_path(p) for p in left if p.is_file()} if temps else set()
        # The second form is the long name an earlier version of this script wrote.
        self.stale = sorted(p for p in temps
                            if p in beside or p.with_name(p.name[:-len(TEMP)]).is_file())
        if (self.root / ".claude" / "skills" / "front-sync" / "SKILL.md").is_file():
            self.notes.append(".claude/skills/front-sync/: the old skill is still there and reads fronts/. "
                              "The next brainia-update.sh run removes it unless you edited it; if you did, "
                              "port your changes to /area-sync and delete it")

    def _link_problem(self, source, destination):
        """Why moving this link would change or lose what it leads to, or None."""
        target = os.path.normcase(os.path.realpath(source))
        for tree in (self.vault / OLD, self.root / OLD, self.vault / NEW, self.root / NEW):
            if tree == source:
                continue
            folder = os.path.normcase(os.path.join(os.path.realpath(tree.parent), tree.name))
            if (target + os.sep).startswith(folder + os.sep):
                return f"it leads into {self.rel(tree)}/, which this moves"
        try:
            written = os.readlink(source)
        except OSError as exc:
            return f"it cannot be read ({exc})"
        if not os.path.isabs(written) and \
                os.path.normcase(os.path.realpath(destination.parent / written)) != target:
            return "its relative target would lead elsewhere from the new place"
        return None

    def _final(self, path):
        return _norm(self.writes[path][0] if path in self.writes else path.read_bytes())

    def _move(self, source, destination):
        for parent in destination.parents:
            if parent in (self.root, self.vault):
                break
            if is_link(parent):
                self.problems.append(f"{self.rel(source)} would be moved through the link {self.rel(parent)}")
                return
            if parent.exists() and not parent.is_dir():
                self.collisions.append((source, parent))
                return
        if is_link(source):
            problem = f"{self.rel(destination)} already exists" if os.path.lexists(destination) \
                else self._link_problem(source, destination)
            if problem:
                self.problems.append(f"{self.rel(source)} is a link and cannot be moved: {problem}")
            else:
                self.moves.append((source, destination))
                self.planned.add(destination)
                self.notes.append(f"{self.rel(source)}: a link, moved as it is; what it leads to is not rewritten")
        elif destination in self.planned:
            self.collisions.append((source, destination))  # two files, one new name
        elif not os.path.lexists(destination):
            self.moves.append((source, destination))
            self.planned.add(destination)
        elif is_link(destination) or os.path.exists(destination) and os.path.samefile(source, destination):
            self.problems.append(f"{self.rel(source)} and {self.rel(destination)} are one file or a link to it")
        elif source.is_file() and destination.is_file() and self._final(source) == self._final(destination):
            self.drops.append((source, destination))
        elif source.name in JUNK:
            self.drops.append((source, destination))
        else:
            self.collisions.append((source, destination))

    def _plan_packs(self):
        old, new = self.root / OLD, self.root / NEW
        if self.vault == self.root:
            return
        if is_link(old):
            self._move(old, new)
            return
        if not old.is_dir():
            return
        retired_kept = []
        for f in _files(old):
            source = old / f
            if source in self.stale:
                continue
            if OLD_RETIRED.match(f):
                retired_kept.append(f"{OLD}/{f}")
            elif f == STATE:
                self.state = self._merged_state(source, new / f)
            elif f in SHIPPED_PACKS and (new / f).is_file() and not is_link(source):
                if unedited(source) and not os.path.samefile(source, new / f):
                    self.stock.append((source, new / f))
                elif self._final(source) != self._final(new / f):
                    stem = f[:-3].lstrip("_")
                    aside = new / f"_{stem}.yours.md"
                    self._move(source, aside)
                    self.notes.append(f"{OLD}/{f}: you edited this shipped pack; it is kept as "
                                      f"{self.rel(aside)}, merge what you want into {NEW}/{f}")
                else:
                    self._move(source, new / f)
            else:
                self._move(source, new / f)
        for f in retired_kept:
            self.notes.append(f"{f}: retired before 7.0.0, left where it is (the next update "
                              "run removes it unless you edited it)")

    def _merged_state(self, old, new):
        merged = {}
        for path in (new, old):
            if not path.is_file():
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8-sig"))
                for key, names in data.items():
                    merged[key] = sorted(set(merged.get(key, [])) | set(names))
            except (ValueError, AttributeError, TypeError) as exc:
                raise Stop(f"{self.rel(path)} is not the JSON object expected ({exc}); "
                           "fix or delete it, then run this again")
        return (json.dumps(merged, indent=2, sort_keys=True) + "\n").encode("utf-8")

    def _plan_tree(self):
        old, new = self.vault / OLD, self.vault / NEW
        if not os.path.lexists(old):
            return
        if is_link(old):
            self._move(old, new)
        elif not old.is_dir():
            self.collisions.append((old, new))
        else:
            for f in _files(old):
                if old / f not in self.stale:
                    self._move(old / f, new / f)

    def dirty(self):
        """Files to be rewritten whose current content is in no commit, per git repo."""
        repos = {}
        for path in self.writes:
            if self._copy_of_staged(path):
                continue
            for folder in path.parents:
                if (folder / ".git").exists():
                    repos.setdefault(folder, []).append(path)
                    break
        found = []
        for repo, paths in repos.items():
            names = [p.relative_to(repo).as_posix() for p in paths]
            try:
                tree = subprocess.run(["git", "ls-tree", "-r", "-z", "HEAD"], cwd=repo,
                                      capture_output=True).stdout.decode("utf-8", "replace")
                hashes = subprocess.run(["git", "hash-object", "--stdin-paths"], cwd=repo, check=True,
                                        input="\n".join(names).encode("utf-8"),
                                        capture_output=True).stdout.decode().split()
            except (OSError, subprocess.CalledProcessError) as exc:
                raise Stop(f"cannot ask git about {repo} ({exc}); commit your work and pass "
                           "--allow-dirty")
            committed = {}
            for entry in tree.split("\0"):
                if "\t" in entry:
                    meta, name = entry.split("\t", 1)
                    committed[name] = meta.split()[2]
            found += [p for p, n, h in zip(paths, names, hashes) if committed.get(n) != h]
        return sorted(found)

    def _copy_of_staged(self, path):
        """An activated skill identical to its staged source can be rebuilt from it."""
        skills = self.root / ".claude" / "skills"
        if skills not in path.parents:
            return False
        rest = path.relative_to(skills)
        return any(s.is_file() and s.read_bytes() == path.read_bytes()
                   for s in (self.root / OLD).glob(f"*/skills/{rest.as_posix()}"))

    def apply(self):
        marker = self.root / MARKER
        marker.write_bytes(b"")
        for path in self.stale:
            discard(path)
        for path, (data, _) in self.writes.items():
            write_bytes(path, data)
        if self.state is not None:
            (self.root / NEW).mkdir(exist_ok=True)
            write_bytes(self.root / NEW / STATE, self.state)
            discard(self.root / OLD / STATE)
        tree = self.vault / OLD
        # Packs first: vault/fronts is what the guard and the validator look at, so it goes last.
        in_tree = lambda pair: pair[0] == tree or tree in pair[0].parents
        for source, destination in sorted(self.moves, key=in_tree):
            destination.parent.mkdir(parents=True, exist_ok=True)
            os.rename(source, destination)
        # The only deletions of a person's file: each is checked again, against the disk.
        for source, destination in sorted(self.drops + self.stock, key=in_tree):
            other = destination.is_file() and not is_link(destination) and \
                not os.path.samefile(source, destination)
            same = source.name in JUNK or (source, destination) in self.stock and unedited(source) \
                or other and _norm(source.read_bytes()) == _norm(destination.read_bytes())
            if not (other and same):
                raise Stop(f"{self.rel(source)} was not removed: {self.rel(destination)} is not a second "
                           "copy of it. Nothing is lost; compare the two, then run this again")
            discard(source)
        for folder in ([self.root / OLD] if self.vault != self.root else []) + [tree]:
            if folder.is_dir() and not is_link(folder):
                _remove_empty(folder, self.vault / NEW if folder == tree else None)
        discard(marker)


def _remove_empty(folder, mirror):
    """Remove the folders left empty, recreating empty ones of the vault under their new name."""
    for child in sorted(folder.iterdir()):
        if child.is_dir() and not is_link(child):
            _remove_empty(child, mirror / child.name if mirror else None)
        elif child.name in JUNK:
            discard(child)
    if not any(folder.iterdir()):
        if mirror:
            mirror.mkdir(parents=True, exist_ok=True)
        discard(folder)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def report(plan, applied):
    moved = len(plan.moves) + len(plan.drops) + len(plan.stock) + (plan.state is not None)
    references = sum(n for _, n in plan.writes.values())
    will = "" if applied else "would be "
    print(f"{moved} file(s) {will}moved, {len(plan.writes)} file(s) {will}rewritten "
          f"({references} change(s))")
    for source, destination in plan.moves:
        print(f"  move     {plan.rel(source)} -> {plan.rel(destination)}")
    for source, destination in plan.drops:
        print(f"  remove   {plan.rel(source)} (already at {plan.rel(destination)})")
    for source, destination in plan.stock:
        print(f"  remove   {plan.rel(source)} (unedited shipped pack, {plan.rel(destination)} replaces it)")
    for path in plan.stale:
        print(f"  remove   {plan.rel(path)} (left by an interrupted run)")
    for path, (_, count) in sorted(plan.writes.items()):
        print(f"  rewrite  {plan.rel(path)} ({count})")
    if plan.notes:
        print(f"left alone, for you to check ({len(plan.notes)}):")
        for note in plan.notes:
            print(f"  {note}")


def _report_by_hand(hand):
    if hand:
        print(f"by hand, no run changes these ({len(hand)}):")
        for _, edit in hand:
            print(f"  {edit}")


def _cause(exc):
    name = getattr(exc, "filename2", None) or getattr(exc, "filename", None)
    folder = os.path.dirname(str(name)) if name else ""
    if folder and os.path.isdir(folder) and not os.access(folder, os.W_OK):
        return f"The folder {folder} is read-only for you: change its permissions"
    return ("Something holds the file (a viewer, an editor, a sync client) or its permissions "
            "forbid the change: close or fix that")


def run(root, apply=False, allow_dirty=False):
    vault = vault_of(root)
    if vault is None:
        raise Stop(f"{root} is not a brainia folder (no vault/ and no map.md)")
    print(f"brainia folder: {root}")
    # Before anything is planned: moving a tree onto itself would delete the only copy.
    for old in (vault / OLD, root / OLD):
        for new in (vault / NEW, root / NEW):
            if _same_place(old, new):
                raise Stop(f"{old} and {new} are the same place (one is a link to the other, or "
                           "inside it). Nothing was written. Remove the link, not the folder it "
                           "leads to, then run this again")
    todo = pending(root)
    plan = Plan(root)
    hand = by_hand(root, plan)
    if not todo:
        # Migrated: newer notes may name anything they like. List it, write nothing.
        print("nothing to migrate")
        for path, (_, count) in sorted(plan.writes.items()):
            print(f"  left alone: {plan.rel(path)}: names the old folders or keys ({count})")
        for note in plan.notes:
            print(f"  left alone: {note}")
        return 0
    if plan.problems:
        for problem in plan.problems:
            print(f"  link     {problem}")
        raise Stop("nothing was written. Replace or remove these links, then run this again")
    if plan.collisions:
        for source, destination in plan.collisions:
            print(f"  conflict {plan.rel(source)} and {plan.rel(destination)} differ")
        raise Stop("both the old and the new place hold these, with different content. Nothing was "
                   "written. Merge or rename one of each pair, then run this again")
    if not apply:
        report(plan, applied=False)
    dirty = [] if allow_dirty else plan.dirty()
    if dirty:
        for path in dirty:
            print(f"  uncommitted: {plan.rel(path)}")
        message = ("these files would be rewritten and have changes git does not hold. Commit them, "
                   "or pass --allow-dirty")
        if apply:
            raise Stop(message + ". Nothing was written")
        print("note: --apply will refuse: " + message)
    if not apply:
        _report_by_hand(hand)
        print("dry run: nothing was written. Run again with --apply to do it.")
        return 0
    try:
        plan.apply()
    except OSError as exc:
        raise Stop(f"stopped part way: {exc}. Nothing is lost. {_cause(exc)}, then run this "
                   "again to finish")
    report(plan, applied=True)
    _report_by_hand(hand)
    agents = root / "AGENTS.md"
    if agents.is_file() and b"<!-- brainia:start -->" in agents.read_bytes():
        print("To bring the brainia block of AGENTS.md up to date, run from a buistack clone: "
              f'python brainia/install.py --instance "{root}" --light --update-block')
    print("Instruction files outside this folder that name fronts/ are yours to update.")
    if hand:
        raise Stop("the migration stays pending until you make the edit(s) listed under \"by hand\"")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="migrate_areas.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="write the changes (default: dry run)")
    parser.add_argument("--root", help="the brainia folder (default: the one holding this script)")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="rewrite files that have uncommitted changes")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    root = Path(args.root).expanduser() if args.root else Path(__file__).parent.parent
    try:
        return run(root.resolve(), args.apply, args.allow_dirty)
    except Stop as exc:
        print(f"error: {exc}.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
