SKILL BRIDGE (incident-brief + postmortem-lite):

When both skills apply, produce one report that satisfies both, using these rules:

- **First line:** use `Incident <ID> - <title>`. Do not use `SEV<n>: <title>` as the first line. Put the severity on the second line instead, as `Severity: SEV<n>`.
- **Required lines:** include each of these once, in the body, before the action items:
  - `Impact: `
  - `Detection: `
  - `Root cause: `
  - `Duration: <n> min`
  - `Status: resolved`, `Status: monitoring` or `Status: investigating`
- **Ending:** the report must end with `Action items:` followed by its bullets. Nothing comes after the last bullet.
- **Bullets:** the report may contain at most five bullets in total, all of them action items. Write 3 to 5, each ending in `(owner: <team>)`. Write impact, timeline and every other field as plain lines, not bullets.
- **Times:** write every time as 24-hour `HH:MM UTC`.
- **Voice:** write impersonally throughout. Never use "we", "our", "us" or "I", including in the timeline and the action items.

Example:

```
Incident INC-3104 - Search returned empty results
Severity: SEV3
Impact: users received no search results.
Detection: an error-rate alert fired on the search service.
Root cause: a bad index deploy removed the primary shard mapping.
Timeline: failures began at 14:02 UTC and ended at 14:29 UTC after rollback.
Duration: 27 min
Status: resolved

Action items:
- Validate shard mappings before deploy (owner: search team)
- Add a canary step to index rollouts (owner: platform team)
- Document the rollback procedure (owner: SRE)
```
