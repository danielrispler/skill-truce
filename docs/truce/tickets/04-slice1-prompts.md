# 04: Slice 1: Lead-proposal, shorten and edit prompts

**What to build:** three prompt files beside the Bridge prompt, each in the same layout (invocation, exact prompt, results), run with the spec's isolation flags on the two spike Pairs (grilling + brainstorming, tdd + diagnosing-bugs):
- **Lead proposal:** sees the two `SKILL.md` files; returns one line of JSON `{"lead":"<name>","reason":"<one line>"}`.
- **Shorten:** sees an over-cap Bridge and the cap; returns a Bridge under 400 tokens (characters ÷ 4) that keeps the Lead, each resolution and the worked example.
- **Edit:** sees the current Bridge, its stored Lead, the two `SKILL.md` files and a plain-words instruction; returns the new Bridge whose first line is `Lead: <name>`.

**Blocked by:** None

**Status:** ready-for-agent

- [ ] Lead proposal: valid JSON naming one of the two skills in 3 of 3 runs per spike Pair.
- [ ] Shorten: under the cap in 3 of 3 runs on an over-cap Bridge made by the existing Bridge prompt.
- [ ] Edit: first line is a valid `Lead: <name>` in 3 of 3 runs, including one instruction that flips the Lead.
- [ ] The Bridge prompt file's note about missing prompts points at the new files.

- **Route:** strong · effort medium — three prompt texts are open design choices; outputs are checkable by format and cap
