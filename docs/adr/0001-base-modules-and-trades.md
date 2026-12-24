# 0001. harnessing and brainia are the base, devaing and gotomia are trades

- **Status:** accepted, built for the three modules that exist. devaing requires harnessing since devaing 2.0.0; `/harnessing-init` sets up brainia by default and records a no; the connection to brainia is defined in harnessing's `structure/README.md`. brainia comes through `/harnessing-init`: installing the harnessing plugin does not install it. Replaced in part by [0002](0002-frozen-and-projects-with-steps.md): gotomia is not built as a module, and the diagram below is superseded by the one there.
- **Date:** 2026-12-23

## Context

The modules promise that each one works alone. To keep that promise, devaing carries its
own way of launching and reviewing agents, which is harnessing's subject. The copy adds
weight and makes devaing feel like a separate product instead of an addition. gotomia, the
go-to-market module being designed, would need the same copy.

## Decision

- **harnessing and brainia are the base.** One is how work gets done, the other is what is
  known. Both serve any kind of work: research, a personal project, code.
- **brainia is installed with harnessing by default and can be removed.** Nothing fails
  without it. It can also be installed alone.
- **devaing and gotomia are trades: they require harnessing.** They are added separately,
  devaing to build a software product and gotomia to sell one. Neither is mandatory: a
  script or a small fix needs only harnessing.
- **The connection to brainia is defined once, in harnessing.** The trades receive it from
  there.
- **Where a rule goes:** if a rule in one trade would serve the other equally well, it
  belongs in harnessing.

```
┌─ INSTALLED BY DEFAULT ─────────────────────────────────────────────────┐
│                                                                        │
│  ┌──────────────────────────┐            ┌──────────────────────────┐  │
│  │        harnessing        │       0..1 │         brainia          │  │
│  ├──────────────────────────┤◇──────────>├──────────────────────────┤  │
│  │ doctrine                 │            │ vault                    │  │
│  │ agent roles              │            │ captured sessions        │  │
│  ├──────────────────────────┤            ├──────────────────────────┤  │
│  │ dispatch()               │            │ remember()               │  │
│  │ verify()                 │            │ capture_sessions()       │  │
│  │ protect_context()        │            │ answer_why()             │  │
│  └─────────────△────────────┘            └──────────────────────────┘  │
│                │                                                       │
└────────────────┼───────────────────────────────────────────────────────┘
                 │ inherits
                 ├───────────────────────────────────────┐
   ┌─────────────┴────────────┐            ┌─────────────┴────────────┐
   │         devaing          │            │         gotomia          │
   ├──────────────────────────┤            ├──────────────────────────┤
   │ software rules           │            │ selling rules            │
   ├──────────────────────────┤            ├──────────────────────────┤
   │ define_product()         │            │ open_stage()             │
   │ test()                   │            │ run_stage()              │
   │ migrate_data()           │            │ measure()                │
   │ ship_to_production()     │            │                          │
   └──────────────────────────┘            └──────────────────────────┘

   ADDED SEPARATELY, ONLY WHEN NEEDED
```

The triangle is inheritance: a trade does not exist without harnessing. The diamond is
aggregation: harnessing comes with brainia, and works without it. The members name
responsibilities, not functions in the code, and gotomia's may change with its design.

## Why brainia is not required

Without harnessing, a trade has nobody to dispatch or verify its work. Without brainia,
harnessing still does its job and only forgets. Some people who use harnessing have no
vault to offer: a collaborator on someone else's repository, a session in the cloud, a
person who keeps their notes elsewhere.

## Consequences

- Nobody can install a trade without harnessing. Someone who uses devaing alone today will
  need harnessing after that change.
- "Suggest, never require" in [CONTEXT.md](../../CONTEXT.md) stops covering the trades'
  need for harnessing. It still covers brainia and everything else.
- When this is built, the text that promises independence changes with it:
  [CONTEXT.md](../../CONTEXT.md), [README.md](../../README.md),
  [harnessing/README.md](../../harnessing/README.md) and
  [brainia/README.md](../../brainia/README.md). Until then those files describe what is
  true.
- devaing drops its own agent handling and keeps what belongs to software.
- A trade's installer installs harnessing from the sibling folder. Without it, or without Python, it still copies its own skills, says what is missing and exits non-zero.
