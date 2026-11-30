# 15: Re-injection after compaction

**What to build:** on `SessionStart` with `source: compact`, truce re-checks every Pair active in the session and re-injects each Bridge that is still approved and not Stale. No Nudges here. If ticket 05 brought the fading-Bridge fallback back into scope, re-route this ticket before starting.

**Blocked by:** 05, 09

**Status:** ready-for-agent

- [ ] After compaction, a fresh bridged Pair's Bridge is injected again.
- [ ] A Stale or allowed Pair injects nothing and no Nudge is emitted.

- **Route:** cheap · effort medium — one hook on existing state, settled by the spec, tested at the spec's single seam
