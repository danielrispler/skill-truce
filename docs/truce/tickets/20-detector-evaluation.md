# 20: Detector evaluation

**What to build:** a benchmark command that runs the Detector through ticket 07's guarded call, same prompt and rule, on the labelled held-out set and reports Precision and Recall with `n`, plus each miss and false flag with its reason.

**Blocked by:** 07, 19

**Status:** ready-for-agent

- [ ] With a stubbed model, P/R are computed correctly on a small fixture set.
- [ ] A real run reports P/R with `n` and the list of errors.

- **Route:** medium · effort medium — settled by the spec and reuses ticket 07's call, but a new benchmark command (cheap rule 4)
