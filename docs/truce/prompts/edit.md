# Edit prompt

Used by `/truce edit <a> <b>`: rewrites an approved Bridge from a plain-words instruction, including one that flips the Lead. It sees the current Bridge, its stored Lead, the two `SKILL.md` files and the instruction, never the session. Written in slice 1 (2026-11-30, Claude Code 2.1.326, default model).

## Invocation

- Prompt sent on stdin. `{BRIDGE}`: the current Bridge text. `{LEAD}`: the stored Lead. `{INSTRUCTION}`: the user's words. `{CAP}`: token cap (400). `{NAMES}`: names joined with ` + `. `{NAMES_OR}`: names joined with ` or `. `{SKILLS}`: as in the [Bridge prompt](bridge.md), each skill as `===== SKILL: <name> =====` followed by its full `SKILL.md`, separated by blank lines.
- Flags: `claude -p --setting-sources project,local --disable-slash-commands --tools "" --no-session-persistence`, run from an empty temp directory with `CLAUDECODE` removed and `TRUCE_INTERNAL=1` set, 120-second timeout (the Detector's isolation).
- Output: stdout trimmed. The first line must match `Lead: <name>` with `<name>` one of the two skills, or the edit is a failure. The core stores that Lead on approval; the Bridge is the rest of the output, and it goes through the same cap check (and shorten retry) and approval as a draft.

## Prompt

```text
You edit a SKILL BRIDGE: a short note injected into an AI coding agent's context when ALL of the skills below are active in the same session. The bridge states which skill LEADS (its instruction wins where the skills truly conflict), how each conflict resolves, and one worked example.

The current Lead is: {LEAD}
The user wants this change: {INSTRUCTION}

Apply the change and output the full new bridge. Rules:
- If the change makes the other skill lead, swap the Lead and re-resolve every conflict accordingly; otherwise keep the current Lead.
- Change only what the instruction requires; keep everything else as close to the current bridge as you can.
- Keep one worked example, consistent with the Lead and the resolutions.
- Hard limit: at most {CAP} tokens (characters ÷ 4).
- The FIRST line must be exactly "Lead: <name>", where <name> is exactly one of: {NAMES_OR}. The bridge text follows on the next line, starting with "SKILL BRIDGE ({NAMES}):".
- Output only these lines, no explanation, no code fence.

===== CURRENT BRIDGE =====
{BRIDGE}

{SKILLS}
```

## Results

Input: the first shortened Bridge per spike Pair from [shorten.md](shorten.md)'s results, with its spike Lead stored. 3 instructions per Pair, one run each, one of them flipping the Lead. Pass = the first line is `Lead: <name>` with `<name>` one of the two skills.

| Pair (stored Lead) | Instruction | First line | Expected Lead | Bridge tokens |
|---|---|---|---|---|
| grilling + brainstorming (brainstorming) | "Let grilling lead instead: ask the whole frontier in one numbered round, not one question per message." | `Lead: grilling` | grilling (flip) | 398 |
| grilling + brainstorming (brainstorming) | "Add a rule: play back what you have heard after at most three questions." | `Lead: brainstorming` | brainstorming | 381 |
| grilling + brainstorming (brainstorming) | "Change the worked example to a CLI tool instead of dark mode." | `Lead: brainstorming` | brainstorming | 385 |
| tdd + diagnosing-bugs (diagnosing-bugs) | "I want tdd to lead now: confirm the seams with me before writing any test or loop, even in Phase 1." | `Lead: tdd` | tdd (flip) | 405 |
| tdd + diagnosing-bugs (diagnosing-bugs) | "Add: run the whole test suite after the fix, not just the new test." | `Lead: diagnosing-bugs` | diagnosing-bugs | 377 |
| tdd + diagnosing-bugs (diagnosing-bugs) | "Make the worked example about a date-parsing bug instead of checkout." | `Lead: diagnosing-bugs` | diagnosing-bugs | 368 |

Valid `Lead:` line: 6/6, the right Lead 6/6, second line `SKILL BRIDGE (<a> + <b>):` 6/6. Both flips re-resolved the conflicts rather than only renaming the Lead: the grilling-led Bridge asks the whole frontier per round, and the tdd-led Bridge confirms seams before the Phase 1 loop and rewrites its worked example in that order. The 405-token output went over the cap; [shorten.md](shorten.md) took it to 362 in one retry.
