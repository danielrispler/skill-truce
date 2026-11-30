# 08: Nudges

**What to build:** the user is told about Pairs that need a decision. At every load truce goes through all of this session's active Pairs (not only new ones): an unsettled Clash gets one Nudge through `systemMessage`, once per Pair per session, including a Verdict that arrived after the triggering load. No Nudges when `CI` is set or the event has an `agent_id`; Bridges are unaffected. The smoke test also checks that a Nudge doesn't reach Claude. Uses the Nudge channel ticket 05 confirmed.

**Blocked by:** 05, 07.

**Status:** ready-for-agent

- [ ] A `clash` Pair Nudges at its first load in a session and not again in that session; it Nudges again in a new session.
- [ ] A Verdict stored after the triggering load Nudges at the next load of any skill in that session.
- [ ] No Nudge under `CI` or with `agent_id`, while a bridged Pair still injects there.
- [ ] The smoke test shows Claude can't quote the Nudge.

- **Route:** medium · effort medium — the spec settles every rule and ticket 06 already stores Pairs nudged, so no stored shape changes; a new hook output path
