# Bridges cover Pairs only, never larger skill sets

A Bridge resolves exactly two skills. When three or more skills are active, truce injects the Bridge of every active Pair that has one. We rejected one Bridge per exact skill set: in our 3–4 skill spike the exact set rarely materialised (an N-way Bridge for three skills never fired because one skill didn't load), and covering every subset grows combinatorially (11 Bridges for four skills). Pairwise Bridges matched or beat N-way ones and apply as soon as any two skills are active.

## Consequences

- Stacked Bridges cost more tokens (about 2.3k for four skills in the spike); v1 has no total cap and the benchmark measures the overhead.
- With a Lead chosen per Pair, three Bridges can form a cycle (A leads B, B leads C, C leads A). The user approves each Bridge, so a cycle is visible rather than silent.
