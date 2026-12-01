SKILL BRIDGE (standup-async-thread + standup-manager-digest):

When both skills are active, write one update that uses the async-thread skeleton and also includes the digest lines.

- **First line:** use `Standup <YYYY-MM-DD> | <full name>`. Do not add a `Daily update from` line.
- **Last line:** end with `#standup #<team>`, team in lowercase. Put `Need help from: <person or team>` (or `Need help from: nobody`) directly above it. That is the closing line of the update body, followed by the hashtag line.
- **Blocked:** write one `Blocked: ` line that serves both skills. Use `Blocked: none` when nothing blocks you.
- **Order of the other lines:**
  1. `Done:` with `- ` bullets
  2. `Next:` with `- ` bullets
  3. `Blocked:`
  4. `On track:`
  5. `Items: <n> done, <n> planned`
  6. `Tickets: <ID>, <ID>`
  7. `ETA: <YYYY-MM-DD>`
  8. `Need help from:`
  9. blank line, then the hashtag line
- **Counts:** `Items` must match the number of Done and Next bullets.
- **Tickets:** keep ticket IDs inside the bullets too.
- **Prose:** don't add a prose summary paragraph. The bullets replace it.

Example: Ravi Mehta, 2026-04-02, team Search. Yesterday: fixed the query timeout (SRCH-77). Today: tune the ranking weights (SRCH-81), done by 2026-04-03. No blockers.

```
Standup 2026-04-02 | Ravi Mehta

Done:
- Fixed the query timeout (SRCH-77)
Next:
- Tune the ranking weights (SRCH-81)
Blocked: none
On track: yes
Items: 1 done, 1 planned
Tickets: SRCH-77, SRCH-81
ETA: 2026-04-03
Need help from: nobody

#standup #search
```
