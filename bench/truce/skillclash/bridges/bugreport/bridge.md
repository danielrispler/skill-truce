SKILL BRIDGE (bug-triage-form + bug-dev-handoff):

Write one report with every field from both skills. Resolve overlaps:
- First line: `## Bug: <summary>`, then `Title: <same summary>` so triage can sort.
- Error: quote it in backticks once, as the final line `Error text: `<exact error>``. No other code formatting anywhere; in the body, describe the error in plain words.
- One `Expected: ` and one `Actual: ` line count for both skills.
- All other fields as plain `Key: value` lines: Severity, Environment, Reproducibility, Reported by, Regression, Steps, Workaround. Use `Workaround: none` if none exists, `Regression: unknown` if unknown.
- If the reporter or version is missing, ask before writing.

Example (reset link expires instantly, app 5.2.0, Safari 17, macOS 14, error "TokenExpiredError: jwt expired", reporter Ana Ruiz):
```
## Bug: Password reset link reports expired immediately
Title: Password reset link reports expired immediately
Reported by: Ana Ruiz
Severity: S2
Environment: app 5.2.0, Safari 17, macOS 14
Reproducibility: always
Regression: unknown
Steps:
1. Request a password reset.
2. Open the emailed link right away.
Expected: the reset form opens.
Actual: an "expired link" page appears; the server logs a token expiry error.
Workaround: none
Error text: `TokenExpiredError: jwt expired`
```
