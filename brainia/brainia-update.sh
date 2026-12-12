#!/usr/bin/env bash
# Brainia Upstream Update Script
# Safely updates framework files (skills, docs, scripts) without touching your personal content.
#
# Usage:
#   bash brainia-update.sh            Interactive update
#   bash brainia-update.sh --check    Check for available updates (no changes)
#   bash brainia-update.sh --dry-run  Show what would change (no changes)
#   bash brainia-update.sh --force    Update all framework files without prompting
#   bash brainia-update.sh --validate Run packaging validator only
#   bash brainia-update.sh --help     Show this help message

set -euo pipefail

# Git Bash on Windows rewrites arguments like `origin/main:.claude/x` as paths, so every
# dot-prefixed framework file was silently skipped. Harmless on Linux and macOS.
export MSYS_NO_PATHCONV=1

# ── Configuration ────────────────────────────────────────────────────
# The defaults below point at buistack, where brainia lives as the `brainia/` folder.
# An instance can pull its framework files from somewhere else (a fork, another
# repository, a repo that keeps brainia at its root) by creating a gitignored
# `.brainia-update.local` next to this script, e.g.:
#   BRAINIA_REMOTE_NAME="upstream"
#   BRAINIA_REMOTE_URL="https://github.com/<you>/<repo>.git"
#   BRAINIA_REMOTE_PATH_PREFIX=""
# This file is NOT in FRAMEWORK_FILES, so updates never reset an instance's
# upstream. An already-added remote keeps the URL it was added with: see ensure_remote.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
[ -f "${SCRIPT_DIR}/.brainia-update.local" ] && source "${SCRIPT_DIR}/.brainia-update.local"

# Every path below is relative, and brainia is no longer the root of its repository:
# it is one folder inside buistack. Without this, running the script from the repo root
# writes README.md and .claude/skills/ to the wrong level and silently wrecks the
# layout instead of failing. Anchor to the script's own directory and refuse to run if
# that is not brainia.
cd "$SCRIPT_DIR" || exit 1
if [ ! -f "BRAINIA-VERSION" ]; then
  echo "This script must sit next to BRAINIA-VERSION. Found neither." >&2
  exit 1
fi

# Instances made before 5.4.1 hold these two as mode 644, so `./` on them fails with
# "Permission denied". Best effort and silent: a read-only checkout must not stop the update.
for _f in brainia-update.sh scripts/validate-agent-surface.sh; do
  if [ -f "$_f" ] && [ ! -x "$_f" ]; then chmod +x "$_f" 2>/dev/null || true; fi
done
unset _f

REMOTE_NAME="${BRAINIA_REMOTE_NAME:-upstream}"
REMOTE_URL="${BRAINIA_REMOTE_URL:-https://github.com/builes-carlos/buistack.git}"
BRANCH="${BRAINIA_BRANCH:-main}"
VERSION_FILE="BRAINIA-VERSION"
VALIDATOR_SCRIPT="scripts/validate-agent-surface.sh"

# brainia lives inside buistack rather than at the remote's root, so every
# FRAMEWORK_FILES path needs that subdirectory prepended before it means anything in
# the remote's tree. `brainia/` by default. An instance pointed at a flat repo (the
# old standalone builes-carlos/brainia fork) sets it to the
# empty string in `.brainia-update.local`, which is a different thing from leaving it
# unset (`:-` would turn an empty value back into the default, `-` does not).
REMOTE_PATH_PREFIX="${BRAINIA_REMOTE_PATH_PREFIX-brainia/}"

# Resolve a local framework-relative path to its path in the remote's tree.
remote_path() {
  echo "${REMOTE_PATH_PREFIX}${1}"
}

# Framework files — these are safe to overwrite (your content is never in this list).
# This is exactly every file tracked under brainia/ that install.py ships, minus the
# exclusions documented in scripts/check_framework_files.py (starters a new instance gets
# once and then owns, and repository-only files). CI fails when the two disagree.
FRAMEWORK_FILES=(
  # Core docs
  "README.md"
  "SETUP.md"
  "AGENTS.md"
  "CHANGELOG.md"
  "CONTRIBUTING.md"
  "LICENSE"
  "BRAINIA-VERSION"
  "brainia-update.sh"
  "docs/AGENT-SUPPORT.md"
  "docs/commands.md"
  "docs/vault-structure.md"
  "docs/workers.md"
  "docs/configuration.md"
  "LIGHT.md"
  "global-hooks/README.md"
  "scripts/validate-agent-surface.sh"
  "scripts/check_version_bump.py"
  "scripts/check_framework_files.py"
  "scripts/front.py"

  # Claude Code skills
  ".claude/skills/onboarding/SKILL.md"
  ".claude/skills/braindump/SKILL.md"
  ".claude/skills/daily-brief/SKILL.md"
  ".claude/skills/weekly-checkin/SKILL.md"
  ".claude/skills/knowledge-consolidation/SKILL.md"
  ".claude/skills/url-dump/SKILL.md"
  ".claude/skills/update-brainia/SKILL.md"
  ".claude/skills/comprehensive-analysis/SKILL.md"
  ".claude/skills/meeting-transcript/SKILL.md"
  ".claude/skills/auto-research/SKILL.md"
  ".claude/skills/front-sync/SKILL.md"
  ".claude/skills/scout/SKILL.md"

  # Front packs, their profiles, and the skills a front owns (staged under fronts/<id>/skills/)
  "fronts/_template.md"
  "fronts/_profile-template.md"
  "fronts/biz.md"
  "fronts/career.md"
  "fronts/code.md"
  "fronts/code/profiles/engineer.md"
  "fronts/code/profiles/engineering-lead.md"
  "fronts/finances.md"
  "fronts/health.md"
  "fronts/learning.md"
  "fronts/people.md"
  "fronts/personal.md"
  "fronts/strategy.md"
  "fronts/work.md"
  "fronts/work/profiles/designer.md"
  "fronts/work/profiles/founder.md"
  "fronts/work/profiles/marketer.md"
  "fronts/work/profiles/product-manager.md"
  "fronts/work/skills/create-user-story/SKILL.md"
  "fronts/work/skills/export-open-issues/SKILL.md"
  "fronts/work/skills/generate-prd/SKILL.md"
  "fronts/work/skills/generate-release-notes/SKILL.md"
  "fronts/work/skills/publish-to-confluence/SKILL.md"
  "fronts/work/skills/team-brief/SKILL.md"
  "fronts/work/skills/update-knowledge-base/SKILL.md"

  # Worker agents
  ".claude/agents/worker-data-collector.md"
  ".claude/agents/worker-researcher.md"
  ".claude/agents/worker-analyst.md"
  ".claude/agents/worker-file-ops.md"
  ".claude/agents/worker-executor.md"
  ".claude/agents/worker-publisher.md"
  ".claude/agents/brief-people-updater.md"

  # Framework config
  "CLAUDE.md"

  # Machine installer (the install verb, not this script's: it copies nothing from an
  # upstream). Item 1 puts the global guard hook into ~/.claude; global-hooks/install.py
  # is a shim that runs it. Both ship so an instance carries them.
  "install.py"
  "global-hooks/guard-bulk-extraction.py"
  "global-hooks/install.py"

  # Vault write guard (Claude Code; the instance registers it in its own .claude/settings.json)
  "hooks/guard-vault-writes.py"
  "hooks/test_guard_vault_writes.py"
  "hooks/test_install.py"
  "hooks/test_update.py"

  # Plugin metadata
  ".claude-plugin/plugin.json"
  "marketplace-entry.json"
)

# Starters a release adds. Created in an instance only when absent, never overwritten: from
# then on they are the user's (the vault skeleton and 06-templates are never updated). Each is
# in NOT_FRAMEWORK in scripts/check_framework_files.py, which checks this list against it.
STARTER_FILES=(
  "vault/entities.md"
  "06-templates/people-profile-template.md"
  "06-templates/process-template.md"
  "06-templates/context-template.md"
  "06-templates/analysis-template.md"
  "06-templates/project-hub-template.md"
  "06-templates/todo-template.md"
  "06-templates/entity-template.md"
)

# ── Helpers ──────────────────────────────────────────────────────────
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
BOLD='\033[1m'
RESET='\033[0m'

info()  { echo -e "${CYAN}ℹ${RESET}  $*"; }
ok()    { echo -e "${GREEN}✓${RESET}  $*"; }
warn()  { echo -e "${YELLOW}⚠${RESET}  $*"; }
err()   { echo -e "${RED}✗${RESET}  $*" >&2; }

usage() {
  cat <<'EOF'
Brainia Upstream Update Script

Updates framework files (skills, docs, scripts) from the official upstream
(buistack, its brainia/ folder) without touching your personal content
(braindumps, profiles, notes). To update from somewhere else, see
.brainia-update.local in SETUP.md.

Usage:
  bash brainia-update.sh            Interactive update (prompts per file)
  bash brainia-update.sh --check    Check for available updates (no changes)
  bash brainia-update.sh --dry-run  Show what would change (no changes)
  bash brainia-update.sh --force    Update all framework files without prompting
  bash brainia-update.sh --validate Run packaging validator only
  bash brainia-update.sh --help     Show this help message

How it works:
  1. Adds/fetches the upstream remote (upstream)
  2. Compares each framework file against the upstream version
  3. Offers to update changed files (interactive mode) or updates all (--force)
  4. Refuses, changing nothing, if upstream's version is older than yours (a stale fork)
  5. Warns if your working tree is already dirty before replacing framework files
  6. Runs the packaging validator after updates when available
  7. Your content (vault/me, vault/inbox, vault/projects, vault/fronts, vault/cross, vault/map.md) is NEVER modified.
     Starters a release adds (STARTER_FILES: vault/entities.md and the templates) are created only if absent
  8. The file lists (FRAMEWORK_FILES, STARTER_FILES) are read from the upstream copy of this script, so one run delivers files this copy does not know yet

Safe to run anytime — your notes, profiles, and braindumps are never touched.
EOF
}

# ── Ensure remote exists & fetch ─────────────────────────────────────
ensure_remote() {
  if ! git remote get-url "$REMOTE_NAME" &>/dev/null; then
    info "Adding remote ${BOLD}${REMOTE_NAME}${RESET} → ${REMOTE_URL}"
    git remote add "$REMOTE_NAME" "$REMOTE_URL"
  else
    local have
    have="$(git remote get-url "$REMOTE_NAME")"
    if [[ "$have" != "$REMOTE_URL" ]]; then
      warn "Remote ${BOLD}${REMOTE_NAME}${RESET} already points at ${have}, not at ${REMOTE_URL}. Keeping it. To move it: git remote set-url ${REMOTE_NAME} ${REMOTE_URL}"
    fi
  fi
  info "Fetching latest from ${BOLD}${REMOTE_NAME}/${BRANCH}${RESET}..."
  git fetch "$REMOTE_NAME" "$BRANCH" --quiet
}

# ── Get local and upstream versions ──────────────────────────────────
local_version() {
  if [[ -f "$VERSION_FILE" ]]; then
    cat "$VERSION_FILE" | tr -d '[:space:]'
  else
    echo "unknown"
  fi
}

upstream_version() {
  git show "${REMOTE_NAME}/${BRANCH}:$(remote_path "$VERSION_FILE")" 2>/dev/null | tr -d '[:space:]' || echo "unknown"
}

# True when dotted version $1 is lower than $2, compared number by number (5.10.0 > 5.9.0).
# A version that is not dotted digits is never "lower": the caller treats it as unknown.
version_lt() {
  local IFS=. a b i
  [[ "$1" =~ ^[0-9]+(\.[0-9]+)*$ && "$2" =~ ^[0-9]+(\.[0-9]+)*$ ]] || return 1
  read -ra a <<<"$1"; read -ra b <<<"$2"
  for i in 0 1 2 3; do
    (( 10#${a[i]:-0} < 10#${b[i]:-0} )) && return 0
    (( 10#${a[i]:-0} > 10#${b[i]:-0} )) && return 1
  done
  return 1
}

# ── The file lists come from upstream ────────────────────────────────
# This copy's lists describe the release it was installed at. An update that only read them
# would never see a file added since, and would deliver it one run late (after the script
# itself was replaced). So the lists are read from the upstream copy of this script, in every
# mode, and a run delivers everything the new release names. Nothing is written here.
upstream_list() {
  git show "${REMOTE_NAME}/${BRANCH}:$(remote_path brainia-update.sh)" 2>/dev/null |
    awk -v n="$1" '$0 ~ ("^" n "=\\(") {f=1; next} f && /^\)/ {exit}
                   f && /^[[:space:]]*"/ {s=$0; sub(/^[[:space:]]*"/, "", s); sub(/".*$/, "", s); print s}'
}

load_upstream_lists() {
  local line fw=() st=()
  while IFS= read -r line; do [[ -n "$line" ]] && fw+=("$line"); done < <(upstream_list FRAMEWORK_FILES)
  while IFS= read -r line; do [[ -n "$line" ]] && st+=("$line"); done < <(upstream_list STARTER_FILES)
  # An upstream whose script has no such list (or is not readable) leaves this copy's list.
  if [[ ${#fw[@]} -gt 0 ]]; then FRAMEWORK_FILES=("${fw[@]}"); fi
  if [[ ${#st[@]} -gt 0 ]]; then STARTER_FILES=("${st[@]}"); fi
  return 0
}

# ── Diff a single file ──────────────────────────────────────────────
file_has_changes() {
  local file="$1"
  # File exists upstream?
  if ! git show "${REMOTE_NAME}/${BRANCH}:$(remote_path "$file")" &>/dev/null; then
    return 1  # no upstream version
  fi
  # File differs from upstream?
  if [[ -f "$file" ]]; then
    ! diff -q <(git show "${REMOTE_NAME}/${BRANCH}:$(remote_path "$file")" 2>/dev/null) "$file" &>/dev/null
  else
    return 0  # file missing locally → counts as changed
  fi
}

# ── Update a single file from upstream ───────────────────────────────
update_file() {
  local file="$1"
  local dir
  dir=$(dirname "$file")
  [[ "$dir" != "." ]] && mkdir -p "$dir"
  git show "${REMOTE_NAME}/${BRANCH}:$(remote_path "$file")" > "$file" 2>/dev/null
  # `>` keeps the local mode, and the upstream mode is lost. Carry the executable bit over.
  if git ls-tree "${REMOTE_NAME}/${BRANCH}" -- "$(remote_path "$file")" 2>/dev/null | grep -q '^100755 '; then
    chmod +x "$file" 2>/dev/null || true
  fi
}

# ── Backup a file before overwriting ─────────────────────────────────
backup_file() {
  local file="$1"
  if [[ -f "$file" ]]; then
    local backup="${file}.backup-$(date +%Y%m%d-%H%M%S)"
    cp "$file" "$backup"
    echo "$backup"
  fi
}

worktree_is_dirty() {
  # Scoped to this folder. brainia shares a repository with two other frameworks now,
  # and their uncommitted work is none of this script's business.
  [[ -n "$(git status --porcelain -- .)" ]]
}

warn_if_dirty() {
  if worktree_is_dirty; then
    warn "Your working tree has uncommitted changes. Framework updates are still safe, but review carefully before committing."
  fi
}

run_validator() {
  # Run through bash, not as an executable: an update rewrites a file's contents but keeps
  # its local mode, so an instance holding the validator as 644 would skip it forever.
  if [[ -f "$VALIDATOR_SCRIPT" ]]; then
    echo ""
    info "Running ${BOLD}${VALIDATOR_SCRIPT}${RESET}..."
    if bash "$VALIDATOR_SCRIPT"; then
      ok "Packaging validation passed"
      return 0
    else
      warn "Packaging validation reported issues. Review before committing."
      return 1
    fi
  else
    warn "Validator not found at ${VALIDATOR_SCRIPT}; skipping packaging validation"
    return 0
  fi
}

# ── Pending layout migration ─────────────────────────────────────────
# Framework 5.x moved the vault from the numbered folders of the 4.x layout
# to me/, inbox/, projects/, fronts/, cross/ and map.md. The update does NOT stop for
# an instance that still has the old layout: stopping would leave it unable to receive
# the fix. It finishes, and then says the migration is still owed.
# Second argument: "preview" for --check and --dry-run (nothing has been updated yet),
# anything else for runs that did or already had the update.
warn_if_migration_pending() {
  local version="$1" when="${2:-done}"
  if [[ "$version" == 5.* && -f "vault/00-inbox/MY-PROFILE.md" && ! -f "vault/me/MY-PROFILE.md" ]]; then
    echo ""
    warn "${BOLD}Pending migration:${RESET} this instance still uses the pre-5.0 vault layout (vault/00-inbox/MY-PROFILE.md)."
    if [[ "$when" == "preview" ]]; then
      warn "Nothing was changed. Once the framework is updated, its skills will look for vault/me/, vault/inbox/, vault/projects/, vault/fronts/, vault/cross/ and vault/map.md."
      warn "Plan to move the vault to the new layout right after the update, before running a Brainia skill: with the old layout a skill sends you to /onboarding, which would build the new tree on top of the old one."
    else
      warn "The framework is updated, but its skills now look for vault/me/, vault/inbox/, vault/projects/, vault/fronts/, vault/cross/ and vault/map.md."
      warn "Move the vault to the new layout before running a Brainia skill: a skill run now sends you to /onboarding, which would build the new tree on top of the old one."
    fi
  fi
}

# ── Main logic ───────────────────────────────────────────────────────
main() {
  local mode="interactive"

  while [[ $# -gt 0 ]]; do
    case "$1" in
      --check)    mode="check";    shift ;;
      --dry-run)  mode="dry-run";  shift ;;
      --force)    mode="force";    shift ;;
      --validate) mode="validate"; shift ;;
      --help|-h)  usage; exit 0 ;;
      *) err "Unknown option: $1"; usage; exit 1 ;;
    esac
  done

  # Sanity check — are we in a git repo?
  if ! git rev-parse --is-inside-work-tree &>/dev/null; then
    err "Not inside a git repository. In an instance made by install.py, run git init and commit once (the installer never runs git); in a clone of buistack, run this from its brainia folder."
    exit 1
  fi

  if [[ "$mode" == "validate" ]]; then
    run_validator
    exit $?
  fi

  echo ""
  echo -e "${BOLD}Brainia Upstream Update${RESET}"
  echo -e "─────────────────────"
  echo ""

  ensure_remote

  local lv uv
  lv=$(local_version)
  uv=$(upstream_version)

  info "Local version:    ${BOLD}${lv}${RESET}"
  info "Upstream version: ${BOLD}${uv}${RESET}"
  echo ""

  if [[ "$mode" == "interactive" || "$mode" == "force" ]]; then
    warn_if_dirty
    [[ -n "$(git status --porcelain -- .)" ]] && echo ""
  fi

  if [[ "$uv" == "unknown" ]]; then
    err "Could not read $(remote_path "$VERSION_FILE") at ${REMOTE_NAME}/${BRANCH} ($(git remote get-url "$REMOTE_NAME" 2>/dev/null))."
    err "Either the fetch failed (check your connection) or that repository does not hold brainia at that path (see .brainia-update.local)."
    exit 1
  fi

  # An upstream older than this instance would replace its files, this script included,
  # with older ones (a fork kept at 5.4.0 after the instance reached 5.4.1, say). Refuse in
  # every mode and say what to do; there is no override, because a deliberate downgrade is
  # a manual `git show <remote>/<branch>:<path> > <file>`, not something a routine run
  # (or an agent) should be able to do.
  if version_lt "$uv" "$lv"; then
    err "Refusing to update: ${REMOTE_NAME}/${BRANCH} ($(git remote get-url "$REMOTE_NAME" 2>/dev/null)) holds brainia ${uv}, older than this instance (${lv}). Applying it would downgrade every framework file, this script included. Nothing was changed."
    err "Next step: bring that repository up to date with buistack's brainia/ folder, or point .brainia-update.local at buistack (BRAINIA_REMOTE_URL=\"https://github.com/builes-carlos/buistack.git\", BRAINIA_REMOTE_PATH_PREFIX=\"brainia/\")."
    exit 1
  fi

  load_upstream_lists

  # Collect changed files
  local changed=()
  local new_files=()
  for file in "${FRAMEWORK_FILES[@]}"; do
    if file_has_changes "$file"; then
      if [[ -f "$file" ]]; then
        changed+=("$file")
      else
        new_files+=("$file")
      fi
    fi
  done

  # Starters: only when absent here, so a user's own copy is never a candidate.
  for file in ${STARTER_FILES[@]+"${STARTER_FILES[@]}"}; do
    if [[ ! -e "$file" ]] && file_has_changes "$file"; then
      new_files+=("$file")
    fi
  done

  local total=$(( ${#changed[@]} + ${#new_files[@]} ))

  if [[ $total -eq 0 ]]; then
    ok "Everything is up to date! (v${lv})"
    warn_if_migration_pending "$uv"
    exit 0
  fi

  info "${BOLD}${#changed[@]}${RESET} file(s) changed, ${BOLD}${#new_files[@]}${RESET} new file(s) available"
  echo ""

  # ── Check mode ───────────────────────────────────────────────────
  if [[ "$mode" == "check" ]]; then
    if [[ ${#changed[@]} -gt 0 ]]; then
      echo -e "${BOLD}Changed:${RESET}"
      for f in "${changed[@]}"; do echo "  ~ $f"; done
    fi
    if [[ ${#new_files[@]} -gt 0 ]]; then
      echo -e "${BOLD}New:${RESET}"
      for f in "${new_files[@]}"; do echo "  + $f"; done
    fi
    echo ""
    info "Run ${BOLD}bash brainia-update.sh${RESET} to update, or ${BOLD}bash brainia-update.sh --dry-run${RESET} to preview."
    warn_if_migration_pending "$uv" preview
    exit 0
  fi

  # ── Dry-run mode ─────────────────────────────────────────────────
  if [[ "$mode" == "dry-run" ]]; then
    echo -e "${BOLD}Dry run — no changes will be made:${RESET}"
    echo ""
    if [[ ${#changed[@]} -gt 0 ]]; then
      echo "Would update:"
      for f in "${changed[@]}"; do echo "  ~ $f"; done
    fi
    if [[ ${#new_files[@]} -gt 0 ]]; then
      echo "Would create:"
      for f in "${new_files[@]}"; do echo "  + $f"; done
    fi
    echo ""
    info "Run ${BOLD}bash brainia-update.sh --force${RESET} to apply all, or ${BOLD}bash brainia-update.sh${RESET} for interactive mode."
    warn_if_migration_pending "$uv" preview
    exit 0
  fi

  # ── Force mode ───────────────────────────────────────────────────
  if [[ "$mode" == "force" ]]; then
    local updated=0
    for f in "${changed[@]}" "${new_files[@]}"; do
      if [[ -f "$f" ]]; then
        backup_file "$f" >/dev/null
      fi
      update_file "$f"
      ok "Updated: $f"
      updated=$((updated + 1))
    done
    echo ""
    ok "Updated ${updated} file(s) to v${uv}"
    info "Backups saved as *.backup-YYYYMMDD-HHMMSS alongside originals"
    run_validator || true
    warn_if_migration_pending "$uv"
    exit 0
  fi

  # ── Interactive mode ─────────────────────────────────────────────
  local updated=0 skipped=0

  # New files first
  if [[ ${#new_files[@]} -gt 0 ]]; then
    echo -e "${BOLD}New files available:${RESET}"
    for f in "${new_files[@]}"; do
      echo -ne "  ${GREEN}+${RESET} ${f} — add? [Y/n] "
      read -r answer
      if [[ -z "$answer" || "$answer" =~ ^[Yy] ]]; then
        update_file "$f"
        ok "Added: $f"
        updated=$((updated + 1))
      else
        warn "Skipped: $f"
        skipped=$((skipped + 1))
      fi
    done
    echo ""
  fi

  # Changed files
  if [[ ${#changed[@]} -gt 0 ]]; then
    echo -e "${BOLD}Changed files:${RESET}"
    for f in "${changed[@]}"; do
      echo -ne "  ${YELLOW}~${RESET} ${f} — update? [Y/n/d(iff)/b(ackup+update)] "
      read -r answer
      case "$answer" in
        d|D|diff)
          diff --color=auto <(cat "$f") <(git show "${REMOTE_NAME}/${BRANCH}:$(remote_path "$f")") || true
          echo -ne "  Update this file? [Y/n/b] "
          read -r answer2
          if [[ -z "$answer2" || "$answer2" =~ ^[Yy] ]]; then
            update_file "$f"
            ok "Updated: $f"
            updated=$((updated + 1))
          elif [[ "$answer2" =~ ^[Bb] ]]; then
            local bk
            bk=$(backup_file "$f")
            update_file "$f"
            ok "Updated: $f (backup: $bk)"
            updated=$((updated + 1))
          else
            warn "Skipped: $f"
            skipped=$((skipped + 1))
          fi
          ;;
        b|B)
          local bk
          bk=$(backup_file "$f")
          update_file "$f"
          ok "Updated: $f (backup: $bk)"
          updated=$((updated + 1))
          ;;
        n|N)
          warn "Skipped: $f"
          skipped=$((skipped + 1))
          ;;
        *)
          update_file "$f"
          ok "Updated: $f"
          updated=$((updated + 1))
          ;;
      esac
    done
  fi

  echo ""
  echo -e "${BOLD}Summary:${RESET}"
  ok "${updated} file(s) updated"
  [[ $skipped -gt 0 ]] && warn "${skipped} file(s) skipped"
  echo ""

  if [[ $updated -gt 0 ]]; then
    run_validator || true
    info "Review changes with ${BOLD}git diff${RESET}, then commit when ready:"
    echo "  git add -A && git commit -m \"Update brainia framework to v${uv}\""
  fi
  warn_if_migration_pending "$uv"
}

main "$@"
