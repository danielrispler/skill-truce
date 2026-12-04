# truce

When two Claude Code skills that disagree are active in the same session, one of them can quietly win. truce notices the first time two skills are active together, and asks a background model call whether their instructions contradict. If they do, you get a one-line notice. Run `/truce` to approve a short Bridge (which skill leads, how each contradiction resolves, one example), and truce injects it whenever that pair is active again. It never edits either skill's files.

## Install

```
/plugin marketplace add danielrispler/skill-truce
/plugin install truce@skill-truce
```

## Requirements

- macOS, Linux or Windows. On Windows, Git for Windows (Claude Code runs hooks in Git Bash).
- Python 3.9 or newer on the `PATH` that Claude Code hooks see: `python3` on macOS and Linux; `python3`, `python` or `py -3` on Windows. Standard library only.
- The `claude` CLI on that `PATH`. truce makes its model calls through it.

## Cost and privacy

- Each new pair of skills gets one background `claude -p` call on your default model (at most two at once). Proposing a Lead, drafting and editing a Bridge with `/truce` make a few more, only when you run it. These use your own Claude account, like any `claude -p` call.
- Those calls send the two skills' `SKILL.md` text and nothing else. truce itself makes no network requests.
- An approved Bridge adds about 360 tokens of context when its pair is active.
- Setting `CI` turns off the background check.

## Commands

- `/truce`: list pairs waiting for a decision, and Bridges that went stale because a skill changed.
- `/truce <a> <b>`: draft a Bridge for a pair, confirm which skill leads, and approve it for all repos or only this one (a Repo Bridge, kept in `.claude/truce/` and committed with the repo; it wins over the global one there).
- `/truce edit <a> <b> <words>`: change an approved Bridge.
- `/truce allow <a> <b>`: mark a pair as needing no Bridge.
- `/truce help`: list these commands.

## Limitations

- Only skills in Claude Code's documented locations are seen: managed, personal (`$CLAUDE_CONFIG_DIR/skills` or `~/.claude/skills`), project `.claude/skills`, and enabled plugins. Nested and `--add-dir` skill folders, and git submodules' own skill folders, aren't. A worktree with no `.claude/skills` of its own uses the main checkout's, as Claude Code does.
- A Bridge goes stale when either skill's `SKILL.md` changes and isn't injected until you approve it again. A Repo Bridge records the approver's skill versions, so a teammate on another version of a personal skill sees it as stale.
- A Skill call that is denied after truce sees it (a permission rule, another hook) still counts as loaded for that session.
- A Bridge is a note in context, not enforcement. In our benchmark it raised compliance on clashing skills, but a hand-merged skill file still scored slightly higher. See the [results](https://github.com/danielrispler/skill-truce/blob/main/bench/truce/results.md).

## Uninstall

```
claude plugin uninstall truce@skill-truce
```

This deletes your approved Bridges (not Repo Bridges, which live in their repos) along with the plugin's data folder. Add `--keep-data` to keep them.

## More

- [Benchmark results](https://github.com/danielrispler/skill-truce/blob/main/bench/truce/results.md)
- [Spec](https://github.com/danielrispler/skill-truce/blob/main/docs/truce/SPEC.md) and [ADRs](https://github.com/danielrispler/skill-truce/tree/main/docs/truce/adr)
- License: MIT
