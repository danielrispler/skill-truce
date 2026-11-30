# 12: `/truce edit` and hand edits

**What to build:** `/truce edit <a> <b>` sends the current Bridge, its stored Lead, both `SKILL.md` files and the user's plain-words instruction to the isolated edit call, reads the `Lead: <name>` first line, applies the cap and approval, and stores the new text, hashes and Lead. It also works on an allowed Pair that kept its Bridge text (approval replaces the Allow). `/truce` prints each Bridge's file path; a hand-edited Bridge over the cap is still injected, and `/truce` plus a once-per-session Nudge say it is over.

**Blocked by:** 11.

**Status:** ready-for-agent

- [ ] Every cell of the `/truce edit` row behaves as specified.
- [ ] An edit that flips the Lead stores the new Lead.
- [ ] An edit output without a valid Lead line is a failure and stores nothing.
- [ ] An over-cap hand edit is injected and reported.

- **Route:** medium · effort medium — reuses ticket 11's isolated call, cap and approval; the spec settles the Lead line
