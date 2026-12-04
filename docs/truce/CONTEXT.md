# Truce

Keeps Claude Code skills from silently overriding each other when they are active in the same session, by injecting a short, user-approved note at runtime, without ever editing the skills themselves.

## Language

**Pair**:
Two skills, identified by their names, that have been active in the same session. truce remembers each Pair's Verdict, Bridge or Allow across sessions; a Pair is **active** while both skills are loaded in the current session.
_Avoid_: combo, combination, set

**Clash**:
A Pair whose instructions contradict each other, so following one makes the agent break a concrete rule of the other.
_Avoid_: conflict, friction, overlap

**Takeover**:
What happens to an unresolved Clash: one skill's rules win and the other's are dropped, without the user being told.
_Avoid_: domination, override

**Lead**:
The skill in a Pair whose rules win where the two truly contradict.
_Avoid_: priority, winner, ranking

**Bridge**:
The short, user-approved note for one Pair: its Lead, how each contradiction resolves, and one worked example. Injected whenever the Pair is active; never written into either skill.
_Avoid_: merge, merged skill, mix, patch, truce

**Global Bridge**:
A Bridge that applies in every repo. It is what a Bridge means unless a repo has its own.
_Avoid_: user Bridge, default Bridge

**Repo Bridge**:
A Bridge kept in one repo and shared with everyone who works in it. Where it exists it wins over the Pair's Global Bridge, Allow or Clash; elsewhere it does nothing.
_Avoid_: local Bridge (Claude Code's "local" means gitignored), project Bridge (sounds like a project skill), override

**Allow**:
The user's decision that a Pair needs no Bridge. It silences the Pair and survives later edits to either skill.
_Avoid_: ignore, whitelist

**Detector**:
The background check that decides whether a newly seen Pair is a Clash.
_Avoid_: scanner, classifier

**Verdict**:
The Detector's answer for a Pair, Clash or no Clash, with a one-line reason. Unlike an Allow, a Verdict is tied to the skills' content and is redone silently when either changes.
_Avoid_: result, score

**Nudge**:
A one-line notice to the user saying a Pair needs a decision. For a Clash, the agent is also asked to repeat it as the last line of its reply, and nothing more.
_Avoid_: alert, warning, prompt

**Stale**:
A Bridge whose skills have changed since it was approved. A Stale Bridge is not injected until re-approved.
_Avoid_: outdated, expired
