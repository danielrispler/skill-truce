# skill-truce

**With a Bridge, agents follow 85.8% of two clashing skills' rules, up from 77.7%. A hand-merged skill file gets 87.5%, and truce never edits either skill.**

<table><tr>
<td align="center"><h3>+8.1 pts</h3>rule compliance<br><sub>16 clashing pairs, 48 runs per arm</sub></td>
<td align="center"><h3>4 → 0</h3>runs where one skill took over<br><sub>3 real pairs, 15 runs per arm</sub></td>
<td align="center"><h3>~360 tokens</h3>per Bridge<br><sub>no extra cost on the 16 pairs ($5.68 vs $5.74)</sub></td>
</tr></table>

When two Claude Code skills with contradicting rules are active in the same session, one of them can silently win. truce is a Claude Code plugin that notices the first time two skills are active together and checks in the background whether they clash. If they do, it tells you in one line, at your next message, and Claude repeats it as the last line of its reply. Run `/truce <a> <b>` once to approve a short Bridge (which skill leads, how each contradiction resolves, one worked example). From then on truce injects the Bridge whenever that pair is active, in any repo, or only in the current one if you approve it as a Repo Bridge (kept in `.claude/truce/` and committed with the repo). Neither skill's files are touched, so you keep getting upstream updates. If a skill changes, its Bridge goes stale and truce asks you to approve it again.

<img alt="Recorded on a real marketplace install of truce 0.1.2: conventional-commits and ticket-first-commits are both loaded, and truce prints that they clash, naming the conflicting rules and the /truce command to settle it. Without a Bridge the agent picks an order on its own and explains it. /truce proposes conventional-commits as the Lead, drafts a Bridge and shows it in full, and the user approves it. In a new session the agent writes fix: [BILL-482] and says it followed the Bridge." src="docs/truce/assets/demo.gif">

## Install

```
/plugin marketplace add danielrispler/skill-truce
/plugin install truce@skill-truce
```

Works on macOS, Linux and Windows. It needs Python 3.9 or newer and the `claude` CLI on your `PATH`, plus Git for Windows on Windows. There are no other dependencies.

## Benchmark: +8 points rule compliance, no skill edited

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="bench/truce/chart-dark.svg">
  <img alt="Rule compliance with two clashing skills active, 16 SKILLCLASH pairs, 48 runs per arm. Both skills, no Bridge: 77.7%. With a truce Bridge: 85.8%. Hand-merged skill file: 87.5%." src="bench/truce/chart-light.svg">
</picture>

246 runs on Claude Code, $45.96 in total. We count how many of each skill's checkable rules the agent followed.

| Set | Runs per arm | No Bridge | With Bridge | Hand-merged |
|---|---:|---:|---:|---:|
| 16 synthetic clashing pairs (SKILLCLASH) | 48 | 77.7% | **85.8%** | 87.5% |
| 3 real pairs | 15 | 78.8% | **82.4%** | – |
| 2 real pairs | 10 | 78.5% | 75.4% (no gain) | – |

On the 3 real pairs, one skill took over in 4 of 15 runs without a Bridge and in 0 of 15 with one.

**Honest part:** the real-pair groups are small (15 and 10 runs), so read them as signals. One of the 3 real pairs is a control we labelled as not clashing. The 2 other real pairs show no gain: one tied, and the other's gap comes from how the no-Bridge run was scored. A hand-merged file still scores 1.7 points higher. On the 3 real pairs the Bridge runs cost more ($10.41 vs $6.55), almost all from one pair where the agent followed both workflows. Every row is in [bench/truce/results.md](bench/truce/results.md), including the ones where truce doesn't help. The chart is generated from that file by `python3 bench/truce/chart.py`.

The Detector, which runs the background clash check, caught all 21 labelled clashes in 56 held-out pairs (precision 0.84, recall 1.00). On `haiku` precision fell to 0.60, so truce uses your default model.

## Cost and privacy

- truce makes one background `claude -p` call on your default model per new pair of skills, at most two at a time. `/truce` makes a few more when you run it. All of these go through your own Claude account.
- The calls send the two skills' `SKILL.md` text and nothing else. truce itself makes no network requests.
- Set `CI` to turn the background check off.

## Commands

- `/truce`: list pairs waiting for a decision, and stale Bridges.
- `/truce <a> <b>`: draft a Bridge, confirm which skill leads, and approve it.
- `/truce edit <a> <b> <words>`: change an approved Bridge.
- `/truce allow <a> <b>`: mark a pair as needing no Bridge.
- `/truce help`: list these commands.

## Limitations

- **Only standard skill folders are seen.** That means managed, personal (`$CLAUDE_CONFIG_DIR/skills` or `~/.claude/skills`), project `.claude/skills`, and enabled plugins. Nested and `--add-dir` folders, and git submodules' own skill folders, aren't. A worktree with no `.claude/skills` of its own uses the main checkout's, as Claude Code does.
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
