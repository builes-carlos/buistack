#!/usr/bin/env bash
# Idempotent installer for devaing's skills, and for the harnessing it requires.
#
# With Python 3 and ../harnessing beside this folder, harnessing's installer does the
# whole job: it installs harnessing and links devaing's skills into this clone, under one
# set of rules (harnessing/install.py, harnessing/install-contract.md). Without either,
# this script copies devaing's skills, says what is missing and exits non-zero. No network.
#
# Usage:
#   ./install.sh            install, report what changed, changed or not
#   ./install.sh --check    report only, write nothing, exit 1 if incomplete
set -euo pipefail

SKILLS_DIR="$HOME/.claude/skills"
REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
HARNESSING="$REPO_DIR/../harnessing/install.py"

CHECK=0
for arg in "$@"; do
  case "$arg" in
    --check) CHECK=1 ;;
    *) echo "unknown option: $arg" >&2; exit 2 ;;
  esac
done

# No ~/.claude at all: nothing to install onto, and not an error -- the same
# "skipped" verdict harnessing/install.py gives for the same situation.
if [ ! -d "$HOME/.claude" ]; then
  echo "  [skipped ] skills: no ~/.claude on this machine"
  echo "devaing requires harnessing. For a project used with another runtime, run from the clone:"
  echo "  python harnessing/install.py --path <project>"
  exit 0
fi

# nullglob so a repo moved or a skills/ directory missing reports as "no
# skills found" rather than iterating over the literal, unexpanded glob
# string and trying to install a skill named "devaing-*".
shopt -s nullglob
skill_dirs=("$REPO_DIR"/skills/devaing-*/)

if [ ${#skill_dirs[@]} -eq 0 ]; then
  echo "  [missing ] skills: no devaing-* directories found under $REPO_DIR/skills -- wrong location?"
  exit 1
fi

done_message() {
  echo ""
  echo "Done. Restart Claude Code to pick up any new or updated skills."
  echo ""
  echo "Then run /devaing-init to start your first project."
}

# Found by running it: a `python` on PATH may be a stub that only opens a store.
PYTHON=""
for c in python3 python py; do
  if "$c" -c 'import sys; sys.exit(sys.version_info[0] != 3)' >/dev/null 2>&1; then PYTHON="$c"; break; fi
done

if [ -f "$HARNESSING" ] && [ -n "$PYTHON" ]; then
  # In Git Bash, hand Python Windows paths: its own conversion skips a path with an
  # apostrophe. Python takes the home folder from USERPROFILE, this script from HOME.
  native() { if command -v cygpath >/dev/null 2>&1; then cygpath -w "$1"; else printf '%s' "$1"; fi; }
  if command -v cygpath >/dev/null 2>&1; then export USERPROFILE="$(native "$HOME")"; fi
  args=(--skip-doctrine --module-skills "$(native "$REPO_DIR/skills")")
  if [ "$CHECK" -eq 1 ]; then args+=(--check); fi
  echo "(no doctrine pointer is written here; for a project: python $HARNESSING --path <project>)"
  if ! "$PYTHON" "$(native "$HARNESSING")" "${args[@]}"; then
    echo "devaing requires harnessing, and the install is not complete. See the lines above."
    exit 1
  fi
  if [ "$CHECK" -eq 0 ]; then done_message; fi
  exit 0
fi

# One of: absent | current | stale | obstructed -- the four states
# install-contract.md declares generic to any install mechanism. devaing
# copies rather than links, so the two link-specific states (linked,
# dangling) never apply here.
skill_state() {
  local src="$1" dest="$2" f base
  if [ -e "$dest" ] && [ ! -d "$dest" ]; then
    echo "obstructed"; return
  fi
  if [ ! -d "$dest" ]; then
    echo "absent"; return
  fi
  for f in "$src"*.md; do
    base="$(basename "$f")"
    if [ ! -f "$dest/$base" ] || ! cmp -s "$f" "$dest/$base"; then
      echo "stale"; return
    fi
  done
  echo "current"
}

incomplete=0

for skill in "${skill_dirs[@]}"; do
  name="$(basename "$skill")"
  dest="$SKILLS_DIR/$name"
  # A link is never copied through: it leads into a clone.
  if [ -L "$dest" ]; then
    if [ "$dest" -ef "$skill" ]; then
      echo "  [ok      ] $name: linked at $dest"
    else
      echo "  [missing ] $name: $dest is a link to somewhere else -- not touching it"
      incomplete=1
    fi
    continue
  fi
  state="$(skill_state "$skill" "$dest")"

  case "$state" in
    current)
      echo "  [ok      ] $name: already up to date at $dest"
      ;;
    obstructed)
      echo "  [missing ] $name: $dest exists and is not a directory this installer owns -- not touching it"
      incomplete=1
      ;;
    absent|stale)
      if [ "$CHECK" -eq 1 ]; then
        if [ "$state" = "absent" ]; then
          echo "  [missing ] $name: would copy to $dest"
        else
          echo "  [missing ] $name: copied and stale at $dest; would update"
        fi
        incomplete=1
      else
        mkdir -p "$dest"
        for f in "$skill"*.md; do
          cp "$f" "$dest/"
        done
        if [ "$state" = "absent" ]; then
          echo "  [written ] $name: copied to $dest"
        else
          echo "  [updated ] $name: copied to $dest"
        fi
      fi
      ;;
  esac
done

echo ""
if [ ! -f "$HARNESSING" ]; then
  echo "  [missing ] harnessing: $HARNESSING not found"
  todo="From a full buistack clone run: python harnessing/install.py --skip-doctrine"
else
  echo "  [missing ] harnessing: no Python 3 on this machine"
  todo="Install Python 3, then run: python $HARNESSING --skip-doctrine"
fi
echo "devaing requires harnessing: without it /devaing-work stops before dispatching anything. $todo"
exit 1
