# Release

How a truce release is cut.

## Tag pattern

`vX.Y.Z` (for example `v0.1.4`).

## Who notices

People who install the plugin: the `/truce` commands, Nudges and injected Bridges, hook behaviour, and the plugin's README.

## Level rule

- Patch: fixes.
- Minor: new user-facing features.
- Major: reserved until 1.0.

## Bump

Edit `"version"` in `plugins/truce/.claude-plugin/plugin.json`, the only file that holds the version.

## Changelog

None in the repo. Release notes go in the GitHub release.

## User-facing docs to check

`README.md`, `plugins/truce/README.md`, and `plugins/truce/skills/truce/SKILL.md` (the `help` list).

## Check command

`python3 -m unittest discover -s plugins/truce/tests`

## Branch

`release/vX.Y.Z`, merged through a PR with `/ship-it`.

## Publish (the user runs it)

```sh
git tag vX.Y.Z && git push origin vX.Y.Z
gh release create vX.Y.Z --title "truce X.Y.Z" --notes-file <notes>
```

## After the publish

Nothing: users get the new version from the marketplace on their next plugin update.
