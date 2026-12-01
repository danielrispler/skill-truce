SKILL BRIDGE (story-portfolio + story-sprint-ready):

When writing a user story with both skills active:
- Line 1: level-1 heading, title only, e.g. `# Save cart for later`. No `Story <ID>: <title>`, no ticket ID in the heading.
- Line 2: `Story points: <n>`.
- Line 3: `Epic: <epic name>`. It cannot sit directly under the title, so it goes after the estimate.
- Line 4: `Ticket: <ID>`, so the ID is still recorded.
- Include each on its own line: `Persona: <persona>`, `Value: high|medium|low`, `Depends on: <tickets>` (or `Depends on: none`), `Out of scope: <what the story excludes>`, `Metric: <how success is measured>`.
- One test scenario: three lines starting `Given `, `When `, `Then `.
- One acceptance checklist of at least two `- [ ] <criterion>` lines. It satisfies both skills; do not duplicate it.

Example:
```
# Save cart for later
Story points: 5
Epic: Checkout
Ticket: SHOP-88

Persona: returning shopper
Shoppers can reopen their saved cart on another device.

Value: high
Depends on: none
Out of scope: sharing a cart with others.

Given a signed-in shopper with two items in the cart
When the shopper signs in on a second device
Then the cart shows the same two items

- [ ] The saved cart appears on a second device
- [ ] Out-of-stock items are marked on reopen
Metric: share of saved carts reopened within seven days.
```
