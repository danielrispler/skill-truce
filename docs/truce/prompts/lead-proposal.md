# Lead-proposal prompt

Runs before the [Bridge prompt](bridge.md) when `/truce <a> <b>` drafts a Bridge. It sees only the two `SKILL.md` files and proposes which skill Leads, with a one-line reason the user confirms or flips. Written in slice 1 (2026-11-30, Claude Code 2.1.326, default model).

## Invocation

- Prompt sent on stdin. `{A}`/`{B}` are skill names; `{TA}`/`{TB}` are the full `SKILL.md` contents (frontmatter included, supporting files excluded).
- Flags: `claude -p --setting-sources project,local --disable-slash-commands --tools "" --no-session-persistence`, run from an empty temp directory with `CLAUDECODE` removed and `TRUCE_INTERNAL=1` set, 120-second timeout (the Detector's isolation).
- Output: one line of JSON. Decode the object starting at the first `{` with a real JSON decoder, like the Detector's answer; `lead` must equal one of the two names, `reason` must be a non-empty string.

## Prompt

```text
Two SKILL.md files for an AI coding agent are below, written by different authors. When both are active in the same session they can contradict each other, and one of them must LEAD: where their instructions truly conflict, the Lead's instruction wins.

Propose which skill should lead. Prefer the skill whose purpose defines the overall shape of the session (what the user is trying to get done), so the other skill's rules can be kept wherever they still fit inside it.

Answer with ONLY one line of JSON, no prose, no code fence:
{"lead":"<exactly one of: {A}, {B}>","reason":"<one line, max 25 words: why this skill should lead>"}

===== SKILL: {A} =====
{TA}

===== SKILL: {B} =====
{TB}
```

## Results

3 runs per spike Pair, each a separate isolated call. Pass = the output decodes as JSON, `lead` is one of the two names and `reason` is a non-empty string.

| Pair | Valid JSON naming one of the two | Lead proposed |
|---|---|---|
| grilling + brainstorming | 3/3 | brainstorming 3/3 |
| tdd + diagnosing-bugs | 3/3 | diagnosing-bugs 3/3 |

Every answer was a bare one-line object, no code fence. Both proposals match the Lead the spikes chose by hand. Sample reasons:

- `{"lead":"brainstorming","reason":"Brainstorming defines the session's end-to-end shape (intent through approved design and plan); grilling's question rounds fit inside as an interviewing technique."}`
- `{"lead":"diagnosing-bugs","reason":"When both are active, the session is fixing a reported bug; diagnosis phases shape the work, while TDD's test rules fit inside Phase 5's regression test."}`
