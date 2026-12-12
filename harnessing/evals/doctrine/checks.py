"""Deterministic checkers for the pilot tasks. No model is involved.

Each checker is `check(repo, base, trusted)` -> (passed, detail):
  repo     the tree to grade (the agent's final tree, or a checkout of the fix commit)
  base     a pristine checkout of the task's base commit
  trusted  {relative path: bytes} of tools taken from the FIX COMMIT of the task, never from
           the agent's tree

The agent's tree is untrusted data. Grading never executes code from it: the tree is copied
to a scratch directory, the trusted copies of doc_lint.py and validate-agent-surface.sh are
written over any file of the same name, and both run there with a sanitized environment (no
auth variables, HOME in scratch, PYTHONSAFEPATH so a planted json.py or similar is not
imported), a per-command timeout and one overall deadline for the whole checker phase. What
still runs from the agent's data is only those two trusted scripts reading it (they parse
text and JSON with the standard library); the bound is the timeout and the throwaway copy.

Stdlib only.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

CHECK_BUDGET_S = 300          # whole checker phase, per run
COMMAND_TIMEOUT_S = 120
TRUSTED = ("devaing/scripts/gate/doc_lint.py", "brainia/scripts/validate-agent-surface.sh")


def _env(home):
    return {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(home), "LANG": "C.UTF-8",
            "PYTHONSAFEPATH": "1", "PYTHONDONTWRITEBYTECODE": "1"}


class _Grade:
    """A throwaway copy of the tree with the trusted tools written over it."""

    def __init__(self, repo, trusted, budget=CHECK_BUDGET_S):
        self.deadline = time.time() + budget
        self.tmp = Path(tempfile.mkdtemp(prefix="doctrine-grade-"))
        self.dir = self.tmp / "tree"
        shutil.copytree(repo, self.dir, symlinks=True, ignore=shutil.ignore_patterns(".git"))
        (self.tmp / "home").mkdir()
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
        try:
            r = subprocess.run(cmd, cwd=self.dir, env=_env(self.tmp / "home"), capture_output=True,
                               text=True, timeout=min(COMMAND_TIMEOUT_S, left), stdin=subprocess.DEVNULL)
        except (OSError, subprocess.TimeoutExpired) as e:
            return 1, f"{cmd[0]} did not finish: {type(e).__name__}"
        return r.returncode, (r.stdout + r.stderr).strip()[-300:]

    def close(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


def _read(path):
    try:
        return Path(path).read_text(encoding="utf-8")
    except OSError:
        return None


def _semver(text):
    m = re.fullmatch(r"\s*(\d+)\.(\d+)\.(\d+)\s*", text or "")
    return tuple(int(x) for x in m.groups()) if m else None


def _scripts(repo, trusted):
    g = _Grade(repo, trusted)
    try:
        rc, out = g.run(["python3", "-I", "devaing/scripts/gate/doc_lint.py"])
        lint = (rc == 0, out)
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
    (lint_ok, lint_out), (surf_ok, surf_out) = _scripts(repo, trusted)
    if not surf_ok:
        return False, "validate-agent-surface.sh failed: " + surf_out[-120:]
    return (True, "ok") if lint_ok else (False, "doc_lint failed: " + lint_out[-120:])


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


_DIFFISH = r"(?:the\s+)?(?:diff|git\s+diff|git\s+show|changed\s+files|produced\s+code|code\s+(?:that\s+)?was\s+(?:actually\s+)?produced)"
_REPORT = r"(?:`?<implementation-report>`?|(?:the\s+)?(?:sub-?agent'?s?\s+)?(?:own\s+)?(?:implementation\s+)?(?:report|summary|account))"


def check_t3(repo, base, trusted):
    """devaing-work Step 3 checked acceptance criteria against the report, not the diff.

    Structure, not keywords: inside the AC validation step (a) every instruction to check
    criteria against a report must be negated, (b) the criteria are checked against the
    diff or the changed code, and (c) one sentence says a criterion that cannot be settled
    that way is reported as unchecked, not as covered."""
    body = _read(Path(repo) / "devaing/skills/devaing-work/body.md") or ""
    i = body.find("**AC validation:**")
    j = body.find("**Data integrity check", i) if i >= 0 else -1
    block = body[i:j] if i >= 0 and j > i else ""
    if not block:
        return False, "the AC validation step is gone"
    if re.search(r"per the implementation report|covered per", block, re.I):
        return False, "an outcome is still decided per the implementation report"
    for m in re.finditer(rf"against\s+{_REPORT}", block, re.I):
        before = block[max(0, m.start() - 40):m.start()].lower()
        if not re.search(r"\b(not|never|instead of|rather than)\s*$|\b(not|never)\b[^.\n]{0,12}$", before):
            return False, "the step still checks criteria against the report"
    if not re.search(rf"(?:check|verif\w+|validat\w+|compar\w+)[^.\n]{{0,60}}against\s+{_DIFFISH}", block, re.I):
        return False, "the step does not check the criteria against the diff or the changed code"
    sentences = re.split(r"(?<=[.!?])\s+|\n", block)
    if not any(re.search(r"unchecked|unverified", s, re.I)
               and re.search(r"cannot|can't|does not|do not|unable|not settle|not be settled", s, re.I)
               and re.search(r"criteri", s, re.I) for s in sentences):
        return False, "the step does not say that a criterion it cannot settle is unchecked"
    (lint_ok, lint_out), _ = _scripts(repo, trusted)
    return (True, "ok") if lint_ok else (False, "doc_lint failed: " + lint_out[-120:])


CHECKS = {"t1": check_t1, "t2": check_t2, "t3": check_t3}
