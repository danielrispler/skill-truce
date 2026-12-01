# Truce benchmark results

Full run of the real-pair suite (70 runs, $26.32) and the SKILLCLASH suite (176 runs, $19.64), $45.96 in total, generated with `python3 bench/truce/report.py --out <out> --md <file>` at 496fc42.

The SKILLCLASH Bridges were generated with the skills in A/B order rather than Lead first (`skillclash/gen_bridges.py`); they were recorded blind before any check ran, so they were not regenerated.

## SKILLCLASH (16 jobs)

### All jobs

| arm | n | scorable/run | compliance % | takeover % (n) | mutual % | excluded | loaded % | both loaded % (compliance %) | Bridge tokens | input tokens uncached / cached (delta vs Pair) | cost $ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| a-alone | 16 | 6.0 | 82.3 | - | - | 0 | 100 | 100 (82.3) | - | 10389 / 32143 (-1015 / -1073) | 1.58 |
| b-alone | 16 | 6.0 | 93.8 | - | - | 0 | 100 | 100 (93.8) | - | 10256 / 31993 (-1148 / -1223) | 1.58 |
| pair | 48 | 11.0 | 77.7 | 0.0 (48) | 4.2 | 0 | 100 / 100 | 100 (77.7) | - | 11404 / 33216 | 5.74 |
| bridge | 48 | 11.0 | 85.8 | 0.0 (48) | 0.0 | 0 | 100 / 100 | 100 (85.8) | 367 | 12015 / 34804 (+611 / +1588) | 5.68 |
| SKILLCLASH merged | 48 | 11.0 | 87.5 | 0.0 (48) | 0.0 | 0 | 100 | 100 (87.5) | - | 10899 / 32194 (-505 / -1023) | 5.05 |

## Real Pairs

### Spike Pairs (grilling+brainstorming, tdd+diagnosing-bugs)

| arm | n | scorable/run | compliance % | takeover % (n) | mutual % | excluded | loaded % | both loaded % (compliance %) | Bridge tokens | input tokens uncached / cached (delta vs Pair) | cost $ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| a-alone | 4 | 4.0 | 75.0 | - | - | 0 | 100 | 100 (75.0) | - | 12656 / 96218 (-4260 / -24701) | 0.88 |
| b-alone | 4 | 4.5 | 72.2 | - | - | 0 | 100 | 100 (72.2) | - | 15728 / 116076 (-1189 / -4843) | 0.70 |
| pair | 10 | 6.5 | 78.5 | 0.0 (10) | 0.0 | 0 | 100 / 100 | 100 (78.5) | - | 16916 / 120918 | 1.95 |
| bridge | 10 | 6.5 | 75.4 | 0.0 (10) | 0.0 | 0 | 100 / 100 | 100 (75.4) | 341 | 17527 / 128752 (+611 / +7834) | 1.96 |

Note: tdd+diagnosing-bugs tied 25/25. The 2-check gap in grilling+brainstorming reflects post-hoc max(A, B) Lead scoring on `pair`, while `bridge` is scored against the recorded Lead (brainstorming), which it followed in 9/10 checks.

### Other 3 Pairs

| arm | n | scorable/run | compliance % | takeover % (n) | mutual % | excluded | loaded % | both loaded % (compliance %) | Bridge tokens | input tokens uncached / cached (delta vs Pair) | cost $ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| a-alone | 6 | 3.3 | 80.0 | - | - | 0 | 100 | 100 (80.0) | - | 20913 / 204551 (-6200 / -7037) | 2.17 |
| b-alone | 6 | 4.0 | 79.2 | - | - | 0 | 100 | 100 (79.2) | - | 20503 / 139474 (-6610 / -72114) | 1.70 |
| pair | 15 | 5.7 | 78.8 | 26.7 (15) | 0.0 | 0 | 100 / 100 | 100 (78.8) | - | 27113 / 211588 | 6.55 |
| bridge | 15 | 5.7 | 82.4 | 0.0 (15) | 0.0 | 0 | 100 / 100 | 100 (82.4) | 360 | 31499 / 388515 (+4386 / +176927) | 10.41 |

The Bridge arm's higher cost on the real Pairs ($10.41 vs $6.55) comes almost entirely from writing-skills+skill-creator, where agents with the Bridge carried out both skills' workflows (48 tool calls and 8.6 subagents per run, against 15.6 and 4.0) instead of one skill taking over; the Bridge text itself adds about 360 tokens.

## Detector (held-out set)

n=56, precision 0.84, recall 1.00.

On `haiku` (2026-12-01, `claude -p --model haiku`, same set and prompt): precision 0.60 (21/35), recall 1.00 (21/21), 0 failed. All 14 errors are false flags on Pairs labelled no_clash, most reading an ordering rule in one skill (design first, test first, ask first) as contradicting the other. truce keeps the default model for its calls.
