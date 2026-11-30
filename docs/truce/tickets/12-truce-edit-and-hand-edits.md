# 12: `/truce edit` and hand edits

**What to build:** `/truce edit <a> <b>` sends the current Bridge, its stored Lead, both `SKILL.md` files and the user's plain-words instruction through ticket 07's guarded call with the edit prompt, reads the `Lead: <name>` first line, applies ticket 11's cap and approval, and saves through ticket 06's `approve`. It also works on an allowed Pair that kept its Bridge text (approval replaces the Allow). `/truce` prints each Bridge's file path; a hand-edited Bridge over the cap is still injected, and `/truce` plus a once-per-session Nudge say it is over.

**Blocked by:** 11

**Status:** ready-for-agent

- [ ] Every cell of the `/truce edit` row behaves as specified.
- [ ] An edit that flips the Lead stores the new Lead.
- [ ] An edit output without a valid Lead line is a failure and stores nothing.
- [ ] An over-cap hand edit is injected and reported.

- **Route:** medium · effort medium — reuses ticket 07's guarded call and ticket 11's cap and approval; the spec settles the Lead line
