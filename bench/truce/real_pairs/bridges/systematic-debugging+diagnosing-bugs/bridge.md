SKILL BRIDGE (systematic-debugging + diagnosing-bugs):

- **Order:** Loop leads: first build a tight red-capable loop; show the command and redacted output. Read errors/traces/diffs only to build it. No theory until red; then minimise. Pattern analysis after.
- **Can't reproduce:** Raise the rate (loop, stress, pin time/seeds). Still no loop: stop, list attempts, ask user for access/artifact/permission. Don't gather-and-guess.
- **Hypotheses:** 3–5 ranked, falsifiable; show user, don't block. Test one at a time, one variable per probe.
- **Instrumentation:** Each probe maps to a prediction; boundary logs only if they separate hypotheses. Tag `[DEBUG-xxxx]`; redact secrets as `<REDACTED>` incl. env/keychain/headers.
- **Fix:** Failing test first only at a correct seam; else document "no seam" and use the red loop as repro. One fix, nothing bundled.
- **Stop:** 3 failed fixes, or no-seam plus repeated failures → discuss architecture with user first.
- **Done:** Loop green; regression test passes (or absence documented); other tests pass; tags grepped out, harnesses deleted; commit names the confirmed hypothesis.

**Example (export 500):**
```
Loop: curl -H "Authorization: <REDACTED>" /export?id=42 → 500 (3/3)
Minimised: id=42 alone
H: 1) null owner 2) serializer TZ 3) stale cache
[DEBUG-7c1e] serializer: owner=null → H1
Seam test red → null guard → green; tags grepped
Commit: "Fix export 500: null owner (H1)"
```
