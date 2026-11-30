# 03: Slice 1: runtime checks

**What to build:** live answers, recorded in the hook payload file, to:
- whether a hook can start a detached process (new session, stdin/stdout/stderr on `/dev/null`) that keeps running after the hook exits, without the hook call taking longer than the hook itself. Measure the hook's duration and prove the child finished (it writes a file after sleeping longer than the hook ran), and show what happens when stdout is inherited instead;
- whether the stream-json `result` event of `claude -p` carries `total_cost_usd` on subscription auth.

**Blocked by:** None

**Status:** ready-for-agent

- [ ] The detached-process answer states the measured hook duration and whether the child's file appeared; if the child was killed or the hook waited, it says how.
- [ ] The cost answer quotes the field (or its absence) from a real result event.
- [ ] Probe session folders under `~/.claude/projects` are deleted afterwards; nothing else under `~/.claude` changes.

- **Route:** medium · effort high — no source code, but whether a detached child outlives the hook is an edge case only a live run shows
