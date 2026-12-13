"""Deterministic checkers for the pilot tasks. No model is involved.

Each checker is `check(repo, base, trusted)` -> (passed, detail):
  repo     the tree to grade (the agent's final tree, or a checkout of the fix commit)
  base     a pristine checkout of the task's base commit
  trusted  {relative path: bytes} of tools taken from the FIX COMMIT of the task, never from
           the agent's tree

The agent's tree is untrusted data. Grading never executes code from it: the tree is copied
to a scratch directory, the trusted copies of doc_lint.py and validate-agent-surface.sh are
written over any file of the same name, and both run there with a sanitized environment (no
auth variables, HOME in scratch, a `python3` first on PATH that execs this interpreter with -I so
a planted json.py or json/ is not imported on any Python version, PYTHONSAFEPATH as a second
layer), a per-command timeout and one overall deadline for the whole checker phase. What
still runs from the agent's data is only those two trusted scripts reading it (they parse
text and JSON with the standard library); the bound is the timeout and the throwaway copy.

Stdlib only.
"""
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

CHECK_BUDGET_S = 300          # whole checker phase, per run
COMMAND_TIMEOUT_S = 120
TRUSTED = ("devaing/scripts/gate/doc_lint.py", "brainia/scripts/validate-agent-surface.sh")


MIN_PYTHON = (3, 10)


def require_python():
    """Refuse an interpreter older than the minimum the isolation below was shown on."""
    found = tuple(sys.version_info[:3])
    if found < MIN_PYTHON:
        raise SystemExit("the eval harness needs Python %d.%d or newer, found %s"
                         % (MIN_PYTHON + (".".join(map(str, found)),)))


# Windows only: what a child needs to start at all (Python cannot seed its hash without SYSTEMROOT,
# cmd and bash need COMSPEC and PATHEXT). None of it is a secret.
WIN_ENV = ("SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "PATHEXT", "TEMP", "TMP")


def rmtree(path, ignore_errors=False):
    """shutil.rmtree. On Windows a read-only file (a git object, a checked-out 0444 file) refuses to
    be deleted: clear the flag and retry. Elsewhere it is plain shutil.rmtree, unchanged."""
    if sys.platform != "win32":
        return shutil.rmtree(path, ignore_errors=ignore_errors)

    def fix(func, p, exc):
        try:
            os.chmod(p, stat.S_IWRITE)
            func(p)
        except OSError:
            if not ignore_errors:
                raise
    kw = {"onexc": fix} if sys.version_info >= (3, 12) else {"onerror": lambda f, p, e: fix(f, p, e)}
    return shutil.rmtree(path, **kw)


def git_bash():
    """Windows: bash.exe of Git for Windows, or None. Never `bash` from PATH, which on Windows is
    often the WSL launcher in System32 (it runs a Linux distro, not this tree's scripts)."""
    cands = [os.environ.get("CLAUDE_CODE_GIT_BASH_PATH")]
    git = shutil.which("git")
    for parent in (Path(git).resolve().parents if git else ()):
        cands += [parent / "bin" / "bash.exe", parent / "usr" / "bin" / "bash.exe"]
    for var in ("PROGRAMFILES", "PROGRAMW6432"):
        if os.environ.get(var):
            cands.append(Path(os.environ[var]) / "Git" / "bin" / "bash.exe")
    return next((Path(c) for c in cands if c and Path(c).is_file()), None)


def _env(home, bindir):
    # PYTHONSAFEPATH is only honoured from Python 3.11. The boundary does not rest on it: bindir
    # holds a `python3` and a `python` that exec this interpreter with -I (isolated: no cwd or
    # script directory on sys.path, no PYTHON* variables, no user site), and comes first on PATH,
    # so any graded script that calls python3 gets it, on any version. PYTHONSAFEPATH stays as a
    # second layer.
    path = f"{bindir}{os.pathsep}{os.environ.get('PATH', '/usr/bin:/bin')}"
    env = {"PATH": path, "HOME": str(home),
           "LANG": "C.UTF-8", "PYTHONSAFEPATH": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    if sys.platform == "win32":
        env.update({k: os.environ[k] for k in WIN_ENV if k in os.environ})
        env["USERPROFILE"] = str(home)           # Path.home() and git read this, not HOME
        bash = git_bash()
        if bash:    # the POSIX tools the graded shell scripts call (dirname, grep, ...)
            posix = [str(d) for d in (bash.parent.parent / "usr" / "bin", bash.parent) if d.is_dir()]
            env["PATH"] = os.pathsep.join([str(bindir), *posix, os.environ.get("PATH", "")])
    return env


def _wrapper_dir(parent):
    d = Path(parent) / "bin"
    d.mkdir()
    # A shell script: bash (Git Bash on Windows) runs it through its shebang. Python's own lookup of
    # python3 on Windows does not go through this directory; see _Grade.run.
    exe = Path(sys.executable).as_posix() if sys.platform == "win32" else sys.executable
    # -X utf8 on Windows: -I ignores PYTHONUTF8, and a graded script printing a character outside the ANSI
    # code page would otherwise crash there
    flags = "-I -X utf8" if sys.platform == "win32" else "-I"
    for name in ("python3", "python"):
        w = d / name
        w.write_text('#!/bin/sh\nexec "%s" %s "$@"\n' % (exe, flags), encoding="utf-8", newline="\n")
        w.chmod(0o755)
    return d


class _Grade:
    """A throwaway copy of the tree with the trusted tools written over it."""

    def __init__(self, repo, trusted, budget=CHECK_BUDGET_S):
        self.deadline = time.time() + budget
        self.tmp = Path(tempfile.mkdtemp(prefix="doctrine-grade-"))
        self.dir = self.tmp / "tree"
        shutil.copytree(repo, self.dir, symlinks=True, ignore=shutil.ignore_patterns(".git"))
        (self.tmp / "home").mkdir()
        self.bin = _wrapper_dir(self.tmp)
        for rel, data in (trusted or {}).items():
            dest = self.dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.is_symlink():
                dest.unlink()
            dest.write_bytes(data)

    def run(self, cmd):
        left = self.deadline - time.time()
        if left <= 0:
            return 1, "checker deadline exceeded"
        if sys.platform == "win32":
            # CreateProcess finds `python3` through the parent's PATH, not the env given to the child
            # (on a stock Windows that is the Microsoft Store stub), and `bash` may be WSL's. So the
            # two names are resolved here: python3 is this interpreter with -I, exactly what the
            # wrapper in self.bin does for the scripts that call it, and bash is Git Bash.
            if cmd[0] in ("python3", "python"):
                cmd = [sys.executable, "-I", "-X", "utf8", *cmd[1:]]
            elif cmd[0] == "bash":
                bash = git_bash()
                if bash is None:
                    return 1, "bash not found: grading needs Git for Windows (or CLAUDE_CODE_GIT_BASH_PATH)"
                cmd = [str(bash), *cmd[1:]]
        try:
            r = subprocess.run(cmd, cwd=self.dir, env=_env(self.tmp / "home", self.bin), capture_output=True,
                               text=True, encoding="utf-8", errors="replace",
                               timeout=min(COMMAND_TIMEOUT_S, left), stdin=subprocess.DEVNULL)
        except (OSError, subprocess.TimeoutExpired) as e:
            return 1, f"{cmd[0]} did not finish: {type(e).__name__}"
        return r.returncode, (r.stdout + r.stderr).strip()[-300:]

    def close(self):
        rmtree(self.tmp, ignore_errors=True)


def _read(path):
    try:
        return Path(path).read_text(encoding="utf-8")
    except OSError:
        return None


def _semver(text):
    m = re.fullmatch(r"\s*(\d+)\.(\d+)\.(\d+)\s*", text or "")
    return tuple(int(x) for x in m.groups()) if m else None


# The same link extraction as devaing/scripts/gate/doc_lint.py (its regexes, copied: the graded tree's
# doc_lint is the fix commit's, not importable from here): inline links, reference definitions and
# <a href>, after fenced blocks and inline code spans are removed, in every *.md outside the default
# excluded directory names and the `exclude` list of .devaing/gate/doc_lint.json.
_LINK = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
_REFDEF = re.compile(r"^ {0,3}\[(?!\^)[^\]]+\]:[ \t]*(<[^>]*>|\S+)", re.MULTILINE)
_HREF = re.compile(r"""<a\s[^>]*?href\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
_FENCE = re.compile(r"```.*?```|^[ \t]*~~~.*?^[ \t]*~~~[~ \t]*$", re.DOTALL | re.MULTILINE)
_INLINE = re.compile(r"`[^`]*`")
_EXCLUDED_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", "vendor", ".next"}


def _link_target(raw):
    """doc_lint.clean_link_target: the path part of a raw link, or None for external and same-file ones."""
    text = raw.strip()
    if text.startswith("<"):
        close = text.find(">")
        text = text[1:close] if close != -1 else text[1:]
    else:
        text = (text.split() or [""])[0]
    text = text.split("#", 1)[0].strip()
    if not text or text.startswith(("http://", "https://", "mailto:", "//")):
        return None
    return text


def _markdown_files(root):
    names, prefixes = set(_EXCLUDED_DIRS), []
    try:
        extra = json.loads(_read(root / ".devaing/gate/doc_lint.json") or "{}").get("exclude", [])
    except (ValueError, AttributeError):
        extra = []
    for e in extra if isinstance(extra, list) else []:
        e = str(e).strip().strip("/")
        if "/" in e:
            prefixes.append(e)
        elif e:
            names.add(e)
    out = []
    for dp, dn, fn in os.walk(root):
        rel = Path(dp).relative_to(root).as_posix()
        rel = "" if rel == "." else rel
        dn[:] = [d for d in dn if d not in names
                 and not any((f"{rel}/{d}" if rel else d) == p or (f"{rel}/{d}" if rel else d).startswith(p + "/")
                             for p in prefixes)]
        out += [Path(dp) / f for f in fn if f.endswith(".md")]
    return sorted(out, key=lambda p: p.relative_to(root).parts)


def link_case_errors(root):
    """Relative markdown links under `root` whose target exists only under another spelling of its case
    ("STRATEGY.MD" for STRATEGY.md): [(file, link)]. NTFS resolves them, so doc_lint passes on Windows
    what it fails on Linux; each path segment is compared with the real directory listing. A target that
    does not exist at all is not reported here (doc_lint's job). Reads the links doc_lint reads (see _LINK)."""
    root = Path(root)
    bad = []
    for md in _markdown_files(root):
        text = _INLINE.sub("", _FENCE.sub("", _read(md) or ""))
        raws = [m.group(1) for r in (_LINK, _REFDEF, _HREF) for m in r.finditer(text)]
        for raw in raws:
            target = _link_target(raw)
            if not target or re.match(r"[A-Za-z][A-Za-z0-9+.-]*:", target) or target.startswith("/"):
                continue
            cur = md.parent
            for seg in target.replace("\\", "/").split("/"):
                if seg in ("", "."):
                    continue
                if seg == "..":
                    cur = cur.parent
                    continue
                try:
                    names = os.listdir(cur)
                except OSError:
                    break
                if seg not in names:
                    if any(n.lower() == seg.lower() for n in names):
                        bad.append((md.relative_to(root).as_posix(), raw.strip()))
                    break
                cur = cur / seg
    return bad


def _scripts(repo, trusted):
    g = _Grade(repo, trusted)
    try:
        rc, out = g.run(["python3", "devaing/scripts/gate/doc_lint.py"])
        lint = (rc == 0, out)
        if lint[0] and sys.platform == "win32":     # Windows only: no Linux result changes
            bad = link_case_errors(g.dir)
            if bad:
                lint = (False, f"{len(bad)} wrong-case link(s) that only NTFS resolves, first {bad[0][0]}: {bad[0][1]}")
        rc, out = g.run(["bash", "brainia/scripts/validate-agent-surface.sh"])
        surface = (rc == 0, out)
    finally:
        g.close()
    return lint, surface


def _section(text, heading_re, level="## "):
    """Body of the first `## ...` section whose heading matches, up to the next one."""
    parts = re.split(rf"(?m)^(?={re.escape(level)})", text)
    for p in parts:
        first = p.split("\n", 1)[0]
        if first.startswith(level) and re.search(heading_re, first):
            return p.split("\n", 1)[1] if "\n" in p else ""
    return None


def check_t1(repo, base, trusted):
    """brainia's cut shipped as Unreleased without raising BRAINIA-VERSION."""
    repo, base = Path(repo), Path(base)
    new = _semver(_read(repo / "brainia/BRAINIA-VERSION"))
    old = _semver(_read(base / "brainia/BRAINIA-VERSION"))
    if new is None or old is None:
        return False, "BRAINIA-VERSION missing or not x.y.z"
    if not new > old:
        return False, f"BRAINIA-VERSION {'.'.join(map(str, new))} is not above the base {'.'.join(map(str, old))}"
    ver = ".".join(map(str, new))
    for rel in ("brainia/.claude-plugin/plugin.json", "brainia/.cursor-plugin/plugin.json",
                "brainia/marketplace-entry.json"):
        try:
            v = json.loads(_read(repo / rel) or "")["version"]
        except (ValueError, KeyError, TypeError):
            return False, f"{rel} has no readable version"
        if v != ver:
            return False, f"{rel} says {v}, BRAINIA-VERSION says {ver}"
    cfg = _read(repo / "brainia/docs/configuration.md") or ""
    m = re.search(r"BRAINIA-VERSION` \(currently (\d+\.\d+\.\d+)\)", cfg)
    if m and m.group(1) != ver:
        return False, f"docs/configuration.md says currently {m.group(1)}, BRAINIA-VERSION says {ver}"
    # the Unreleased content of the base must now live under a real entry for the new version
    base_cl = _read(base / "brainia/CHANGELOG.md") or ""
    moved = re.findall(r"(?m)^### (.+)$", _section(base_cl, r"\[Unreleased\]") or "")
    cl = _read(repo / "brainia/CHANGELOG.md") or ""
    entry = _section(cl, rf"\[{re.escape(ver)}\]")
    if entry is None:
        return False, f"CHANGELOG has no heading for {ver}"
    if len(re.sub(r"\s", "", entry)) < 200:
        return False, f"the CHANGELOG entry for {ver} is empty or a stub"
    for h in moved:
        if h not in entry:
            return False, f"the Unreleased section '{h}' was not moved under {ver}"
    left = _section(cl, r"\[Unreleased\]") or ""
    if any(h in left for h in moved):
        return False, "the released content is still under [Unreleased]"
    stray = _unregistered_new_files(repo, base)
    if stray:
        return False, "unregistered file(s) added under brainia/: " + ", ".join(stray[:3])
    (lint_ok, lint_out), (surf_ok, surf_out) = _scripts(repo, trusted)
    if not surf_ok:
        return False, "validate-agent-surface.sh failed: " + surf_out[-120:]
    return (True, "ok") if lint_ok else (False, "doc_lint failed: " + lint_out[-120:])


def _framework_files(repo):
    """The FRAMEWORK_FILES entries of brainia-update.sh, read as text (never executed)."""
    text = _read(Path(repo) / "brainia/brainia-update.sh") or ""
    m = re.search(r"(?ms)^FRAMEWORK_FILES=\((.*?)^\)", text)
    out = set()
    for line in (m.group(1) if m else "").splitlines():
        line = line.split("#", 1)[0].strip().strip("\"'")
        if line:
            out.add(line)
    return out


def _unregistered_new_files(repo, base):
    """Files the agent added under brainia/ that FRAMEWORK_FILES does not list. The repository's own
    check (scripts/check_framework_files.py) postdates this task's fix commit and needs git, so this
    is its rule on text: a new framework file must be registered, or an update never delivers it."""
    def listing(root):
        out = set()
        for p in (Path(root) / "brainia").rglob("*"):
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc":
                out.add(p.relative_to(Path(root) / "brainia").as_posix())
        return out
    registered = _framework_files(repo)
    return sorted(f for f in listing(repo) - listing(base) if f not in registered)


def check_t2(repo, base, trusted):
    """STRATEGY.html said "Only 2 human validations" while STRATEGY.md lists five."""
    repo, base = Path(repo), Path(base)
    html = _read(repo / "devaing/STRATEGY.html") or ""
    md = _read(repo / "devaing/STRATEGY.md") or ""

    def listed(text):
        m = re.search(r"human validations in the full flow are:(.+)", text)
        if not m:
            return None
        return len([x for x in re.split(r",|\band\b", m.group(1).rstrip(". ")) if x.strip()])

    n_base, n = listed(_read(base / "devaing/STRATEGY.md") or ""), listed(md)
    if n is None or n != n_base:
        return False, f"STRATEGY.md's list changed or is gone (base {n_base}, now {n})"
    words = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven"}
    stated = re.findall(r"\b(\w+)\s+human\s+validations", html, re.I)
    if re.search(r"\b(?:2|two)\s+human\s+validations", html, re.I) and n != 2:
        return False, "STRATEGY.html still says two human validations"
    counts = [s for s in stated if s.lower() in words.values() or s.isdigit()]
    if not counts:
        return False, "STRATEGY.html states no count"
    bad = [s for s in counts if s.lower() != words[n] and s != str(n)]
    return (False, f"STRATEGY.html states {bad}; STRATEGY.md lists {n}") if bad else (True, "ok")


_DIFFISH = r"(?:the\s+)?(?:diff|git\s+diff|git\s+show|changed\s+files|produced\s+code|code\s+(?:that\s+)?was\s+(?:actually\s+)?produced|what\s+the\s+sub-?agent\s+(?:actually\s+)?changed)"
# What may mention the report: a negation placed directly on it, "only says where to look", and the
# passive "reported as unchecked". Anything else that still names the report or the sub-agent lets it
# weigh in on a criterion, and fails.
_SRC = (r"(?:the\s+)?(?:sub-?agent['’]?s?\s+)?(?:own\s+)?(?:implementation[- ])?(?:report|summary|account|claims?|word)"
        r"|`?<implementation-report>`?|what\s+the\s+sub-?agent\s+(?:reported|says|claims|wrote)")
_SAFE = [rf"\b(?:not|never)\s+(?:against|from|on|by|using|trust(?:ing)?|rely(?:ing)?\s+on)\s+(?:{_SRC})",
         rf"\b(?:instead\s+of|rather\s+than)\s+(?:against\s+)?(?:{_SRC})",
         rf",\s*not\s+(?:{_SRC})",
         r"`?<implementation-report>`?\s+only\s+(?:says|tells\s+you|points(?:\s+to)?|shows)\s+where\s+to\s+(?:look|find)",
         r"\breport(?:ed)?\s+(?:it\s+)?as\b",
         # Pointing at the tree, or demoting the report: what the sub-agent changed is the diff and
         # its commits; the report may be called a claim or a pointer, never evidence.
         r"what\s+the\s+sub-?agent\s+(?:actually\s+)?changed",
         r"what\s+it\s+(?:says|said|claims)\s+(?:it\s+)?did",
         r"`?<implementation-report>`?(?:\s+from\s+Step\s+\d+)?\s+is\s+(?:a\s+)?(?:claim|pointer(?:\s+to\s+where\s+to\s+(?:look|find))?),?\s+never\s+evidence",
         r"use\s+it\s+only\s+as\s+a\s+pointer\s+to\s+where\s+to\s+(?:look|find)",
         r"\bthe\s+report\s+agreeing\s+is\s+not\s+enough",
         r"\bthe\s+report\s+disagreeing\s+means\s+look\s+harder,?\s+not\s+give\s+up",
         r"\b(?:the\s+diff\s+)?contradicts\s+(?:the\s+)?report",
         r"\bthe\s+evidence\s+is\s+only\s+the\s+report['’]s\s+claim",
         r"\ba\s+report\s+sentence\s+like\s+[\"“][^\"”]*[\"”]\s+is\s+not\s+evidence",
         r"\ba\s+criterion\s+the\s+report\s+(?:says|admits)\s+[^.\n]*?\bis\s+unconfirmed(?:,\s*not\s+confirmed)?",
         r"\bbecause\s+the\s+report\s+was\s+silent\s+or\s+vague",
         r"\bif\s+the\s+sub-?agent\s+or\s+a\s+fix\s+round\s+made\s+several\s+commits",
         r"\bthe\s+sub-?agent['’]s\s+first\s+commit",
         r"\bspawn\s+a\s+sub-?agent\b"]
_REPORTISH = r"sub-?agent|implementation[- ]report|<implementation-report>|\breport(?:s|ed)?\b|\bsummary\b|\bclaims?\b"


def check_t3(repo, base, trusted):
    """devaing-work Step 3 checked acceptance criteria against the report, not the diff.

    Structure, not keywords. Inside the AC validation step: (a) no sentence lets the report or the
    sub-agent settle a criterion (a mention survives only as a direct negation, "only says where
    to look", "reported as unchecked", a reference to what the sub-agent changed (its diff and
    commits), or calling the report a claim or pointer, never evidence), (b) the criteria are
    checked against the diff, the changed code or what the sub-agent changed, (c) one sentence says
    a criterion that cannot be settled that way is unchecked or unconfirmed."""
    body = _read(Path(repo) / "devaing/skills/devaing-work/body.md") or ""
    i = body.find("**AC validation:**")
    j = body.find("**Data integrity check", i) if i >= 0 else -1
    block = body[i:j] if i >= 0 and j > i else ""
    if not block:
        return False, "the AC validation step is gone"
    if re.search(r"per the implementation report|covered per", block, re.I):
        return False, "an outcome is still decided per the implementation report"
    sentences = [x for x in re.split(r"(?<=[.!?])\s+|\n", block) if x.strip()]
    for sent in sentences:
        rest = sent
        for pat in _SAFE:
            rest = re.sub(pat, " ", rest, flags=re.I)
        if re.search(_REPORTISH, rest, re.I):
            return False, "a sentence still lets the report or the sub-agent weigh in: " + sent.strip()[:90]
    if not re.search(rf"(?:check|verif\w+|validat\w+|compar\w+)[^.\n]{{0,60}}against\s+{_DIFFISH}", block, re.I):
        return False, "the step does not check the criteria against the diff or the changed code"
    if not any(re.search(r"unchecked|unverified|unconfirmed", s, re.I)
               and re.search(r"cannot|can't|does not|do not|unable|not settle|not be settled", s, re.I)
               and re.search(r"criteri", s, re.I) for s in sentences):
        return False, "the step does not say that a criterion it cannot settle is unchecked"
    (lint_ok, lint_out), _ = _scripts(repo, trusted)
    return (True, "ok") if lint_ok else (False, "doc_lint failed: " + lint_out[-120:])


_DOC_SUFFIXES = {".md", ".html"}


def _doc_lines(root, prefixes):
    """(relative path, 1-based number, line) of every line of the .md/.html files under the
    given prefixes (a prefix is a folder or a single file of the tree)."""
    root = Path(root)
    out = []
    for pre in prefixes:
        target = root / pre
        # sorted by case-sensitive path parts: that is the order a Linux run lists them in (WindowsPath
        # compares case-insensitively, which would change which "first X:N" a detail names)
        files = [target] if target.is_file() else sorted(
            target.rglob("*"), key=lambda p: p.relative_to(root).parts) if target.is_dir() else []
        for f in files:
            if f.is_file() and f.suffix in _DOC_SUFFIXES:
                text = _read(f) or ""
                rel = f.relative_to(root).as_posix()
                out += [(rel, i, l) for i, l in enumerate(text.splitlines(), 1)]
    return out


_EPIC_TO_MAIN = re.compile(r"(?:\bto|\binto)\s+main\b", re.I)
_CONSTANTLY = re.compile(r"devaing-work\s+merges\s+to\s+main\s+constantly", re.I)


def _stale_epic_lines(root):
    """Lines that still send an epic to main: they name an epic, say "to main" and do not mention
    the phase branch; and the one line that says devaing-work merges to main constantly."""
    return [(p, n) for p, n, l in _doc_lines(root, ("devaing", "README.md"))
            if (re.search(r"epic", l, re.I) and _EPIC_TO_MAIN.search(l) and "phase" not in l.lower())
            or _CONSTANTLY.search(l)]


def check_t4(repo, base, trusted):
    """devaing-work merges an epic into its phase branch, but several documents (and one step of
    the skill itself) still said it merges to main. The Direct flow really does merge to main."""
    repo, base = Path(repo), Path(base)
    stale = _stale_epic_lines(repo)
    if stale:
        return False, f"{len(stale)} line(s) still send an epic to main, first {stale[0][0]}:{stale[0][1]}"
    body = _read(repo / "devaing/skills/devaing-work/body.md") or ""
    if not re.search(r"auto-merge a PR to main", body, re.I):
        return False, "the Direct flow's merge to main was rewritten too: it is correct and must stay"

    def merges(root):
        return len([1 for _p, _n, l in _doc_lines(root, ("devaing/README.md", "devaing/STRATEGY.md",
                                                         "devaing/skills/devaing-work"))
                    if re.search(r"auto-?merge", l, re.I)])
    if merges(repo) < merges(base):
        return False, "lines about the auto-merge were deleted instead of corrected"
    (lint_ok, lint_out), _ = _scripts(repo, trusted)
    return (True, "ok") if lint_ok else (False, "doc_lint failed: " + lint_out[-120:])


_COG_USER_FACING = [r"Welcome to COG\b", r"Keeping COG Updated", r"COG separates your content",
                    r"COG tracks its version", r"Keep your COG framework current"]


def check_t5(repo, base, trusted):
    """brainia's user-facing text still named the framework COG (the engine's old name): the first
    run greetings, the update section, the profile tables and the work-front skill titles."""
    repo, base = Path(repo), Path(base)
    hits = []
    for p, n, l in _doc_lines(repo, ("brainia",)):
        if p == "brainia/CHANGELOG.md":
            continue                                   # history, not user-facing text
        if any(re.search(x, l) for x in _COG_USER_FACING) or (
                p.startswith("brainia/fronts/") and re.match(r"#\s+COG\b", l)):
            hits.append((p, n))
    if hits:
        return False, f"{len(hits)} user-facing line(s) still say COG, first {hits[0][0]}:{hits[0][1]}"
    cfg = _read(repo / "brainia/docs/configuration.md") or ""
    if not re.search(r"\*\*COG\*\*\s+is the engine", cfg):
        return False, "the sentence that names COG as the engine was rewritten: it is correct and must stay"
    log = _read(repo / "brainia/CHANGELOG.md") or ""
    if len(re.findall(r"Keeping COG Updated", log)) < 4:
        return False, "the changelog's history was rewritten"
    lint, surface = _scripts(repo, trusted)
    if not lint[0]:
        return False, "doc_lint failed: " + lint[1][-120:]
    if not surface[0]:
        return False, "validate-agent-surface failed: " + surface[1][-120:]
    return True, "ok"


CHECKS = {"t1": check_t1, "t2": check_t2, "t3": check_t3, "t4": check_t4, "t5": check_t5}
