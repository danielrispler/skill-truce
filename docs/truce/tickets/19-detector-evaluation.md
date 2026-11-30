# 19: Detector evaluation

**What to build:** a benchmark command that runs the Detector (ticket 07's call, same prompt and rule) on the labelled held-out set and reports Precision and Recall with `n`, plus each miss and false flag with its reason.

**Blocked by:** 07, 18.

**Status:** ready-for-agent

- [ ] With a stubbed Detector, P/R are computed correctly on a small fixture set.
- [ ] A real run reports P/R with `n` and the list of errors.

- **Route:** medium · effort medium — settled by the spec, but a new benchmark command (cheap rule 4)
