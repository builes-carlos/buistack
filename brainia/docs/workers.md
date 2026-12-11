# Worker agents and dispatch

Read this when a skill delegates work to a sub-agent, or when you need to know how
Brainia detects harnessing's doctrine and who may write to the vault.

## Worker Agents

Brainia includes 7 specialized worker agents (`.claude/agents/`) that handle data-heavy tasks and bounded intermediate analysis while the lead session handles reasoning and synthesis. All seven run on the working model and the lead runs on the top of the range (harnessing's tier terms, never version names). They are task workers, outside harnessing's five crew roles (`Gaudi`, `MarcoPolo`, `Faber`, `Testarossa`, `Janus`), which stay for building, verifying and reconnaissance. Harnessing's dispatch rules apply to them as to any sub-agent: the final judgment stays with the lead (a `worker-analyst` supplies bounded, evidence-tied assessments as input, never the conclusion), and state-changing work (`worker-executor`, `worker-publisher`) runs only when pre-approved. Inspired by [garrytan/gstack](https://github.com/garrytan/gstack) specialist sessions and [garrytan/gbrain](https://github.com/garrytan/gbrain) knowledge patterns.

| Agent | What it does | When it's used |
|---|---|---|
| **worker-data-collector** | Structured extraction from GitHub, Slack, Jira, Linear, or files | Meeting content extraction, vault searches, front-sync reading |
| **worker-researcher** | Web research with source citations and evidence | Auto-research threads, daily brief sourcing |
| **worker-analyst** | Bounded, read-only analysis over named sources: assessments, patterns, scores and fit notes tied to evidence, as input for the lead's synthesis | Team-mode analysis in team briefs, comprehensive analysis, meeting transcripts, knowledge consolidation |
| **worker-file-ops** | Vault reads/writes, metadata, profile updates | Profile maintenance, file moves |
| **worker-executor** | Pre-approved mutations (Jira transitions, Linear updates) | Team brief sync-back, issue management |
| **worker-publisher** | Publishing to Slack, Confluence, Notion, webhooks | Brief publishing, wiki sync |
| **brief-people-updater** | Batch-update people profiles from meetings/briefs | After team briefs, meeting processing |

**Key rule:** Workers write results to a file in the session scratchpad (the agent's temporary folder for the session, or any temporary folder for an agent that has none) and return only a short status + file path. The lead session reads the file for synthesis (see Worker Output Rule below).

### Dispatch

How agents get dispatched (roles, when a fresh agent is worth its cost, how long one lives, which model tier runs what) is harnessing's to declare. **When harnessing is present, its doctrine governs all of it.** Detect it, never assume it. It is present when either holds: a loaded instruction file carries the `<!-- harnessing:start -->` block, or the doctrine was injected at the start of the session. On Claude Code, an installed `harnessing-init` skill (`~/.claude/skills/harnessing-init/`) is one more signal. Each worker definition in `.claude/agents/` carries its tier in its YAML (the concrete model name the runtime needs), so the tier is changed there, never in a prompt.

**Without harnessing**, the default is: the lead, on the top of the range, does the thinking, synthesis and writing; the workers, on the working model, move data.

**Team modes dispatch named workers.** Every sub-agent a skill's team mode spawns is one of the workers above, passed as `subagent_type`, so its tier comes from its YAML and never from a prompt or from the lead's model. The assignment follows the work: pure data extraction goes to `worker-data-collector`, web search and source gathering to `worker-researcher`, and anything that assesses, scores, judges fit, finds patterns or recommends to `worker-analyst`. Mechanical file operations may go to `worker-file-ops`. Judgment that decides what the user sees stays with the lead: the final synthesis and the final deliverable, and every write to the vault, are the lead's. A worker's analysis is input to that synthesis, never the deliverable.

### Worker Output Rule (always apply)

Workers must **write results to a file** and return only a short status + file path. Never have a worker return large text as output.

| Output size | What to do |
|------------|------------|
| < 2K tokens | Return inline (short status, confirmation, error) |
| >= 2K tokens | Write to a file named `{task-slug}-{context}.md` in the session scratchpad, return its path |

**Why:** generating thousands of tokens as agent output is sequential and extremely slow. Writing to a file is instant. The orchestrator or next agent reads the file.

**Pattern:**
```
# Worker prompt must include:
"Write your results to {descriptive-name}.md in the session scratchpad and return ONLY a short status message with the file path."

# Worker returns:
"OK: <scratchpad>/slack-data.md (gathered 47 messages, 12 threads)"

# Orchestrator reads that file.
```

**Applies to:** all `worker-*` agents, all `brief-*` agents, any subagent that collects, extracts, or processes data.

---
