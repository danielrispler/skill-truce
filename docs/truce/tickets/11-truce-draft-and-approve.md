# 11: `/truce <a> <b>`: draft and approve

**What to build:** `/truce <a> <b>` resolves both skills, runs the isolated Lead proposal, lets the user confirm or flip the Lead, drafts the Bridge blind with the Bridge prompt, retries once with the shorten prompt when over 400 tokens (and if still over, shows the length and lets the user decide), shows the text, and on approval stores `bridged` with the current hashes and the Lead. Works from every state in the command table: for a bridged Pair (fresh or Stale) the stored Lead is the default; for an allowed Pair the approval replaces the Allow; unknown skills error and store nothing. Drafting calls get a 120 s timeout.

**Blocked by:** 04, 10.

**Status:** ready-for-agent

- [ ] With stubbed model calls, every cell of the `/truce <a> <b>` row behaves as specified.
- [ ] An over-cap draft triggers exactly one shorten call; a still-over draft is shown with its length, never cut.
- [ ] Nothing is injected or stored before approval.
- [ ] An invalid Lead-proposal answer is a failure shown to the user, not a guess.

- **Route:** strong · effort high — a multi-step interactive flow with open UX choices in the skill, and model output from untrusted skill text crossing into stored Bridges (trust boundary)
