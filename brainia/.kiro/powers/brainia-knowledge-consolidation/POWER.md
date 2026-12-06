---
name: "brainia-knowledge-consolidation"
displayName: "Brainia Knowledge Consolidation"
description: "Build frameworks from scattered insights across all braindumps and notes"
keywords: ["consolidate knowledge", "build frameworks", "synthesize insights", "extract patterns", "knowledge consolidation", "create framework", "analyze patterns"]
---

# Brainia Knowledge Consolidation Power

Transform scattered insights from braindumps, daily briefs, and check-ins into coherent frameworks and "single source of truth" knowledge documents through pattern recognition and systematic synthesis.

## When This Power Activates

- User wants to consolidate their insights
- User mentions "consolidate knowledge", "build frameworks", "synthesize insights"
- Time for periodic knowledge base maintenance
- Before major decisions that could benefit from framework consultation

## Process Flow

### 1. Data Gathering

Scan vault for unprocessed content:
- Braindumps: `vault/projects/*/`, `vault/fronts/*/`, `vault/cross/`, `vault/inbox/` (where the routing rule put them: project in `vault/map.md` → `projects/<slug>/`, life domain → `fronts/<front>/`, several projects → `cross/`, unknown → `inbox/`)
- Daily briefs: `vault/me/daily/briefs/`
- Check-ins: `vault/me/daily/checkins/`
- Project documents: `vault/projects/*/` (flat folders, type and date in the file name)

Ask user: "What time period should I analyze? (last week, last month, last quarter, all time, custom?)"

### 2. Pattern Recognition

Apply systematic pattern detection:

**Frequency Analysis:** What comes up repeatedly?
- Themes across multiple documents
- Persistent questions or concerns
- Recurring action items or decisions

**Temporal Clustering:** What emerged together?
- Related insights by time period
- Thinking evolution over time
- Inflection points where thinking shifted

**Domain Correlation:** What crosses domains?
- Personal insights affecting professional thinking
- Project experiences informing personal growth
- Strategic themes spanning all domains

**Contradiction Analysis:** Where does thinking conflict?
- Contradictory thoughts or approaches
- Evolution vs. inconsistency
- Perspective shifts over time

### 3. Framework Development

Synthesize patterns into actionable frameworks:

**Identify Core Principles:** What fundamental truths emerge?
**Test Against Evidence:** Do sources support these principles?
**Define Boundaries:** When does this framework apply/not apply?
**Create Applications:** How to use this framework?

### 4. Knowledge Integration

**Update Existing Frameworks:** Add new evidence, refine principles
**Create New Frameworks:** For newly identified patterns
**Document Patterns:** Create pattern analysis files
**Create Timeline Entries:** Track thinking evolution

## Output Locations

- Frameworks: `vault/cross/consolidated/[framework-name]-framework.md`
- Patterns: `vault/cross/patterns/pattern-[name].md`
- Timeline: `vault/me/timeline/[topic]-evolution-YYYY-MM.md`
- Reports: `vault/cross/consolidated/consolidation-YYYY-MM-DD.md`

### 5. Cleanup and Archival

- Mark processed braindumps: `status: "consolidated"`
- Add consolidation reference: `consolidated_in: "[[consolidation-YYYY-MM-DD]]"`
- Archive superseded content to `vault/inbox/archive/`

## Framework Status Levels

- **Emerging:** New, needs more evidence
- **Working:** Generally useful, still refining
- **Stable:** Well-established, proven useful

## Quality Guidelines

- **Quality Over Quantity:** Don't force insights that aren't mature
- **Preserve Nuance:** Don't over-simplify complex insights
- **Maintain Traceability:** Always link back to sources
- **Living Documents:** Frameworks should evolve with new insights

## Success Metrics

- Completeness: All relevant insights processed
- Coherence: Frameworks logically consistent
- Traceability: Clear links to source material
- Actionability: Frameworks applicable to decisions
- Evolution: Documented thinking progression
