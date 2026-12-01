SKILL BRIDGE (tdd + diagnosing-bugs):

diagnosing-bugs leads (phases, order); tdd governs kept tests.

- Phase 1 loop: build/run at once, no seam agreement. Diagnostic only: throwaway harnesses, mocks, internal calls OK; delete in Phase 6.
- Seam: propose it with the Phase 3 hypotheses, plus one line: catches/misses. User away? Continue at the seam diagnosing-bugs deems correct; mark "seam unconfirmed" in summary.
- Phase 5: one test, public interface, red before green. Expected value from the user's exact symptom or a known-good literal, never recomputed like the code. No internal mocks or side-channel asserts.
- No correct seam: document it; no shallow test.
- Fix minimally; defer refactors and seam/architecture changes to review.
- Redact secrets in fixtures and outputs. Read GLOSSARY.md once; use its terms in test names.

Example (cart double-applies discount):
1. Loop: `node scripts/repro-discount.js` → `FAIL total=80 expected=90` (red 5/5); minimise to cart, one coupon, second applyCoupon.
2. H1 applyCoupon not idempotent; H2 stale cache. Seam `Cart.checkout()`: catches repeat coupons, misses UI double-submits. "Confirm?"
3. Probe `[DEBUG-7c1e]` confirms H1.
4. Test "applying the same coupon twice discounts once" expects 90: red, fix, green, re-run loop.
5. Cleanup: grep `DEBUG-7c1e` probes, delete script, PR: "Cause: H1 (non-idempotent applyCoupon)".
