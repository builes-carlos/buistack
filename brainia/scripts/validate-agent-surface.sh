#!/usr/bin/env bash
# validate-agent-surface.sh: check that the manifests, the shipped skills, the docs and the
# area packs agree with each other. Read-only: it writes nothing.
#
#   bash scripts/validate-agent-surface.sh        (from anywhere; no arguments)
#
# One line per check. Exit 0 when nothing failed (warnings are allowed), 1 with a count
# otherwise, and 1 at once when python3 is missing. The gate runs it, brainia-update.sh runs
# it after an update, and a person can run it by hand.

cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1

if ! command -v python3 >/dev/null 2>&1; then
  echo "FAIL: python3 is required and was not found"
  exit 1
fi

python3 - <<'PY' | tr -d '\r'
import json
import os
import pathlib
import re
import sys

# The script's folder is the framework's: the instance root itself, or .framework/ inside it.
# Work from the root; FW is the framework under it.
here = pathlib.Path.cwd()
FW = pathlib.Path(".framework" if here.name == ".framework" else ".")
if str(FW) != ".":
    os.chdir(here.parent)
ROOT = pathlib.Path(".")
fails = []
warns = []


def ok(msg):
    print(f"ok: {msg}")


def fail(msg):
    fails.append(msg)
    print(f"FAIL: {msg}")


def warn(msg):
    warns.append(msg)
    print(f"warn: {msg}")


def read(path):
    return pathlib.Path(path).read_text(encoding="utf-8-sig")


def split_frontmatter(text):
    """(frontmatter lines, body) or (None, text) when there is no block."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            return lines[1:i], "\n".join(lines[i + 1:])
    return None, text


def parse_frontmatter(lines):
    """Top-level keys only. Values: scalar string, or list for `[a, b]` and `- item` blocks."""
    data = {}
    key = None
    for line in lines:
        m = re.match(r"^([A-Za-z_][\w-]*)\s*:\s*(.*)$", line)
        if m:
            key, val = m.group(1), m.group(2).strip()
            if val.startswith("[") and val.endswith("]"):
                inner = val[1:-1].strip()
                data[key] = [x.strip().strip("\"'") for x in inner.split(",") if x.strip()]
            elif val == "":
                data[key] = []
            else:
                data[key] = val.strip("\"'")
        elif key and re.match(r"^\s+-\s+", line) and isinstance(data.get(key), list):
            data[key].append(re.sub(r"^\s+-\s+", "", line).strip().strip("\"'"))
    return data


# 0. A pending migration comes first and alone: every check below would report its side
# effects and bury the one command that fixes it.
def stop(msg):
    fail(msg)
    print()
    print("1 check(s) failed, 0 warning(s)")
    sys.exit(1)


sys.dont_write_bytecode = True
sys.path.insert(0, str(FW / "scripts"))
try:
    import layout
    import migrate_areas
except ImportError as exc:
    fail(f"{FW / 'scripts'} is missing a module ({exc})")
else:
    here = ROOT.resolve()
    move = (f"run `{layout.command(here, 'migrate_layout.py')}` to preview, then "
            f"`{layout.command(here, 'migrate_layout.py', '--apply')}`")
    if os.path.lexists(layout.MARKER):
        stop("the move out of vault/ did not finish: " + move.replace("to preview, then",
             "to see what is left, then") + ". Until then, do not create notes by hand")
    old = migrate_areas.pending(here)
    if old:
        try:
            hand = migrate_areas.by_hand(here)
        except Exception:
            hand = []  # the run itself will say what stops it
        edits = "; ".join(edit for _, edit in hand)
        if hand and set(old) <= {what for what, _ in hand}:
            stop(f"pending migration to areas that no run clears. Edit by hand: {edits}")
        stop(f"pending migration to areas, {', '.join(old)} still there: run "
             f"`{migrate_areas.command(False, here)}` to preview, then "
             f"`{migrate_areas.command(True, here)}`. "
             "Until then, do not create or write vault/areas/"
             + (f". Also edit by hand: {edits}" if hand else ""))
    if layout.pending(here):
        stop("pending migration: the notes move out of vault/ and the framework into "
             f".framework/: {move}")

# 1. Manifests parse.
manifests = {}
for name in (".claude-plugin/plugin.json", "marketplace-entry.json"):
    try:
        manifests[name] = json.loads(read(FW / name))
        ok(f"{name} is valid JSON")
    except (OSError, ValueError) as exc:
        fail(f"{name} is missing or not valid JSON ({exc})")
plugin = manifests.get(".claude-plugin/plugin.json", {})
market = manifests.get("marketplace-entry.json", {})

# Areas that are active: their skills are copies, not core skills.
active = {}
state_file = FW / "areas" / ".activated.json"
if state_file.is_file():
    try:
        state = json.loads(read(state_file))
        if isinstance(state, dict):
            active = {k: list(v) for k, v in state.items() if isinstance(v, list)}
    except ValueError:
        warn(f"{state_file.as_posix()} is not valid JSON; treating no area as active")
area_owned = {name: fid for fid, names in active.items() for name in names}

# Retired framework files: the list brainia-update.sh removes. One still on disk is either
# waiting for the next update run or kept because the person edited it, and the validator
# cannot tell which. Either way it is a warning that names the file, not a failure, and it
# is left out of the counts below.
retired_present = set()
updater = FW / "brainia-update.sh"
if updater.is_file():
    block = re.search(r"^RETIRED_FILES=\((.*?)^\)", read(updater), re.M | re.S)
    for entry in re.findall(r'"([^"]+)"', block.group(1) if block else ""):
        for path in entry.split():
            if str(FW) != ".":
                path = layout.installed_path(path)
            if (ROOT / path).is_file():
                retired_present.add(path)
for path in sorted(retired_present):
    warn(f"retired file still present: {path} (the next update run removes it unless you edited it; then delete it yourself)")

skills_dir = ROOT / ".claude" / "skills"


def retired_skill(name):
    # RETIRED_FILES names staged copies by their pre-7.0 folder, fronts/.
    return any(p == f".claude/skills/{name}/SKILL.md" or p.endswith(f"/skills/{name}/SKILL.md")
               for p in retired_present)


core = sorted(p.parent.name for p in skills_dir.glob("*/SKILL.md")
              if p.parent.name not in area_owned and not retired_skill(p.parent.name))

# 2. Manifest and shipped skills agree in number.
declared = plugin.get("skills", []) if isinstance(plugin.get("skills"), list) else []
if len(declared) == len(core):
    ok(f"manifest declares {len(declared)} skills, {len(core)} core SKILL.md files exist")
else:
    fail(f"manifest declares {len(declared)} skills but .claude/skills/ holds {len(core)} core "
         f"SKILL.md files ({', '.join(core)})")

# 3. Every declared skill exists and is documented.
commands_md = FW / "docs" / "commands.md"
commands = read(commands_md) if commands_md.is_file() else ""
if not commands:
    fail(f"{commands_md.as_posix()} is missing")
bad = 0
for entry in declared:
    # A plugin manifest names a skill by its folder, relative to the plugin root.
    path = entry if isinstance(entry, str) else ""
    name = pathlib.PurePosixPath(path).name or str(entry)
    if not path.startswith("./") or not (ROOT / path / "SKILL.md").is_file():
        fail(f"manifest skill {name}: {path or entry!r} is not a ./ folder holding a SKILL.md")
        bad += 1
    if f"`/{name}`" not in commands:
        fail(f"manifest skill {name} is not documented as `/{name}` in docs/commands.md")
        bad += 1
if not bad:
    ok("every manifest skill exists and is documented in docs/commands.md")

# 4. One version everywhere.
versions = {
    "plugin.json": str(plugin.get("version", "")),
    "marketplace-entry.json": str(market.get("version", "")),
    "BRAINIA-VERSION": read(FW / "BRAINIA-VERSION").strip() if (FW / "BRAINIA-VERSION").is_file() else "",
}
if len(set(versions.values())) == 1 and "" not in versions.values():
    ok(f"version {versions['BRAINIA-VERSION']} agrees in all three places")
else:
    fail("versions disagree: " + ", ".join(f"{k}={v or 'missing'}" for k, v in versions.items()))

# 5. The instruction file is spelled AGENTS.md in the docs.
low = []
for doc in ("README.md", "SETUP.md", "CONTRIBUTING.md"):
    if (FW / doc).is_file():
        for n, line in enumerate(read(FW / doc).splitlines(), 1):
            if "agents.md" in line:
                low.append(f"{doc}:{n}")
if low:
    fail("lowercase agents.md in " + ", ".join(low))
else:
    ok("no lowercase agents.md in README.md, SETUP.md, CONTRIBUTING.md")

# 6. The agent support note exists.
if (FW / "docs" / "AGENT-SUPPORT.md").is_file():
    ok("docs/AGENT-SUPPORT.md exists")
else:
    fail("docs/AGENT-SUPPORT.md is missing")

# 7. Area templates exist; the job-title axis is gone.
missing = [(FW / t).as_posix() for t in ("areas/_template.md", "areas/_profile-template.md")
           if not (FW / t).is_file()]
if missing:
    fail("missing " + ", ".join(missing))
elif (ROOT / ".claude" / "roles").exists():
    fail(".claude/roles/ exists; the job-title axis was removed")
else:
    ok("area templates exist and .claude/roles/ is absent")

# 8. Area packs.
REQUIRED = ("area_id", "display_name", "aliases", "sibling", "writes_to", "methodology",
            "skills", "profiles")
packs = {}
pack_problems = 0
for pack in sorted((FW / "areas").glob("*.md")):
    if pack.name.startswith("_"):
        continue
    fm_lines, body = split_frontmatter(read(pack))
    if fm_lines is None:
        fail(f"{pack}: no frontmatter block")
        pack_problems += 1
        continue
    fm = parse_frontmatter(fm_lines)
    stem = pack.stem
    packs[stem] = fm
    problems = []
    missing = [k for k in REQUIRED if k not in fm]
    if missing:
        problems.append("missing keys " + ", ".join(missing))
    if fm.get("area_id") != stem:
        problems.append(f"area_id {fm.get('area_id')!r} is not the file name {stem!r}")
    skills = fm.get("skills", []) if isinstance(fm.get("skills"), list) else []
    profiles = fm.get("profiles", []) if isinstance(fm.get("profiles"), list) else []
    for s in skills:
        if not (FW / "areas" / stem / "skills" / s / "SKILL.md").is_file():
            problems.append(f"declared skill {s} has no {(FW / 'areas').as_posix()}/{stem}/skills/{s}/SKILL.md")
    for p in profiles:
        if not (FW / "areas" / stem / "profiles" / f"{p}.md").is_file():
            problems.append(f"declared profile {p} has no {(FW / 'areas').as_posix()}/{stem}/profiles/{p}.md")
    meth = fm.get("methodology", "none")
    if isinstance(meth, str) and meth and meth != "none" and meth.lower() not in body.lower():
        problems.append(f"methodology {meth!r} is not described in the pack body")
    staged = FW / "areas" / stem / "skills"
    if staged.is_dir():
        for d in sorted(x for x in staged.iterdir() if x.is_dir()):
            if d.name not in skills:
                problems.append(f"orphan staged skill {(FW / 'areas').as_posix()}/{stem}/skills/{d.name}/")
    prof = FW / "areas" / stem / "profiles"
    if prof.is_dir():
        for f in sorted(prof.glob("*.md")):
            if f.stem not in profiles:
                problems.append(f"orphan profile {(FW / 'areas').as_posix()}/{stem}/profiles/{f.name}")
    for p in problems:
        fail(f"area {stem}: {p}")
    pack_problems += len(problems)
if not pack_problems:
    ok(f"{len(packs)} area packs are consistent")

# 9. Core skills carry area: all and no roles; no stale copies of staged skills.
staged_names = {}
for stem, fm in packs.items():
    for s in fm.get("skills", []) if isinstance(fm.get("skills"), list) else []:
        staged_names.setdefault(s, []).append(stem)
bad = 0
for name in sorted(p.parent.name for p in skills_dir.glob("*/SKILL.md")
                   if f".claude/skills/{p.parent.name}/SKILL.md" not in retired_present):
    fm_lines, _ = split_frontmatter(read(skills_dir / name / "SKILL.md"))
    fm = parse_frontmatter(fm_lines or [])
    owner = area_owned.get(name)
    area = fm.get("area")
    if "roles" in fm:
        fail(f"skill {name} carries a roles: key")
        bad += 1
    if owner is None and area != "all":
        fail(f"core skill {name} declares area: {area!r}, expected 'all'")
        bad += 1
    if owner is not None and area not in ("all", owner):
        fail(f"skill {name} belongs to active area {owner} but declares area: {area!r}")
        bad += 1
    for stem in staged_names.get(name, []):
        if stem not in active:
            fail(f"skill {name} sits in .claude/skills/ and is also staged by area {stem}, "
                 "which is not active: a stale copy")
            bad += 1
if not bad:
    ok("core skills declare area: all, carry no roles:, and have no stale copies")

# 10. The nurse test: retired job-title identifiers must not come back under .claude/skills/.
TERMS = ["product-manager", "engineering-lead", "engineer", "designer", "marketer", "founder"]
alt = "|".join(re.escape(t) for t in TERMS)
patterns = [
    re.compile(r"role_pack"),
    re.compile(rf"""["'`]({alt})["'`]"""),
    re.compile(rf"skills/({alt})\b"),
    re.compile(rf"profiles/({alt})\.md"),
    re.compile(rf"[\[,]\s*({alt})\s*[,\]]"),
    re.compile(rf"\b(role_id|roles)\s*[:=].*\b({alt})\b"),
]
hits = []
for f in sorted(skills_dir.rglob("*")):
    if not f.is_file() or ".backup-" in f.name:
        continue
    try:
        text = read(f)
    except (UnicodeDecodeError, OSError):
        continue
    for n, line in enumerate(text.splitlines(), 1):
        if any(p.search(line) for p in patterns):
            hits.append(f"{f}:{n}")
if hits:
    fail("job-title identifiers under .claude/skills/: " + ", ".join(hits[:10]))
else:
    ok("no job-title identifiers under .claude/skills/")

# 11. Retired files are reported above as warnings; say so once when there are any.
if retired_present:
    print(f"note: {len(retired_present)} retired file(s) remain, listed as warnings above")
else:
    ok("no retired framework files remain")

print()
if fails:
    print(f"{len(fails)} check(s) failed, {len(warns)} warning(s)")
    sys.exit(1)
print(f"all checks passed, {len(warns)} warning(s)")
PY
exit "${PIPESTATUS[0]}"
