# 17: Benchmark runner and SKILLCLASH arms

**What to build:** a thin runner over `claude -p --output-format stream-json` in the benchmark area: per-run temp folders with project-local skills, `--setting-sources project,local`, no session persistence and cleanup of the session folders it creates, one checkpoint per (case, arm, repeat), `--smoke`, `--model`, and the $75-equivalent ceiling summed from `total_cost_usd` (per ticket 03). The Bridge arm runs truce via `--plugin-dir` with a seeded data folder and `CI=1`. Pins the SKILLCLASH data (16 jobs, 1 prompt each) with source, commit and license, reuses its rule checkers, and labels the merged arm "SKILLCLASH merged" with a note that truce never merges.

**Blocked by:** 03, 06.

**Status:** ready-for-agent

- [ ] `--smoke` runs one prompt once per arm and prints scored results.
- [ ] A re-run skips finished checkpoints.
- [ ] The run stops at the ceiling and reports partial results (tested with a stubbed `claude`).
- [ ] Scoring follows the spec's scorable-rules and Lead rules, tested on recorded outputs.

- **Route:** medium · effort high — a new module settled by the spec; checkpoint resume and the cost ceiling are edge cases only partly checkable offline
