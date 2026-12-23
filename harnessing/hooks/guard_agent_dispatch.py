#!/usr/bin/env python3
"""
PreToolUse hook: enforces the two agent-dispatch rules that plain doctrine text was
not enough to make anyone follow (see doctrine/universal.md, "The crew" / "An agent
lives a slice, never a task").

Installed by install.py as a Claude Code PreToolUse hook matching the Agent tool.

Contract, verified against https://code.claude.com/docs/en/hooks (fetched
2026-09-15) rather than assumed:

  - stdin carries a JSON object per PreToolUse invocation, including at least
    `session_id`, `tool_name`, and `tool_input`. For the Agent tool, `tool_input`
    carries `description`, `prompt`, `subagent_type`, and optionally `model`.
  - PreToolUse is the one event whose decision lives under `hookSpecificOutput`
    rather than a top-level `decision` field, and it is the richest of the lot:
    "four outcomes (allow, deny, ask, or defer) plus the ability to modify tool
    input before execution" (quoted from the doc's PreToolUse decision control
    section). We only ever use two of the four: `deny` and `ask`.
  - `permissionDecisionReason` reaches different audiences depending on the
    decision: "For 'deny', shown to Claude. For 'ask' ... shown to the user but
    not Claude" (same section). That is exactly the split this hook wants: the
    model check denies and the calling agent needs to see why so it can retry
    correctly; the reuse check asks and the human at the permission prompt needs
    to see why so they can decide.
  - Exit 0 with that JSON on stdout is sufficient; exit code 2 would route through
    the same `deny` path via stderr but with none of `ask`'s richer control, so
    this hook never uses it.

Two independent checks, deliberately different strengths:

  1. Model (denies). No dispatch inherits the lead's model by omission, and the
     call has to say so somewhere. There are two ways to say it and they are
     equally good: an explicit `model` argument on the call, or an agent type
     whose definition on disk carries a model in its frontmatter. Neither
     present is refused outright, with the reason saying what to add. Gaudi is
     the one role that runs on the top of the range, and it says so in its own
     definition rather than by inheriting. This is not a check on which model
     was passed, only that one is determined: the doctrine names roles by tier,
     not by pinned version, and a hardcoded model name here would go stale the
     same way a hardcoded version name would in the doctrine.

     The check covers every dispatch, not only the five roles, because the
     unnamed ones are where the bill actually lands. Measured on this machine on
     2026-09-21: `general-purpose` was 32% of the week's usage while the whole
     named crew was 4%, for the plain reason that an agent type with no model of
     its own inherits the lead's, and the lead runs on the top of the range.
     Checking only the roles left the one door with no fence on it.

     `model: inherit` counts as undetermined, wherever it is written. It is not
     a missing value, it is an explicit request for the lead's model, which is
     the outcome the doctrine refuses for everything but Gaudi. It is worth
     knowing how common that is: of the 163 plugin agent definitions installed
     here, 106 declare `inherit`, so a review that fans out several personas
     runs all of them on the top of the range unless the call says otherwise.
     `fork` is exempt, because a fork is the lead continuing itself and
     inheriting is its definition rather than an oversight.

  2. Reuse (asks), for the roles whose reuse is the default. A per-session,
     append-only register under
     ~/.claude/harnessing/agent-dispatch-register/<session_id>.jsonl records every
     recognised-role dispatch this hook has let through. A second dispatch of a
     role already in that session's register does not get silently allowed or
     silently blocked: the three legitimate reasons to open a new one anyway (the
     zone changed, it is going in circles, it hung) are real and this hook cannot
     tell them apart from a redundant one, so it asks, naming the previous
     dispatch of that role, when it fired, and what its description said.

     MarcoPolo is deliberately outside this check, and that is a rule rather than
     an exemption. Its deliverable is a written finding, so it is one per
     question and ends when the finding is written: a second, third and eighth
     dispatch in a session are the intended shape, not a smell. Asking on each
     would push exactly the behaviour the doctrine now forbids, one recon agent
     kept alive across every question until it carries several zones at once.
     Its dispatches are still recorded, so the register stays a full account of
     what the session opened.

The register only ever grows within a session and is never consulted for
liveness -- this hook has no way to know whether a previously dispatched agent is
still running, and does not pretend otherwise. It records what was dispatched,
nothing more.

Fails open, always. Any exception here -- a malformed stdin payload, a corrupt or
unreadable register file, a permissions error writing it -- prints a note to
stderr and allows the call. A guard that can break the agent is worse than the
problem it guards.
"""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROLE_NAMES = ("Gaudi", "MarcoPolo", "Faber", "Testarossa", "Janus")
WORKING_MODEL_ROLES = ("Faber", "MarcoPolo", "Testarossa", "Janus")
# The roles whose reuse is the default, and so the only ones a second dispatch is
# worth asking about. MarcoPolo is absent on purpose: see the module docstring.
REUSE_DEFAULT_ROLES = ("Gaudi", "Faber", "Testarossa", "Janus")

_CANON = {name.lower(): name for name in ROLE_NAMES}
_ROLE_ALTERNATION = "|".join(ROLE_NAMES)
# A dispatch description follows the convention "Faber: issue 98 distributors",
# optionally with an instance number ("Faber2: ..."), the doctrine's own examples
# for how instances of a role are told apart.
_DESC_RE = re.compile(r"^\s*(" + _ROLE_ALTERNATION + r")\d*\s*:", re.IGNORECASE)
# Fallback: scan the prompt's opening for "You are <Role>", the convention every
# subagent prompt in this stack is written with.
_PROMPT_RE = re.compile(r"\byou are\s+(" + _ROLE_ALTERNATION + r")\d*\b", re.IGNORECASE)
# The role agent types installed under ~/.claude/agents/ (install.py's
# ROLE_AGENT_NAMES). A dispatch through one of these carries its model in the
# definition, so the call itself does not have to repeat it.
_ROLE_AGENT_TYPES = {name.lower() for name in ROLE_NAMES}
_PROMPT_WINDOW = 1000
_DESCRIPTION_KEPT = 300
_REASON_DESCRIPTION_SHOWN = 150

# HARNESSING_GUARD_ASK=log turns the reuse "ask" into a record: the dispatch is allowed and the
# register entry carries `would_ask: true`. For a headless run (`claude -p`, the doctrine eval),
# where nobody can answer an ask and a refused second dispatch would change what is measured.
# Anything else, or unset, keeps the ask. The model check is not affected.
ASK_MODE_ENV = "HARNESSING_GUARD_ASK"

REGISTER_DIR = Path.home() / ".claude" / "harnessing" / "agent-dispatch-register"

# A fork is the lead continuing itself in another window, so inheriting the model
# is what it is for. Everything else states its model or gets refused.
MODEL_CHECK_EXEMPT_TYPES = {"fork"}
# Types Claude Code ships itself, which have no file in any agents/ directory.
# Listed so a lookup for one can skip the plugin-tree walk, never to grant an
# exemption: a built-in with no model of its own is exactly what this denies.
BUILTIN_TYPES_WITHOUT_DEFINITION = {
    "general-purpose", "explore", "plan", "claude", "statusline-setup",
    "output-style-setup", "fork",
}
# Written in a definition or passed on a call, this asks for the lead's model.
# That is the outcome the check exists to prevent, so it is not a model.
_INHERIT = "inherit"
_FRONTMATTER_SCAN_LINES = 20


def extract_role(description: str, prompt: str, subagent_type: str = "") -> str | None:
    """Read the role from the agent type first, then the description, then the
    prompt.

    The agent type is checked first because it is the only one of the three that
    is structural: `subagent_type: "faber"` names a definition on disk, while a
    description prefix is a convention someone can forget to type.

    Never guesses a role that is not one of the five -- every pattern only matches
    ROLE_NAMES literally, case-insensitively.
    """
    # Installed as a plugin, the same definitions are named harnessing:<role>.
    agent_type = re.sub(r"^harnessing:", "", (subagent_type or "").strip().lower())
    if agent_type in _ROLE_AGENT_TYPES:
        return _CANON[agent_type]
    if description:
        m = _DESC_RE.match(description)
        if m:
            return _CANON[m.group(1).lower()]
    if prompt:
        m = _PROMPT_RE.search(prompt[:_PROMPT_WINDOW])
        if m:
            return _CANON[m.group(1).lower()]
    return None


def _frontmatter_model(path: Path) -> str | None:
    """The `model:` line of a definition's frontmatter, or None.

    Reads the opening lines rather than the file: frontmatter is at the top and
    an agent definition's body can be long.
    """
    try:
        with path.open(encoding="utf-8", errors="replace") as f:
            head = [next(f, "") for _ in range(_FRONTMATTER_SCAN_LINES)]
    except OSError:
        return None
    if not head or head[0].strip() != "---":
        return None
    for line in head[1:]:
        if line.strip() == "---":
            break
        if line.lower().startswith("model:"):
            value = line.split(":", 1)[1].strip().strip("\"'")
            return value or None
    return None


def declared_model(agent_type: str, cwd: str) -> str | None:
    """The model the agent type's own definition declares, or None if it has no
    definition on disk or the definition is silent.

    Cheap lookups first, and the plugin tree last and lazily: that tree is a few
    thousand entries here, and walking it on every dispatch would put half a
    second in front of work that is usually allowed. A built-in type has no
    definition by construction, so it never triggers the walk. A name that has
    since become a built-in only costs a walk that finds nothing.
    """
    name = (agent_type or "").strip()
    if not name:
        return None
    if ":" in name:  # plugin-scoped, e.g. "compound-engineering:ce-security-reviewer"
        name = name.split(":", 1)[1]
    if name.lower() in BUILTIN_TYPES_WITHOUT_DEFINITION:
        return None
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", name):
        return None  # never build a path out of something unvetted

    # Claude Code sets CLAUDE_PLUGIN_ROOT for a plugin's own hooks: the definitions it ships.
    plugin_root = os.environ.get("CLAUDE_PLUGIN_ROOT")
    for directory in (Path(cwd) / ".claude" / "agents" if cwd else None,
                      Path.home() / ".claude" / "agents",
                      Path(plugin_root) / "agents" if plugin_root else None):
        if directory is None:
            continue
        candidate = directory / f"{name}.md"
        try:
            if candidate.is_file():
                return _frontmatter_model(candidate)
        except OSError:
            continue

    plugins = Path.home() / ".claude" / "plugins"
    try:
        for candidate in plugins.rglob(f"{name}.md"):  # lazy: stops at the first hit
            if candidate.parent.name == "agents":
                return _frontmatter_model(candidate)
    except OSError:
        return None
    return None


def determines_model(tool_input: dict, cwd: str) -> bool:
    """Whether this dispatch says which model it runs on, anywhere.

    `inherit` is not an answer. It names the lead's model, which is the outcome
    the check exists to prevent.
    """
    model = tool_input.get("model")
    if isinstance(model, str) and model.strip() and model.strip().lower() != _INHERIT:
        return True
    from_definition = declared_model(tool_input.get("subagent_type") or "", cwd)
    return bool(from_definition) and from_definition.strip().lower() != _INHERIT


def register_path(session_id: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", session_id or "")[:200] or "unknown-session"
    return REGISTER_DIR / f"{safe}.jsonl"


def load_register(path: Path) -> list[dict]:
    """Every entry this session has recorded. Fails open: a missing, unreadable or
    partially corrupt register is treated as no known prior dispatches rather than
    as a reason to block anything.
    """
    if not path.is_file():
        return []
    entries: list[dict] = []
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue  # one corrupt line does not invalidate the rest
        if isinstance(entry, dict):
            entries.append(entry)
    return entries


def append_register(path: Path, entry: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def _trim(text: str, limit: int) -> str:
    text = text.strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def build_deny_reason(role: str) -> str:
    return (
        f'{role} must run on the working model, and this call says so nowhere. Either '
        f'add an explicit model argument (e.g. model: "sonnet"), or dispatch through '
        f'the role agent type (subagent_type: "{role.lower()}", or "harnessing:{role.lower()}" '
        f'when harnessing is a plugin), whose definition '
        f'already carries it. No judgment is needed here: the doctrine reserves the top '
        f'of the range for Gaudi alone, and {role} never inherits the model of the lead '
        f'by omission.'
    )


def build_unnamed_deny_reason(agent_type: str, model: object) -> str:
    named = f'"{agent_type}"' if agent_type else "this agent type"
    said_inherit = isinstance(model, str) and model.strip().lower() == _INHERIT
    problem = (
        f'{named} was dispatched with model "inherit", which is the lead\'s model.'
        if said_inherit else
        f'{named} determines no model, so it inherits the lead\'s.'
    )
    return (
        f'{problem} The top of the range is reserved for Gaudi, and nothing reaches it '
        f'by omission. Add an explicit model argument (e.g. model: "sonnet"), or dispatch '
        f'through a role that carries one: faber to build, marcopolo to find something '
        f'out, testarossa to verify. If this genuinely needs the top of the range, say so '
        f'by passing it, so the bill has a name on it.'
    )


def build_ask_reason(role: str, prior_entries: list[dict]) -> str:
    matches = [e for e in prior_entries if e.get("role") == role]
    last = matches[-1]
    when = last.get("timestamp") or "an earlier point this session"
    what = _trim(last.get("description") or "", _REASON_DESCRIPTION_SHOWN)
    extra = f" ({len(matches)} previous dispatches of {role} this session.)" if len(matches) > 1 else ""
    return (
        f'This session already dispatched {role} at {when}: "{what}".{extra} '
        f'An agent lives a slice, not a task -- reuse it unless the zone changed, '
        f'it is going in circles, it hung, or what it holds is finished work. '
        f'Dispatch a new {role} anyway?'
    )


def decide(role: str | None, tool_input: dict, prior_entries: list[dict], cwd: str = "") -> tuple[str | None, str | None]:
    """Return (permissionDecision, reason). (None, None) means allow, silently."""
    agent_type = (tool_input.get("subagent_type") or "").strip()
    if agent_type.lower() not in MODEL_CHECK_EXEMPT_TYPES and not determines_model(tool_input, cwd):
        if role in WORKING_MODEL_ROLES:
            return "deny", build_deny_reason(role)
        return "deny", build_unnamed_deny_reason(agent_type, tool_input.get("model"))

    if role in REUSE_DEFAULT_ROLES and any(e.get("role") == role for e in prior_entries):
        return "ask", build_ask_reason(role, prior_entries)

    return None, None


def emit(decision: str, reason: str) -> None:
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision,
            "permissionDecisionReason": reason,
        }
    }))


def main() -> int:
    try:
        raw = sys.stdin.buffer.read().decode("utf-8")   # the payload is UTF-8, never the locale's code page
        payload = json.loads(raw) if raw.strip() else {}
    except Exception as e:
        print(f"guard_agent_dispatch: could not parse hook input ({e}); allowing.", file=sys.stderr)
        return 0

    try:
        tool_name = payload.get("tool_name", "")
        if tool_name and tool_name != "Agent":
            return 0  # the matcher should already restrict this; be safe anyway

        tool_input = payload.get("tool_input") or {}
        description = tool_input.get("description") or ""
        prompt = tool_input.get("prompt") or ""

        role = extract_role(description, prompt, tool_input.get("subagent_type") or "")

        session_id = payload.get("session_id") or ""
        path = register_path(session_id)
        prior_entries = load_register(path) if role else []

        decision, reason = decide(role, tool_input, prior_entries, payload.get("cwd") or "")

        if decision == "deny":
            emit("deny", reason)
            return 0

        if role is None:
            return 0  # allowed, and it is not a role, so there is nothing to record

        entry = {
            "role": role,
            "description": description[:_DESCRIPTION_KEPT],
            "model": tool_input.get("model"),
            "subagent_type": tool_input.get("subagent_type"),
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        if decision == "ask" and os.environ.get(ASK_MODE_ENV, "").strip().lower() == "log":
            entry["would_ask"] = True
            decision = None
        try:
            append_register(path, entry)
        except OSError as e:
            print(f"guard_agent_dispatch: could not write dispatch register ({e}); allowing anyway.", file=sys.stderr)

        if decision == "ask":
            emit("ask", reason)
        return 0
    except Exception as e:
        print(f"guard_agent_dispatch: unexpected error ({e}); allowing.", file=sys.stderr)
        return 0


if __name__ == "__main__":
    sys.exit(main())
