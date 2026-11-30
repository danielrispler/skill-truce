# Bridges are injected at runtime, never merged into skills

When two skills Clash, truce injects a short user-approved Bridge into the session through hooks (`additionalContext`) and leaves both `SKILL.md` files untouched. We rejected writing a merged skill file and redirecting skill loads to it (`updatedInput`): hooks cannot rewrite a skill's content, most users can't edit third-party skills, and in our spikes the Bridge alone, with one worked example, removed the Takeover that merging was meant to fix.

## Considered Options

- **Merged skill file per Pair, loads redirected to it.** The redirect worked in a probe, but it duplicates both skills, goes stale silently on every upstream edit, and a merged file still has to be loaded by name, which preloaded subagents and typed commands bypass.
- **Shared example appended to each skill.** Effective in the "One Skill Takes Over" paper, but it requires editing skills we don't own.
