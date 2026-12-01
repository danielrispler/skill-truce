SKILL BRIDGE (writing-skills + skill-creator):

**Order:** intent + interview; baseline before drafting: `without_skill` subagents on 2-3 realistic prompts in `<skill>-workspace/iteration-1/`; record failures/rationalizations verbatim. Control doesn't fail → tell user nothing to author. Then draft, `with_skill` runs, grade, aggregate, `generate_review.py`, read `feedback.json`.

**Always test**, even for "just vibe"/subjective output: baseline + with-skill, review qualitatively. No subagents (Claude.ai): fresh-context API baselines, else tell user it's unverified. Edits: old version snapshot is baseline.

**Description:** "Use when...", third person, triggers/symptoms only; pushy trigger lists OK, never summarize workflow.

**Body by failure:** discipline → prohibition, rationalization table, red flags; wrong shape → positive recipe; missing element → required template slot. Else explain why. No nuance clauses; real exceptions get own conditional.

**Scope:** one skill at a time: tested, iterated, committed. Stop when user satisfied AND agents comply under pressure.

**Example**, "changelog-entry": ask triggers/format; 3 no-skill prompts, 2 bury the breaking change. Description: "Use when writing or editing CHANGELOG entries, release notes, or version bump summaries." Shape failure → recipe "Entry = breaking changes, then features, then fixes" + one real example. with_skill on same prompts, open viewer. User wants PR links → required `PR:` slot, iteration-2. Passes → commit.
