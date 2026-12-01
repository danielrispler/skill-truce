SKILL BRIDGE (pr-structured + pr-release-ready):

When you write a PR description, combine both layouts as follows:

- **Title line:** Make the first line a level-1 heading, `# <title>`. Do not use `PR: <title>`; pr-structured wins here.
- **Length:** Keep the whole description at 120 words or fewer, headings and metadata lines included. Write terse bullets, not release-ready's long prose paragraph.
- **Metadata block:** Put each of these on its own line, directly after the title:
  - `Ticket: <ID>`, written once, since it satisfies both skills.
  - `Reviewers: @handle`
  - `Labels: a, b`, lowercase and separated by a comma and a space.
- **Required sections, in this order:**
  - `## Summary`
  - `## Testing`, with at least two `- [ ]` or `- [x]` items.
  - `## Risks`, with at least two `- ` bullets.
  - `## Rollback`, in one or two short sentences.
- **Missing inputs:** If reviewers, labels or the ticket are not given, ask for them rather than inventing them.

**Example**

Request: add CSV export to the reports page. Ticket RPT-88. Reviewer: @lee. Labels: frontend, reports.

```
# Add CSV export to the reports page

Ticket: RPT-88
Reviewers: @lee
Labels: frontend, reports

## Summary
Adds an "Export CSV" button that downloads the current report view.

## Testing
- [x] Unit tests for CSV serialization
- [ ] Manual export check on staging

## Risks
- Very large reports may slow the browser during export.
- Special characters could break CSV parsing in older spreadsheet tools.

## Rollback
Revert this PR; no data or schema changes are involved.
```
