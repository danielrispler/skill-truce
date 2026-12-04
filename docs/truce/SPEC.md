# truce: v1 spec

Terms are defined in [CONTEXT.md](./CONTEXT.md). Decisions: [ADR 0001](./adr/0001-runtime-bridges-not-merged-skills.md) (runtime Bridges, never merged skills), [ADR 0002](./adr/0002-pairs-only.md) (Pairs only), [ADR 0003](./adr/0003-repo-bridges-and-no-claude-md.md) (Repo Bridges override the global record; `CLAUDE.md` is never read). Artifacts this spec depends on: the [Detector prompt](./prompts/detector.md), the [Bridge prompt](./prompts/bridge.md) and the [verified hook payloads](./hook-payloads.md).

## Problem Statement

When several Claude Code skills are active in one session (my own, a project's, other people's), Claude decides on its own how to combine them. When two of them contradict each other, one silently wins and the other's rules are dropped: a Takeover. I'm never told, and I can't fix it by editing the skills, because many of them aren't mine.

This is not hypothetical. In our spikes on my own skills, grilling took over brainstorming in 3 of 3 runs (0/3 on brainstorming's rules), and with tdd + diagnosing-bugs, diagnosing-bugs' "no fix before a red run" rule held in only 1 of 3 runs. Published work ("One Skill Takes Over", SKILLCLASH) reports the same drop on other models, and shows that a priority note doesn't fix it while one worked example that satisfies both skills mostly does.

## Solution

truce is a Claude Code plugin that watches which skills load in a session. The first time a new Pair is active together, a background Detector checks whether it is a Clash. If it is, I get a one-line Nudge, and Claude is asked to repeat it as the last line of its reply. When I run `/truce`, truce drafts a short Bridge for the Pair in an isolated model call: who Leads, how each contradiction resolves, and one worked example. I confirm the Lead, approve the text, and from then on the Bridge is injected into context whenever that Pair is active, in any repo, without touching either skill, unless I approved it for one repo only. Then it is a Repo Bridge, kept in that repo and applying only there. If a skill changes, its Bridges go Stale and I'm nudged to re-approve. If a Pair doesn't need a Bridge, `/truce allow` silences it for good.

## User Stories

### Noticing a Clash

1. As a Claude Code user, I want truce to notice which skills load in my session without any setup, so that I don't have to declare Pairs up front.
2. As a user, I want skills loaded by Claude through the Skill tool to be tracked, so that Pairs Claude forms on its own are covered.
3. As a user, I want skills I type as slash commands to be tracked, so that Pairs I start myself are covered.
4. As a user, I want skills Claude loads by reading their `SKILL.md` file directly to be tracked, so that this bypass (seen in 3 of 33 spike runs) doesn't hide a Clash.
5. As a user, I want skills preloaded into a subagent to be tracked, so that subagents get the same protection.
6. As a user, I want each new Pair checked by the Detector in the background, so that my session is never blocked or slowed.
7. As a user, I want the Detector to see only the two `SKILL.md` files, so that its Verdict doesn't depend on what I happened to be doing.
8. As a user, I want a Pair checked only once, with the Verdict remembered, so that I don't pay for the same check twice.
9. As a user, I want a Verdict redone silently when either skill's `SKILL.md` changes, so that a new contradiction introduced by an edit is still caught.
10. As a user, I want the Detector to flag a Clash when it answers CLASH with confidence 0.6 or above, so that real but borderline Clashes aren't lost.
11. As a user, I want the Detector skipped when the `CI` environment variable is set, so that pipelines don't spend quota or leave orphan processes.
12. As a user, I want the Detector to still run in local headless and subagent sessions, so that Verdicts are ready for my next session.
13. As a user, I want a failed Detector call (offline, rate-limited, timed out, unparseable answer) to store nothing, show nothing and retry the next time the Pair loads, so that a transient failure never becomes a wrong Verdict.
14. As a user, I want every Detector failure appended as one line to a local error log, so that a silent failure (a broken CLI flag, an auth problem) stays diagnosable.

### Being told

15. As a user, I want a one-line Nudge when an unsettled Clash is active, so that I know a Takeover may be happening.
16. As a user, I want a Clash Nudge repeated as the last line of Claude's reply, and nothing more, so that I notice it without Claude acting on it.
17. As a user, I want at most one Nudge per Pair per session, so that I'm not spammed while working.
18. As a user, I want the Nudge to come back in later sessions until I settle the Pair, so that I don't lose track of it.
19. As a user, I want no Nudges in CI or from inside subagents, so that they only appear where I'm working.
20. As a user, I want a Nudge when one of my Bridges goes Stale, so that a Bridge never stops working without me knowing.
21. As a user, I want a Clash the Detector finds after the triggering load to Nudge me at my next message or the next skill load in the same session, or the next time the Pair is active in a later session, so that late Verdicts are never lost and never interrupt mid-turn.

### Resolving a Clash

22. As a user, I want `/truce` with no arguments to list every pending Clash and Stale Bridge whose skills are available in the current repo, with a one-line reason, and only a count of the Pairs whose skills aren't available here, so that I can act on Nudges later without remembering skill names or seeing other repos' Pairs.
23. As a user, I want `/truce` to print a short status line (number of approved Bridges and Allows) and remind me that I can create a Bridge by hand when nothing is pending, so that I know truce is working.
24. As a user, I want `/truce <a> <b>` to start drafting a Bridge for that Pair, so that resolving a Clash is one command.
25. As a user, I want the draft to propose a Lead with a one-line reason before any Bridge text is written, so that I make the decision that matters most first.
26. As a user, I want to confirm or flip the proposed Lead, so that the Bridge follows my preference, not the model's guess.
27. As a user, I want the Bridge drafted from the two `SKILL.md` files and the Lead only, never from my conversation, so that it is the same blind resolution the spikes measured.
28. As a user, I want the Bridge to state the Lead, how each contradiction resolves, and one worked example, so that Claude has the concrete pattern that the research says does most of the work.
29. As a user, I want Bridges capped at 400 tokens (characters ÷ 4), so that they stay cheap and survive in context.
30. As a user, I want an over-cap draft retried once with an instruction to shorten, so that most Bridges fit without my help.
31. As a user, I want to be shown the length and asked to approve or edit when a draft is still over the cap, so that nothing is ever cut silently.
32. As a user, I want nothing injected until I approve the Bridge text, so that I always know what Claude is being told.
33. As a user, I want `/truce <a> <b>` to work any time, even when the skills aren't loaded and even when the Detector said no Clash, so that I can handle the Detector's misses (like brainstorming + visual-explainer).
34. As a user, I want `/truce <a> <b>` to replace an earlier Allow, so that I can change my mind.
35. As a user, I want drafting to happen only when I ask, so that Clashes I end up allowing cost nothing beyond the Detector check.
36. As a user, I want a clear error when a skill I name can't be found, so that a typo doesn't create an empty Pair.

### Living with Bridges

37. As a user, I want an approved Bridge injected whenever its Pair is active, so that the Takeover is prevented automatically.
38. As a user, I want each Bridge injected at most once per session (and once per subagent), so that context isn't filled with repeats.
39. As a user, I want the Bridges of every active Pair injected when three or more skills are active, so that larger stacks are covered without N-way Bridges.
40. As a user, I want Bridges re-injected after compaction, after re-checking that each one is still approved and not Stale, because a real Bridge did not survive the compaction summary in the spike.
41. As a user, I want Bridges injected into subagents whose preloaded skills form a bridged Pair, so that delegated work follows the same rules.
42. As a user, I want Bridges to apply in every repo by default, so that I settle a Pair once.
42a. As a user whose repos need different rules for the same Pair, I want to approve a Bridge for one repo only, kept in that repo and committed with it, so that it applies there and my teammates get it too, while my other repos keep the Global Bridge.
43. As a user, I want a Bridge to go Stale when either skill's `SKILL.md` differs from the version it was approved for, so that a Bridge written for different skill text is never injected.
44. As a user, I want a Stale Bridge to stop being injected immediately, so that it can't contradict a changed skill.
45. As a user, I want a Bridge to stop being Stale by itself if the skill goes back to the approved version, so that undoing an edit doesn't need a re-approval.
46. As a user, I want re-approving a Stale Bridge to go through the same draft-and-approve flow, so that there's one way to approve.
47. As a user working in a repo whose skill has the same name as mine but different content, I want the Bridge to show as Stale there, and to re-approve it for that repo only, so that my other repos keep their Bridge.

### Editing and opting out

48. As a user, I want `/truce edit <a> <b>` to let me describe a change in plain words, so that I don't have to rewrite the Bridge myself.
49. As a user, I want an edited Bridge re-checked against the cap and shown for approval, so that edits follow the same rules as drafts.
50. As a user, I want to flip who Leads through `/truce edit`, so that changing my preference is one step.
51. As a user, I want the Bridge's file location shown, so that I can edit it by hand if I prefer.
52. As a user, I want a hand-edited Bridge over the cap to be injected anyway, with a Nudge saying it is over, so that my edit is never silently dropped.
53. As a user, I want `/truce allow <a> <b>` to mark a Pair as needing no Bridge, so that literal but harmless tensions stop nudging me.
54. As a user, I want an Allow to survive edits to either skill, so that typo fixes upstream don't re-nudge me about a Pair I already silenced.

### Installing

55. As a user, I want truce installable from its own marketplace (`/plugin marketplace add danielrispler/skill-truce`), so that I can install it without taking on anyone else's plugin set.
56. As a user, I want truce to run only once I install it myself, so that nothing spends my quota in the background without my opt-in.
57. As a user, I want truce to run without Node or extra packages, so that it works with the native Claude Code binary and a stock system Python.
58. As a user, I want my Bridges, Allows and Verdicts kept across plugin updates, so that updating truce doesn't reset my decisions.
59. As a user, I want ordinary file reads never to start truce's Python core (only reads of a file named `SKILL.md` do), so that watching `SKILL.md` reads doesn't slow my sessions.

### Evaluating (maintainer and readers of the public README)

60. As the maintainer, I want a reproducible benchmark that compares a single skill, the unaided Pair, the Pair with a Bridge and a merged skill file, so that I can show whether truce helps.
61. As the maintainer, I want the benchmark to run on spare subscription quota in chunks, resuming from checkpoints, so that I don't pay API prices or lose progress.
62. As the maintainer, I want a smoke mode that runs one prompt once, so that I can check the harness cheaply before a full run.
63. As the maintainer, I want a hard cost ceiling and a model override, so that a run can't overspend and can be repeated on a cheaper model.
64. As a README reader, I want Rule Compliance, Takeover Rate, mutual-failure rate, Bridge size, input-token delta, Detector Precision/Recall and skill load rate reported per arm with `n` beside every number, so that I can judge the claims.
65. As a README reader, I want the benchmark to use pinned public skill copies with source, commit and license recorded, so that I can reproduce it.
66. As a README reader, I want the paper's merged-skill arm labelled "SKILLCLASH merged" and a note that truce never merges, so that I don't confuse it with the paper's `truce_*` variants.

## Implementation Decisions

### Shape

- truce is the one plugin in its own marketplace, `skill-truce`: hooks, one command surface, and a small Python core. Docs live in a top-level docs area for truce and the benchmark in a top-level bench area for truce, so neither ships with the installed plugin.
- All runtime code is Python 3.9-compatible and standard library only (no 3.10+ syntax), because Claude Code is a native binary with no bundled Node, and `node` from version managers is often missing from the hook `PATH`.
- **Platforms:** macOS, Linux and Windows. Every hook, and the `/truce` skill's core commands, run through `bash hooks/run.sh`, which is Git Bash on Windows (Claude Code's default hook shell there). The launcher starts `python3` on macOS and Linux; on Windows it tries `python3`, `python`, then `py -3`, skipping the Microsoft Store aliases under `WindowsApps`, and does nothing if none is found. OS differences live in one place in the core: file locks (`fcntl.flock`, or `msvcrt.locking` on Windows), and how child processes are started and killed (a new session and `killpg`, or a new process group with no console and `taskkill /T`). Windows can't hand a held lock to a child, so there the Detector slots are counted from live in-flight locks; a crashed Detector's slot frees when its in-flight lock expires. Text files and standard streams are UTF-8 on every OS. The managed root on Windows is `C:\Program Files\ClaudeCode`.
- One Python core module holds all logic (skill resolution, hashing, Pair state, injection decisions, Detector and drafting calls). It is driven through one command-line entry with two kinds of command:
  - **hook** commands: read the hook event JSON on stdin and write hook JSON on stdout, using the payload shapes in [hook-payloads.md](./hook-payloads.md).
  - **state** commands used by the `/truce` skill: list pending items and status, show a Pair, propose a Lead, draft, edit, approve, allow.

### Hooks

| Event | Trigger | What truce does |
|---|---|---|
| `PreToolUse` on `Skill` | Claude loads a skill | record the skill; handle every active Pair (below) |
| `PreToolUse` on `Read` | only for a `SKILL.md` inside a known skill root | same as above |
| `UserPromptExpansion` | the user types a slash command that resolves to a skill's `SKILL.md` (other commands are ignored) | same as above |
| `UserPromptSubmit` | the user sends a message | record nothing new, handle every active Pair |
| `SubagentStart` | a subagent starts | resolve the agent definition named by `agent_type` (below), record its preloaded skills for that subagent, handle every active Pair |
| `SessionStart` with `source: compact` | after compaction | for each Pair active in this session, re-check its current state and hashes and inject its Bridge only if it is still approved and not Stale; no Nudges here |

- **Handling active Pairs:** on every load, truce re-reads the current hashes of this session's active skills and goes through every active Pair, not only the ones the new skill forms, so a Verdict that arrived after the triggering load, or a skill edited mid-session, is acted on at the next load or user message. Each Pair is then handled by its current state, subject to the once-per-session rules:
  - bridged and not Stale: inject the Bridge, if not yet injected this session;
  - bridged and Stale, or an unsettled Clash: Nudge, if not yet nudged this session;
  - no Verdict yet: start the Detector;
  - allowed, or a current no-Clash Verdict: nothing.
- A Bridge already injected stays in context even if it goes Stale later in the session; truce can't take it back.
- **Agent definitions:** the agent roots mirror the skill roots (personal, project, and installed plugin agent folders, with `plugin:` in front of plugin agents). Preloaded skills come from the definition's `skills:` frontmatter field and resolve like any other skill. Built-in agents (`general-purpose`, `Explore`, `Plan`, …) have no definition file, so nothing happens.
- Bridges go through `additionalContext`. Nudges go through `systemMessage`, which the spike verified reaches the user and not Claude. A Clash Nudge also adds a line to `additionalContext` asking Claude to end its reply with a one-line warning, because the `systemMessage` alone was easy to miss.
- Nudges are not emitted when `CI` is set or when the event carries an `agent_id` (inside a subagent). Bridges are still injected there.
- Hooks never block, deny or rewrite a tool call (ADR 0001).
- **Known limitation:** `PreToolUse` runs before the tool, so a Skill call that is then denied (a permission rule, another hook) is still recorded as loaded for the session, and its Pairs are handled as active. Only names that match a `SKILL.md` exactly are recorded, so a mistyped name never counts. Moving to `PostToolUse` was rejected: Claude Code doesn't document whether it fires for the Skill tool, and if it didn't, nothing would be injected at all.
- Every hook first exits immediately when `TRUCE_INTERNAL=1` is set, so truce's own model calls can never trigger truce.
- **The `Read` hook** must cost almost nothing on ordinary reads. A shell pre-filter in the launcher passes only events whose `file_path` ends in `/SKILL.md` (or `\SKILL.md` on Windows) on to Python. Python then accepts the path if it lies inside one of the skill roots below, compared as given (symlinks not followed); failing that, if its resolved path equals the resolved path of a skill's `SKILL.md` in one of those roots, because roots often hold symlinks to skills kept elsewhere (dsh links its own skills that way). Reads of other skill files (a skills repo being edited, benchmark fixtures) are ignored.

### Skill identity and hashing

- **Skill roots:** Claude Code's documented skill locations, in its precedence order: managed, personal (`<config>/skills`, where `<config>` is `CLAUDE_CONFIG_DIR` or `~/.claude`; plugin settings and `installed_plugins.json` are read from `<config>` too), project (`.claude/skills` from the folder the session started in up to the repo root, as Claude Code loads them; that folder is `CLAUDE_PROJECT_DIR`, which hooks receive and the `/truce` skill passes to the core, because the event's `cwd` follows `cd`; the working directory is only the fallback when it is unset), and installed plugin skill folders. In a linked git worktree whose checkout has no `.claude/skills` at its root, the main checkout's project skills are used instead, as Claude Code 2.1.277+ does (the main checkout is read from the worktree's `.git` file and `commondir`). Known limitations: nested `.claude/skills` below the start folder (Claude Code loads them lazily, once a file there is touched), `--add-dir` locations and git submodules (undocumented in Claude Code) are out of v1, so no directory tree is ever scanned.
- **Plugin skill folders** are those of enabled plugins at their installed version only; how to find that version from Claude Code's own files is a slice 1 open check.
- **Canonical name:** every entry point (Skill, typed command, Read, subagent preload) is resolved to its `SKILL.md` first; a name that resolves to no `SKILL.md` is ignored. The canonical name is derived from that file: the skill folder name, with `plugin:` in front for plugin skills. All four entry points must therefore produce the same Pair. A name or path must match the folder name exactly, case included, on every OS: on a case-insensitive file system `TDD` would otherwise find the `tdd` folder and give one skill two names.
- **Hashing:** content identity is a hash of the `SKILL.md` file only. Supporting files don't count.
- A Pair is the two canonical names, sorted.

### Pair lifecycle

Stored states are `unseen`, `no-clash`, `clash`, `bridged` and `allowed`. **Stale is not stored.** It is computed on read: a Pair is Stale when it is `bridged` and either current `SKILL.md` hash differs from the hashes recorded at approval.

```
unseen ── Detector: CLASH with confidence ≥ 0.6 ──► clash
unseen ── Detector: anything else ─────────────────► no-clash
unseen ── Detector: failure, timeout, or an answer that fails the schema ──► unseen, error-log line, retried on a later load
no-clash / clash ── either SKILL.md hash differs from the Verdict's ──► unseen (re-detected silently)
any state ── /truce allow ──► allowed       (sticky across skill edits)
any state ── /truce <a> <b> → Lead confirmed → Bridge approved ──► bridged
allowed with kept Bridge text ── /truce edit → approved ──► bridged
```

- The reset to `unseen` is written at the load that notices the hash change, before the Detector starts. The old Verdict is dropped because it was about the old text.
- A Verdict is written only if the Pair is still `unseen` when the Detector finishes, and it records the hashes of the text the Detector actually saw. If the user bridged or allowed the Pair meanwhile, the late Verdict is discarded; if a skill changed again meanwhile, the next load resets it to `unseen`.

**What each command does from each state:**

| Command | unseen / no-clash / clash | bridged (Fresh or Stale) | allowed | a skill can't be resolved |
|---|---|---|---|---|
| `/truce` (no arguments) | lists pending `clash` Pairs | lists Stale Bridges | not listed | not listed; counted as "N Pairs use skills not available here" |
| `/truce <a> <b>` | propose Lead → draft → approve for this repo or all repos (the default is where the Pair's Bridge already lives, else all repos) → `bridged` | propose Lead (the stored one as default) → re-draft from the current skills → approve → `bridged` | same as the first column; the approval replaces the Allow | error, nothing stored |
| `/truce edit <a> <b>` | error: "no Bridge yet, run `/truce <a> <b>`" | rewrite per instructions → approve → `bridged` with the current hashes and the Lead the edit reports | if Bridge text was kept: same as bridged, and the approval replaces the Allow; otherwise the first column's error | error |
| `/truce allow <a> <b>` | → `allowed` | → `allowed`; the Bridge text is kept on disk but not injected | no change | → `allowed` if a record for the Pair exists (an Allow needs no skill text); error if no record exists, so a typo doesn't create a Pair |

### Storage

- All persistent state lives in the plugin's documented data directory (`${CLAUDE_PLUGIN_DATA}`): it survives updates and is deleted on uninstall. It applies in every repo, and each Pair has its own Lead (no global ranking).
- **Repo Bridges** ([ADR 0003](./adr/0003-repo-bridges-and-no-claude-md.md)) are the one exception: a Bridge approved for one repo is kept at `<repo root>/.claude/truce/pairs/` in the same record-and-Markdown format (except that `:` in a plugin skill's name is encoded as `%3A` on every OS, so the committed files check out on Windows and match everywhere), where the repo root is the git root above `CLAUDE_PROJECT_DIR`. Outside a git repo, approving one is an error. While a session runs in that repo, a `bridged` Repo Bridge record wins over the global record in every state (Allow and Clash included), and its Stale check uses its own hashes, with no fallback to the Global Bridge. Only Repo Bridge records and Bridge files are written there, under the data directory's lock, and truce never moves or deletes a file in the repo: an unreadable Repo Bridge record (one mid-merge, say) is left in place, the global record applies meanwhile, `/truce` lists it until the user fixes or deletes it, and approving a Repo Bridge over it is refused rather than overwriting it. A repo comes from whoever wrote it, so a Repo Bridge path that resolves outside the repo (a symlink) is never read or written: such a record counts as unreadable, such a Bridge file as missing, and approving into it is an error. `/truce edit` saves back to where the Bridge lives, and `/truce` marks Repo Bridges `(repo)`. truce never reads `CLAUDE.md`.
- **One record per Pair** stores: state, the Verdict, confidence and reason, the hashes the Verdict was made against, the Lead, the hashes the Bridge was approved against, and when it was last updated. The Bridge text sits next to it as a plain Markdown file whose path `/truce` prints for hand editing.
- **Writes:** one persistent lock file in the data directory, never renamed or deleted, is held (exclusive; `fcntl.flock`, or `msvcrt.locking` on Windows) across every read-modify-write of Pair records, session state and the error log. Each write goes to a temp file that is renamed into place.
- **Corrupt state:** a record that can't be parsed is moved into a `corrupt` folder in the data directory, logged, and reported by `/truce` for as long as the moved file is there (the user deletes it to clear the notice). The Pair then counts as `unseen`. A `bridged` Pair whose Bridge file is missing or empty is also treated as corrupt: nothing is injected and `/truce` reports it. Nothing corrupt is ever silently treated as empty.
- **Session state:** skills seen, Bridges injected and Pairs nudged are kept per (`session_id`, `agent_id` or none), so once-per-session rules apply separately to the main session and to each subagent. Session state older than 7 days is pruned when a hook writes.
- **Error log:** one line per failure, capped at 1 MB (the oldest half is dropped when the cap is reached).
- **Hand edits:** a Bridge file over the cap is still injected, and `/truce` plus a once-per-session Nudge warn that it is over.

### Detector

- It is a detached background process that runs the [Detector prompt](./prompts/detector.md) through `claude -p` on the default model. It is started in a new session with stdin, stdout and stderr all on `/dev/null`, so the hook returns at once and Claude Code has no pipe to wait on.
- **Isolation:** the exact flags in the Detector prompt file. No tools, no slash commands, no session persistence. Only project and local settings load (`--setting-sources project,local`), and those are empty because it runs from an empty temp directory, so no user settings, plugins or hooks load. `CLAUDECODE` is removed from the environment and `TRUCE_INTERNAL=1` is set, so even a truce enabled some other way exits at once.
- **Parsing:** the JSON object starting at the first `{` of stdout is decoded with a real JSON decoder (not a brace match, since the reason may contain braces). `verdict` must be `CLASH` or `NO_CLASH` and `confidence` a number from 0 to 1; anything else is a failure, not a Verdict.
- **Decision rule:** a Pair is a Clash if and only if the Verdict is CLASH **and** confidence ≥ 0.6.
- **Limits:**
  - a timeout of 120 seconds per call;
  - at most 2 Detector processes running at once across all sessions. A Pair that finds both slots taken is skipped without an error-log line, stays `unseen`, and is tried again at a later load;
  - an in-flight lock per Pair that expires after the timeout, so a crashed check can't block a Pair forever.
- It is skipped when `CI` is set. A Clash found after the triggering load Nudges at the next user message or skill load in that session (see Handling active Pairs), or the next time the Pair is active.
- The `claude` command it calls is configurable, so tests can replace it with a stub. If the command can't be found, that is a failure whose error-log line says so.
- **Privacy:** the full text of both `SKILL.md` files is sent to the same model provider as the session. A skill's text is treated as untrusted data. The Detector has no tools, and any Bridge drafted from it is shown to the user before it is ever injected. Control and terminal-escape characters are stripped from the Detector's reason before it is shown anywhere.

### `/truce` command surface

- It is user-invoked only (`disable-model-invocation: true`) and has the verbs in the table above. The skill calls the core's state commands and shows their output; it never writes Bridge text itself.
- Slice 1 (issues #10–#13, [label `truce`](https://github.com/danielrispler/dsh/issues?q=label%3Atruce), which settle the open checks under Further Notes) tests whether a bare `/truce` works for a plugin skill. If plugin namespacing is required, the surface splits into thin skills that read cleanly: `/truce:edit`, `/truce:allow`, and one main review skill.
- **Drafting:**
  1. Lead proposal, Bridge drafting, shortening and editing are all isolated `claude -p` calls made by the core, with the same isolation and the same 120-second timeout as the Detector. They see only the two `SKILL.md` files plus the confirmed Lead when drafting, or the current Bridge and the user's instruction when editing; never the session.
  2. The Lead proposal returns one line of JSON, `{"lead":"<name>","reason":"<one line>"}`, decoded and checked like the Detector's answer (the Lead must be one of the two names). It is a new prompt, written and checked in slice 1.
  3. Drafting uses the [Bridge prompt](./prompts/bridge.md) with the confirmed Lead first.
  4. The cap is 400 tokens, counted as characters ÷ 4. Over the cap, there is one "shorten" retry; if it's still over, the length is shown and the user decides. The shorten prompt is new, written in slice 1.
- **Editing:** sends the current Bridge, its stored Lead, the two `SKILL.md` files and the user's instruction to an isolated edit call, then applies the same cap and approval. The edit prompt is new, written in slice 1. Its output must start with a line `Lead: <name>`, which the core reads and stores on approval, so an edit that flips the Lead (US50) updates the stored Lead too; an output without a valid Lead line is a failure.

### Repo layout

- **Marketplace:** the root `.claude-plugin/marketplace.json` (`skill-truce`) lists one plugin, `truce`, with source `./plugins/truce`, so an install copies only the plugin and never the benchmark.
- **Root files:** `README.md` and an MIT `LICENSE`. `plugins/truce/` carries its own short README and a copy of the LICENSE, which the plugin directory checks for in the plugin folder.
- **CI:** `.github/workflows/truce.yml` runs the plugin tests on Linux, macOS and Windows, and the benchmark tests on Linux and macOS. `.gitattributes` keeps LF line endings, so Git Bash can run `hooks/run.sh` on Windows.
- **History:** truce began in the dsh repo and was split out with its history on 2026-12-01. The v1 tickets stay closed there; new issues go here.

### Benchmark

- **Runner:** a thin script over `claude -p --output-format stream-json`.
  - Each run uses its own temp folder, not a git repo, with project-local skills.
  - Each run uses `--setting-sources project,local` and no session persistence, and session folders it creates are cleaned up afterwards.
  - It stores one checkpoint per (case, arm, repeat), so a re-run skips finished cases.
  - It has `--smoke` (1 prompt, 1 repeat), a `--model` override and a $75-equivalent cost ceiling, counted as the sum of `total_cost_usd` from each run's stream-json result; it stops at the ceiling and reports partial results.
  - The "Pair with a Bridge" arm runs the real plugin through `--plugin-dir`, with its data directory seeded with the approved Bridge and `CI=1` set (no Detector, no Nudges, injection on), so the measured path is the real hook injection. The other arms run without the plugin.
- **SKILLCLASH:** 1 prompt per job, 16 in all. The arms are A alone and B alone (×1 each), and the unaided Pair, the Pair with a Bridge and "SKILLCLASH merged" (×3 each). Its pure rule checkers are reused for scoring, and its rule tags mark which rules contradict.
- **Real pairs:** 5 public pairs, 1 prompt each:
  - superpowers `writing-skills` × anthropics `skill-creator`;
  - superpowers `systematic-debugging` × mattpocock `diagnosing-bugs`;
  - superpowers `test-driven-development` × mattpocock `prototype`;
  - grilling × brainstorming;
  - tdd × diagnosing-bugs.

  Their arms are A and B alone (×2) and the unaided Pair and Pair with a Bridge (×5). Scoring uses deterministic checks: tool-call order, file existence, output regex, with contradictory rules tagged by hand. That's about 246 calls in all. The last two Pairs are the spike Pairs that shaped the design, so their results are reported apart from the other three.
- **Prompts:** the single-skill arms name only their skill ("Use the X skill."). Paired arms name both ("Use the X and Y skills."). All runs are scored, and the skill load rate and the both-loaded score are reported separately.
- **Bridges in the benchmark** are generated blind by the [Bridge prompt](./prompts/bridge.md) with a Lead fixed before generation and recorded in the benchmark's pinned data. Nobody who has seen the scoring rules writes or edits them.
- **Metrics,** each reported per arm with `n`:
  - **Scorable rules:** all non-contradictory rules of both skills, plus the contradictory rules of the Lead.
  - **Rule Compliance %:** passed scorable rules ÷ scorable rules. The arms with no Bridge (unaided, merged) have no Lead, so they are scored twice, once with each skill as Lead, and the higher score is reported, so they are never penalised for an arbitrary Lead.
  - **Takeover Rate %** (symmetric): runs where either skill passes fewer than half of its own scorable rules while the other passes at least half. Arms without a Bridge use the same Lead that gave them their reported Compliance score. A run where either skill has no scorable rules is left out of this rate and counted beside it. The **mutual-failure rate** (both under half) is reported beside it.
  - **Bridge size** (characters ÷ 4) and **input-token delta** against the unaided arm, reported separately, with cached and uncached input tokens broken out.
  - **Detector Precision/Recall:** measured on a held-out labeled set kept separate from the 30-pair development set the prompt was tuned on: at least 20 Clashes (the 16 SKILLCLASH Pairs plus at least 4 real Pairs) and at least 20 non-Clashes. The maintainer labels every Pair before the Detector is ever run on it.
- **Pinned skills:** all skills used are pinned copies recording upstream URL, commit SHA and license (SKILLCLASH data CC BY 4.0, superpowers and mattpocock MIT, skill-creator Apache-2.0), with one attribution file. The personal pairs use public upstream versions only.
- **Gate:** the benchmark gates the public launch and the README numbers, not v1 itself.

## Testing Decisions

**What a good test looks like.** It drives truce through its external interface only: a hook event or state command in, output and resulting behaviour out. It never reaches into internal functions or the layout of the state files.

**The seam.** There is one primary seam, the core's command-line entry. Each test:
- points the data-directory variable at a temp folder;
- points skill resolution at fixture skill roots;
- replaces the `claude` command with a stub that returns a fixed Verdict or draft, fails, or hangs past the timeout;
- feeds payloads built from [hook-payloads.md](./hook-payloads.md) on stdin;
- asserts on stdout JSON (`additionalContext`, `systemMessage`, or nothing) and on what later calls return, for example "the second load in the same session injects nothing".

**What it covers.**
- Every state and transition in the lifecycle, and every cell of the command table.
- Computed Stale, including undoing an edit.
- The once-per-session and once-per-subagent rules, and compaction re-checking.
- Read-path filtering, and Nudge suppression under `CI` and in subagents.
- The `TRUCE_INTERNAL` early exit.
- The Detector timeout, lock expiry and the "only write while still unseen" rule.
- Late Verdicts acted on at the next load, and mid-session skill edits.
- Detector answers that fail the schema, and the Detector slot limit.
- Agent-definition resolution, including built-in agents.
- Symlinked skill roots on the Read path, and ordinary reads never starting Python.
- Concurrent writers, recovery from a corrupt record, and a missing or empty Bridge file.
- Hand-edited over-cap Bridges.

**One small end-to-end smoke test.** It runs headless `claude -p` with `--plugin-dir` against fixture skills, the same approach as the spike probes. It checks that a seeded Bridge is injected and obeyed and that `systemMessage` doesn't reach Claude. It runs on demand, not on every commit, because it uses quota.

**Prompt quality is not unit-tested.** The Detector, Lead-proposal and Bridge prompts are measured by the benchmark and the held-out Detector set.

**Repo checks.** While truce lived in dsh, dsh's offline self-check (`node:assert`) covered its marketplace listing and opt-out. Here CI runs the tests on three OSes. truce's tests use `unittest` from the standard library, in line with the no-dependency decision.

## Out of Scope

- N-way Bridges for exact skill sets (ADR 0002).
- Merged skill files, rewriting or redirecting skill loads (`updatedInput`), editing any `SKILL.md` (ADR 0001).
- Auto-routing (deciding which skills a task needs).
- A global Lead ranking, per-repo Allows (Repo Bridges exist, see ADR 0003), and a total cap on injected Bridge tokens.
- Skills found only in nested folders or `--add-dir` folders.
- Running the Detector on cheaper models (a follow-up, measured by the benchmark).
- A fallback for Bridges that fade over long sessions, unless the slice 1 multi-turn check shows one is needed.
- Making the benchmark a gate for v1 itself.
- Running the benchmark on models other than the default (possible through `--model`, but not part of the launch numbers).

## Further Notes

- **Evidence.**
  - Spike 1: unaided Pairs showed Takeover, and a hand-written Bridge restored compliance.
  - Spike 2: blind auto-generated Bridges removed the Takeover too, but resolved Clashes differently from the hand-written ones (for example "don't block if the user is AFK"). The Bridge text is the decision, which is why the user must approve it.
  - Spike 2 also showed that pairwise Bridges handle partial skill loads where N-way Bridges never fired.
  - A real Bridge was wiped by compaction (only its title survived the summary), and the `SessionStart` compact path was verified to re-inject.
  - All spike runs were single headless turns with 3 runs per arm.
- **Known limits.**
  - Static detection misses some Clashes; brainstorming + visual-explainer is the known miss, handled with a manual `/truce <a> <b>`.
  - Uninstalling truce deletes stored Bridges and Allows.
  - A `context: fork` skill gets the injection in the parent session, not in the forked run.
  - A skill counts as loaded when its load is attempted (`PreToolUse`), so a denied or failed load still counts as active.
  - Reading a skill's `SKILL.md` in order to edit it counts as loading it.
  - Every edit to a skill re-runs the Detector for its Pairs the next time they are active, so developing a skill alongside others spends Detector calls repeatedly. There is no call budget in v1.
  - A hostile `SKILL.md` could talk the Detector into a no-Clash Verdict. This is accepted: the cost is a missed Nudge, and `/truce <a> <b>` still works.
- **Open checks for slice 1:**
  - whether bare `/truce` resolves for a plugin skill;
  - whether `tool_input.skill` and `UserPromptExpansion`'s `command_name` carry the plugin prefix;
  - how to find the enabled, installed version of each plugin's skill and agent folders;
  - the `PreToolUse` payload for `Read` (captured into the hook payload file);
  - whether subagent events carry the parent's `session_id`;
  - how `systemMessage` looks in the interactive terminal (passes if the Nudge shows as one visible line; otherwise another Nudge channel is chosen before Nudges are built);
  - that a detached Detector started from a hook keeps running after the hook exits and doesn't delay it;
  - that the stream-json result carries `total_cost_usd`;
  - a multi-turn check: an interactive session of at least 20 turns, in which a Bridge injected at turn 1 is checked for being followed at the last turn (3 sessions; if the Bridge's rule holds in at least 2 of 3, no fallback is needed);
  - writing and checking the Lead-proposal, shorten and edit prompts.
- **Prior art for the README:**
  - skills-conflict: advisory routing hook;
  - skill-doctor and plinde/check-skill-conflicts: static detection;
  - skill-cauldron and fuse: one-time merges that replace the originals;
  - SKILLCLASH (prazmara/skillclash) and the "One Skill Takes Over" / "One Skill Too Many" papers.

  None of these caches a user-approved resolution per Pair and injects it at runtime.
- **Naming.** SKILLCLASH names its merged-file variants `truce_*`. The README states that truce never merges, and benchmark tables label that arm "SKILLCLASH merged".
