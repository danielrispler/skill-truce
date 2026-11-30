# 07: Detector and Verdicts

**What to build:** when a Pair is `unseen` at a load, truce starts the Detector as a detached background process with the spec's isolation and the Detector prompt, and stores its Verdict. Covers: decoding and schema-checking the answer, the 0.6 rule, the 120 s timeout, at most 2 running at once (extra Pairs skipped silently), the expiring per-Pair in-flight lock, writing only while still `unseen` with the hashes the Detector saw, the `CI` skip, the error log for failures (including a missing `claude` command), and stripping control and escape characters from the reason. The `claude` command is configurable so tests use a stub.

**Blocked by:** 03, 06.

**Status:** ready-for-agent

- [ ] A stubbed CLASH ≥ 0.6 stores `clash`; CLASH < 0.6 or NO_CLASH stores `no-clash`.
- [ ] A stub that fails, hangs past the timeout, prints braces in the reason, or prints JSON with a bad verdict or confidence stores nothing and writes one error-log line (braces in a valid reason parse fine).
- [ ] With 2 Detectors running, a third Pair starts nothing and stays `unseen`.
- [ ] A Verdict arriving after the Pair was bridged or allowed is discarded.
- [ ] Under `CI` no Detector starts.
- [ ] The hook returns without waiting for the Detector (per ticket 03's method).

- **Route:** strong · effort high — detached processes, slots and the in-flight lock (concurrency), the write guard (persistence) and untrusted skill text into a model (trust boundary)
