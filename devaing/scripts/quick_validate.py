#!/usr/bin/env python3
"""Check that a skill folder is loadable: its SKILL.md frontmatter is well formed.

Rules devaing enforces before a skill ships:
  * <skill>/SKILL.md exists. Its first line is exactly `---` and a later line is
    exactly `---` (no indent, no trailing space); the YAML between them is the frontmatter.
  * The frontmatter is a mapping whose top-level keys are among: name, description,
    license, allowed-tools, metadata, compatibility.
  * `name` is text, lowercase kebab-case, at most 64 characters.
  * `description` is non-empty text, at most 1024 characters, with no angle brackets.
  * `compatibility`, when present, is text of at most 500 characters.
  * Plain (unquoted) values must be unambiguous YAML: no `: ` and no ` #` inside
    them, no tab indentation, quotes closed. Quote the value when it needs those.

The frontmatter is read by the small reader below, not by a YAML library, so the verdict
does not depend on what is installed. It understands the YAML shapes a SKILL.md uses:
plain, quoted and block scalars, flow lists, block lists, nested mappings, and anchors
(an alias is only accepted on keys other than name and description).

Usage: python -m scripts.quick_validate skills/<skill-name>
Exit status 0 when valid, 1 otherwise; the verdict is printed.
"""

import re
import sys
from pathlib import Path

ALLOWED_KEYS = {"name", "description", "license", "allowed-tools", "metadata", "compatibility"}
KEY_RE = re.compile(r"^([A-Za-z_][\w.-]*):(?:[ ](.*))?$")
INT_RE = re.compile(r"^[-+]?(0|[1-9][0-9_]*|0[0-7_]+|0x[0-9a-fA-F_]+|0b[01_]+)$")
FLOAT_RE = re.compile(r"^[-+]?(\d[\d_]*\.\d*|\.\d+|\d[\d_]*)([eE][-+]?\d+)?$|^[-+]?\.(inf|Inf|INF)$|^\.(nan|NaN|NAN)$")
BOOLS = {"yes", "no", "true", "false", "on", "off"}
NULLS = {"", "~", "null"}


class FrontmatterError(ValueError):
    pass


class _Alias:
    """Marker for a `*alias` value: it can only be resolved by a full YAML reader."""


def _lines_of(text):
    return re.split(r"\r\n|\r|\n", text)  # a bare CR is a line break in YAML too


def _fenced_block(text):
    lines = _lines_of(text)
    if lines[0] != "---":
        raise FrontmatterError("the first line of SKILL.md must be exactly '---'")
    for end in range(1, len(lines)):
        if lines[end] == "---":
            return lines[1:end]
    raise FrontmatterError("no closing '---' line (it must start at column 0 with nothing after it)")


def _plain_value(raw, tagged=False):
    """Resolve an unquoted scalar to str/int/float/bool/None, rejecting ambiguous text."""
    if ": " in raw or raw.endswith(":"):
        raise FrontmatterError(f"unquoted value contains ': ' (quote it): {raw[:50]}")
    if " #" in raw:
        raise FrontmatterError(f"unquoted value contains ' #', which YAML reads as a comment (quote it): {raw[:50]}")
    if raw[:1] in "@`%|>!&*" and not tagged:
        raise FrontmatterError(f"unquoted value starts with a reserved character: {raw[:50]}")
    if raw[:2] in ("- ", "? ") or raw in ("-", "?"):
        raise FrontmatterError(f"unquoted value starts with a block indicator (quote it): {raw[:50]}")
    low = raw.lower()
    if low in NULLS:
        return None
    if low in BOOLS:
        return low in ("yes", "true", "on")
    if INT_RE.match(raw):
        return 0  # only the type matters: a number is not text
    if FLOAT_RE.match(raw):
        return 0.0
    return raw


def _quoted(first, rest_lines):
    """Read a quoted scalar that opens at the start of `first`; return (value, lines_used)."""
    quote = first[0]
    buf, used, line = [], 0, first[1:]
    while True:
        i = 0
        while i < len(line):
            ch = line[i]
            if quote == '"' and ch == "\\":
                if i + 1 >= len(line):
                    raise FrontmatterError("dangling backslash in a quoted value")
                esc = line[i + 1]
                buf.append({"n": "\n", "t": "\t", '"': '"', "\\": "\\", "/": "/"}.get(esc, esc))
                i += 2
                continue
            if ch == quote:
                if quote == "'" and line[i + 1:i + 2] == "'":
                    buf.append("'")
                    i += 2
                    continue
                tail = line[i + 1:].strip()
                if tail and not tail.startswith("#"):
                    raise FrontmatterError(f"text after the closing quote: {tail[:40]}")
                return "".join(buf), used
            buf.append(ch)
            i += 1
        if used >= len(rest_lines):
            raise FrontmatterError("quoted value is never closed")
        buf.append(" ")  # a line break inside a quoted scalar folds to a space
        line = rest_lines[used].strip()
        used += 1


def _block_scalar(header, rest_lines):
    if not re.fullmatch(r"[|>][+-]?[1-9]?[+-]?(\s+#.*)?", header):
        raise FrontmatterError(f"bad block scalar header: {header[:30]}")
    body = []
    for line in rest_lines:
        if line.strip() and not line[:1].isspace():
            break
        body.append(line)
    text = [b.strip() for b in body]
    return (" " if header[0] == ">" else "\n").join(t for t in text if t or header[0] == "|").strip(), len(body)


def _flow(raw):
    depth, quote = 0, None
    for ch in raw:
        if quote:
            quote = None if ch == quote else quote
        elif ch in "\"'":
            quote = ch
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
            if depth < 0:
                break
    if depth != 0 or quote:
        raise FrontmatterError(f"unbalanced flow collection: {raw[:40]}")
    return [] if raw[0] == "[" else {}


def _parse_mapping(block):
    result, i = {}, 0
    while i < len(block):
        line = block[i]
        i += 1
        if not line.strip() or line.lstrip().startswith("#") and not line[:1].isspace():
            continue
        if line.startswith("\t") or re.match(r"^ *\t", line):
            raise FrontmatterError("tab characters cannot indent YAML")
        if line[:1].isspace():
            raise FrontmatterError(f"unexpected indented line: {line.strip()[:40]}")
        m = KEY_RE.match(line)
        if not m:
            raise FrontmatterError(f"cannot read frontmatter line: {line[:50]}")
        key, raw = m.group(1), (m.group(2) or "").strip()
        if key in result:
            raise FrontmatterError(f"duplicate key '{key}'")
        rest = block[i:]
        tagged = False
        while raw[:1] in ("&", "!") and raw:  # an anchor or tag before the value
            parts = raw.split(None, 1)
            if parts[0] == "&":
                raise FrontmatterError(f"anchor without a name: {raw[:50]}")
            raw, tagged = (parts[1] if len(parts) > 1 else ""), True
        if raw.startswith(("'", '"')):
            value, used = _quoted(raw, rest)
            i += used
        elif raw[:1] in ("|", ">"):
            value, used = _block_scalar(raw, rest)
            i += used
        elif raw[:1] in ("[", "{"):
            value = _flow(raw)
        elif raw.startswith("*"):
            value = _Alias()
        elif raw == "" or raw.startswith("#"):
            nested = []
            while i < len(block) and (not block[i].strip() or block[i][:1].isspace()
                                      or block[i].startswith("- ") or block[i] == "-"):
                nested.append(block[i])
                i += 1
            body = [n for n in nested if n.strip()]
            if any(n.startswith("\t") or re.match(r"^ *\t", n) for n in body):
                raise FrontmatterError("tab characters cannot indent YAML")
            if not body:
                value = None
            elif body[0].lstrip().startswith("- ") or body[0].strip() == "-":
                value = [n.lstrip()[1:].strip() for n in body if n.lstrip().startswith("-")]
            else:
                value = {}
                for n in body:
                    mm = KEY_RE.match(n.strip())
                    if mm:
                        value[mm.group(1)] = mm.group(2)
        else:
            value = _plain_value(raw, tagged)
        result[key] = value
    return result


def _is_text(value):
    return isinstance(value, str)


def validate_skill(skill_dir):
    """Return (ok, message) for the skill folder at skill_dir."""
    md = Path(skill_dir) / "SKILL.md"
    if not md.is_file():
        return False, "SKILL.md not found"
    try:
        data = _parse_mapping(_fenced_block(md.read_text(encoding="utf-8")))
    except FrontmatterError as err:
        return False, f"frontmatter: {err}"

    extra = sorted(set(data) - ALLOWED_KEYS)
    if extra:
        return False, (f"keys not allowed in frontmatter: {', '.join(extra)} "
                       f"(allowed: {', '.join(sorted(ALLOWED_KEYS))})")
    for key in ("name", "description"):
        if key not in data:
            return False, f"frontmatter has no '{key}'"
        if not _is_text(data[key]):
            return False, f"'{key}' must be text (got {type(data[key]).__name__}); quote it if it looks like a number, yes/no or null"
    name, desc = data["name"].strip(), data["description"].strip()
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) or len(name) > 64:
        return False, (f"name '{name}' must be lowercase kebab-case (letters, digits, single hyphens, "
                       "none at either end) and at most 64 characters")
    if not desc:
        return False, "description is empty"
    if len(desc) > 1024:
        return False, f"description has {len(desc)} characters; the limit is 1024"
    if "<" in desc or ">" in desc:
        return False, "description must not contain '<' or '>'"
    if "compatibility" in data:
        comp = data["compatibility"]
        if not _is_text(comp):
            return False, "compatibility must be text"
        if len(comp) > 500:
            return False, f"compatibility has {len(comp)} characters; the limit is 500"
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
