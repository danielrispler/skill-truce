# 18: Benchmark: SKILLCLASH arms and scoring

**What to build:** the SKILLCLASH part of the benchmark on ticket 17's runner: pinned SKILLCLASH data (16 jobs, 1 prompt each) with source, commit and license; arms A and B alone (×1) and unaided Pair, Pair with a Bridge, and "SKILLCLASH merged" (×3), the merged arm labelled with a note that truce never merges; the Bridge arm runs truce via `--plugin-dir` with a seeded data folder and `CI=1`; blind Bridges generated with a Lead fixed beforehand and recorded; scoring by SKILLCLASH's checkers and the spec's scorable-rules, Lead and Takeover rules.

**Blocked by:** 06, 17

**Status:** ready-for-agent

- [ ] `--smoke` runs one job once per arm and prints scored results.
- [ ] Scoring matches the spec's Metrics rules, tested on recorded outputs (including the no-Bridge arms scored with each Lead).
- [ ] The Bridge arm's injection comes from the plugin, not the prompt.

- **Route:** medium · effort medium — arms and metrics are settled by the spec and the checkers are reused; saves through ticket 17's checkpoints
