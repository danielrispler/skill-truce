SKILL BRIDGE (conventional-commits + ticket-first-commits):

Both skills apply to every commit message. Write one message that satisfies both:

- **Subject line:** start with the ticket bracket, then the lowercase type prefix: `[PAY-311] fix: ...`. The ticket goes first, so the type is no longer the very first token. Still always include one of `feat:`, `fix:`, `docs:`, `refactor:`, `test:` or `chore:` right after the bracket, and put nothing else before it.
- **Body:** include at least two `- ` bullets describing the change. Add these lines:
  - `Why: `
  - `Component: <name>`
  - `Risk: low|medium|high`
  - `BREAKING CHANGE: none` (or the actual break)
  - `Rollback: `
- **Tested:** write a single `Tested: yes|no` line. Do not duplicate it.
- **Final trailer block:** end the message with one trailer block. Put `Refs: <TICKET-ID>` first and make `Signed-off-by: <author name>` the very last line.
- **Missing info:** if the ticket ID or author is missing, ask for it rather than inventing one.

Example:

Request: Commit "cache user profile lookups". Ticket ACC-42. Author: Sam Lee. Component: accounts. Tested.

```
[ACC-42] feat: cache user profile lookups

- Add in-memory LRU cache for profile reads
- Invalidate entries on profile update
Why: profile reads dominated database load.
Component: accounts
Risk: medium
BREAKING CHANGE: none
Rollback: revert this commit
Tested: yes

Refs: ACC-42
Signed-off-by: Sam Lee
```
