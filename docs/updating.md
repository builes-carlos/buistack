# Updating buistack

For an agent whose person says "update my buistack", from the root README. Change nothing until
step 1 is done.

1. **Find what they have**: which modules, installed how, at which version.
   - *A clone:* the installed skills in `~/.claude/skills/` are usually links into
     it (`ls -l`, or `dir /AL` on Windows), and harnessing's `SessionStart` hook in
     `~/.claude/settings.json` names its `condensed.md` by full path. Newer installs
     also have `~/.buistack/doctrine-path`, naming `<clone>/harnessing/doctrine`.
     With plain copies and no hook, ask where they cloned it. There may be no clone
     at all.
   - *Plugins:* `claude plugin list` shows what comes from `buistack`, with versions.
   - *Versions:* in a clone, `.claude-plugin/plugin.json` of `harnessing/` and
     `devaing/`, read before you update. Copied skills carry no version of their own.
   - *brainia instance:* a folder with `.framework/BRAINIA-VERSION`, or with
     `BRAINIA-VERSION` beside `vault/`; that file is its version (the `brainia/`
     folder of a clone is the source, not an instance). A light folder has
     a `brainia:start` block in its `AGENTS.md` and no version. Ask where their notes
     are if you do not find them.
   - *Projects using devaing:* folders with a `.devaing.md`.
2. **Get the new version**, by one of two routes, according to how step 1 found each
   module.
   - *Installed as a plugin:* `claude plugin marketplace update buistack`, then
     `claude plugin update <name>@buistack` for each one installed. This is instead
     of cloning and running installers: do neither for that module. If devaing is
     there without harnessing, tell them, then
     `claude plugin install harnessing@buistack`. The harnessing plugin carries its
     two hooks (the doctrine at session start and the dispatch guard), which stand
     down when `install.py` already registered them in `settings.json`; the devaing
     and brainia plugins carry none.
   - *Installed from a clone* (linked or copied skills, or hooks that name it): in
     the existing clone, `git status --porcelain` first, then `git pull --ff-only`.
     If it has local changes or cannot fast-forward, show them and stop: never reset,
     check out, stash, clean or overwrite anything there. Without a clone, ask where
     to put one and clone this repository. Update the clone they already use rather
     than making a second one: the installers point the installed skills at
     whichever clone runs them.

   A module installed both ways takes both routes. A light folder, or a brainia
   instance with no installed hook, needs no clone: step 4 covers it.
3. **Clone route only: run the installers of the modules they have**, from the
   clone's root, each with `--check` first. **An update adds nothing they did not
   have:** ask before anything `--check` shows as new on this machine.
   - harnessing: `python harnessing/install.py`. Add `--skip-hook` if they never had
     its hooks and do not want them.
   - devaing: `bash devaing/install.sh`. It installs harnessing too, which devaing
     requires: if they did not have it, tell them before running it.
   - brainia, full instance: `python brainia/install.py --check`; run it without
     `--check` to refresh the guard hook they have. If the hook is `absent`, they
     never had it: add it only on their yes. A light folder: run no machine
     installer, since it would write the guard hook into `~/.claude`.

   Report what an installer marks `obstructed` and leave it as it is.
4. **Update the brainia instance** by the steps in
   [brainia/SETUP.md](../brainia/SETUP.md#keeping-brainia-updated). A light folder
   follows [brainia/LIGHT.md](../brainia/LIGHT.md#updating) instead, in its order: an
   older `vault/fronts/` moves first, then the block is replaced. For an instance before 5.4.1
   follow [the steps for it](../brainia/docs/upgrading.md#updating-from-a-version-before-541) and
   **do not run its own `/update-brainia`**, which points at the wrong upstream.
   Structure moves (fronts to areas, then no `vault/` folder) are in
   [brainia/docs/upgrading.md](../brainia/docs/upgrading.md) and are done in one
   sitting: commit or back up their notes first (ask), run the dry run, show it, wait for
   their yes, apply. Then have them reopen their editor on the folder and restart the
   agent.
5. **Projects that use devaing** run `/devaing-init` again when the person wants,
   one at a time.
6. **Finish** by saying which version each module ends on, what changed (brainia's
   [CHANGELOG](../brainia/CHANGELOG.md); `git log` for the others) and what is left.
   Restart the agent so the new skills load. Updating adds one module only:
   harnessing, to a devaing that lacks it, because devaing requires it. Tell them
   before it happens. brainia is not added: `/harnessing-init` offers it when they
   want it.
