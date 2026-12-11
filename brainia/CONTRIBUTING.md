# Contributing to Brainia

Thank you for your interest in contributing to Brainia! This document provides guidelines for contributing to the project.

## How to Contribute

### Reporting Issues

If you find a bug or have a suggestion:

1. Check if the issue already exists in [GitHub Issues](https://github.com/builes-carlos/buistack/issues)
2. If not, create a new issue with:
   - Clear, descriptive title
   - Detailed description of the problem or suggestion
   - Steps to reproduce (for bugs)
   - Expected vs actual behavior
   - Your environment (OS, Obsidian version, AI agent used: Claude Code/Kiro/Other)

### Suggesting Enhancements

We welcome ideas for new features or improvements:

1. Create an issue with the "enhancement" label
2. Describe the feature and why it would be useful
3. Provide examples or mockups if applicable
4. Be open to discussion and feedback

### Pull Requests

#### Before You Start

1. Fork the repository
2. Create a new branch for your feature/fix
3. Ensure your changes align with Brainia's philosophy:
   - Simplicity over complexity
   - Plain text over proprietary formats
   - Self-evolving intelligence
   - Verification-first approach
4. **If your PR changes the framework** (skills, docs, scripts):
   - Bump the version in `BRAINIA-VERSION` (e.g., `3.2.0` → `3.3.0`)
   - Add a changelog entry in `CHANGELOG.md`
   - If adding a new file, add it to the `FRAMEWORK_FILES` array in `brainia-update.sh`
   - Update `marketplace-entry.json` and `.claude-plugin/plugin.json` version fields
   - Keep the support matrix truthful in `README.md`, `SETUP.md`, `AGENTS.md`, and `docs/AGENT-SUPPORT.md`
   - Run `bash scripts/validate-agent-surface.sh` before opening the PR

#### Making Changes

1. **Worker Agents**: New agents should be added to `.claude/agents/` with this format:
   - YAML frontmatter with `name`, `description`, and `model` (the working model for I/O workers, in harnessing's tier terms; the YAML carries the concrete model name the runtime needs. Reasoning stays with the lead, not a worker)
   - Clear capability list and output rule
   - Add the file to `FRAMEWORK_FILES` in `brainia-update.sh`
   - Document in `docs/workers.md`
2. **Skills**: New skills should be added in every surface that claims to support them:
   - `.claude/skills/[name]/SKILL.md` - Claude Code format (required; include `front` and `integrations` in frontmatter)
   - `docs/commands.md` - Universal documentation (required)
   - `.claude-plugin/plugin.json` - Packaged skill manifest (required)
   - `.kiro/powers/brainia-[name]/POWER.md` - Kiro format (if Kiro supports the skill)
   - `.gemini/commands/[name].toml` + `.gemini/skills/[name].md` - Gemini CLI format (if Gemini supports the skill)
   - Domain-specific skills do not go in the core at all. They belong to a front, staged under `fronts/<id>/skills/`, and declared in that front's `skills` field in `fronts/<id>.md`.
3. **Fronts**: A new front is the main extension path, and it is deliberately cheap:
   - Copy `fronts/_template.md` to `fronts/<id>.md` and fill the frontmatter. `front_id` must match the filename.
   - A front pack is **optional**. The filesystem decides which fronts exist; a pack exists only to declare something (owned skills, an external methodology, `reads_back` artifacts, a non-obvious `writes_to`).
   - If the front owns skills, stage them under `fronts/<id>/skills/<name>/SKILL.md` and list them in `skills`. Never also place them in `.claude/skills/`; activation copies them there.
   - If the front delegates, set `methodology` and document the tool in the pack body: where it lives, how to install it, how to detect it, and which artifacts `reads_back` should list (`front-sync` reports on them read-only; nothing is copied into the vault). `fronts/code.md` is the worked example.
   - Front-local profiles go in `fronts/<id>/profiles/` from `fronts/_profile-template.md`. They order recommendations inside that front and are never a gate.
   - Declaration and disk must agree in both directions; the validator fails on an undeclared directory as well as on a declared file that is missing.
   - **Two rules a contribution must never break:** the core never asks what the user does for a living, and the core contains no domain tooling.
4. **Templates**: Follow existing YAML frontmatter conventions
5. **Documentation**: Update README.md if adding major features
6. **Examples**: Provide examples of your feature in action

#### Code Style

- **Markdown**: Use consistent formatting
- **YAML**: Follow existing metadata structure
- **Comments**: Explain complex logic or non-obvious decisions
- **Naming**: Use clear, descriptive names

#### Testing

Before submitting:

1. Test your command/feature in actual Brainia setup
2. Ensure it works with existing commands
3. Verify it doesn't break existing functionality
4. Check that documentation is accurate
5. Run `bash scripts/validate-agent-surface.sh` for packaging/manifest consistency

#### Submitting

1. Commit your changes with clear, descriptive messages
2. Push to your fork
3. Create a Pull Request with:
   - Clear description of changes
   - Reference to related issues
   - Examples or screenshots if applicable
   - Testing you've done

## Types of Contributions We're Looking For

### High Priority

- **New Skills**: Useful skills for common workflows (add in all agent formats)
- **Agent Format Support**: Improve support for additional AI agents
- **Documentation**: Tutorials, examples, use cases
- **Bug Fixes**: Fixes for reported issues

### Medium Priority

- **Specialized Skills**: New skills for specific domains
- **Integration Scripts**: Scripts for connecting Brainia with other tools
- **Workflow Examples**: Real-world workflow demonstrations
- **Performance Improvements**: Optimizations for large vaults

### Welcome But Lower Priority

- **UI/Visual**: Visual improvements (Brainia is text-first)
- **Platform-Specific**: Features for specific platforms (keep it universal)
- **Advanced Features**: Complex features that increase learning curve

## Development Setup

1. Fork and clone the repository
2. Create a test Obsidian vault
3. Copy Brainia files to your test vault
4. Make changes and test
5. Submit PR when ready

## Coding Conventions

### Claude Code Skills (`.claude/skills/[name]/SKILL.md`)

```markdown
---
name: skill-name
description: What this skill does
front: all
integrations: [github, slack]
---

# Skill Name

## When to Invoke
[Trigger patterns]

## Process Flow
[Step-by-step process]

## Output Structure
[Expected output format]
```

### Kiro Powers (`.kiro/powers/brainia-[name]/POWER.md`)

```markdown
---
name: "brainia-skill-name"
displayName: "Skill Display Name"
description: "What this power does"
keywords: ["keyword1", "keyword2", "keyword3"]
---

# Skill Name

## When This Power Activates
[Trigger patterns]

## Process Flow
[Step-by-step process]
```

### Worker Agents (`.claude/agents/[name].md`)

```markdown
---
name: worker-name
description: What this worker does
model: sonnet
---

You are a [role]. Your job is [single responsibility].

## Capabilities
- **Source**: What it can access

## Output Rule
- Always write results to `{task-slug}.md` in the session scratchpad
- Return ONLY a short status + file path

## Rules
- Never fabricate data
- [domain-specific rules]
```

### Universal Documentation (`docs/commands.md`)

Add new skills to the command table with:
- Command name and when to use it (triggers)
- Output location
- Path of the procedure (`SKILL.md`)

`AGENTS.md` and `CLAUDE.md` are always loaded and share a 770-word cap, so a skill adds one line to `docs/commands.md`, never prose to `AGENTS.md`.

### Template Files

```yaml
---
type: "template-type"
domain: "domain"
date: "{{date:YYYY-MM-DD}}"
# Standard metadata fields
---

# {{title}}

[Template structure]
```

## Community Guidelines

### Be Respectful

- Treat all contributors with respect
- Provide constructive feedback
- Be open to different perspectives
- Help newcomers get started

### Be Clear

- Write clear commit messages
- Explain your reasoning
- Provide context in PRs
- Ask questions when unclear

### Be Patient

- Maintainers are volunteers
- Reviews may take time
- Be responsive to feedback
- Iterate based on suggestions

## Questions?

- **General Questions**: Brainia has no discussions forum; for questions about the engine underneath, use the [COG engine's discussions](https://github.com/huytieu/COG-second-brain/discussions)
- **Bug Reports**: [Brainia Issues](https://github.com/builes-carlos/buistack/issues)
- **Feature Requests**: [Brainia Issues](https://github.com/builes-carlos/buistack/issues) with "enhancement" label

## License

By contributing, you agree that your contributions will be licensed under the MIT License.

---

Thank you for contributing to Brainia! Your help makes this project better for everyone.
