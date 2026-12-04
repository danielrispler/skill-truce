# Repo Bridges override the global record; truce never reads CLAUDE.md

Two repos can use the same Pair under different rules (one wants Conventional Commits, the other doesn't), and a Bridge that applies in every repo can't express that. So a Bridge can also be approved for one repo: it is kept in the repo at `.claude/truce/pairs/` (committed by default, so the team shares it) and, while the session started in that repo, it wins over the Pair's global record in every state, including an Allow or a Clash. Only Bridges move into the repo: a Verdict depends on nothing but the two skill texts, so Verdicts, Allows, session state, the lock and the error log stay in the plugin's data directory, and a repo is never written to except for the Repo Bridge files the user approves. A Stale Repo Bridge stays Stale: it never falls back to the Global Bridge, which would quietly inject rules the repo chose to replace.

truce never reads `CLAUDE.md` to detect or draft. Drafting is blind to the session by design (only the two `SKILL.md` files and the Lead), which is what the benchmark measures; hashing `CLAUDE.md` into a Bridge would make it go Stale whenever that busy file changes; every Detector call would pay its tokens; and the live session already has it in context. Repo-specific rules go into a Repo Bridge through `/truce edit`.

## Consequences

- A Repo Bridge records the approver's skill hashes, so a teammate on another version of a personal skill sees it as Stale. Plugin skills at the same version hash the same.
- A cloned repo can inject a Repo Bridge into the sessions of anyone with truce installed: the same trust its project skills and `CLAUDE.md` already have. A Repo Bridge path that resolves outside the repo (a symlink to `~/.ssh`, say) is never read or written, so a repo can't pull other local files into context.
- There is no repo-level Allow: a repo can replace a Global Bridge with other text, but not silence it.
- Outside a git repo there is no Repo Bridge, so its location is always predictable.
