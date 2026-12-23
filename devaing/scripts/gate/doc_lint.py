#!/usr/bin/env python3
"""devaing gate: enforce markdown link and traceability invariants across a repo's docs.

Runs two checks unconditionally -- every relative markdown link must resolve to
a real file on disk, and a `#anchor` must match an anchor in a markdown target; and a
quoted section name cited in prose must be a real heading (see below) -- and three more when a config file turns them on: a
child doc must link a matching parent doc (parent_links), a doc in one lane
must link back into named source lanes (lane_traces), and a doc must carry a
heading with at least one EARS-style acceptance statement (ears).

The EARS check is opt-in and narrow on purpose. It only works for a project
that keeps its acceptance criteria inside a spec file the linter can open and
read. A devaing project doesn't: the acceptance criteria for a unit of work
live in its GitHub issue, not in a markdown file in the repo, so a file-walking
linter has no way to see them. Reading issues would need network access and an
API token, which would turn this script into something that can only run with
an agent or a CI secret behind it -- it would stop being the stdlib-only,
session-free check that can run in any CI job with nothing else present. So
this check stays off unless a project's docs genuinely hold the criteria as
text, and the caller has to say so explicitly via config.

One check that is deliberately absent: validating a doc's frontmatter `type`
against the folder it lives in. That would bake in one particular spec-tree
shape (e.g. "a user-story file must sit under a stories/ folder") as if every
devaing project organized its docs the same way. They don't. parent_links and
lane_traces are config-driven glob rules instead, precisely so this linter
enforces traceability without also imposing a doc tree on the project.

A file can opt out of the config-driven checks with `doc-lint: skip` in its
frontmatter. It cannot opt out of the broken-link check -- see is_skipped.

Case sensitivity is the platform's, not this script's. `os.path.exists` is
case-insensitive on Windows and case-sensitive on Linux, so a link written as
`docs/Setup.md` against a file named `docs/setup.md` passes on a developer's
Windows machine and fails in CI. That is not a bug to work around here: CI is
the authority, because it matches the case rules of the host the docs are
served from. Expect the divergence and read the CI failure as correct.

What the link check covers, exactly. Inline links `[t](target)`, reference
definitions `[label]: target` (footnotes `[^n]:` excluded) and `<a href="target">`.
Each target path must exist. When the target is a markdown file in the scan, or the
link is a same-file `(#x)`, its `#anchor` must match one of: an ATX or setext heading
(GitHub slug: inline and reference links reduced to their text, entities decoded,
emphasis with * and word-edge _ dropped, lowercase, punctuation dropped, spaces to '-',
repeats get -1, -2; a leading YAML frontmatter block, valid and closed, is not a heading), or
an explicit `id="..."` / `name="..."` in the file. Percent-encoded anchors are decoded
first, and the comparison is case-insensitive. Headings inside ``` or ~~~ fences and
code spans do not count, and links inside them are not read. Not checked: anchors on
non-markdown targets, on links to files outside the scan, URLs (http, https, mailto),
bare autolinks, and HTML other than `<a href>`.

Section citations, exactly. In prose, `"X" section`, `section "X"` and the Spanish
`sección` / `apartado` forms, with straight, curly or guillemet quotes or backticks.
Checked only when the same sentence names a markdown document (a `.md` name or path, or a
bare name such as README or SETUP that resolves to NAME.md); X must then match, as a GitHub
slug, a heading in it. A sentence that names no document is ordinary prose and is not read.
A leading number in the heading is optional in the citation. A citation written as
`## X` is heading syntax in a template and is not read. To mention a title that no longer
exists on purpose, or a section of generated output that no file here holds, put
`<!-- doc-lint: ignore-section -->` in the same sentence (a list item or table row is its
own sentence). Not checked: citations without quotes, and sections cited by number.

No third-party dependencies (stdlib only).
"""
import html
import importlib.util
import json
import os
import re
import sys
from urllib.parse import unquote

ENV_CONFIG_PATH = "DEVAING_GATE_DOC_LINT_CONFIG"
DEFAULT_CONFIG_PATH = ".devaing/gate/doc_lint.json"
DEFAULT_EARS_SECTION = "Acceptance criteria"

ALLOWED_TOP_KEYS = {"roots", "exclude", "parent_links", "lane_traces", "ears", "installed_maps"}
DEFAULT_EXCLUDED_DIR_NAMES = {
    ".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build",
    "vendor", ".next",
}

LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
FENCE_RE = re.compile(r"```.*?```|^[ \t]*~~~.*?^[ \t]*~~~[~ \t]*$", re.DOTALL | re.MULTILINE)
INLINE_CODE_RE = re.compile(r"`[^`]*`")
SKIP_TARGET_PREFIXES = ("http://", "https://", "mailto:", "//")

REF_RE = re.compile(r"\{(\d+)\}")
H2_RE = re.compile(r"^##\s+")
EARS_RE = re.compile(r"\b(?:WHEN|IF|WHILE|WHERE)\b.*\bTHE SYSTEM SHALL\b")


class ConfigError(Exception):
    """Raised when the config file itself cannot be parsed at all."""


def to_posix(path):
    """Normalize a filesystem path to forward slashes for glob/pattern matching."""
    return path.replace(os.sep, "/").replace("\\", "/")


def strip_code_spans(text):
    """Remove fenced code blocks and inline code spans before any link scan."""
    return INLINE_CODE_RE.sub("", FENCE_RE.sub("", text))


def read_frontmatter(text):
    """Scan a leading '---' ... '---' block as flat key: value lines. Not YAML."""
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end == -1:
        return {}
    fields = {}
    for line in text[3:end].splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            fields[key.strip()] = value.strip()
    return fields


def is_skipped(text):
    """True if this file's frontmatter opts it out of the config-driven checks.

    `doc-lint: skip` exempts a file from parent_links, lane_traces and ears --
    the checks that encode a project's chosen doc shape, where a deliberate
    exception is a real thing. It does NOT exempt it from the broken-link
    check: a link that points at nothing is never a false positive worth
    suppressing, and a per-file, permanent opt-out on a deterministic check
    would hand back the very thing this gate exists to remove, which is
    enforcement that depends on someone remembering.
    """
    return read_frontmatter(text).get("doc-lint") == "skip"


def clean_link_target(raw):
    """Strip a raw markdown link target down to a checkable path, or None to skip it."""
    text = raw.strip()
    if not text:
        return None
    if text.startswith("<"):
        close = text.find(">")
        text = text[1:close] if close != -1 else text[1:]
    else:
        pieces = text.split()
        text = pieces[0] if pieces else ""
    text = text.split("#", 1)[0].strip()
    if not text or text.startswith(SKIP_TARGET_PREFIXES):
        return None
    return text


HEADING_RE = re.compile(r"^ {0,3}#{1,6}[ \t]+(.*?)[ \t]*#*[ \t]*$", re.MULTILINE)
SETEXT_RE = re.compile(r"^ {0,3}(?![#>*+\-]|\d+[.)]\s)(\S[^\n]*?)[ \t]*\n {0,3}(?:=+|-+)[ \t]*$", re.MULTILINE)
EXPLICIT_ID_RE = re.compile(r"""\b(?:id|name)\s*=\s*["']([^"']+)["']""")
REFDEF_RE = re.compile(r"^ {0,3}\[(?!\^)[^\]]+\]:[ \t]*(<[^>]*>|\S+)", re.MULTILINE)
HREF_RE = re.compile(r"""<a\s[^>]*?href\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
MD_LINK_TEXT_RE = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")


def split_anchor(raw):
    """The '#fragment' of a raw link target, or '' when there is none."""
    text = raw.strip()
    if text.startswith("<"):
        close = text.find(">")
        text = text[1:close] if close != -1 else text[1:]
    else:
        pieces = text.split()
        text = pieces[0] if pieces else ""
    if text.startswith(SKIP_TARGET_PREFIXES) or "#" not in text:
        return ""
    return unquote(text.split("#", 1)[1].strip())


AUTOLINK_RE = re.compile(r"<([A-Za-z][A-Za-z0-9+.\-]{1,31}:[^\s<>]*|[^\s<>@]+@[^\s<>]+)>")
HTML_TAG_RE = re.compile(
    r"""</?[A-Za-z][A-Za-z0-9\-]*(?:\s(?:[^<>"']|"[^"]*"|'[^']*')*)?/?>|<![^>]*>""")
REF_LINK_RE = re.compile(r"!?\[([^\]]*)\]\[[^\]]*\]")
EMPH_UNDERSCORE_RE = re.compile(r"(?<!\w)_+(?=\S)(.+?)(?<=\S)_+(?!\w)")
FRONTMATTER_RE = re.compile(r"\A---[ \t]*\n(.*?)\n---[ \t]*(?:\n|\Z)", re.DOTALL)
YAML_LINE_RE = re.compile(r"^(?:\s*|\s*#.*|[A-Za-z_][\w .-]*:(?:\s.*)?|\s*-(?:\s.*)?|\s+\S.*)$")


def strip_frontmatter(text):
    """Drop a leading YAML frontmatter block, but only when it looks like one: it closes,
    and every line inside is blank, a comment, `key: value`, a list item or an indented
    continuation. A file that opens with a `---` thematic break and has another `---` later
    is read as ordinary markdown."""
    m = FRONTMATTER_RE.match(text)
    if m and all(YAML_LINE_RE.match(line) for line in m.group(1).split("\n")):
        return text[m.end():]
    return text


CODE_SPAN_RE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)")


def github_slug(heading):
    """A heading's anchor the way GitHub derives it from the rendered text.

    Code spans are protected first and contribute their literal text (no link, tag,
    entity or emphasis processing inside them: `List<T>` keeps its angle brackets). On
    the rest: inline and reference links are reduced to their text, autolinks to their
    text, real HTML tags (a `<` followed by a tag shape, quoted attribute values
    included) dropped, and only then entities decoded, so `&lt;tag&gt;` stays text;
    emphasis with * and word-edge _ is dropped. The result is lowercased, everything but
    letters, digits, '_', '-' and spaces is removed, and spaces become '-'."""
    spans = []

    def hold(m):
        spans.append(m.group(2).strip() if m.group(2).strip() else m.group(2))
        return f"\x00{len(spans) - 1}\x00"

    text = CODE_SPAN_RE.sub(hold, heading)
    text = MD_LINK_TEXT_RE.sub(r"\1", text)
    text = REF_LINK_RE.sub(r"\1", text)
    text = AUTOLINK_RE.sub(r"\1", text)  # <https://x> and <me@host> render as their text
    text = HTML_TAG_RE.sub("", text)  # real tags only; `x < y`, `<3` stay; &lt;tag&gt; is decoded after
    text = html.unescape(text)
    text = EMPH_UNDERSCORE_RE.sub(r"\1", text)
    text = re.sub(r"[*~]", "", text)
    text = re.sub("\x00(\\d+)\x00", lambda m: spans[int(m.group(1))], text)
    return re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")


def heading_anchors(text):
    """Every anchor a markdown file offers: ATX and setext headings (with GitHub's -1, -2
    suffix on repeats) and explicit id= / name= attributes. Fenced code is ignored."""
    body = FENCE_RE.sub("", strip_frontmatter(text))
    found = [(m.start(), m.group(1)) for m in HEADING_RE.finditer(body)]
    found += [(m.start(), m.group(1)) for m in SETEXT_RE.finditer(body)]
    seen = {}
    anchors = {m.group(1).lower() for m in EXPLICIT_ID_RE.finditer(body)}
    for _, heading in sorted(found):
        slug = github_slug(heading)
        n = seen.get(slug, 0)
        seen[slug] = n + 1
        anchors.add(slug if n == 0 else f"{slug}-{n}")
    return anchors


def resolve_link(file_rel, target):
    """Resolve a link target against its containing file into a repo-relative posix path."""
    joined = os.path.normpath(os.path.join(os.path.dirname(file_rel), target))
    return to_posix(joined)


def compile_glob(pattern):
    """Compile a repo-relative glob into a regex; each wildcard becomes a capture group.

    '**/' -> optional '.../' prefix, '**' -> anything, '*' -> one path segment
    (no '/'), '?' -> one character (no '/'). Returns (regex, wildcard_count);
    match with regex.fullmatch(path), never regex.match.
    """
    tokens = []
    count = 0
    i, n = 0, len(pattern)
    while i < n:
        if pattern.startswith("**/", i):
            tokens.append("((?:.*/)?)")
            count += 1
            i += 3
        elif pattern.startswith("**", i):
            tokens.append("(.*)")
            count += 1
            i += 2
        elif pattern[i] == "*":
            tokens.append("([^/]*)")
            count += 1
            i += 1
        elif pattern[i] == "?":
            tokens.append("([^/])")
            count += 1
            i += 1
        else:
            tokens.append(re.escape(pattern[i]))
            i += 1
    return re.compile("".join(tokens)), count


def substitute_refs(template, captures):
    """Replace {1}, {2}, ... in a parent template with a matched child's captures."""
    return REF_RE.sub(lambda m: captures[int(m.group(1)) - 1], template)


def build_heading_regex(section):
    """Build a case-insensitive '## <section words>' matcher for a configured section name."""
    words = [re.escape(w) for w in section.split()]
    return re.compile(r"^##\s+" + r"\s+".join(words), re.IGNORECASE)


def _is_str_list(value):
    return isinstance(value, list) and all(isinstance(v, str) for v in value)


def load_raw_config(path):
    """Read and JSON-parse the config file. Raises ConfigError if it isn't valid JSON."""
    with open(path, encoding="utf-8") as fh:
        content = fh.read()
    try:
        return json.loads(content)
    except json.JSONDecodeError as exc:
        raise ConfigError(f"{path} is not valid JSON ({exc})")


def validate_config(raw):
    """Validate and compile the parsed config. Returns (compiled_config, error_messages).

    On any error, compiled_config is None and every problem found is reported
    -- a config with three typos should say so three times, not stop at the
    first one.
    """
    errors = []
    if not isinstance(raw, dict):
        return None, ["config root must be a JSON object"]

    for key in sorted(set(raw) - ALLOWED_TOP_KEYS):
        errors.append(f"unknown top-level key '{key}'")

    roots = raw.get("roots", ["."])
    if not _is_str_list(roots) or not roots:
        errors.append("'roots' must be a non-empty list of strings")
        roots = ["."]

    exclude = raw.get("exclude", [])
    if not _is_str_list(exclude):
        errors.append("'exclude' must be a list of strings")
        exclude = []

    parent_links = []
    pl_raw = raw.get("parent_links", [])
    if not isinstance(pl_raw, list):
        errors.append("'parent_links' must be a list")
        pl_raw = []
    for i, rule in enumerate(pl_raw):
        label = f"parent_links[{i}]"
        if not isinstance(rule, dict):
            errors.append(f"{label} must be an object")
            continue
        children = rule.get("children")
        parent = rule.get("parent")
        if not isinstance(children, str) or not children:
            errors.append(f"{label}.children must be a non-empty string")
            continue
        if not isinstance(parent, str) or not parent:
            errors.append(f"{label}.parent must be a non-empty string")
            continue
        children_regex, group_count = compile_glob(children)
        bad_refs = sorted(
            {int(n) for n in REF_RE.findall(parent)} - set(range(1, group_count + 1))
        )
        if bad_refs:
            errors.append(
                f"{label}.parent references {{{bad_refs[0]}}} but children pattern "
                f"'{children}' only has {group_count} wildcard(s)"
            )
            continue
        parent_links.append({"children_regex": children_regex, "parent_template": parent})

    lane_traces = []
    lt_raw = raw.get("lane_traces", [])
    if not isinstance(lt_raw, list):
        errors.append("'lane_traces' must be a list")
        lt_raw = []
    for i, rule in enumerate(lt_raw):
        label = f"lane_traces[{i}]"
        if not isinstance(rule, dict):
            errors.append(f"{label} must be an object")
            continue
        from_pattern = rule.get("from")
        to_patterns = rule.get("to")
        if not isinstance(from_pattern, str) or not from_pattern:
            errors.append(f"{label}.from must be a non-empty string")
            continue
        if not _is_str_list(to_patterns) or not to_patterns:
            errors.append(f"{label}.to must be a non-empty list of strings")
            continue
        from_regex, _ = compile_glob(from_pattern)
        to_regexes = [compile_glob(p)[0] for p in to_patterns]
        lane_traces.append(
            {"from_regex": from_regex, "to_regexes": to_regexes, "to_patterns": to_patterns}
        )

    ears = None
    if "ears" in raw:
        ears_raw = raw["ears"]
        if not isinstance(ears_raw, dict):
            errors.append("'ears' must be an object")
        else:
            files_pattern = ears_raw.get("files")
            section = ears_raw.get("section", DEFAULT_EARS_SECTION)
            if not isinstance(files_pattern, str) or not files_pattern:
                errors.append("ears.files must be a non-empty string")
            elif not isinstance(section, str) or not section:
                errors.append("ears.section must be a non-empty string")
            else:
                files_regex, _ = compile_glob(files_pattern)
                ears = {"files_regex": files_regex, "section": section}

    installed_maps = raw.get("installed_maps", [])
    if not isinstance(installed_maps, list) or not all(
            isinstance(m, dict) and isinstance(m.get("root"), str) and m.get("root")
            and isinstance(m.get("map"), str) and os.path.isfile(m.get("map"))
            for m in installed_maps):
        errors.append("'installed_maps' must be a list of {root, map} where map is a file")
        installed_maps = []

    if errors:
        return None, errors
    return {
        "roots": roots,
        "exclude": exclude,
        "parent_links": parent_links,
        "lane_traces": lane_traces,
        "ears": ears,
        "installed_maps": installed_maps,
    }, []


def discover_markdown_files(roots, extra_excludes):
    """Walk roots for *.md files, pruning default and configured excluded directories."""
    bare_excludes = set(DEFAULT_EXCLUDED_DIR_NAMES)
    prefix_excludes = []
    for entry in extra_excludes:
        cleaned = entry.strip().strip("/")
        if not cleaned:
            continue
        if "/" in cleaned:
            prefix_excludes.append(cleaned)
        else:
            bare_excludes.add(cleaned)

    found = set()
    for root in roots:
        for dirpath, dirnames, filenames in os.walk(root):
            rel_dir = to_posix(os.path.normpath(dirpath))
            if rel_dir == ".":
                rel_dir = ""
            kept = []
            for d in dirnames:
                child = f"{rel_dir}/{d}" if rel_dir else d
                if d in bare_excludes or any(
                    child == p or child.startswith(p + "/") for p in prefix_excludes
                ):
                    continue
                kept.append(d)
            dirnames[:] = kept
            for name in filenames:
                if name.endswith(".md"):
                    found.add(f"{rel_dir}/{name}" if rel_dir else name)
    return found


def load_installed_maps(entries):
    """(root, function, {installed path: repository path}) per entry. A folder whose files are
    installed somewhere else than the repository keeps them (map's installed_path says where)
    writes its links as they read once installed."""
    found = []
    for entry in entries:
        root = to_posix(os.path.normpath(entry["root"]))
        spec = importlib.util.spec_from_file_location("installed_map", entry["map"])
        module = importlib.util.module_from_spec(spec)
        sys.dont_write_bytecode = True
        spec.loader.exec_module(module)
        placed = {}
        for base, dirs, names in os.walk(root):
            dirs[:] = [d for d in dirs if d not in DEFAULT_EXCLUDED_DIR_NAMES]
            for name in names:
                source = to_posix(os.path.relpath(os.path.join(base, name), root))
                installed = module.installed_path(source)
                placed[installed] = f"{root}/{source}"
                while "/" in installed and "/" in source:
                    installed, source = installed.rsplit("/", 1)[0], source.rsplit("/", 1)[0]
                    placed.setdefault(installed, f"{root}/{source}")
        found.append((root, module.installed_path, placed))
    return found


def resolve_installed(file_rel, target, maps):
    """The repository path a link leads to, None when it leads nowhere once installed, or
    False when no map has a say (the file is outside every root, or the link leaves it)."""
    for root, installed_path, placed in maps:
        # A link that leaves the folder in the repository is the repository's own, not installed.
        if file_rel.startswith(root + "/") and resolve_link(file_rel, target).startswith(root + "/"):
            here = installed_path(file_rel[len(root) + 1:])
            there = resolve_link(here, target)
            if there == ".." or there.startswith("../"):
                return False
            return placed.get(there)
    return False


def check_broken_links(files, file_texts, maps=()):
    """Resolve every relative link in every file. Returns (errors, resolved_count, link_index)."""
    errors = []
    resolved_count = 0
    link_index = {}
    for f in files:
        stripped = strip_code_spans(file_texts[f])
        resolved_targets = []
        raws = [m.group(1) for m in LINK_RE.finditer(stripped)]
        raws += [m.group(1) for m in REFDEF_RE.finditer(stripped)]
        raws += [m.group(1) for m in HREF_RE.finditer(stripped)]
        for raw in raws:
            target = clean_link_target(raw)
            anchor = split_anchor(raw)
            if target is None:
                # `(#heading)` points into this same file.
                if anchor and raw.strip().startswith("#") and f.endswith(".md"):
                    if anchor.lower() not in heading_anchors(file_texts[f]):
                        errors.append(f"BROKEN ANCHOR   {f} -> #{anchor}")
                continue
            candidate = resolve_installed(f, target, maps)
            if candidate is False:
                candidate = resolve_link(f, target)
            if candidate is not None and os.path.exists(candidate):
                resolved_targets.append(candidate)
                resolved_count += 1
                if anchor and candidate.endswith(".md") and candidate in file_texts:
                    if anchor.lower() not in heading_anchors(file_texts[candidate]):
                        errors.append(f"BROKEN ANCHOR   {f} -> {target}#{anchor}")
            else:
                errors.append(f"BROKEN LINK   {f} -> {target}")
        link_index[f] = resolved_targets
    return errors, resolved_count, link_index


# Precision over recall: ordinary prose ("part of", the "heading" of a doc) must not turn the
# gate red. After the name: section, sección, apartado, heading. Before it: section, sección,
# apartado only, with the optional number, "of/de" and "called/llamado".
_Q = (r'"[^"\n]{2,80}"|“[^”\n]{2,80}”|«[^»\n]{2,80}»'
      r"|‘[^’\n]{2,80}’|(?<!\w)'[^'\n]{2,80}'(?!\w)|`[^`\n]{2,80}`")
QUOTED_RE = re.compile(_Q)
_AND = r"(?i:,|and|y|or|o|&)"
_CHAIN = rf"(?:{_Q})(?:\s*{_AND}\s*(?:{_Q}))*"
_SEC = r"(?i:sections?|secci[oó]n|secciones|apartados?)"
_SEC_AFTER = r"(?i:sections?|secci[oó]n|secciones|apartados?|headings?)"
_OPT = r"(?:(?:(?i:of|the|de|del|la|el|called|llamado|llamada)|\d+(?:\.\d+)*)\s+){0,2}"
_PREP = r"(?i:of|in|de|del|en)\s+(?:(?i:the|el|la)\s+)?"
# a document: a path ending in .md, or a bare ALL-CAPS name of 3+ characters (README, SETUP),
# with optional backticks. Case-sensitive on purpose: `readme` and `UI` are not documents.
_PATH = r"[\w./-]+\.md"
_BARE = r"[A-Z][A-Z0-9_-]{2,}"
_DOC_NAME = rf"{_PATH}|{_BARE}"
_SEP = r"\s*(?:,|(?i:and|y|or|o))\s+"
# where a sentence may end after a bare name that closes the noun phrase
_END = r"(?:\s*\Z|[.,;:!?](?:\s|\Z)|[)\]}])"


def _docs(tail):
    """One or more documents, each a path ending in .md (not followed by `-` or a word
    character) or a bare ALL-CAPS name of 3+ characters. A bare name is a document only
    where the noun phrase ends: before `tail`, or before a separator that continues the
    chain (`README and SETUP.md`). `the SETUP wizard` is not a document. A chain only
    continues from a document."""
    def elem(look):
        return rf"(?<![\w./-])(?:`?(?:{_PATH})`?(?![\w-]|\.\w)|`?(?:{_BARE})`?(?={look}))"
    return rf"(?:{elem(_SEP)}{_SEP})*{elem(tail)}"


_DOCS_END = _docs(_END)
# `DOC section "X"` / `DOC's section "X"`: the bare name is followed directly by the word
_DOCS_LEAD = _docs(rf"(?:['’]s)?\s+{_SEC}\b")
# `DOC's "X" section`
_DOCS_POSS = _docs(r"['’]s\s")
# The only shapes where a document is bound to a cited section name (X); each is
# case-insensitive in its words and case-sensitive in the document.
CITE_SHAPES = [re.compile(rx) for rx in (
    # DOC section "X"   /   DOC's section "X"
    rf"(?P<d>{_DOCS_LEAD})(?:['’]s)?\s+{_SEC}\s+{_OPT}(?P<c>{_CHAIN})",
    # DOC's "X" section
    rf"(?P<d>{_DOCS_POSS})['’]s\s+(?P<c>{_CHAIN})\s+{_SEC_AFTER}\b",
    # "X" section of/in DOC   (the "X" section of DOC)
    rf"(?P<c>{_CHAIN})\s+{_SEC_AFTER}\b\s+{_PREP}(?P<d>{_DOCS_END})",
    # section "X" of/in DOC   /   la sección "X" de/del/en DOC
    rf"\b{_SEC}\s+{_OPT}(?P<c>{_CHAIN})\s+{_PREP}(?P<d>{_DOCS_END})",
)]
DOC_FIND_RE = re.compile(rf"(?<![\w./-])`?({_DOC_NAME})`?(?![\w-])")
NOT_A_SECTION_RE = re.compile(r"(?:\w+://|www\.)\S*")
FILENAME_RE = re.compile(r"[\w./-]+\.\w{1,5}")
URL_RE = re.compile(r"\w+://\S+")
IGNORE_MARKER = "doc-lint: ignore-section"
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n\s*\n|\n(?=[ \t]*(?:[-*+][ \t]|\d+[.)][ \t]|\|))")


def _with_unnumbered(slugs):
    """`10-linear-sync-report` is also citable as `linear-sync-report`."""
    return set(slugs) | {re.sub(r"^\d+-", "", x) for x in slugs}


def _cited_bound(sentence):
    """(documents, names) for every shape in which a document is bound to quoted section names."""
    out = []
    for rx in CITE_SHAPES:
        for m in rx.finditer(sentence):
            names = [q[1:-1] for q in QUOTED_RE.findall(m.group("c"))]
            # a quoted file name (`section of `CLAUDE.md``) or URL is not a section name
            names = [n for n in names if not FILENAME_RE.fullmatch(n) and not NOT_A_SECTION_RE.match(n)]
            if names:
                out.append((DOC_FIND_RE.findall(m.group("d")), names))
    return out


def check_section_citations(files, file_texts):
    """A quoted section name cited in prose must be a heading somewhere real.

    A citation is checked only when the document is grammatically bound to it, in one of
    these shapes (X is a quoted name, DOC a path ending in .md, not followed by `-`, a word
    character or a further extension (`a.md.bak`; a sentence-final `of README.md.` is fine), or a bare ALL-CAPS name of 3+ characters such as README whose NAME.md exists;
    `readme` and `UI` are not documents, and a bare name is one only where the noun phrase
    ends: before . , ; : ! ? or a closing bracket or the end, or directly before the word
    section in the first shape, so `the SETUP wizard` is a plain word, while `The "Settings" section of the SETUP.` is
    flagged by design: a bare name that ends the sentence is a document. The object of of / in
    / de / del / en must itself be a document, and a chain `README and SETUP.md` continues
    only from a document): `DOC section "X"`, `DOC's "X" section`, `the "X" section of/in DOC`,
    `section "X" of/in DOC`, and in Spanish `la sección / el apartado "X" de/del/en DOC`.
    `section` also reads sección, apartado, plurals and chains (`"X" and "Y" sections`),
    `"X" heading` reads as a name then word; the name may carry a number (`section 3 "X"`)
    or `called`. Quotes may be straight or curly, single (not an apostrophe), guillemets or
    backticks, with bold around the word or name. A quoted URL or file name is never a
    name. Any other sentence is not checked even if it names a document, so
    `Open README.md and click the "Settings" section in the app` is ordinary prose, and so
    is `The "Settings" section of settings.json` (a config section). Each document is printed
    once in an error. If several documents are bound (`of a.md and b.md`), X may be a
    heading of any one. X must match (as a GitHub slug, so case and punctuation do not
    matter) a heading in a named document (any one of them, if several), resolved against
    the scan, then the citing file's folder, then the repo root, even when the file is
    outside the scan; a named .md file that does not exist is reported. A sentence that
    carries the marker `<!-- doc-lint: ignore-section -->` is skipped: use it for a
    deliberate mention of a title that no longer exists, or of a section of generated output
    that no file here holds. A sentence ends at . ! ? or a blank line, and a list item or
    table row is its own sentence. A leading number in a heading ("10. Linear Sync Report")
    is optional in the citation, and a citation written as `## X` (heading syntax, which
    describes a template) is not read. Code fences are not read."""
    errors = []
    by_name = {}
    for f in files:
        by_name.setdefault(os.path.basename(f), []).append(f)
    anchors = {f: _with_unnumbered(heading_anchors(file_texts[f])) for f in files}
    disk = {}

    def headings_of(citing, token):
        """Heading slugs of the markdown file `token` names, or None if it does not exist."""
        norm = os.path.normpath(token).replace(os.sep, "/")
        for cand in (resolve_link(citing, token), norm):
            if cand in anchors:
                return anchors[cand]
            if os.path.isfile(cand):
                if cand not in disk:
                    with open(cand, encoding="utf-8") as fh:
                        disk[cand] = _with_unnumbered(heading_anchors(fh.read()))
                return disk[cand]
        base = by_name.get(os.path.basename(token))
        if base:
            return set().union(*(anchors[g] for g in base))
        return None

    for f in files:
        body = FENCE_RE.sub("", file_texts[f]).replace("**", "").replace("__", "")
        seen = set()
        for sentence in SENTENCE_SPLIT_RE.split(body):
            if not sentence or IGNORE_MARKER in sentence:
                continue
            for docs, names in _cited_bound(URL_RE.sub("", sentence)):
                pool = set()
                where = []
                missing = False
                chain = []
                for d in docs:
                    tok = d if d.endswith(".md") else d + ".md"
                    if tok != d and headings_of(f, tok) is None:
                        break  # a bare name that is no document: just a word, and the chain ends
                    chain.append(tok)
                for tok in dict.fromkeys(chain):
                    where.append(tok)
                    found = headings_of(f, tok)
                    if found is None:
                        if (f, tok) not in seen:
                            seen.add((f, tok))
                            errors.append(f"BROKEN SECTION   {f} cites a section of {tok}, which does not exist")
                        missing = True
                    else:
                        pool |= found
                if missing or not where:
                    continue
                for x in names:
                    if x.startswith("#"):
                        continue  # `## X` is heading syntax in a template, usually of a file the repo does not hold
                    if github_slug(x) not in pool and (f, x, tuple(where)) not in seen:
                        seen.add((f, x, tuple(where)))
                        errors.append(f"BROKEN SECTION   {f} cites section \"{x}\", no such heading in {', '.join(where)}")
    return errors


def check_parent_links(rules, files, link_index):
    """Each file matching a rule's children glob must link a file matching its parent glob."""
    errors = []
    for rule in rules:
        for f in files:
            match = rule["children_regex"].fullmatch(f)
            if not match:
                continue
            resolved_pattern = substitute_refs(rule["parent_template"], match.groups())
            parent_regex, _ = compile_glob(resolved_pattern)
            satisfied = any(
                t != f and parent_regex.fullmatch(t) for t in link_index.get(f, [])
            )
            if not satisfied:
                errors.append(
                    f"NO PARENT LINK   {f} (must link a parent matching {resolved_pattern})"
                )
    return errors


def check_lane_traces(rules, files, link_index):
    """Each file matching a rule's from glob must link a file matching one of its to globs."""
    errors = []
    for rule in rules:
        for f in files:
            if not rule["from_regex"].fullmatch(f):
                continue
            satisfied = any(
                t != f and any(rx.fullmatch(t) for rx in rule["to_regexes"])
                for t in link_index.get(f, [])
            )
            if not satisfied:
                targets = ", ".join(rule["to_patterns"])
                errors.append(f"NO TRACE   {f} (must link one of: {targets})")
    return errors


def check_ears(cfg, files, file_texts):
    """Each matching file must carry the configured section, containing an EARS statement."""
    errors = []
    files_regex = cfg["files_regex"]
    section = cfg["section"]
    heading_re = build_heading_regex(section)
    for f in files:
        if not files_regex.fullmatch(f):
            continue
        lines = file_texts[f].splitlines()
        start = next((i for i, ln in enumerate(lines) if heading_re.match(ln)), None)
        if start is None:
            errors.append(f"NO ACCEPTANCE CRITERIA   {f} (missing a '## {section}' heading)")
            continue
        end = next((j for j in range(start + 1, len(lines)) if H2_RE.match(lines[j])), len(lines))
        body = "\n".join(lines[start + 1:end])
        if not EARS_RE.search(body):
            errors.append(
                f"NO EARS CRITERIA   {f} (the '## {section}' section has no "
                "WHEN/IF/WHILE/WHERE ... THE SYSTEM SHALL statement)"
            )
    return errors


def print_failure(errors, closing_lines):
    print("doc_lint FAILED:")
    for e in errors:
        print(f"  {e}")
    print()
    for line in closing_lines:
        print(f"  {line}")


def main():
    config_path = os.environ.get(ENV_CONFIG_PATH, DEFAULT_CONFIG_PATH)
    compiled_config = None

    if os.path.exists(config_path):
        try:
            raw = load_raw_config(config_path)
        except ConfigError as exc:
            print_failure(
                [f"BAD CONFIG   {exc}"],
                [
                    f"{config_path} is malformed -- fix it and re-run.",
                    "A config that fails silently would disable checks without telling anyone.",
                ],
            )
            return 1
        compiled_config, config_errors = validate_config(raw)
        if config_errors:
            print_failure(
                [f"BAD CONFIG   {m}" for m in config_errors],
                [
                    f"{config_path} is malformed -- fix it and re-run.",
                    "A config that fails silently would disable checks without telling anyone.",
                ],
            )
            return 1

    roots = compiled_config["roots"] if compiled_config else ["."]
    exclude = compiled_config["exclude"] if compiled_config else []

    all_files = sorted(discover_markdown_files(roots, exclude))
    file_texts = {}
    skipped = set()
    for f in all_files:
        with open(f, encoding="utf-8") as fh:
            text = fh.read()
        file_texts[f] = text
        if is_skipped(text):
            skipped.add(f)
    files = sorted(file_texts)
    # Broken links run on every file, opted out or not. The opt-out only covers
    # the config-driven checks (see is_skipped).
    rule_files = [f for f in files if f not in skipped]

    maps = load_installed_maps(compiled_config["installed_maps"]) if compiled_config else []
    errors, resolved_count, link_index = check_broken_links(files, file_texts, maps)
    errors.extend(check_section_citations(files, file_texts))

    if compiled_config:
        errors.extend(check_parent_links(compiled_config["parent_links"], rule_files, link_index))
        errors.extend(check_lane_traces(compiled_config["lane_traces"], rule_files, link_index))
        if compiled_config["ears"]:
            errors.extend(check_ears(compiled_config["ears"], rule_files, file_texts))

    if errors:
        print_failure(
            errors,
            [
                "Fix the flagged files -- resolve broken links, anchors and cited sections, add the missing",
                "parent/lane links, or add EARS acceptance criteria -- and re-run.",
            ],
        )
        return 1

    summary = f"{len(files)} markdown files, {resolved_count} links resolved"
    if skipped:
        summary += f", {len(skipped)} opted out of rule checks"
    if compiled_config is None:
        note = f"link, anchor and section-citation check only -- no {config_path}"
    else:
        parts = []
        if compiled_config["parent_links"]:
            parts.append(f"{len(compiled_config['parent_links'])} parent-link rule(s)")
        if compiled_config["lane_traces"]:
            parts.append(f"{len(compiled_config['lane_traces'])} lane-trace rule(s)")
        if compiled_config["ears"]:
            ears_regex = compiled_config["ears"]["files_regex"]
            ears_count = sum(1 for f in rule_files if ears_regex.fullmatch(f))
            parts.append(f"EARS check on {ears_count} file(s)")
        note = ", ".join(parts) if parts else "config present, no rules configured"
    print(f"doc_lint OK: {summary} ({note}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
