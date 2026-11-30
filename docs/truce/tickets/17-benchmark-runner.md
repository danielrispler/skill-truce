# 17: Benchmark runner: checkpoints and cost ceiling

**What to build:** the thin benchmark runner over `claude -p --output-format stream-json`, in the benchmark area: per-run temp folders with project-local skills, `--setting-sources project,local`, no session persistence and cleanup of the session folders it creates, one checkpoint per (case, arm, repeat) so a re-run skips finished cases, `--smoke`, `--model`, and the $75-equivalent ceiling summed from `total_cost_usd` (per ticket 03), stopping with partial results. Cases and arms are plain data so tickets 18 and 21 only add data and scoring.

**Blocked by:** 03

**Status:** ready-for-agent

- [ ] With a stubbed `claude`, a run writes one checkpoint per (case, arm, repeat), and a re-run skips them.
- [ ] A killed run resumes without losing or duplicating a finished checkpoint.
- [ ] The run stops at the ceiling and reports partial results.
- [ ] Session folders the runs create are removed.

- **Route:** strong · effort high — defines the stored checkpoint shape and its resume rule (persistence), and stopping at the cost ceiling
