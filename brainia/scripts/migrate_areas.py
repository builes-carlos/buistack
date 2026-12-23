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
  - rewrites references to the old paths in your notes and templates (wikilinks, markdown
    links, backticked paths, table cells and frontmatter values that are paths), a
    vault/fronts/ path written in plain text or in a comment, and the frontmatter keys
    front:, front_id: and active_fronts:. Ordinary prose, URLs, fenced code and other
    folders called fronts are left alone, and listed when they look relevant.

It rewrites first and moves vault/fronts/ last, so an interrupted run leaves that folder in
place: the validator keeps failing and running this again finishes the job. Nothing is copied:
every file is rewritten in place and then renamed. Standard library only, Python 3.8+.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

sys.dont_write_bytecode = True

OLD, NEW = "fronts", "areas"
KEYS = {"front": "area", "front_id": "area_id", "active_fronts": "active_areas"}
# The packs 6.x shipped. An edited one is kept beside the new pack, never over it.
SHIPPED_PACKS = frozenset(
    f"{n}.md" for n in ("_profile-template", "_template", "biz", "career", "code", "finances",
                        "health", "learning", "people", "personal", "strategy", "work"))
# Retired before 7.0.0 and left in fronts/ by the updater when edited: not moved.
OLD_RETIRED = re.compile(r"^(code|work)/(profiles|skills)/")
JUNK = frozenset({".DS_Store", "Thumbs.db", "desktop.ini"})
STATE = ".activated.json"
SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]+:")
# vault/fronts/ written in plain text (an HTML comment included), with nothing path-like before
# it. "skip" consumes what the other rules decide on (code spans, links) and URLs.
PLAIN = re.compile(r"(?P<skip>(?P<tick>`+).+?(?P=tick)|\[\[[^\]\n]*\]\]|\]\([^)\n]*\)"
                   r"|^ {0,3}\[[^\]\n]+\]:.*|[^\s`]*://[^\s`]*)"
                   r"|(?<![\w./\\~:%$@+-])vault/fronts/")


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


def _files(folder):
    """Every file and linked folder under folder, as paths relative to it."""
    found = []
    for base, dirs, files in os.walk(folder):
        links = [d for d in dirs if (Path(base) / d).is_symlink()]
        for name in files + links:
            found.append((Path(base) / name).relative_to(folder).as_posix())
    return sorted(found)


def pending(root):
    """What still sits in the old place, as short descriptions. Empty when migrated."""
    root = Path(root)
    vault = vault_of(root)
    found = []
    if vault is not None and os.path.lexists(vault / OLD):
        found.append((vault / OLD).relative_to(root).as_posix() + "/")
    if vault != root and (root / OLD).is_dir():
        mine = [f for f in _files(root / OLD)
                if not OLD_RETIRED.match(f) and Path(f).name not in JUNK]
        if mine:
            found.append(f"{OLD}/ ({', '.join(mine[:3])}{', ...' if len(mine) > 3 else ''})")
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

        line = re.sub(r"\[\[(?P<t>[^\]|#\n]+)", lambda m: sub(m, True), line)
        line = re.sub(r"\]\(\s*(?P<t><[^>\n]*>|[^)\s]+)", sub, line)
        line = re.sub(r"^ {0,3}\[[^\]\n]+\]:[ \t]+(?P<t><[^>\n]*>|\S+)", sub, line)
        line = re.sub(r"`(?P<t>[^`\n]+)`", lambda m: sub(m) if _is_path(m.group("t")) else m.group(0), line)
        if line.lstrip().startswith("|"):
            line = re.sub(r"(?<=\|)[ \t]*(?P<t>[^|`\[\]\n]+?)[ \t]*(?=\|)",
                          lambda m: sub(m) if _is_path(m.group("t")) else m.group(0), line)
        return line

    def plain(self, line, count):
        # In a folder that is itself the vault, vault/ is this tree only if that is its name.
        if not self.vault and self.root.name != "vault":
            return line

        def sub(match):
            if match.group("skip"):
                return match.group(0)
            count[0] += 1
            return f"vault/{NEW}/"
        return PLAIN.sub(sub, line)

    def text(self, text, folder):
        """(new text, number of changes, lines that still mention the old paths)."""
        lines = text.splitlines(keepends=True)
        count, mentions, out = [0], [], []
        end = 0
        if lines and lines[0].strip() == "---":
            end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), 0)
        keys = {l.split(":")[0] for l in lines[1:end] if ":" in l}
        fence = None
        for number, line in enumerate(lines):
            if 0 < number < end:
                m = re.match(r"^(front|front_id|active_fronts)(?=[ \t]*:)", line)
                if m and KEYS[m.group(1)] not in keys:
                    line = KEYS[m.group(1)] + line[m.end():]
                    count[0] += 1
                elif m:
                    mentions.append((number + 1, f"both {m.group(1)}: and {KEYS[m.group(1)]}: are present"))

                def value(match):
                    new = self.path(match.group(0), folder)
                    if new != match.group(0):
                        count[0] += 1
                    return new
                line = self.line(line, folder, count)
                line = re.sub(r"""[^\s\[\]{}(),'"`|]*fronts[/\\][^\s\[\]{}(),'"`|]*""", value, line)
            else:
                mark = re.match(r"^ {0,3}(```+|~~~+)", line)
                if fence:
                    if mark and mark.group(1).startswith(fence):
                        fence = None
                elif mark:
                    fence = mark.group(1)
                else:
                    line = self.plain(self.line(line, folder, count), count)
            if re.search(r"(?<![\w-])fronts[/\\]|/front-sync\b", line):
                mentions.append((number + 1, line.strip()[:120]))
            out.append(line)
        return "".join(out), count[0], mentions


def _is_path(text):
    """A code span or table cell that is one path, not a command or a sentence."""
    return bool(re.match(r"^(\.{0,2}[/\\])*([\w.<>{}*%-]+[/\\])?(vault[/\\])?fronts[/\\]", text))


def read_text(path):
    """(text, encoding, bom) or None when the file cannot be decoded."""
    raw = path.read_bytes()
    for bom, encoding in ((b"\xef\xbb\xbf", "utf-8"), (b"\xff\xfe", "utf-16-le"),
                          (b"\xfe\xff", "utf-16-be"), (b"", "utf-8")):
        if raw.startswith(bom):
            try:
                return raw[len(bom):].decode(encoding), encoding, bom
            except UnicodeDecodeError:
                return None


def write_bytes(path, data):
    """Replace a file in one step, so an interrupted run never leaves half a file."""
    temp = path.with_name(path.name + ".migrating.tmp")
    try:
        temp.write_bytes(data)
        if path.exists():
            shutil.copymode(path, temp)
        os.replace(temp, path)
    finally:
        if temp.exists():
            temp.unlink()


# --------------------------------------------------------------------------
# Planning
# --------------------------------------------------------------------------

class Plan:
    def __init__(self, root):
        self.root = root
        self.vault = vault_of(root)
        self.writes = {}      # path -> (bytes, number of changes)
        self.moves = []       # (source, destination)
        self.drops = []       # (source, identical destination)
        self.state = None     # merged .activated.json, or None
        self.notes = []       # reported and left alone
        self.collisions = []
        self.rewriter = Rewriter(root, self.vault)
        self._plan_rewrites()
        self._plan_packs()
        self._plan_tree()

    def rel(self, path):
        return path.relative_to(self.root).as_posix()

    def _retired(self):
        script = self.root / "brainia-update.sh"
        if not script.is_file():
            return set()
        block = re.search(r"^RETIRED_FILES=\((.*?)^\)", script.read_text(encoding="utf-8"), re.M | re.S)
        return {p for e in re.findall(r'"([^"]+)"', block.group(1) if block else "") for p in e.split()}

    def _candidates(self):
        root, vault, seen = self.root, self.vault, []
        folders = [vault, root / "06-templates", root / NEW, root / ".claude" / "skills"]
        if vault != root:
            folders.append(root / OLD)
        retired = self._retired()
        for folder in folders:
            if not folder.is_dir():
                continue
            # os.walk does not enter linked folders, but the old tree may itself be one.
            walk = [folder]
            if folder == vault and (vault / OLD).is_symlink():
                walk.append(vault / OLD)
            for top in walk:
                for f in _files(top):
                    path = top / f
                    rel = self.rel(path)
                    if not path.is_file() or path.suffix.lower() != ".md" or rel.startswith(".claude/skills/") and rel in retired:
                        continue
                    if folder == root / OLD and OLD_RETIRED.match(f):
                        continue
                    seen.append(path)
        seen += [root / n for n in ("AGENTS.md", "CLAUDE.md", "CLAUDE.local.md")
                 if vault != root and (root / n).is_file()]
        return sorted(set(seen))

    def _plan_rewrites(self):
        for path in self._candidates():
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
        if ignore.is_file():
            raw = ignore.read_bytes()
            old, new = f"{OLD}/{STATE}".encode(), f"{NEW}/{STATE}".encode()
            lines = raw.split(b"\n")
            if old in (l.strip() for l in lines) and new not in (l.strip() for l in lines):
                eol = b"\r\n" if b"\r\n" in raw else b"\n"
                end = b"" if raw.endswith(b"\n") else eol
                self.writes[ignore] = (raw + end + new + eol, 1)
        others = [p for p in (self.vault / ".obsidian").glob("*.json")]
        others += list(self.vault.rglob("*.canvas"))
        for path in sorted(others):
            if re.search(rb"(?<![\w-])fronts[/\\\"]", path.read_bytes()):
                self.notes.append(f"{self.rel(path)}: mentions fronts, not rewritten (change it in the app)")
        if (self.root / ".claude" / "skills" / "front-sync" / "SKILL.md").is_file():
            self.notes.append(".claude/skills/front-sync/: your edited copy of the old skill still reads "
                              "fronts/; port your changes to /area-sync, then delete it")

    def _move(self, source, destination):
        for parent in destination.parents:
            if parent == self.root:
                break
            if parent.exists() and not parent.is_dir():
                self.collisions.append((source, parent))
                return
        if not os.path.lexists(destination):
            self.moves.append((source, destination))
        elif source.is_file() and destination.is_file() and \
                destination.read_bytes() in (source.read_bytes(), self.writes.get(source, (None,))[0]):
            self.drops.append((source, destination))
        elif source.name in JUNK:
            self.drops.append((source, destination))
        else:
            self.collisions.append((source, destination))

    def _plan_packs(self):
        old, new = self.root / OLD, self.root / NEW
        if self.vault == self.root or not old.is_dir():
            return
        retired_kept = []
        for f in _files(old):
            source = old / f
            if OLD_RETIRED.match(f):
                retired_kept.append(f"{OLD}/{f}")
            elif f == STATE:
                self.state = self._merged_state(source, new / f)
            elif f in SHIPPED_PACKS and (new / f).is_file() and \
                    self.writes.get(source, (source.read_bytes(),))[0] != (new / f).read_bytes() \
                    and source.read_bytes() != (new / f).read_bytes():
                stem = f[:-3].lstrip("_")
                aside = new / f"_{stem}.yours.md"
                self._move(source, aside)
                self.notes.append(f"{OLD}/{f}: you edited this shipped pack; it is kept as "
                                  f"{self.rel(aside)}, merge what you want into {NEW}/{f}")
            else:
                self._move(source, new / f)
        for f in retired_kept:
            self.notes.append(f"{f}: retired before 7.0.0, left where it is (yours to delete)")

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
        if old.is_symlink():
            self._move(old, new)
        elif not old.is_dir():
            self.collisions.append((old, new))
        else:
            for f in _files(old):
                self._move(old / f, new / f)

    def empty(self):
        return not (self.writes or self.moves or self.drops or self.state is not None
                    or pending(self.root))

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
        for path, (data, _) in self.writes.items():
            write_bytes(path, data)
        if self.state is not None:
            (self.root / NEW).mkdir(exist_ok=True)
            write_bytes(self.root / NEW / STATE, self.state)
            (self.root / OLD / STATE).unlink()
        tree = self.vault / OLD
        # Packs first: vault/fronts is what the guard and the validator look at, so it goes last.
        in_tree = lambda pair: pair[0] == tree or tree in pair[0].parents
        for source, destination in sorted(self.moves, key=in_tree):
            destination.parent.mkdir(parents=True, exist_ok=True)
            os.rename(source, destination)
        for source, _ in sorted(self.drops, key=in_tree):
            source.unlink()
        for folder in ([self.root / OLD] if self.vault != self.root else []) + [tree]:
            if folder.is_dir() and not folder.is_symlink():
                _remove_empty(folder, self.vault / NEW if folder == tree else None)


def _remove_empty(folder, mirror):
    """Remove the folders left empty, recreating empty ones of the vault under their new name."""
    for child in sorted(folder.iterdir()):
        if child.is_dir() and not child.is_symlink():
            _remove_empty(child, mirror / child.name if mirror else None)
        elif child.name in JUNK:
            child.unlink()
    if not any(folder.iterdir()):
        if mirror:
            mirror.mkdir(parents=True, exist_ok=True)
        folder.rmdir()


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def report(plan, applied):
    moved = len(plan.moves) + len(plan.drops) + (plan.state is not None)
    references = sum(n for _, n in plan.writes.values())
    will = "" if applied else "would be "
    print(f"{moved} file(s) {will}moved, {len(plan.writes)} file(s) {will}rewritten "
          f"({references} change(s))")
    for source, destination in plan.moves:
        print(f"  move     {plan.rel(source)} -> {plan.rel(destination)}")
    for source, destination in plan.drops:
        print(f"  remove   {plan.rel(source)} (already at {plan.rel(destination)})")
    for path, (_, count) in sorted(plan.writes.items()):
        print(f"  rewrite  {plan.rel(path)} ({count})")
    if plan.notes:
        print(f"left alone, for you to check ({len(plan.notes)}):")
        for note in plan.notes:
            print(f"  {note}")


def run(root, apply=False, allow_dirty=False):
    if vault_of(root) is None:
        raise Stop(f"{root} is not a brainia folder (no vault/ and no map.md)")
    print(f"brainia folder: {root}")
    plan = Plan(root)
    if plan.collisions:
        for source, destination in plan.collisions:
            print(f"  conflict {plan.rel(source)} and {plan.rel(destination)} differ")
        raise Stop("both the old and the new place hold these, with different content. Nothing was "
                   "written. Merge or rename one of each pair, then run this again")
    if plan.empty():
        print("nothing to migrate")
        for note in plan.notes:
            print(f"  left alone: {note}")
        return 0
    if not apply:
        report(plan, applied=False)
    dirty = plan.dirty()
    if dirty and not allow_dirty:
        for path in dirty:
            print(f"  uncommitted: {plan.rel(path)}")
        message = ("these files would be rewritten and have changes git does not hold. Commit them, "
                   "or pass --allow-dirty")
        if apply:
            raise Stop(message + ". Nothing was written")
        print("note: --apply will refuse: " + message)
    if not apply:
        print("dry run: nothing was written. Run again with --apply to do it.")
        return 0
    try:
        plan.apply()
    except OSError as exc:
        raise Stop(f"stopped part way: {exc}. Nothing is lost. Close whatever holds the file "
                   "(a viewer, a sync client) and run this again to finish")
    report(plan, applied=True)
    agents = root / "AGENTS.md"
    if agents.is_file() and b"<!-- brainia:start -->" in agents.read_bytes():
        print("To bring the brainia block of AGENTS.md up to date, run from a buistack clone: "
              f'python brainia/install.py --instance "{root}" --light --update-block')
    print("Instruction files outside this folder that name fronts/ are yours to update.")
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
