# 16: Corrupt state and housekeeping

**What to build:** truce never treats broken state as empty. An unparseable record is moved to the `corrupt` folder, logged, reported by `/truce` while the file is there, and the Pair counts as `unseen`. A bridged Pair with a missing or empty Bridge file injects nothing and is reported. The error log stays under 1 MB (oldest half dropped), and session state older than 7 days is pruned when a hook writes.

**Blocked by:** 10

**Status:** ready-for-agent

- [ ] A garbage record is moved aside and reported, and the Pair is re-detected.
- [ ] Deleting the moved file clears the notice.
- [ ] A missing or empty Bridge file is reported, not injected.
- [ ] The error log never exceeds 1 MB; old session state is pruned.

- **Route:** strong · effort high — changes the write rules for corrupt records, the error log and session-state pruning (persistence)
