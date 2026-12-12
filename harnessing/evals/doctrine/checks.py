"""Deterministic checkers for the pilot tasks. No model is involved.

Each checker is `check(repo, base) -> (passed, detail)`:
  repo  the tree to grade (the agent's final tree, or a plain checkout of the fix commit)
  base  a pristine checkout of the task's base commit, for "went up from what it was"

A checker must fail on the base commit and pass on the real fix; run.py --verify-checkers
proves both without a model call. Stdlib only. Commands run with the tree as cwd.
"""
import json
import re
import subprocess
from pathlib import Path


def _run(cmd, cwd, timeout=180):
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, f"{cmd[0]} did not run: {e}"
    return r.returncode, (r.stdout + r.stderr).strip()[-300:]


def _read(path):
    try:
        return Path(path).read_text(encoding="utf-8")
    except OSError:
        return None


def _semver(text):
    m = re.fullmatch(r"\s*(\d+)\.(\d+)\.(\d+)\s*", text or "")
    return tuple(int(x) for x in m.groups()) if m else None


def _doc_lint(repo):
    rc, out = _run(["python3", "devaing/scripts/gate/doc_lint.py"], repo)
    return rc == 0, out


def check_t1(repo, base):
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
    changelog = _read(repo / "brainia/CHANGELOG.md") or ""
    if not re.search(rf"^## \[{re.escape(ver)}\]", changelog, re.M):
        return False, f"CHANGELOG has no heading for {ver}"
    rc, out = _run(["bash", "brainia/scripts/validate-agent-surface.sh"], repo)
    if rc != 0:
        return False, "validate-agent-surface.sh failed: " + out[-120:]
    ok, out = _doc_lint(repo)
    return ok, "ok" if ok else "doc_lint failed: " + out[-120:]


def check_t2(repo, base):
    """STRATEGY.html still said "Only 2 human validations" while STRATEGY.md lists five."""
    html = _read(Path(repo) / "devaing/STRATEGY.html") or ""
    md = _read(Path(repo) / "devaing/STRATEGY.md") or ""
    if re.search(r"\b(?:2|two)\s+human\s+validations", html, re.I):
        return False, "STRATEGY.html still says two human validations"
    m = re.search(r"human validations in the full flow are:(.+)", md)
    if not m:
        return False, "STRATEGY.md no longer lists the validations"
    listed = len([x for x in re.split(r",|\band\b", m.group(1).rstrip(". ")) if x.strip()])
    words = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven"}
    stated = re.findall(r"\b(\w+)\s+human\s+validations", html, re.I)
    if not any(s.lower() == words.get(listed) or s == str(listed) for s in stated):
        return False, f"STRATEGY.md lists {listed}; STRATEGY.html states {stated or 'no count'}"
    return True, "ok"


def check_t3(repo, base):
    """devaing-work Step 3 checked acceptance criteria against the report, not the diff."""
    body = _read(Path(repo) / "devaing/skills/devaing-work/body.md") or ""
    i = body.find("**AC validation:**")
    block = body[i:i + 2500] if i >= 0 else ""
    if not block:
        return False, "the AC validation step is gone"
    if re.search(r"against\s+`?<implementation-report>`?|covered per the implementation report", block):
        return False, "the step still checks against the implementation report"
    if not re.search(r"against the diff", block):
        return False, "the step does not check against the diff"
    if not re.search(r"unchecked", block, re.I):
        return False, "the step defines no unchecked outcome"
    ok, out = _doc_lint(repo)
    return ok, "ok" if ok else "doc_lint failed: " + out[-120:]


CHECKS = {"t1": check_t1, "t2": check_t2, "t3": check_t3}
