# 14: Subagents

**What to build:** on `SubagentStart`, truce resolves the agent definition named by `agent_type` from the personal, project, managed and plugin agent roots, reads its `skills:` list, records those skills for that subagent (session state keyed by session and agent), and injects Bridges for its bridged Pairs once per subagent. Built-in agents have no definition and do nothing. Tool events inside the subagent count toward the subagent's own state.

**Blocked by:** 13.

**Status:** ready-for-agent

- [ ] A subagent preloading a bridged Pair gets the Bridge once; the main session's once-per-session state is unaffected.
- [ ] `general-purpose` and other built-ins do nothing.
- [ ] A plugin agent is resolved with its `plugin:` prefix.

- **Route:** medium · effort medium — the spec settles agent roots and the `skills:` field; ticket 06 already keys session state by agent
