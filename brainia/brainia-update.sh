#!/usr/bin/env bash
# brainia-update.sh: bring an instance's framework files up to date from an upstream git
# remote, without touching anything personal.
#
#   bash brainia-update.sh [--check | --dry-run | --force | --validate | --help]
#
# Every path in the lists is a source path, as the framework's repository spells it. In an
# installed instance (this script in .framework/) installed_path says where each one lives.
#
# It adds a remote and fetches; it never commits and never rewrites history. The lists
# below are the whole decision about what an update may touch: FRAMEWORK_FILES are replaced
# when upstream differs, STARTER_FILES are created only when absent, RETIRED_FILES are
# files an earlier release shipped and a later one dropped. Everything else, the vault above
# all, is the instance's own. The lists are read from upstream's copy of this script
# first, so a single run delivers files this copy has never heard of.
#
# Pointing at another upstream: put BRAINIA_REMOTE_URL (and, if needed,
# BRAINIA_REMOTE_PATH_PREFIX, BRAINIA_REMOTE_NAME, BRAINIA_BRANCH) in a gitignored
# .brainia-update.local next to this script. An empty prefix means the repo is flat.

FRAMEWORK_FILES=(
  "AGENTS.md"
  "BRAINIA-VERSION"
  "CHANGELOG.md"
  "CLAUDE.md"
  "CONTRIBUTING.md"
  "LICENSE"
  "LIGHT.md"
  "README.md"
  "SETUP.md"
  "brainia-update.sh"
  "install.py"
  "marketplace-entry.json"
  ".claude-plugin/plugin.json"
  ".claude/agents/people-updater.md"
  ".claude/skills/braindump/SKILL.md"
  ".claude/skills/area-sync/SKILL.md"
  ".claude/skills/knowledge-consolidation/SKILL.md"
  ".claude/skills/meeting-transcript/SKILL.md"
  ".claude/skills/onboarding/SKILL.md"
  ".claude/skills/scout/SKILL.md"
  ".claude/skills/update-brainia/SKILL.md"
  ".claude/skills/url-dump/SKILL.md"
  ".claude/skills/weekly-checkin/SKILL.md"
  "docs/AGENT-SUPPORT.md"
  "docs/commands.md"
  "docs/configuration.md"
  "docs/first-run.md"
  "docs/upgrading.md"
  "docs/vault-structure.md"
  "areas/_profile-template.md"
  "areas/_template.md"
  "areas/biz.md"
  "areas/career.md"
  "areas/code.md"
  "areas/finances.md"
  "areas/health.md"
  "areas/learning.md"
  "areas/people.md"
  "areas/personal.md"
  "areas/strategy.md"
  "areas/work.md"
  "global-hooks/README.md"
  "global-hooks/guard-bulk-extraction.py"
  "global-hooks/install.py"
  "hooks/guard-vault-writes.py"
  "hooks/test_area.py"
  "hooks/test_guard_bulk_extraction.py"
  "hooks/test_guard_vault_writes.py"
  "hooks/test_install.py"
  "hooks/test_migrate_areas.py"
  "hooks/test_session_capture.py"
  "hooks/test_surface_rules.py"
  "hooks/test_update.py"
  "scripts/check_framework_files.py"
  "scripts/check_version_bump.py"
  "hooks/test_layout.py"
  "hooks/test_migrate_layout.py"
  "scripts/area.py"
  "scripts/fileops.py"
  "scripts/layout.py"
  "scripts/migrate_areas.py"
  "scripts/migrate_layout.py"
  "scripts/session_capture.py"
  "scripts/validate-agent-surface.sh"
)

# Starters: created when absent, never overwritten (the person's own from then on).
STARTER_FILES=(
  "vault/entities.md"
  "06-templates/analysis-template.md"
  "06-templates/context-template.md"
  "06-templates/entity-template.md"
  "06-templates/people-profile-template.md"
  "06-templates/process-template.md"
  "06-templates/project-hub-template.md"
  "06-templates/todo-template.md"
)

# Retired: shipped once, dropped later. An entry may carry a second path, the place the
# file was staged before an area copied it to the first one; both histories count.
# A retired file is removed only when it is byte for byte a version upstream once shipped.
RETIRED_FILES=(
  ".claude/agents/brief-people-updater.md"
  ".claude/agents/worker-analyst.md"
  ".claude/agents/worker-data-collector.md"
  ".claude/agents/worker-executor.md"
  ".claude/agents/worker-file-ops.md"
  ".claude/agents/worker-publisher.md"
  ".claude/agents/worker-researcher.md"
  ".claude/skills/daily-brief/SKILL.md"
  ".claude/skills/comprehensive-analysis/SKILL.md"
  ".claude/skills/auto-research/SKILL.md"
  "docs/workers.md"
  "TO-DO.md"
  "fronts/work/skills/create-user-story/SKILL.md"
  "fronts/work/skills/export-open-issues/SKILL.md"
  "fronts/work/skills/generate-prd/SKILL.md"
  "fronts/work/skills/generate-release-notes/SKILL.md"
  "fronts/work/skills/publish-to-confluence/SKILL.md"
  "fronts/work/skills/team-brief/SKILL.md"
  "fronts/work/skills/update-knowledge-base/SKILL.md"
  ".claude/skills/create-user-story/SKILL.md fronts/work/skills/create-user-story/SKILL.md"
  ".claude/skills/export-open-issues/SKILL.md fronts/work/skills/export-open-issues/SKILL.md"
  ".claude/skills/generate-prd/SKILL.md fronts/work/skills/generate-prd/SKILL.md"
  ".claude/skills/generate-release-notes/SKILL.md fronts/work/skills/generate-release-notes/SKILL.md"
  ".claude/skills/publish-to-confluence/SKILL.md fronts/work/skills/publish-to-confluence/SKILL.md"
  ".claude/skills/team-brief/SKILL.md fronts/work/skills/team-brief/SKILL.md"
  ".claude/skills/update-knowledge-base/SKILL.md fronts/work/skills/update-knowledge-base/SKILL.md"
  "fronts/code/profiles/engineer.md"
  "fronts/code/profiles/engineering-lead.md"
  "fronts/work/profiles/designer.md"
  "fronts/work/profiles/founder.md"
  "fronts/work/profiles/marketer.md"
  "fronts/work/profiles/product-manager.md"
  "fronts/_profile-template.md"
  "fronts/_template.md"
  "fronts/biz.md"
  "fronts/career.md"
  "fronts/code.md"
  "fronts/finances.md"
  "fronts/health.md"
  "fronts/learning.md"
  "fronts/people.md"
  "fronts/personal.md"
  "fronts/strategy.md"
  "fronts/work.md"
  ".claude/skills/front-sync/SKILL.md"
  "hooks/test_front.py"
  "scripts/front.py"
)

MODE=interactive
FW=""             # ".framework/" in an installed instance, empty before that
UPSTREAM_REF=""
PREFIX=""
NEW_LIST=()
CHANGED_LIST=()
GONE_LIST=()      # retired and untouched since shipped: safe to remove
KEPT_LIST=()      # retired but edited by the person: reported, never deleted
YOURS_LIST=()     # the person's own file under a framework name in other capitals
BACKUPS=0

say()  { printf '%s\n' "$*"; }
warn() { printf 'warning: %s\n' "$*" >&2; }
die()  { printf 'error: %s\n' "$*" >&2; exit 1; }

usage() {
  cat <<'USAGE'
Usage: bash brainia-update.sh [option]

  (no option)   interactive: asks about each new and changed file
  --check       list what an update would change; write nothing
  --dry-run     same list, worded as what would happen; write nothing
  --force       apply everything; each replaced file is copied to <file>.backup-<timestamp> first
  --validate    only run scripts/validate-agent-surface.sh
  --help, -h    this text

Run it from anywhere; it works on the instance it sits in (from .framework/, the folder
above), which must be inside a git repository. Your notes and templates are never touched.
USAGE
}

# Dotted-number comparison: succeeds when $1 is lower than $2. A version that is not
# dotted numbers is never "lower", so odd tags never block an update.
version_lt() {
  local re='^[0-9]+(\.[0-9]+)*$'
  [[ $1 =~ $re && $2 =~ $re ]] || return 1
  local IFS=. i a b
  local -a x y
  read -r -a x <<<"$1"
  read -r -a y <<<"$2"
  for ((i = 0; i < ${#x[@]} || i < ${#y[@]}; i++)); do
    a=${x[i]:-0}; b=${y[i]:-0}
    ((10#$a < 10#$b)) && return 0
    ((10#$a > 10#$b)) && return 1
  done
  return 1
}

# The same map as scripts/layout.py (a test compares the two): what the agents and git read
# stays at the root, vault/ and 06-templates/ are the person's, the rest is .framework/.
installed_path() {
  case $1 in
    .claude/*|AGENTS.md|CLAUDE.md|.gitignore) printf '%s' "$1" ;;
    vault/*) printf '%s' "${1#vault/}" ;;
    06-templates/*) printf 'templates/%s' "${1#06-templates/}" ;;
    *) printf '.framework/%s' "$1" ;;
  esac
}
local_path() { if [ -n "$FW" ]; then installed_path "$1"; else printf '%s' "$1"; fi; }

up_path()  { printf '%s%s' "$PREFIX" "$1"; }
up_has()   { git cat-file -e "$UPSTREAM_REF:$(up_path "$1")" 2>/dev/null; }
up_blob()  { git rev-parse -q --verify "$UPSTREAM_REF:$(up_path "$1")" 2>/dev/null; }
up_mode()  { git ls-tree "$UPSTREAM_REF" -- "$(up_path "$1")" 2>/dev/null | awk '{print $1; exit}'; }
local_blob() { git hash-object --no-filters -- "$1" 2>/dev/null; }

# Entries of a bash array literal named $1 inside the text $2, one per line.
list_from_text() {
  printf '%s\n' "$2" \
    | awk -v n="$1" '$0 ~ "^" n "=\\(" {p=1; next} p && /^\)/ {exit} p {print}' \
    | sed -n 's/^[[:space:]]*"\([^"]*\)".*$/\1/p'
}

# One run should deliver what upstream's list says, not what this older copy remembers.
# Where upstream has no such list, this copy's own stays.
load_upstream_lists() {
  local text name line
  text=$(git show "$UPSTREAM_REF:$(up_path brainia-update.sh)" 2>/dev/null) || return 0
  for name in FRAMEWORK_FILES STARTER_FILES RETIRED_FILES; do
    local found=()
    while IFS= read -r line; do
      [ -n "$line" ] && found+=("$line")
    done < <(list_from_text "$name" "$text")
    if [ "${#found[@]}" -gt 0 ]; then
      eval "$name=(\"\${found[@]}\")"
    fi
  done
}

# True when the local file of source path $1 equals some version upstream ever shipped at
# that path (or at the staging path given as the second argument).
shipped_before() {
  local want lf c b p file
  file=$(local_path "$1")
  want=$(local_blob "$file")
  [ -n "$want" ] || return 1
  lf=$(tr -d '\r' <"$file" | git hash-object --stdin)   # a CRLF checkout of a shipped file is unedited
  for p in "$1" ${2:-}; do
    for c in $(git log --format=%H "$UPSTREAM_REF" -- "$(up_path "$p")" 2>/dev/null); do
      b=$(git rev-parse -q --verify "$c:$(up_path "$p")" 2>/dev/null) || continue
      [ "$b" = "$want" ] || [ "$b" = "$lf" ] && return 0
    done
  done
  return 1
}

# True when $1 is there only under other capitals. Windows and macOS answer to either, and
# such a file is the person's: never replaced or removed.
other_case() {
  local rest=$1 folder=. part entry found=1 before
  [ -e "$1" ] || return 1
  before=$(shopt -p nullglob dotglob)
  shopt -s nullglob dotglob
  while [ -n "$rest" ] && [ "$found" = 1 ]; do
    part=${rest%%/*}
    [ "$part" = "$rest" ] && rest="" || rest=${rest#*/}
    found=0
    for entry in "$folder"/*; do
      [ "${entry##*/}" = "$part" ] && { found=1; break; }
    done
    folder="$folder/$part"
  done
  eval "$before"
  [ "$found" = 0 ]
}

show_yours() {
  local f
  [ "${#YOURS_LIST[@]}" -gt 0 ] || return 0
  say "Yours, left alone (the name differs from a brainia file only in capitals; rename yours to get brainia's):"
  for f in "${YOURS_LIST[@]}"; do say "  ! $(local_path "$f")"; done
}

collect() {
  local f entry path origin file
  NEW_LIST=(); CHANGED_LIST=(); GONE_LIST=(); KEPT_LIST=(); YOURS_LIST=()
  for f in "${FRAMEWORK_FILES[@]}"; do
    [ -n "$f" ] || continue
    up_has "$f" || continue
    file=$(local_path "$f")
    if other_case "$file"; then
      YOURS_LIST+=("$f")
    elif [ ! -e "$file" ]; then
      NEW_LIST+=("$f")
    elif [ "$(local_blob "$file")" != "$(up_blob "$f")" ]; then
      CHANGED_LIST+=("$f")
    fi
  done
  # Starters: only when absent here; an edited starter is never a candidate.
  for f in "${STARTER_FILES[@]}"; do
    [ -n "$f" ] || continue
    up_has "$f" || continue
    [ -e "$(local_path "$f")" ] || NEW_LIST+=("$f")
  done
  for entry in "${RETIRED_FILES[@]}"; do
    [ -n "$entry" ] || continue
    path=${entry%% *}
    origin=""
    [ "$entry" != "$path" ] && origin=${entry#* }
    [ -f "$(local_path "$path")" ] || continue
    other_case "$(local_path "$path")" && continue
    up_has "$path" && continue        # upstream still ships it: not retired after all
    if shipped_before "$path" "$origin"; then
      GONE_LIST+=("$path")
    else
      KEPT_LIST+=("$path")
    fi
  done
}

write_upstream() {
  local f=$1 mode tmp file
  file=$(local_path "$f")
  mode=$(up_mode "$f")
  mkdir -p "$(dirname "$file")" || return 1
  tmp="$file.tmp.$$"
  git show "$UPSTREAM_REF:$(up_path "$f")" >"$tmp" || { rm -f "$tmp"; return 1; }
  if [ "$mode" = "100755" ]; then chmod +x "$tmp" 2>/dev/null; else chmod -x "$tmp" 2>/dev/null; fi
  mv -f "$tmp" "$file"   # a new inode, so a running copy of this script is not overwritten under itself
}

backup() {
  local file
  file=$(local_path "$1")
  cp -p "$file" "$file.backup-$(date +%Y%m%d-%H%M%S)" && BACKUPS=$((BACKUPS + 1))
}

remove_retired() {
  local file
  file=$(local_path "$1")
  rmdir -p "$(dirname "$file")" 2>/dev/null
  rm -f "$file"
  rmdir -p "$(dirname "$file")" 2>/dev/null
  return 0
}

run_validator() {
  if [ ! -f "${FW}scripts/validate-agent-surface.sh" ]; then
    warn "${FW}scripts/validate-agent-surface.sh is missing, so nothing was validated"
    return 0
  fi
  bash "${FW}scripts/validate-agent-surface.sh"
}

show_kept() {
  local f
  [ "${#KEPT_LIST[@]}" -gt 0 ] || return 0
  say "Retired but edited by you (kept; delete it yourself if you no longer use it):"
  for f in "${KEPT_LIST[@]}"; do say "  ! $(local_path "$f")"; done
}

show_lists() {
  local verb_new=$1 verb_chg=$2 verb_gone=$3 f
  if [ "${#NEW_LIST[@]}" -gt 0 ]; then
    say "New ($verb_new):"
    for f in "${NEW_LIST[@]}"; do say "  + $(local_path "$f")"; done
  fi
  if [ "${#CHANGED_LIST[@]}" -gt 0 ]; then
    say "Changed ($verb_chg):"
    for f in "${CHANGED_LIST[@]}"; do say "  ~ $(local_path "$f")"; done
  fi
  if [ "${#GONE_LIST[@]}" -gt 0 ]; then
    say "Retired, unedited ($verb_gone):"
    for f in "${GONE_LIST[@]}"; do say "  - $(local_path "$f")"; done
  fi
  show_kept
  show_yours
}

layout_notice() {
  local preview=$1 major=${UP_VERSION%%.*}
  [[ $major =~ ^[0-9]+$ ]] || return 0
  [ -z "$FW" ] || return 0
  if [ "$major" -ge 7 ] && { [ -e vault/fronts ] || [ -L vault/fronts ] || [ -f fronts/.activated.json ]; }; then
    local when="Run"
    [ "$preview" = 1 ] && when="After updating, run"
    warn "fronts are now called areas and this instance still has the old folders. $when python3 scripts/migrate_areas.py to preview, then python3 scripts/migrate_areas.py --apply. Until then, do not create or write vault/areas/."
  fi
  # vault/ beside BRAINIA-VERSION, except in the framework's own clone.
  if [ "$major" -ge 8 ] && [ -d vault ] && ! grep -q '"./brainia"' ../.claude-plugin/marketplace.json 2>/dev/null; then
    local run="Run"
    [ "$preview" = 1 ] && run="After updating, run"
    warn "brainia 8.0 has no vault/ folder: your notes move to the root and the framework to .framework/. $run python3 scripts/migrate_layout.py to preview, then python3 scripts/migrate_layout.py --apply."
  fi
  [ "$major" -ge 5 ] || return 0
  if [ -f vault/00-inbox/MY-PROFILE.md ] && [ ! -f vault/me/MY-PROFILE.md ]; then
    if [ "$preview" = 1 ]; then
      warn "this instance still has the pre-5.0 vault layout (profile in vault/00-inbox/). After updating, move the MY-*.md files from vault/00-inbox/ to vault/me/."
    else
      warn "this instance still has the pre-5.0 vault layout (profile in vault/00-inbox/). Move the MY-*.md files from vault/00-inbox/ to vault/me/ so the skills find your profile."
    fi
  fi
}

warn_if_dirty() {
  if [ -n "$(git status --porcelain -- . 2>/dev/null)" ]; then
    warn "this folder has uncommitted changes; commit them first if you want a clean way back."
  fi
}

apply_all() {
  local f
  for f in "${NEW_LIST[@]}"; do
    if write_upstream "$f"; then say "  + $(local_path "$f")"; else warn "could not write $(local_path "$f")"; fi
  done
  for f in "${CHANGED_LIST[@]}"; do
    backup "$f" || { warn "could not back up $(local_path "$f"); left as it is"; continue; }
    if write_upstream "$f"; then say "  ~ $(local_path "$f")"; else warn "could not write $(local_path "$f")"; fi
  done
  for f in "${GONE_LIST[@]}"; do
    remove_retired "$f"; say "  - $(local_path "$f")"
  done
}

ask() {  # ask "prompt" -> reads one answer into REPLY; fails at end of input
  printf '%s' "$1"
  IFS= read -r REPLY || { echo; return 1; }
}

apply_interactive() {
  local f
  for f in "${NEW_LIST[@]}"; do
    ask "Add $(local_path "$f")? [Y/n] " || return 0
    case $REPLY in [nN]*) continue ;; esac
    write_upstream "$f" && say "  + $(local_path "$f")"
  done
  for f in "${CHANGED_LIST[@]}"; do
    while :; do
      ask "Update $(local_path "$f")? [Y/n/d(iff)/b(ackup then update)] " || return 0
      case $REPLY in
        [nN]*) break ;;
        [dD]*) git show "$UPSTREAM_REF:$(up_path "$f")" | diff -u "$(local_path "$f")" - | ${PAGER:-cat} ;;
        [bB]*) backup "$f" && write_upstream "$f" && say "  ~ $(local_path "$f") (backup kept)"; break ;;
        *) write_upstream "$f" && say "  ~ $(local_path "$f")"; break ;;
      esac
    done
  done
  for f in "${GONE_LIST[@]}"; do
    ask "Remove retired $(local_path "$f")? [Y/n] " || return 0
    case $REPLY in [nN]*) continue ;; esac
    remove_retired "$f"; say "  - $(local_path "$f")"
  done
}

main() {
  while [ $# -gt 0 ]; do
    case $1 in
      --check) MODE=check ;;
      --dry-run) MODE=dry ;;
      --force) MODE=force ;;
      --validate) MODE=validate ;;
      --help|-h) usage; exit 0 ;;
      *) printf 'unknown option: %s\n' "$1" >&2; usage >&2; exit 1 ;;
    esac
    shift
  done

  export MSYS_NO_PATHCONV=1
  cd "$(dirname "${BASH_SOURCE[0]}")" || exit 1
  local framework=$PWD
  if [ "${framework##*/}" = .framework ]; then
    cd .. || exit 1
    FW=".framework/"
  fi
  if [ -e .brainia-migrating-layout ] && [ "$MODE" != validate ]; then
    local move=.framework/scripts/migrate_layout.py
    [ -f "$move" ] || move=scripts/migrate_layout.py
    die "the move out of vault/ did not finish, and an update now would write into a half-moved folder. Run python3 $move --apply first. Nothing was changed."
  fi
  [ -f "${FW}BRAINIA-VERSION" ] || die "BRAINIA-VERSION is not next to this script; run it from inside a brainia folder."
  chmod +x "${FW}brainia-update.sh" "${FW}scripts/validate-agent-surface.sh" 2>/dev/null || true

  if [ "$MODE" = validate ]; then
    [ -f "${FW}scripts/validate-agent-surface.sh" ] || die "${FW}scripts/validate-agent-surface.sh is missing."
    bash "${FW}scripts/validate-agent-surface.sh"
    exit $?
  fi

  git rev-parse --is-inside-work-tree >/dev/null 2>&1 \
    || die "this folder is not inside a git repository. For an instance, run git init and commit once, then try again; if you cloned brainia, run this from the brainia folder of the clone."

  # Local overrides first, then defaults for whatever is still unset (an explicit empty
  # prefix stays empty: it means the upstream repo is flat).
  [ -f "${FW}.brainia-update.local" ] && . "./${FW}.brainia-update.local"
  : "${BRAINIA_REMOTE_NAME=upstream}"
  : "${BRAINIA_REMOTE_URL=https://github.com/builes-carlos/buistack.git}"
  : "${BRAINIA_REMOTE_PATH_PREFIX=brainia/}"
  : "${BRAINIA_BRANCH=main}"
  PREFIX=$BRAINIA_REMOTE_PATH_PREFIX
  [ -z "$PREFIX" ] || [ "${PREFIX%/}" != "$PREFIX" ] || PREFIX="$PREFIX/"
  local remote=$BRAINIA_REMOTE_NAME branch=$BRAINIA_BRANCH current

  if current=$(git remote get-url "$remote" 2>/dev/null); then
    if [ "$current" != "$BRAINIA_REMOTE_URL" ]; then
      warn "remote '$remote' points at $current, not $BRAINIA_REMOTE_URL. Keeping it. To repoint it: git remote set-url $remote $BRAINIA_REMOTE_URL"
    fi
  else
    git remote add "$remote" "$BRAINIA_REMOTE_URL" || die "could not add remote '$remote'."
  fi
  git fetch --quiet "$remote" "+refs/heads/$branch:refs/remotes/$remote/$branch" 2>/dev/null \
    || die "could not fetch $remote/$branch. Check the network and the URL in the remote (git remote -v)."
  UPSTREAM_REF="refs/remotes/$remote/$branch"

  LOCAL_VERSION=$(tr -d '[:space:]' <"${FW}BRAINIA-VERSION")
  UP_VERSION=$(git show "$UPSTREAM_REF:${PREFIX}BRAINIA-VERSION" 2>/dev/null | tr -d '[:space:]')
  [ -n "$UP_VERSION" ] || die "could not read BRAINIA-VERSION from $remote/$branch under '${PREFIX}'. Check BRAINIA_REMOTE_PATH_PREFIX."
  if version_lt "$UP_VERSION" "$LOCAL_VERSION"; then
    die "upstream is at $UP_VERSION, older than this folder's $LOCAL_VERSION. Nothing was changed."
  fi

  load_upstream_lists
  collect
  local total=$(( ${#NEW_LIST[@]} + ${#CHANGED_LIST[@]} + ${#GONE_LIST[@]} ))

  if [ "$total" -eq 0 ]; then
    say "brainia is up to date (version $LOCAL_VERSION)."
    show_kept
    show_yours
    layout_notice 0
    exit 0
  fi

  say "brainia $LOCAL_VERSION here, $UP_VERSION upstream."
  case $MODE in
    check)
      show_lists "would be created" "would be replaced" "would be removed"
      layout_notice 1
      exit 0 ;;
    dry)
      show_lists "would create" "would update" "would remove"
      layout_notice 1
      exit 0 ;;
  esac

  warn_if_dirty
  if [ "$MODE" = force ]; then
    apply_all
    show_kept
    show_yours
    say "$total file(s) applied."
    [ "$BACKUPS" -eq 0 ] || say "$BACKUPS replaced file(s) were copied to <file>.backup-<timestamp>; delete them once you have checked your own edits survived."
    run_validator || warn "the validator reported problems (see above); the update itself is applied."
  else
    show_lists "will offer" "will offer" "will offer"
    apply_interactive
    [ "$BACKUPS" -eq 0 ] || say "$BACKUPS backup(s) kept as <file>.backup-<timestamp>."
    run_validator || warn "the validator reported problems (see above)."
  fi
  layout_notice 0
  say "Review with git status, then commit, for example: git add -A . && git commit -m \"Update brainia to $UP_VERSION\""
  exit 0
}

main "$@"
exit $?
