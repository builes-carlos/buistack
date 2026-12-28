# 0002. The product is frozen, and work that runs as steps is a project, not a module

- **Status:** accepted, in force. Replaces [0001](0001-base-modules-and-trades.md) in what it says about a go-to-market module; the rest of 0001 stands. The exceptions to the freeze are recorded in [0003](0003-onboarding-sorts-existing-notes.md) and [0004](0004-the-link-is-enough.md).
- **Date:** 2026-12-23

## Context

Renaming one folder in every instance, removing another and hardening the installers took
a full day and more than twenty agents, for an installed base of one person. Most of that
effort went into installers and migrations, not into the method.

[0001](0001-base-modules-and-trades.md) planned a fourth module, a trade for go-to-market,
with an installer of its own.

An outside method, ICM (see [harnessing/SOURCES.md](../../harnessing/SOURCES.md)), gives a
piece of work a folder with steps, each with a contract and a check, in one small skill.
Used directly it conflicts with the layer contract in
[harnessing/structure/README.md](../../harnessing/structure/README.md): its `CONTEXT.md` and
`AGENTS.md` mean other things, and it does not know that private knowledge goes to the
person's notes.

## Decision

- **The product is frozen** after harnessing 1.3.0, devaing 2.0.0 and brainia 8.1.0. What
  breaks is fixed. No new modules, installers, migrations or update command are built.
- **harnessing and brainia stay in use** as they are. **devaing receives fixes only.**
- **Go-to-market is not a module.** Work that repeats as a sequence, go-to-market
  included, is a project made from harnessing's no-code template, with a `STEPS.md`: each
  step says what it reads, what it does, what it writes and the one check that ends it.
  Such a project works under harnessing's doctrine and leaves what it learns in the
  person's notes.
- **Ideas from outside enter as small text changes to harnessing**, with their source in
  `harnessing/SOURCES.md`. ICM is a source, not a dependency. Three ideas were taken from
  it: the walk test in `harnessing-audit`, the verifier's verdict written to a file, and
  the steps of the no-code template.

```
   ┌──────────────────────────────┐              ┌──────────────────────────────┐
   │          harnessing          │              │           brainia            │
   │            in use            │              │            in use            │
   ├──────────────────────────────┤     0..1     ├──────────────────────────────┤
   │ doctrine                     │◇────────────>│ the person's notes           │
   │ agent roles                  │              │ captured sessions            │
   │ structure templates          │              │                              │
   ├──────────────────────────────┤              ├──────────────────────────────┤
   │ dispatch()                   │              │ remember()                   │
   │ verify()                     │              │ capture_sessions()           │
   │ assess_business()            │              │                              │
   └────────△─────────────△───────┘              └───────────────△──────────────┘
            │ inherits    ┆ works under it                       │ leaves what it learns
            │             └─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─┐      │
   ┌────────┴─────────────────────┐              ┌────────┴──────┴──────────────┐
   │           devaing            │              │     «project with steps»     │
   │          fixes only          │              │  from the no-code template   │
   ├──────────────────────────────┤              ├──────────────────────────────┤
   │ software rules               │              │ STEPS.md                     │
   │                              │              │ reference/ and runs/         │
   │                              │              │ e.g. go-to-market            │
   ├──────────────────────────────┤              ├──────────────────────────────┤
   │ define_product()             │              │ run_step()                   │
   │ test()                       │              │ check_step()                 │
   │ ship_to_production()         │              │                              │
   └──────────────────────────────┘              └──────────────────────────────┘
```

The solid triangle is inheritance: devaing does not exist without harnessing. The diamond
is aggregation: harnessing comes with brainia, and works without it. The dashed line is
use: a project with steps follows harnessing's doctrine without being part of it. The
members name responsibilities, not functions in the code.

## Consequences

- The diagram in 0001 and its lines about a go-to-market trade are replaced by this
  record. What 0001 says about devaing requiring harnessing, about brainia arriving through
  `/harnessing-init`, and about the one place that defines the connection to the notes
  stays in force.
- A project with steps needs nothing installed beyond harnessing, and nothing if its files
  are copied by hand.
- The known limitations in [CONTEXT.md](../../CONTEXT.md) stay as they are until one of
  them breaks something for a person.
