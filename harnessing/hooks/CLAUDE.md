<!-- harnessing:start -->
## harnessing doctrine

Read `../doctrine/universal.md` before doing anything in this session. It governs how work gets dispatched to an agent: agent roles, when a fresh one is worth its read-the-world cost, when review needs a clean context, how much rigor a change needs.

Claude Code also gets the condensed version injected automatically at session start (see harnessing/hooks/), so this pointer matters most for agents without a SessionStart hook.
<!-- harnessing:end -->
