"""
Safe handling of a person's files, shared by the migrations (migrate_areas.py and
migrate_layout.py): links and junctions, read-only files, atomic replace, encodings,
uncommitted work. Standard library only, Python 3.8+.
"""
import bisect
import hashlib
import os
import re
import stat
import subprocess
from pathlib import Path

JUNK = frozenset({".DS_Store", "Thumbs.db", "desktop.ini"})
# What a file being rewritten is called until it replaces the original.
TEMP = ".brainia-migrating.tmp"
# Neither can cross a colon or a closing quote, so a long line stays linear.
YAML_KEY = re.compile(r"""(?:"[^"\n]*"|'[^'\n]*'|\w[\w .()/+&'-]*):(?:\s|$)""")
QUOTE = re.compile(r"""[ \t]*(?:- +)?(?:(?:"[^"\n]*"|'[^'\n]*'|[^:"'\n]*):[ \t]+)?(["'])""")
CLOSES = {'"': re.compile(r'[^"\\]*(?:\\.[^"\\]*)*"'), "'": re.compile(r"[^']*(?:''[^']*)*'(?!')")}


class Stop(Exception):
    """A reason to end the run before (or without further) writing."""


def is_link(path):
    """A symlink, a Windows junction or another reparse point that stands for a different path.
    Cloud placeholders (OneDrive, iCloud) are reparse points too, and are ordinary files."""
    try:
        info = os.lstat(path)
    except OSError:
        return False
    # Bit 29 of a reparse tag marks a name surrogate: symlinks and mount points have it.
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_reparse_tag", 0) & 0x20000000)


def list_files(folder):
    """Every file and link under folder, as paths relative to it. Links are not entered."""
    found = []
    for base, dirs, files in os.walk(folder):
        links = [d for d in dirs if is_link(Path(base) / d)]
        dirs[:] = [d for d in dirs if d not in links]
        for name in files + links:
            found.append((Path(base) / name).relative_to(folder).as_posix())
    return sorted(found)


def same_place(one, other):
    """True when two folders are one, or one holds the other, however the links spell it."""
    if not (os.path.exists(one) and os.path.exists(other)):
        return False
    if os.path.samefile(one, other):
        return True
    a, b = (os.path.normcase(os.path.realpath(p)) + os.sep for p in (one, other))
    return a.startswith(b) or b.startswith(a)


def normalized(data):
    return data.replace(b"\r\n", b"\n")


def frontmatter_end(lines):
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


def fence(line):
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


def decided_elsewhere(line):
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


def held(path):
    """Why path cannot be moved or replaced right now, or None. Asks without changing it."""
    if os.name != "nt":
        flags = getattr(os.lstat(path), "st_flags", 0)
        if flags & (stat.UF_IMMUTABLE | stat.SF_IMMUTABLE):
            return "it is locked"
        parent = os.path.dirname(os.path.abspath(path))
        return None if os.access(parent, os.W_OK | os.X_OK) else "its folder is read-only"
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                   ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD,
                                   wintypes.HANDLE]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    full = os.path.abspath(path)
    if len(full) > 240 and not full.startswith("\\\\"):
        full = "\\\\?\\" + full
    # DELETE access, sharing everything: what a rename needs. Fails when another program
    # holds the file without letting it be renamed.
    handle = kernel.CreateFileW(full, 0x00010000, 7, None, 3, 0x02200000, None)
    if handle == wintypes.HANDLE(-1).value:
        error = ctypes.get_last_error()
        return {32: "another program holds it open", 33: "another program holds it open",
                5: "permission is denied"}.get(error)
    kernel.CloseHandle(handle)
    return None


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


def remove_empty(folder, mirror):
    """Remove the folders left empty, recreating empty ones of the vault under their new name."""
    for child in sorted(folder.iterdir()):
        if child.is_dir() and not is_link(child):
            remove_empty(child, mirror / child.name if mirror else None)
        elif child.name in JUNK:
            discard(child)
    if not any(folder.iterdir()):
        if mirror:
            mirror.mkdir(parents=True, exist_ok=True)
        discard(folder)


def cause(exc):
    name = getattr(exc, "filename2", None) or getattr(exc, "filename", None)
    folder = os.path.dirname(str(name)) if name else ""
    if folder and os.path.isdir(folder) and not os.access(folder, os.W_OK):
        return f"The folder {folder} is read-only for you: change its permissions"
    return ("Something holds the file (a viewer, an editor, a sync client) or its permissions "
            "forbid the change: close or fix that")


def dirty_files(paths):
    """Those of paths whose current content is in no commit of the git repo holding them."""
    repos = {}
    for path in paths:
        for folder in path.parents:
            if (folder / ".git").exists():
                repos.setdefault(folder, []).append(path)
                break
    found = []
    for repo, mine in repos.items():
        names = [p.relative_to(repo).as_posix() for p in mine]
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
        found += [p for p, n, h in zip(mine, names, hashes) if committed.get(n) != h]
    return sorted(found)
