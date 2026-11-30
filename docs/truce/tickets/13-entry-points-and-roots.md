# 13: Typed commands, `SKILL.md` reads, plugin and managed skills

**What to build:** truce sees skills however they load. Adds the `UserPromptExpansion` hook (commands that don't resolve to a `SKILL.md` are ignored), the `PreToolUse` `Read` hook with its shell pre-filter (only paths ending in `/SKILL.md` start Python) and the symlink fallback, and the managed and plugin skill roots using ticket 02's findings (only enabled plugins at their installed version, `plugin:` prefix).

**Blocked by:** 02, 06

**Status:** ready-for-agent

- [ ] A skill loaded by the Skill tool, a typed command, or a `Read` of its `SKILL.md` produces the same Pair.
- [ ] An ordinary `Read` never starts Python.
- [ ] A `SKILL.md` read through a symlinked personal skill counts; one in an unrelated repo doesn't.
- [ ] A plugin skill is named `plugin:skill`; a disabled plugin's skills are ignored.

- **Route:** medium · effort high — settled by the spec and ticket 02, but the plugin-cache layout and symlinked roots are edge cases fixtures only partly check
