# Brainia Knowledge Consolidation Playbook

## Goal
Transform scattered insights from braindumps, briefs, and check-ins into coherent frameworks and knowledge documents.

## Pre-Flight
1. Read `vault/me/MY-PROFILE.md` for context and agent_mode
2. Identify last consolidation date (check `vault/cross/consolidated/` for most recent report)

## Steps

### 1. Scan Vault
Gather all unprocessed content since last consolidation:
- `vault/projects/*/`, `vault/fronts/*/`, `vault/cross/` and `vault/inbox/` (braindumps and project documents, wherever the routing rule put them: project in `vault/map.md` → `projects/<slug>/`, life domain → `fronts/<front>/`, several projects → `cross/`, unknown → `inbox/`)
- `vault/me/daily/briefs/`
- `vault/me/daily/checkins/`

### 2. Pattern Recognition
Apply multi-layer analysis:
- **Frequency patterns**: Topics that appear 3+ times
- **Temporal patterns**: How thinking evolves over time
- **Domain correlations**: Insights that span personal + professional
- **Contradictions**: Where thinking conflicts across notes

### 3. Framework Building
For significant patterns, create or update frameworks:
- Name the pattern/framework
- Define its components
- Provide actionable application guidelines
- Link to source braindumps

### 4. Generate Outputs

**Frameworks** → `vault/cross/consolidated/[framework-name]-framework.md`
```yaml
type: framework
created: YYYY-MM-DD
sources: [list of source braindumps]
tags: ["#framework", "#knowledge"]
```

**Patterns** → `vault/cross/patterns/pattern-[name].md`

**Timeline** → `vault/me/timeline/[topic]-evolution-YYYY-MM.md`

**Report** → `vault/cross/consolidated/consolidation-YYYY-MM-DD.md`

### 5. Mark Processed
Add `consolidated: YYYY-MM-DD` to frontmatter of processed braindumps.
