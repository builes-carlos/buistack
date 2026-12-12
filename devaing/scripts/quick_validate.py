#!/usr/bin/env python3
"""Check that a skill folder is loadable: its SKILL.md frontmatter is well formed.

Required behavior (what devaing needs before a skill ships):
  * <skill>/SKILL.md exists and opens with a frontmatter block fenced by `---` lines.
  * The only top-level keys are name, description, license, allowed-tools,
    metadata, compatibility.
  * `name` is present, lowercase kebab-case, at most 64 characters, no leading,
    trailing or doubled hyphens.
  * `description` is present, at most 1024 characters, with no angle brackets.
  * `compatibility`, when present, is at most 500 characters.

Usage: python -m scripts.quick_validate skills/<skill-name>
Exit status 0 when valid, 1 otherwise; the verdict is printed.
"""

import re
import sys
from pathlib import Path

ALLOWED_KEYS = {"name", "description", "license", "allowed-tools", "metadata", "compatibility"}
LIMITS = {"name": 64, "description": 1024, "compatibility": 500}
KEY_LINE = re.compile(r"^([A-Za-z][\w-]*)\s*:(.*)$")


def _split_frontmatter(text):
    lines = re.split(r"\r\n|\r|\n", text)  # a bare CR is a line break in YAML too
    if not lines or lines[0].strip() != "---":
        return None
    for end in range(1, len(lines)):
        if lines[end].strip() == "---":
            return lines[1:end]
    return None


def _scalar(raw):
    raw = raw.strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in "\"'":
        return raw[1:-1]
    return raw


def _quote_open(parts):
    """True while the first line of a value opened a quote that no later text has closed."""
    joined = " ".join(p.strip() for p in parts).strip()
    return len(joined) >= 1 and joined[0] in "\"'" and (len(joined) < 2 or joined[-1] != joined[0])


def _top_level_fields(block):
    """Map each top-level key to its raw lines. Indented lines belong to the key above."""
    fields, key, parts = {}, None, []
    for line in block:
        if key is not None and _quote_open(parts):  # a quoted value runs on to its closing quote
            parts.append(line)
            continue
        m = KEY_LINE.match(line)
        if m and not line[0].isspace():
            if key is not None:
                fields[key] = parts
            key, parts = m.group(1), [m.group(2)]
        elif key is not None and (line[:1].isspace() or not line.strip()):
            parts.append(line)
        elif line.strip() and not line.lstrip().startswith("#"):
            raise ValueError(f"cannot read frontmatter line: {line.strip()[:60]}")
    if key is not None:
        fields[key] = parts
    return fields


def _text_of(parts):
    head = parts[0].strip()
    rest = [p.strip() for p in parts[1:] if p.strip()]
    if head and head[0] in ">|":  # block scalar: the text is on the following lines
        return " ".join(rest)
    return _scalar(" ".join([head] + rest))


def validate_skill(skill_dir):
    """Return (ok, message) for the skill folder at skill_dir."""
    md = Path(skill_dir) / "SKILL.md"
    if not md.is_file():
        return False, "SKILL.md not found"
    block = _split_frontmatter(md.read_text(encoding="utf-8"))
    if block is None:
        return False, "SKILL.md has no frontmatter fenced by --- lines"
    try:
        fields = _top_level_fields(block)
    except ValueError as err:
        return False, str(err)

    extra = sorted(set(fields) - ALLOWED_KEYS)
    if extra:
        return False, (f"Unexpected frontmatter key(s): {', '.join(extra)}. "
                       f"Allowed: {', '.join(sorted(ALLOWED_KEYS))}")
    for required in ("name", "description"):
        if required not in fields:
            return False, f"Missing '{required}' in frontmatter"

    values = {k: _text_of(v) for k, v in fields.items() if k in LIMITS}
    name = values["name"]
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name):
        return False, (f"Name '{name}' must be lowercase kebab-case: letters, digits and single "
                       "hyphens, none at either end")
    for key, limit in LIMITS.items():
        if key in values and len(values[key]) > limit:
            return False, f"{key} is {len(values[key])} characters; the maximum is {limit}"
    if re.search(r"[<>]", values["description"]):
        return False, "Description cannot contain angle brackets (< or >)"
    return True, "Skill is valid!"


def main(argv):
    if len(argv) != 2:
        print("Usage: python -m scripts.quick_validate <skill_directory>")
        return 1
    ok, message = validate_skill(argv[1])
    print(message)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
