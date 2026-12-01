# skill-truce

**Never edits your skills, and gets within 2 points of a hand-merged skill file (85.8% vs 87.5%).**

When two Claude Code skills with contradicting rules are active in the same session, one of them can silently win. truce is a Claude Code plugin that notices the first time two skills are active together and checks in the background whether they clash. If they do, it tells you in one line. Run `/truce <a> <b>` once to approve a short Bridge (which skill leads, how each contradiction resolves, one worked example). From then on truce injects the Bridge whenever that pair is active, in any repo. Neither skill's files are touched, so you keep getting upstream updates. If a skill changes, its Bridge goes stale and truce asks you to approve it again.

<!-- demo GIF goes here, recorded from a real marketplace install (Wave 1 gate) -->

## Install

```
/plugin marketplace add danielrispler/skill-truce
/plugin install truce@skill-truce
```

Works on macOS, Linux and Windows. It needs Python 3.9 or newer and the `claude` CLI on your `PATH`, plus Git for Windows on Windows. There are no other dependencies.

## Benchmark

246 runs, measuring how often the agent followed each skill's checkable rules. Full tables, method and per-pair notes are in [bench/truce/results.md](bench/truce/results.md).

| Set | Runs per arm | Both skills, no Bridge | With Bridge | Hand-merged skill |
|---|---|---|---|---|
| 16 synthetic clashing pairs (SKILLCLASH) | 48 | 77.7% | 85.8% | 87.5% |
| 3 real pairs, compliance | 15 | 78.8% | 82.4% | – |
| 3 real pairs, runs where one skill took over | 15 | 4 of 15 (26.7%) | 0 of 15 | – |
| 2 real pairs, compliance | 10 | 78.5% | 75.4% (no gain) | – |

What to keep in mind:

- **The real-pair groups are small.** n=15 and n=10 runs. Read "26.7% → 0" as a signal, not a rate.
- **One of the 3 real pairs is a control.** It was labelled as not clashing, by us and by both labelling models, but it sits in the group where takeovers dropped to 0.
- **The 2 other real pairs show no gain.** One tied exactly. The other's 2-point gap comes from how the run without a Bridge was scored; see the note in results.md.
- **A hand-merged skill file still scores a little higher than a Bridge.** truce's case is that you never fork or merge anyone's skill.
- **Bridges can cost more.** On the 3 real pairs, runs with the Bridge cost $10.41 against $6.55. Almost all of that is one pair, where the agent followed both skills' workflows instead of letting one take over. The Bridge text itself adds about 360 tokens.
- **The Detector** (the background clash check) scored precision 0.84 and recall 1.00 on 56 held-out labelled pairs. It caught all 21 labelled clashes, and about 1 in 6 of its flags is a false alarm that you dismiss with `/truce allow`. On `haiku` precision fell to 0.60, so truce uses your default model.

## Cost and privacy

- truce makes one background `claude -p` call on your default model per new pair of skills, at most two at a time. `/truce` makes a few more when you run it. All of these go through your own Claude account.
- The calls send the two skills' `SKILL.md` text and nothing else. truce itself makes no network requests.
- Set `CI` to turn the background check off.

## Commands

- `/truce`: list pairs waiting for a decision, and stale Bridges.
- `/truce <a> <b>`: draft a Bridge, confirm which skill leads, and approve it.
- `/truce edit <a> <b> <words>`: change an approved Bridge.
- `/truce allow <a> <b>`: mark a pair as needing no Bridge.

## Limitations

- **Only standard skill folders are seen.** That means managed, personal (`$CLAUDE_CONFIG_DIR/skills` or `~/.claude/skills`), project `.claude/skills`, and enabled plugins. Nested and `--add-dir` folders aren't.
- **A Bridge is a note in context, not enforcement.**

## Uninstall

```
claude plugin uninstall truce@skill-truce
```

This deletes your approved Bridges. Add `--keep-data` to keep them.

## Repo layout

- `plugins/truce/`: the plugin
- `bench/truce/`: the benchmark and its fixtures, with third-party skills vendored under their own licenses (see `bench/truce/real_pairs/ATTRIBUTION.md`)
- `docs/truce/`: [spec](docs/truce/SPEC.md), [ADRs](docs/truce/adr/), prompts

## License

MIT
