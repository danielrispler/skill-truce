SKILL BRIDGE (test-driven-development + prototype):
**Prototype phase (prototype wins)**
- Prototype code is TDD's throwaway exception: no tests, no red-green-refactor.
- User reachable: one-line confirm it's throwaway, plus the logic-vs-UI question. Unreachable: proceed, state the assumption atop the prototype.
- Follow all prototype rules; never let prototype code reach main.
**Fold-in phase (TDD applies fully)**
- Folding in the verdict is production work: full TDD, whole suite, failures reported by name.
- Prototype is the source for the decision, not code. Commit it to a throwaway branch, leave the issue pointer, then write fresh code from tests encoding the verdict. Never copy or adapt it into main.
- A case the prototype surfaced in the verdict becomes a named test.
**Example:** Can an order go `cancelled` → `pending`?
1. `orders/order-state.PROTOTYPE.html`, top line "PROTOTYPE – throwaway, logic branch"; free-play buttons, guided "cancel then retry" tab, state dump per click; no tests.
2. User verdict: no, retry = new order.
3. `git switch -c prototype/order-state`, commit, switch back. Issue: "Verdict: cancelled is terminal; retry = new order. Prototype: branch prototype/order-state."
4. RED on main: `test('cancelled order cannot return to pending')` fails (transition allowed).
5. GREEN: minimal guard.
6. `npm test`; report unrelated failures by name.
