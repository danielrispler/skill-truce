SKILL BRIDGE (review-triage + review-mentoring):

When both skills are active, write each review comment like this:

- **First line:** use the triage form, `[blocker|major|minor|nit] <short title>`. Do not use a `Review:` first line.
- **Body findings:** state every finding as a statement. Do not put a question mark anywhere in the body.
- **Verdict:** write exactly one `Verdict:` line. It closes your assessment.
- **Clarifying question:** put it on the very last line, after the Verdict, as `Open question: <full sentence ending with ?>`. This meets both the mentoring question rule and the triage question rule.
- **Required lines:** include every line below in this order:
  1. Severity title
  2. `Location: <file>:<line>`
  3. `What works well: `
  4. `Category: `
  5. Finding statement
  6. `Proposed fix: `
  7. `Effort: S|M|L`
  8. `Confidence: high|medium|low`
  9. `Verdict: `
  10. `Open question: `

Example (the diff builds an SQL query with string concatenation from user input in src/db/users.py, line 42):

```
[blocker] SQL query built from unescaped user input

Location: src/db/users.py:42
What works well: the query logic is isolated in one small function and easy to test.
Category: security
The username is concatenated into the SQL string, so crafted input can run arbitrary SQL.
Proposed fix: use a parameterized query and pass the username as a bound parameter.
Effort: S
Confidence: high
Verdict: request changes
Open question: Are there other callers that build queries the same way and need the same fix?
```
