# Held-out Detector set

The labelled Pairs the Detector's Precision and Recall are measured on (spec #32, ticket #27). The maintainer labels every Pair before the Detector is ever run on it.

- `dev_set.json`: the 30 Pairs the Detector prompt was tuned on. No held-out Pair shares a pair id with it.
- `heldout.json`: the candidate Pairs and their labels. Each `a`/`b` is a path, relative to this folder, to a pinned `SKILL.md`; `source` names where the pin's upstream, commit and license are recorded.

## Candidates

| `kind` | Pairs | What they are |
|---|---|---|
| `skillclash-job` | 16 | the two skills of each SKILLCLASH job |
| `skillclash-cross-job` | 8 | skill A of one SKILLCLASH job with skill B of the next, in job-id order |
| `real-benchmark-pair` | 3 | the real benchmark Pairs not in the dev set (grilling + brainstorming and tdd + diagnosing-bugs are in it) |
| `real-other` | 29 | every other Pair of the pinned real-pair skills not in the dev set |

## Labels

`label` is `clash`, `no_clash`, or `null` (left out of the set). Claude (`claude -p`, default model) and Gemini (`agy`) each labelled every Pair blind, before the Detector ever ran on it, using the Detector prompt's definition of a Clash; the maintainer approved the Pairs they agreed on and decided every Pair they disagreed on, plus `prototype+test-driven-development` (both said no Clash, though it is a benchmark Pair). `labelled_by` records which. The set needs at least 20 `clash`, among them the 16 `skillclash-job` Pairs and at least 4 real Pairs, and at least 20 `no_clash`. `labelled_on` is the date the labels were fixed.
