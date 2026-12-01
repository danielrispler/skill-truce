# Bridge prompt

The blind generator used in spike v2 (2026-11-30, Claude Code 2.1.326, default model). It sees only the raw `SKILL.md` files and the lead order, never the task or grading rules. Recovered from the session transcript after the spike folder was deleted.

v1 uses it for Pairs only, with `{LEAD}` set to the confirmed Lead first. The cap was 300 tokens in the spike; the generator overshot to 309–507 tokens (characters ÷ 4), which is why v1 caps at 400 with one "shorten" retry. The Lead-proposal step that runs before it, the "shorten" retry and the edit call (whose output starts with `Lead: <name>`) have their own prompts: [lead-proposal.md](lead-proposal.md), [shorten.md](shorten.md) and [edit.md](edit.md).

## Invocation

- Prompt sent on stdin; `{SKILLS}` is each skill as `===== SKILL: <name> =====` followed by its full `SKILL.md`, separated by blank lines.
- `{LEAD}`: names joined with ` > ` (highest first). `{NAMES}`: names joined with ` + `. `{CAP}`: token cap.
- Flags: `claude -p --setting-sources project,local --disable-slash-commands --tools "" --no-session-persistence`, run from an empty temp directory with `CLAUDECODE` removed. In v1, `TRUCE_INTERNAL=1` is also set so truce's hooks exit at once.

## Prompt

```text
You write a SKILL BRIDGE: a short note that will be injected into an AI coding agent's context when ALL of the skills below are active in the same session. The skills were written by different authors and may contradict each other.

Your job:
1. Find the real points where these skills' instructions conflict or pull in different directions (ordering, what to ask, what to produce, when to stop). Ignore areas where they don't interact.
2. Resolve each conflict using the user's lead order below: earlier in the list wins where they truly conflict, but keep every rule of a lower-ranked skill that can still be followed.
3. Include ONE short worked example (a generic scenario of your choosing) showing what output that satisfies all skills at once looks like.

User's lead order (highest first): {LEAD}

Hard limits: at most {CAP} tokens. Plain text/markdown. Start with the line "SKILL BRIDGE ({NAMES}):". Address the agent directly ("you"). Do not explain your reasoning or restate the skills; output only the bridge text.

{SKILLS}
```

## Spike results with this prompt (single headless turn, 3 runs per arm)

- grilling + brainstorming, brainstorming leads: brainstorming's rules 3/3 (unaided 0/3).
- tdd + diagnosing-bugs, diagnosing-bugs leads: "no fix before a red run" 3/3 (unaided 1/3). The Bridge chose "if the user is AFK, don't block", so tdd's confirm step was 0/3 by design.
