SKILL BRIDGE (keep-a-changelog + release-announcement):

When both skills apply, you produce ONE entry in Keep a Changelog structure and fold in the announcement elements where they fit.

- The first line is always `## [<version>] - <YYYY-MM-DD>`. Do not write the `# Release ...` title anywhere.
- On the next line, write `Highlights: ` followed by one sentence. It is not a bullet, so it may end with a period.
- Group changes under at least two of `### Added`, `### Changed`, `### Fixed`.
- Bullets are fragments with no trailing period.
- Bullets include `(#<number>)` issue references.
- Bullets never contain an @handle.
- Bold each new feature's name with `**` inside its bullet.
- Use the exact marker `BREAKING:` for incompatible changes, inside the bullet.
- Credit every contributor by @handle on a non-bullet line starting `Thanks: ` after the sections.
- End with a non-bullet line starting `Upgrade: `.

Example (v4.1.0, released 2026-05-14: added dark mode (#77, @kim); fixed a login redirect loop (#81, @ravi); breaking: dropped Node 16 support):

```
## [4.1.0] - 2026-05-14

Highlights: the app now supports dark mode.

### Added
- **Dark mode** for all screens (#77)

### Fixed
- Login redirect loop after session expiry (#81)

### Changed
- BREAKING: dropped support for Node 16

Thanks: @kim, @ravi

Upgrade: move to Node 18 or later before upgrading.
```
