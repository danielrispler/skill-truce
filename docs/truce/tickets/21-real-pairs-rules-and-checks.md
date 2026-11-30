# 21: Real pairs: pin skills, tag contradictory rules, write checks

**What to build:** the 5 real Pairs from the spec as benchmark data: each skill pinned from its public upstream with URL, commit and license, plus one attribution file; 1 prompt per Pair; each skill's rules listed, the contradictory ones tagged, and a deterministic check per rule (tool-call order, file existence, output regex); a Lead fixed per Pair and recorded before any Bridge is generated.

**Blocked by:** 17

**Status:** ready-for-agent

- [ ] Every rule has a check, and every check passes and fails on a recorded sample output written for it.
- [ ] Each tag of a rule as contradictory cites the rule in the other skill it contradicts.
- [ ] Licenses and commits are recorded for every pinned skill.

- **Route:** strong · effort high — tagging contradictory rules and writing checks are open judgment calls that no test can validate
