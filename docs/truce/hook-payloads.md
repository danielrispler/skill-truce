# Verified hook payloads

Captured live on Claude Code 2.1.326 (macOS, headless `claude -p`) during the truce spikes on 2026-11-30. `session_id`, `transcript_path` and `cwd` are present on every event and omitted below; IDs are shortened. Use these as test fixtures.

## Skill loaded by Claude

`PreToolUse`, matcher `Skill`:

```json
{"hook_event_name": "PreToolUse", "tool_name": "Skill", "tool_input": {"skill": "probe-skill"},
 "tool_use_id": "toolu_…", "prompt_id": "…", "permission_mode": "default", "effort": {"level": "medium"}}
```

`PostToolUse`, matcher `Skill`. The skill body is not included:

```json
{"hook_event_name": "PostToolUse", "tool_name": "Skill", "tool_input": {"skill": "probe-skill"},
 "tool_response": {"success": true, "commandName": "probe-skill"}, "tool_use_id": "toolu_…", "duration_ms": 2}
```

For a `context: fork` skill, `tool_response` adds `"status": "forked", "agentId": "…", "result": "…"`.

`PreToolUse` for `Read` (used for `SKILL.md` reads) was not captured; it is a slice 1 open check.

## Skill typed by the user

`/probe-skill` fires `UserPromptSubmit` and then `UserPromptExpansion`. The Skill hooks do **not** fire:

```json
{"hook_event_name": "UserPromptExpansion", "prompt": "/probe-skill", "expansion_type": "slash_command",
 "command_name": "probe-skill", "command_args": "", "command_source": "projectSettings"}
```

## Subagents

`SubagentStart` carries no skill names. The preloaded skills must be read from the agent definition named by `agent_type`:

```json
{"hook_event_name": "SubagentStart", "agent_type": "general-purpose", "agent_id": "a1294…"}
```

Tool events inside a subagent add `agent_type` and `agent_id`:

```json
{"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "echo FORKRAN"},
 "agent_type": "general-purpose", "agent_id": "a1294…"}
```

Whether subagent events carry the parent's `session_id` was not checked.

## Compaction

`/compact` in a resumed session fired these in order:

```json
{"hook_event_name": "PreCompact", "trigger": "manual", "custom_instructions": null}
{"hook_event_name": "SessionStart", "source": "compact", "model": "claude-opus-5-5"}
{"hook_event_name": "PostCompact", "trigger": "manual", "compact_summary": "<analysis>…"}
```

A resumed session fires `SessionStart` with `"source": "resume"`, plus `seconds_since_last_response`, `context_tokens`, `prompt_cache_likely_expired` and `estimated_cache_write_usd`.

## Hook outputs that worked

- **Context for Claude** (obeyed on `PreToolUse`, `PostToolUse`, `UserPromptSubmit`, `UserPromptExpansion`, `SubagentStart`, `SessionStart`):

  ```json
  {"hookSpecificOutput": {"hookEventName": "<event>", "additionalContext": "…"}}
  ```

- **Redirect a skill load** (worked; not used in v1, see ADR 0001):

  ```json
  {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow", "updatedInput": {"skill": "merged-skill"}}}
  ```

- **Notice to the user.** `{"systemMessage": "…"}` from `PreToolUse` or `UserPromptExpansion` arrived in stream-json as the event below. Claude did not see it (asked to quote it, it answered `NONE`):

  ```json
  {"type": "system", "subtype": "informational", "content": "PreToolUse:Skill says: …", "level": "notice"}
  ```

  How it looks in the interactive terminal was not checked.

## Behaviours observed

- A `context: fork` skill's `PreToolUse` injection went to the parent session; the forked run did not receive it.
- In 3 of 33 benchmark runs Claude loaded a skill with `Read` on its `SKILL.md`, so no Skill hook fired.
- A one-line rule injected via `additionalContext` survived `/compact` only because the summary quoted it. A real 288-word Bridge was reduced to its title. `SessionStart` (`source: compact`) `additionalContext` was confirmed to land after compaction.
