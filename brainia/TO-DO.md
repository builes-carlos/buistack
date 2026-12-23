# TODO / Roadmap

## Engine

This project (`Brainia`) is the `Brain/` of an `AI-Coached-Life` container (see README "Where this fits"): a second brain configured as a life-coach mentor.

## Areas architecture — done

The core is now domain-agnostic. Onboarding resolves areas from the filesystem instead of asking for a job title, the job-title role packs are gone (the `profiles` field stays as an area-local mechanism, and no shipped area uses it), and the work area became a life domain with no skills of its own (its seven PM and delivery skills were retired in 6.0.0). The software area delegates to devaing and owns no development tooling. See the "Area Packs" section of `docs/configuration.md` for the contract.

## Deferred, on purpose

- **`brainia-update.sh` awareness of `.framework/areas/`.** The script compares framework files by path and knows nothing about the areas tree. Only matters when an update actually happens.
- **Area-owned skill activation mechanics.** Copy is the current design (mirroring `devaing/install.sh` and `global-hooks/install.py`). Symlinks may be better; not decided.
- **Publishing.** No third-party install path beyond `marketplace-entry.json`, no example areas beyond the real ones. The trigger to generalize is a **second** area delegating to a second external methodology with zero core changes. Until that happens, the architecture is unproven and this stays personal.
