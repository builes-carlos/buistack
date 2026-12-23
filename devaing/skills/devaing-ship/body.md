# devaing-ship

Ship what's ready in dev to production, safely and in order.

## Opening

```
╔══════════════════════════════════════════════════════════════╗
║  devaing-ship                                               ║
╚══════════════════════════════════════════════════════════════╝
```

## Step 0 — Read project context

Read `CONTEXT.md` and `.devaing.md`. Extract:
- Stack (framework, ORM, deploy target) from `## Architecture`
- Project name from `## Project`
- Current phase from `## Phases`: the live row (not an archived comment) with the highest phase number, if there is one. Store as `<phase-num>` the phase number, and note its Status. A project with no `## Phases` section, or whose rows are all archived, has no current phase: that is normal (Direct work), not an error. Set `<phase-num>` = `none`.
- `prod_url:` line from `.devaing.md` if present → store as `<prod-url>`
- `<prod-db-url>` is not kept anywhere: it carries the database password. The first step that needs it and does not have it asks the person to paste it. Store as `<prod-db-url>` for this run only. If `.devaing.md` still has a `prod_db_url:` line from an earlier version, tell the person to delete it, and to change the password if the file was ever pushed: it stays in the git history.

Store stack as `<stack>`, deploy target as `<deploy-target>` (infer from `## Architecture` in CONTEXT.md if not explicit).

## Step 0b — Decide what is being shipped

Set `<ship-mode>`:

- **No current phase** (no `## Phases`, or every row archived): `<ship-mode>` = `main-only`. Ship what is on main (Direct work, hotfixes). Run `git fetch origin && git checkout main && git pull` so every later step (`git log`, diffs, tag) works on main, not on whatever branch is checked out. Skip Step 0c.
- **Current phase Status = `Complete`**: `<ship-mode>` = `phase`. Step 1 distinguishes "first ship" (no tag) from "incremental ship" (tag exists + new commits since tag).
- **Current phase Status = `In Progress`**: the phase is unfinished and is never merged to main by ship. Count open issues for the phase:
  ```bash
  gh issue list --state open --json number,milestone | jq '[.[] | select(.milestone != null)] | length'
  ```
  Ask:
  ```
  Phase "<name>" is still In Progress (<N> issues open), so its branch will not be merged.
  Ship what is already on main only (a hotfix or Direct work), without the unfinished phase? Afterwards main is merged into phase-<n> to keep it current. (y/n)
  ```
  If n: stop. Tell the person to finish with `/devaing-work` or cut scope with `/devaing-phase-revise`. Do not proceed to Step 1.
  If y: `<ship-mode>` = `main-only`. Run `git fetch origin && git checkout main && git pull` so every later step (`git log`, diffs, tag) works on main, not on whatever branch is checked out. Skip Step 0c.

## Step 0c — Merge phase branch to main (phase mode only)

Only when `<ship-mode>` = `phase`. Merge the phase integration branch into main so the deploy reflects the full phase, but only if the branch still exists and holds commits main does not have (a later ship, such as after a hotfix, may find it already merged and deleted):

```bash
git fetch origin
git checkout main && git pull
if git ls-remote --exit-code --heads origin phase-<phase-num> >/dev/null 2>&1 \
   && [ "$(git rev-list --count main..origin/phase-<phase-num>)" -gt 0 ]; then
  git merge origin/phase-<phase-num> --no-ff -m "chore: merge phase-<phase-num> to main for ship"
  git push origin main
  git push origin --delete phase-<phase-num>
  git branch -d phase-<phase-num> 2>/dev/null || true
else
  echo "phase-<phase-num> is gone or already in main: nothing to merge."
fi
```

If the merge fails due to conflicts: stop and report the conflicting files. Do not proceed until conflicts are resolved.

## Step 1 — Determine last ship

```bash
git tag --list "ship/*" | sort -V | tail -1
```

If no tag found: **first deploy flow** — go to Step 2a.
If tag found: store as `<last-ship-tag>`. Then verify there's something new to ship:

```bash
git log <last-ship-tag>..HEAD --oneline | wc -l
```

If 0 commits since tag: stop with `Nothing to ship. Main is already shipped (<last-ship-tag>) and has no new commits.`

Otherwise go to Step 2b.

## Step 2a — First deploy

Ask:

```
Is prod already running (the app is live and users exist)?

  1. No  — provision prod from scratch
  2. Yes — adopt existing prod (establish baseline)
```

Wait for response.

**If 1 (provision from scratch):** go to Step 3 — Provision prod.
**If 2 (adopt existing):** go to Step 4 — Adopt existing prod.

## Step 2b — Incremental deploy (ship tag exists)

Detect what changed since `<last-ship-tag>`:

```bash
# Code changes
git log <last-ship-tag>..HEAD --oneline

# New migration files
git diff <last-ship-tag>..HEAD --name-only | grep -E "migrations?/" | grep -v "^$"

# New seed files
git diff <last-ship-tag>..HEAD --name-only | grep -E "seeds?/" | grep -v "^$"

# New env vars (.env.example changes)
git diff <last-ship-tag>..HEAD -- .env.example
```

Summarize scope:

```
Scope since last ship (<last-ship-tag>):

  Code:              <N> commits
  Schema migrations: <N new files / none>
  Seed migrations:   <N new files / none>
  New env vars:      <list from .env.example diff / none>
```

If only code changes (no migrations, no new env vars):

```
Quick deploy — only code changes detected.

  <N> commits since <last-ship-tag>

Deploy now? (y/n)
```

If yes: skip to the "Deploy code" sub-step within Step 6. Skip the DB snapshot, schema migrations, seed migrations, and env var sub-steps — they have nothing to execute.

Otherwise: proceed to Step 5 — Deploy checklist.

## Step 3 — Provision prod (first deploy, no existing prod)

Walk through each item. Do not proceed until each is confirmed.

```
Provisioning prod environment. Let's go through each item.
```

**DB:**

```
1. Provision the production database.

   Provision your production database and get the connection string.
   e.g. For Supabase: create a new project at supabase.com → Settings → Database → Connection string.

   Paste the prod DATABASE_URL when ready:
```

Wait. Store as `<prod-db-url>`.

**Deploy target:**

```
2. Set up the deploy target.

   For Railway: create a new project at railway.app and connect your repo.
   In Railway: Settings → Source → Branch → set to "prod".
   (The prod branch was created by devaing-init. devaing-work never pushes to it.)

   For other deploy targets: connect to a dedicated deploy branch, not to your
   working branch (main). devaing-work Direct flow merges to main constantly.

   Paste the prod app URL when ready (e.g., https://myapp.up.railway.app):
```

Wait. Store as `<prod-url>`. Save to `.devaing.md`:

```bash
echo "prod_url: <prod-url>" >> .devaing.md
```

**Env vars:**

```
3. Set all environment variables in prod.

   Required vars from .env.example:
```

Read `.env.example` and list all vars. Ask the user to confirm each is set in the deploy target's env config.

```
   Confirm all vars are set in <deploy-target>? (y/n)
```

**Validate:**

```
4. Run a health check to confirm prod is up.
```

```bash
curl -f <prod-url>/health 2>/dev/null || curl -f <prod-url> 2>/dev/null
```

If the check fails: warn but do not stop — the app may not have a `/health` endpoint.

```
   Prod is up? (y/n)
```

Wait for confirmation. Then go to Step 5 — Deploy checklist.

## Step 4 — Adopt existing prod (first deploy, prod already running)

This is a prod that exists but was never managed by devaing-ship. We establish a baseline without touching anything.

```
Adopting existing prod. I'll establish a baseline without running any migrations.

Paste the prod DATABASE_URL (needed to mark seeds as already executed):
```

Wait. Store as `<prod-db-url>` for this run only. Do not write it to `.devaing.md` or to any other file in the repository: it carries the database password, and `.devaing.md` is committed.

**Create _seed_migrations table if absent:**

Using the project's ORM or raw SQL, create the table in prod:

```sql
CREATE TABLE IF NOT EXISTS "_seed_migrations" (
  "id" TEXT PRIMARY KEY,
  "executedAt" TIMESTAMP NOT NULL DEFAULT NOW()
);
```

**Mark all current seed files as already executed:**

```bash
ls prisma/seeds/*.ts 2>/dev/null || ls db/seeds/*.py 2>/dev/null || ls db/seeds/*.sql 2>/dev/null
```

For each seed file found, insert a record into `_seed_migrations` in prod (without running the seed):

```sql
INSERT INTO "_seed_migrations" ("id") VALUES ('<filename-without-extension>')
ON CONFLICT DO NOTHING;
```

This tells the seed runner that these seeds already ran.

**Prod URL:**

```
Paste the prod app URL (needed for health checks on future deploys):
```

Wait. Store as `<prod-url>`. Save to `.devaing.md`:

```bash
echo "prod_url: <prod-url>" >> .devaing.md
```

**Tag the baseline:**

```bash
git tag ship/baseline
git push origin ship/baseline
```

Store `<last-ship-tag>` = `ship/baseline`.

```
✓ Baseline established. Prod is now tracked.

From here, only new seeds (added after today) will run on the next ship.

Continue to deploy any pending code changes? (y/n)
```

If yes: go to Step 2b (detect changes from baseline). If no: go to Step 8 (it ends at Closing) — the ship/baseline tag was already created above.

## Step 5 — Deploy checklist

Build and display ordered checklist.

For seed migrations count:
- If `<last-ship-tag>` is set: show count of new seed files from the git diff.
- If `<last-ship-tag>` is none (first deploy from scratch): show "ALL — first deploy, none previously executed."

```
Deploy checklist:

  [ ] 1. DB snapshot — safety net before any changes
  [ ] 2. Schema migrations — <N pending / none>
  [ ] 3. Seed migrations — <N new / ALL (first deploy) / none>
  [ ] 4. New env vars — <list / none>
  [ ] 5. Deploy code
  [ ] 6. Verify prod

Execute in order? (y/n)
```

Wait for confirmation.

## Step 6 — Execute deploy

Run each step in order. Check each off as it completes.

**DB snapshot:**

```
1. DB snapshot — take a manual snapshot in your DB provider's dashboard before continuing.

Snapshot taken? (y/n)
```

**Schema migrations:**

If pending migrations exist, run against prod DB using the project's ORM:
- Prisma: `DATABASE_URL=<prod-db-url> npx prisma migrate deploy`
- Alembic: `DATABASE_URL=<prod-db-url> alembic upgrade head`
- Other: run equivalent command inferred from `<stack>`

```bash
<migration-command>
```

If command fails: stop and report the error. Do not proceed.

**Seed migrations:**

If new seed files exist (or this is a first deploy — all seeds will run since `_seed_migrations` is empty), run the seed runner against prod:
- Node: `DATABASE_URL=<prod-db-url> npm run seed`
- Python: `DATABASE_URL=<prod-db-url> python db/seeds/runner.py`

```bash
<seed-command>
```

If command fails: stop and report the error. Do not proceed.

**New env vars:**

For each new var detected in `.env.example` diff:

```
Set <VAR_NAME> in <deploy-target> env config.

Done? (y/n)
```

Wait for each.

**Deploy code:**

For Railway (prod branch strategy — set up in Step 3):

```
Push main to the prod deploy branch. Railway auto-deploys from prod.

  git push origin main:prod

Deploy triggered? (y/n)
```

For other deploy targets: push to whatever branch your deploy target monitors,
or trigger a manual deploy. Adapt based on `<deploy-target>` (Step 0).

Wait for confirmation that deploy completed.

**Verify:**

```bash
curl -f <prod-url>/health 2>/dev/null && echo "Health check passed" || echo "WARNING: health check failed or no /health endpoint"
```

```
Prod is working as expected? (y/n)
```

If no: stop and ask the user to investigate before tagging.

## Step 7 — Tag the release

Determine tag name based on context:

- Phase complete deploy (`<ship-mode>` = `phase`): `ship/phase-<N>`
- Hotfix or Direct work (`<ship-mode>` = `main-only`): `ship/hotfix-<YYYYMMDD>`
- Baseline adoption: already tagged in Step 4

`<ship-mode>` decides it; do not ask.

```bash
git tag <tag-name>
git push origin <tag-name>
```

If `<ship-mode>` = `phase` (a phase-complete deploy):

1. Update `CONTEXT.md ## Phases` — change the shipped phase's Status to `Complete`.

2. Archive the phase to `CONTEXT_ARCHIVE.md`:
   - If `CONTEXT_ARCHIVE.md` does not exist, create it with this header:
     ```markdown
     # CONTEXT_ARCHIVE

     Phases shipped to production. Moved from CONTEXT.md by devaing-ship.
     To reconstruct full history, read this file alongside CONTEXT.md.
     ```
   - Append to `CONTEXT_ARCHIVE.md`:
     ```markdown
     ## Phase <N> — <phase-name> (shipped <YYYY-MM-DD> as <tag-name>)

     <the exact row from the Phases table for this phase>
     ```
   - In `CONTEXT.md ## Phases`, replace that phase's table row with:
     `<!-- Phase <N> archived in CONTEXT_ARCHIVE.md -->`
   - Do NOT move `## Architecture`, `## Domain glossary`, `## Key constraints`, or `## Known limitations` — they accumulate across phases and always stay in `CONTEXT.md`.

3. Commit + push:
   ```bash
   git add CONTEXT.md CONTEXT_ARCHIVE.md
   git commit -m "docs: archive Phase <N> to CONTEXT_ARCHIVE.md after ship"
   git push
   ```

## Step 8 — Keep the open phase branch current (main-only ship, phase In Progress)

Only when `<ship-mode>` = `main-only` AND Step 0b found the current phase `In Progress`. The ship put commits on main that `phase-<phase-num>` lacks; merge main into it now so the phase does not diverge. Skip this step in every other case.

```bash
git fetch origin
if git ls-remote --exit-code --heads origin phase-<phase-num> >/dev/null 2>&1; then
  git checkout phase-<phase-num> && git pull origin phase-<phase-num> || exit 1
  git merge origin/main --no-ff -m "chore: merge main into phase-<phase-num> after ship" || {
    git diff --name-only --diff-filter=U   # the conflicting files, for the report
    git merge --abort
    git checkout main
    exit 1                                  # nothing is pushed on a conflict
  }
  git push origin phase-<phase-num>
  git checkout main
else
  echo "phase-<phase-num> has no remote branch: nothing to update."
fi
```

If the merge stops on conflicts (the block above aborts it and pushes nothing): list the conflicting files and hand them to the person to resolve on `phase-<phase-num>`. Never resolve a conflict yourself or pick a side silently. The deploy and the tag are already done and stand; say so in the report.

## Closing

```
╔══════════════════════════════════════════════════════════════╗
║  Shipped: <tag-name>                                        ║
╚══════════════════════════════════════════════════════════════╝

What was shipped:
  Commits:           <N>
  Schema migrations: <N applied / none>
  Seed migrations:   <N applied / none>
  Env vars added:    <list / none>

Tag: <tag-name>
Prod: <prod-url>
<if Step 8 ran:> Main merged into phase-<phase-num> (or: stopped on conflicts, see above)
```
