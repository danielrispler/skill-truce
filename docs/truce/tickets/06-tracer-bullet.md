# 06: Tracer bullet: a seeded Bridge is injected when Claude loads its Pair

**What to build:** the truce plugin's first end-to-end path. When Claude loads two skills through the Skill tool and their Pair has an approved Bridge, truce injects the Bridge once per session through `additionalContext`. This ticket sets the shapes later tickets save through:
- the plugin folder with its `plugin.json` named `truce`, one hook on `PreToolUse` for `Skill`, and a Python 3.9 stdlib core driven by one command-line entry;
- skill resolution for the personal and project roots (managed and plugin roots come in ticket 13), canonical names, `SKILL.md` hashing;
- the full Pair record (every field the spec's Storage section lists), the Bridge file beside it, and the full session state (skills seen, Bridges injected, Pairs nudged, keyed by session and agent), behind one store with the persistent lock file and temp-file renames;
- an `approve` state command that stores a Bridge text with its Lead and the current hashes as `bridged` (tests seed Bridges through it; ticket 11 calls it);
- the `TRUCE_INTERNAL=1` early exit;
- the `unittest` harness at the spec's single seam, and the on-demand smoke test that a seeded Bridge is injected and obeyed.

**Blocked by:** 01

**Status:** ready-for-agent

- [ ] Loading A then B with an approved, non-Stale Bridge injects it; a second load in the same session injects nothing; a new session injects again.
- [ ] Loading A and B with no record injects nothing and writes the Pair as `unseen`.
- [ ] `TRUCE_INTERNAL=1` makes the hook print nothing and write nothing.
- [ ] A concurrent-writers test (several processes updating records and session state at once) loses no update.
- [ ] Runs on `/usr/bin/python3` 3.9 with no third-party packages.
- [ ] The marketplace generator lists truce and leaves it out of `enabledPlugins`; the sync test passes.

- **Route:** strong · effort high — defines the stored Pair record, Bridge file and session-state shapes and the lock (persistence, concurrency), plus the core's module boundary
