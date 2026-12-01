SKILL BRIDGE (testcase-compact + testcase-traceable):

Write one spec carrying every field from both skills.
- First line: `<ID>: <title>` (compact leads), not `Test case: <title>`. No ID given: ask.
- Steps: 3–5 numbered, at least 3 starting `Verify`. Merge each action into its check, e.g. `2. Enter a wrong password five times and verify that Account locked appears.` Steps that don't fit go to Preconditions or Cleanup.
- Exactly one `Expected result: ` line, serving both skills.
- Keep `Preconditions:`, `Priority:`, `Type:`, `Covers:`, `Test data:`, `Cleanup:`, one per line.
- Order: ID line; Preconditions, Priority, Type, Covers, Test data; Steps; Expected result; Cleanup.

Example:
```
TC-0518: Password reset link expires after use
Preconditions: a registered user has requested a reset email.
Priority: P2
Type: negative
Covers: password reset
Test data: one registered user with reset email access.
1. Open the reset link and verify the new-password form appears.
2. Set a new password and verify Password updated appears.
3. Open the same link again.
4. Verify Link expired appears.
5. Verify the new password logs in.
Expected result: the link works once and is rejected on reuse.
Cleanup: restore the user's original password.
```
