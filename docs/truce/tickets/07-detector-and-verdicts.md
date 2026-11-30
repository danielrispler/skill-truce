# 07: Detector and Verdicts

**What to build:** when a Pair is `unseen` at a load, truce starts the Detector as a detached background process and stores its Verdict. This ticket owns truce's **one guarded model-call path**, which every later prompt (Lead proposal, drafting, shortening, editing, the Detector evaluation) must reuse rather than call `claude` itself:
- an isolated call: prompt on stdin, the spec's flags, run from an empty temp folder, `CLAUDECODE` removed, `TRUCE_INTERNAL=1`, a 120 s timeout, a configurable `claude` command (tests use a stub), a missing command reported as a failure;
- an answer checker that decodes the JSON object from the first `{` and validates it against a given schema; anything that fails is a failure, not an answer;
- stripping control and escape characters from any model text shown to the user.

The Detector wraps that path detached. Also: the 0.6 rule, at most 2 Detectors at once (extra Pairs skipped silently), the expiring per-Pair in-flight lock, writing only while still `unseen` with the hashes the Detector saw, the `CI` skip, and one error-log line per failure.

**Blocked by:** 03, 06

**Status:** ready-for-agent

- [ ] A stubbed CLASH ≥ 0.6 stores `clash`; CLASH < 0.6 or NO_CLASH stores `no-clash`.
- [ ] A stub that fails, hangs past the timeout, or prints JSON with a bad verdict or confidence stores nothing and writes one error-log line; braces inside a valid reason parse fine.
- [ ] With 2 Detectors running, a third Pair starts nothing and stays `unseen`.
- [ ] A Verdict arriving after the Pair was bridged or allowed is discarded.
- [ ] Under `CI` no Detector starts.
- [ ] The hook returns without waiting for the Detector (per ticket 03's method).
- [ ] The guarded call and answer checker are usable synchronously by other state commands.

- **Route:** strong · effort high — the only path that sends untrusted skill text to a model (trust boundary), detached processes, slots and the in-flight lock (concurrency), and the write-only-while-unseen rule (persistence)
