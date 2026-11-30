# 09: Stale Bridges and skill edits

**What to build:** truce reacts to skill edits. A `bridged` Pair whose current hashes differ from the approved ones is Stale: not injected, and Nudged once per session. Reverting the skill makes it fresh again with no re-approval. A `no-clash` or `clash` Pair whose hashes differ from its Verdict's is reset to `unseen` at that load, before the Detector starts. Mid-session edits are picked up because every load re-reads the hashes of the session's active skills.

**Blocked by:** 08.

**Status:** ready-for-agent

- [ ] Editing either skill of a bridged Pair stops injection and Nudges once; undoing the edit injects again with no Nudge.
- [ ] Editing a skill of a `clash` Pair resets it to `unseen` and starts the Detector.
- [ ] A skill edited mid-session is re-hashed at the next load.
- [ ] A skill with the same name but different content in another project shows the Bridge as Stale there.

- **Route:** medium · effort medium — computed Stale and one transition, both settled by the spec, through ticket 06's store with no new stored field
