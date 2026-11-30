# 01: dsh accepts first-party plugins, with a marketplace opt-out

**What to build:** dsh can hold a first-party plugin in `plugins/` that is listed in the marketplace but not auto-enabled. The opt-out is a list of plugin names kept in the marketplace generator; every plugin not on it is enabled as today. The repo's sync test expects exactly that, the repo instructions say first-party plugins are allowed (no `REFERENCE.md` needed), and the root glossary's **Plugin** entry says the same. No truce code yet; the list starts with `truce`, which has no folder until ticket 06, so the generator skips opt-out names without a folder.

**Blocked by:** None (can start immediately).

**Status:** ready-for-agent

- [ ] Running the generator leaves every current plugin listed and enabled, byte-identical to today's output.
- [ ] A plugin on the opt-out list is listed in the marketplace but absent from `enabledPlugins`.
- [ ] The sync test passes, and fails if an opted-out plugin appears in `enabledPlugins` or an enabled plugin is missing.
- [ ] `CLAUDE.md` Plugins section and the root `CONTEXT.md` **Plugin** entry describe vendored and first-party plugins and the opt-out.

- **Route:** cheap · effort medium — the ticket settles the opt-out's form; one script plus the existing sync test and two doc edits, no risk area
