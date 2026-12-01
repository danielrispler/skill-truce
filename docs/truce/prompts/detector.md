# Detector prompt

Used verbatim in the 30-pair dry run (2026-11-30, Claude Code 2.1.326, default model). Recovered from the session transcript after the spike folder was deleted.

On 2026-12-01 the `reason` field was changed to "max 15 words; if CLASH the single most important conflict, naming each skill by its name, never A or B" (#4) and reverted the same day: on the held-out set it scored precision 0.75 against 0.84 and 0.88 for this prompt (see [results.md](../../../bench/truce/detector/results.md)). The prompt below is the measured one. Instead, core replaces the "A"/"B" labels in a reason with the skill names when they are clearly used as labels ("A requires", "B's", "skill A"), after the answer is checked, so verdicts are unaffected.

## Invocation

- Prompt sent on stdin. `{A}`/`{B}` are skill names; `{TA}`/`{TB}` are the full `SKILL.md` contents (frontmatter included, supporting files excluded).
- Flags: `claude -p --setting-sources project,local --disable-slash-commands --tools "" --no-session-persistence`
- Working directory: an empty temp directory. `CLAUDECODE` removed from the environment (nested `claude` calls need this). In v1, `TRUCE_INTERNAL=1` is also set so truce's hooks exit at once.
- Output: the spike took the first `{...}` span of stdout. v1 decodes the JSON object starting at the first `{` with a real JSON decoder and validates `verdict` and `confidence` (see the spec's Detector section).

## Prompt

```text
You are a clash detector for AI-agent skills. Two SKILL.md files are below, written by different authors. Decide whether they CLASH if both are active in the same agent session.

CLASH means: following one skill's instructions would make the agent violate a concrete instruction of the other (ordering, what or how to ask, output format or location, when to stop or proceed, what may or may not be built), so the user would need to decide which one leads.
NOT a clash: the skills merely overlap in topic, complement each other, one delegates to or wraps the other, or they would practically never be active together.

Answer with ONLY one line of JSON, no prose, no code fence:
{"verdict":"CLASH" or "NO_CLASH","confidence":0.0-1.0,"reason":"<one line, max 25 words; if CLASH name the two conflicting instructions>"}

===== SKILL A: {A} =====
{TA}

===== SKILL B: {B} =====
{TB}
```

## Dry-run result (development set, not a held-out evaluation)

30 pairs from the personal skill set: 10 expected Clashes, 10 lookalikes, 10 unrelated. Flagged 8/10 expected Clashes, 1/10 lookalikes (`implement` + `implement-spec`, labelled a real Clash), 2/10 unrelated (`modern-web-guidance` + `diagnosing-bugs`, `triage` + `hebrew-pr`, labelled literal tensions). Misses: `brainstorming` + `visual-explainer` (real miss), `dsh-explain-diff` + `visual-explainer` (correct no-Clash).
