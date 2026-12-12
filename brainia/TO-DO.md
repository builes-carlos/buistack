# TODO / Roadmap

## Engine (planned)

This project (`Brainia`) is the `Brain/` of an `AI-Coached-Life` container (see README "Where this fits"): a second brain configured as a life-coach mentor. A gbrain-based variant of the mentor is planned and not built yet. Keep the framing engine-agnostic so the switch, or coexistence, is clean when it arrives.

## Fronts architecture — done

The core is now domain-agnostic. Onboarding resolves fronts from the filesystem instead of asking for a job title, the six software role packs became front-local profiles, and the work front became a life domain with no skills of its own (its seven PM and delivery skills were retired in 6.0.0). The software front delegates to devaing and owns no development tooling. See the "Front Packs" section of `docs/configuration.md` for the contract.

## Deferred, on purpose

- **`brainia-update.sh` awareness of `fronts/`.** The script compares framework files by path and knows nothing about the fronts tree. Only matters when an update actually happens.
- **Front-owned skill activation mechanics.** Copy is the current design (mirroring `devaing/install.sh` and `global-hooks/install.py`). Symlinks may be better; not decided.
- **Publishing.** No third-party install path beyond `marketplace-entry.json`, no example fronts beyond the real ones. The trigger to generalize is a **second** front delegating to a second external methodology with zero core changes. Until that happens, the architecture is unproven and this stays personal.
