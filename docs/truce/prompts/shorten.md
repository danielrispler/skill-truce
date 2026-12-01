# Shorten prompt

The one retry when a drafted or edited Bridge is over the cap. It sees only the over-cap Bridge and the cap, never the skills or the session. Written in slice 1 (2026-11-30, Claude Code 2.1.326, default model).

## Invocation

- Prompt sent on stdin. `{BRIDGE}`: the over-cap Bridge text. `{CAP}`: the token cap (400). `{CHARS}`: `{CAP}` × 4. `{TARGET}`: 85% of `{CHARS}`, rounded down (1360 at a 400 cap), a margin so the answer lands under the cap. `{LENGTH}`: the Bridge's current length in tokens (characters ÷ 4, rounded up).
- Flags: `claude -p --setting-sources project,local --disable-slash-commands --tools "" --no-session-persistence`, run from an empty temp directory with `CLAUDECODE` removed and `TRUCE_INTERNAL=1` set, 120-second timeout (the Detector's isolation).
- Output: the whole of stdout, trimmed, is the new Bridge. If it is still over the cap, the length is shown and the user decides; there is no second retry.

## Prompt

```text
Below is a SKILL BRIDGE: a short note injected into an AI coding agent's context when two skills are active together. It is {LENGTH} tokens long; the hard limit is {CAP} tokens (counted as characters ÷ 4, so at most {CHARS} characters).

Rewrite it to fit under the limit, with a safety margin: aim for about {TARGET} characters. Keep, in this order of priority:
1. The first line exactly as it is.
2. Which skill leads.
3. Every conflict resolution: keep each one, cut only its wording.
4. The one worked example: shorten it, never drop it.

Cut repetition, restated skill rules, hedges and decoration. Do not add anything new. Output only the rewritten bridge text, nothing before or after it.

===== BRIDGE =====
{BRIDGE}
```

## Results

Inputs: one draft per spike Pair from the [Bridge prompt](bridge.md) at `{CAP}` 400, with the spike's Lead first. All four drafts made for this check were over the cap (512–532 tokens), so over-cap first drafts are the normal case. 3 shorten runs per input. Pass = under 400 tokens (characters ÷ 4).

| Input (tokens) | Under the cap | Output tokens | First line kept | Worked example kept |
|---|---|---|---|---|
| grilling + brainstorming, brainstorming leads (532) | 3/3 | 366, 346, 346 | 3/3 | 3/3 |
| tdd + diagnosing-bugs, diagnosing-bugs leads (512) | 3/3 | 356, 332, 341 | 3/3 | 3/3 |

Each output kept every top-level resolution of its input (compared line by line with its input), cutting only wording and folding sub-bullets and numbered steps into single lines. The draft Bridges state the Lead through their resolutions, not as a separate line, so "Lead kept" here means the resolutions still favour the same skill. One extra run shortened the 405-token edit output from [edit.md](edit.md)'s results to 362 tokens, the path an over-cap edit takes.
