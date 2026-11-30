# 10: `/truce` list, status and allow

**What to build:** the user-only `/truce` skill and the core's state commands behind it. `/truce` lists pending Clashes and Stale Bridges whose skills are available here, each with its reason, counts the Pairs whose skills aren't available here, and prints a status line (approved Bridges and Allows) with a reminder that a Bridge can be made by hand when nothing is pending. `/truce allow <a> <b>` works per the spec's command table, including on a Pair with a missing skill when a record exists, and an Allow survives skill edits. If ticket 02 found bare `/truce` doesn't resolve, the surface is split as the spec says.

**Blocked by:** 02, 09

**Status:** ready-for-agent

- [ ] Every cell of the command table's `/truce` and `/truce allow` rows behaves as specified.
- [ ] Pairs from skills not available in the current repo are counted, not listed.
- [ ] An allowed Pair stays allowed and silent after either skill is edited.
- [ ] Allowing unknown names errors and stores nothing.
- [ ] The skill is user-invocable only and never writes Bridge text itself.

- **Route:** medium · effort medium — the command table settles behaviour and saving goes through ticket 06's store, but the state commands are a new interface the skill depends on (cheap rule 4)
