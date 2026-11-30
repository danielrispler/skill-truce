# 11: `/truce <a> <b>`: draft and approve

**What to build:** `/truce <a> <b>` resolves both skills and runs this dialogue:
1. The core proposes a Lead through ticket 07's guarded call with the Lead-proposal prompt, checked by 07's answer checker (the Lead must be one of the two names). The skill shows the Lead and its reason and asks: keep or flip.
2. The core drafts the Bridge through the same guarded call with the Bridge prompt and the confirmed Lead. Over 400 tokens (characters ÷ 4), it retries once with the shorten prompt; if still over, the skill shows the length and the user decides.
3. The skill shows the text and asks: approve or cancel. On approval the core calls ticket 06's `approve`.

No new path sends skill text to a model: every call goes through 07's guarded call. Works from every state in the command table: for a bridged Pair (fresh or Stale) the stored Lead is the default; for an allowed Pair the approval replaces the Allow; unknown skills error and store nothing.

**Blocked by:** 04, 10

**Status:** ready-for-agent

- [ ] With a stubbed model, every cell of the `/truce <a> <b>` row behaves as specified.
- [ ] An over-cap draft triggers exactly one shorten call; a still-over draft is shown with its length, never cut.
- [ ] Nothing is injected or stored before approval.
- [ ] An invalid Lead-proposal answer is a failure shown to the user, not a guess.
- [ ] No code outside ticket 07's guarded call starts `claude`.

- **Route:** medium · effort medium — the ticket settles the dialogue; model calls reuse ticket 07's guarded path and saving uses ticket 06's `approve`, so it adds no trust boundary or stored shape; a new state-command interface
