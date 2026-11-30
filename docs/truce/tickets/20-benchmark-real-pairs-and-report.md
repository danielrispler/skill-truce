# 20: Benchmark: real pairs and report

**What to build:** the 5 real Pairs from the spec, pinned from public upstreams with URL, commit and license and one attribution file, each with 1 prompt, deterministic checks (tool-call order, file existence, output regex) and hand-tagged contradictory rules; blind Bridges generated with a Lead fixed beforehand. Runs the full matrix (about 246 calls) and writes the report: every metric per arm with `n`, the 2 spike Pairs apart from the other 3, Detector P/R from ticket 19.

**Blocked by:** 08, 13, 17, 19.

**Status:** ready-for-agent

- [ ] Every metric in the spec's Metrics list appears per arm with `n`.
- [ ] Spike Pairs are reported separately.
- [ ] Nobody who saw the scoring rules wrote or edited a Bridge (the Bridges are recorded before the checks).

- **Route:** strong · effort high — hand-tagging contradictory rules and writing checks are open judgment calls whose validity no test checks
