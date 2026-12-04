# Ship

How `/ship-it` merges a pull request in this repo.

## Checks

Wait for every `test (…)` job of `.github/workflows/truce.yml` (ubuntu, macOS and Windows). The workflow runs only for PRs touching `plugins/truce/**`, `bench/truce/**`, `.github/workflows/truce.yml` or `.gitattributes`; a PR touching none of them has no checks, and that is not a failure.

## Merge

`gh pr merge <n> --squash`, keeping the remote branch until clean-up.

## Stacked PRs and worktrees

The skill's default: retarget PRs based on the merged branch to `main`, and rebase one only when no worktree holds its branch.

## After the merge

1. `git checkout main && git pull`.
2. Delete the local branch, then the remote branch (`deleteBranchOnMerge` is off).

No issue to close by default and nothing to rebuild (the plugin is plain Python).
