---
type: entity-index
---

# Entities

One row per person, organization or client that appears in more than one note. Before creating a note for one, look here by name **and** by alias: the same entity under another spelling is one note, not two. Add the row when you create the note.

Each entity has one canonical note with `type` (`person`, `organization` or `client`) and `aliases` in its frontmatter. People live in `vault/fronts/people/`; organizations and clients in `vault/cross/entities/`. Other notes link to it and do not repeat it. Never record sensitive data about a third party.

| Name | Type | Aliases | Note |
|---|---|---|---|
