---
type: entity-index
---

# Entities

One row per person, organization or client that appears in more than one note. Before creating a note for one, look here by name **and** by alias: the same entity under another spelling is one note, not two. Add the row when you create the note, which in light mode is proposed first and written on the person's yes.

Each entity has one canonical note with `type` (`person`, `organization` or `client`) and `aliases` (other spellings of its name or alias) in its frontmatter. People live in `vault/fronts/people/`, organizations and clients in `vault/cross/entities/`, even when only one project uses them: this rule wins over the project folder, and the project's notes link to the entity note. Other notes do not repeat it.

**A client or patient is named by an alias only.** `Name` below and the file name are the alias (`client-a`); the real name never enters `vault/`, not in a note, a path or this index. The key from alias to person stays outside the vault, with the person. A third party's sensitive data (health, money, identity) is never recorded.

| Name | Type | Aliases | Note |
|---|---|---|---|
