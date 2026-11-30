# 02: Slice 1: hook and path checks

**What to build:** live answers, captured with throwaway plugins and skills in a temp folder via headless `claude -p --plugin-dir`, to these spec open checks, recorded in `docs/truce/hook-payloads.md` as payload fixtures plus one line per answer:
- whether a bare `/truce` resolves for a plugin skill, or only `/truce:truce`;
- whether `tool_input.skill` (Skill tool) and `command_name` (`UserPromptExpansion`) carry the `plugin:` prefix for a plugin skill;
- where Claude Code keeps the installed version of an enabled plugin, so its skill and agent folders can be found (and how a disabled plugin or an old cached version is told apart);
- where the managed skill and agent roots are on macOS and Linux (from the docs if not testable);
- the `PreToolUse` payload for a `Read` of a `SKILL.md`;
- whether tool events inside a subagent carry the parent's `session_id`.

**Blocked by:** None (can start immediately).

**Status:** ready-for-agent

- [ ] Each question has a recorded answer marked verified (with the command used) or unverified (with the source).
- [ ] New payloads are added to the hook payload file in the same style as the existing ones.
- [ ] Nothing is written under `~/.claude` except session folders the probes create, and those are deleted afterwards; the user's skills and settings are untouched.

- **Route:** medium · effort medium — well-specified probes with no source code; answers are recorded, not test-checked (cheap rule 2)
