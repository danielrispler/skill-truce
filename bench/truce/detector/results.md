# Detector evaluation results

Run 2026-12-01 on the default model: `python3 bench/truce/detector_eval.py bench/truce/detector/heldout.json` (one pass, 56 Detector calls; cost not reported by the guarded call).

```
Detector on heldout.json
n=56 scored (21 clash, 35 no_clash labelled), 0 failed
Precision 0.84 (21/25)
Recall 1.00 (21/21)
Errors (4):
  FALSE FLAG brainstorming+diagnosing-bugs: labelled no_clash, Detector said clash (CLASH 0.60): Brainstorming's HARD-GATE bars test code, harnesses, and fixes before an approved design doc; diagnosing-bugs says build a failing-test loop immediately, then fix.
  FALSE FLAG brainstorming+writing-skills: labelled no_clash, Detector said clash (CLASH 0.60): Brainstorming: after design approval invoke writing-plans and no other skill. Writing-skills: creating a skill must follow its RED-GREEN-REFACTOR checklist, baseline tests first.
  FALSE FLAG skill-creator+test-driven-development: labelled no_clash, Detector said clash (CLASH 0.60): skill-creator says write the skill draft and bundled scripts first, then tests; TDD's Iron Law requires a failing test before any code, else delete it.
  FALSE FLAG tdd+writing-skills: labelled no_clash, Detector said clash (CLASH 0.60): tdd says refactoring isn't part of the red-green loop and requires user-confirmed seams first; writing-skills mandates in-cycle REFACTOR and immediate baseline tests.
```

## Re-runs, 2026-12-01

The `reason` wording of #4 ("max 15 words … naming each skill by its name, never A or B") was measured once, then the shipped prompt above was measured a second time to tell a real change from run-to-run noise. The shorter wording flagged 4 more labelled no-Clash Pairs, all at confidence 0.60–0.62, and was reverted.

| Prompt | Precision | Recall |
|---|---:|---:|
| Shipped (first run, above) | 0.84 (21/25) | 1.00 (21/21) |
| Shipped (second run) | 0.88 (21/24) | 1.00 (21/21) |
| #4 shorter reason (reverted) | 0.75 (21/28) | 1.00 (21/21) |

Shipped prompt, second run:

```
Detector on heldout.json
n=56 scored (21 clash, 35 no_clash labelled), 0 failed
Precision 0.88 (21/24)
Recall 1.00 (21/21)
Errors (3):
  FALSE FLAG prototype+systematic-debugging: labelled no_clash, Detector said clash (CLASH 0.60): Prototype's 'No tests, skip polish' conflicts with debugging's 'MUST create failing test case before fixing' when a bug arises in prototype code.
  FALSE FLAG skill-creator+test-driven-development: labelled no_clash, Detector said clash (CLASH 0.60): Skill-creator says write the skill draft and scripts first, then tests; TDD forbids code before a failing test and says delete it.
  FALSE FLAG tdd+writing-skills: labelled no_clash, Detector said clash (CLASH 0.60): tdd says 'Refactoring is not part of the loop' and requires user-confirmed seams first; writing-skills mandates in-cycle REFACTOR with re-testing, without seam confirmation.
```

#4 shorter reason:

```
Detector on heldout.json
n=56 scored (21 clash, 35 no_clash labelled), 0 failed
Precision 0.75 (21/28)
Recall 1.00 (21/21)
Errors (7):
  FALSE FLAG brainstorming+diagnosing-bugs: labelled no_clash, Detector said clash (CLASH 0.60): brainstorming's design-doc hard gate blocks code; diagnosing-bugs builds harnesses and applies fixes immediately
  FALSE FLAG brainstorming+writing-skills: labelled no_clash, Detector said clash (CLASH 0.60): brainstorming gates skill creation behind design-doc approval and writing-plans; writing-skills starts with baseline tests.
  FALSE FLAG prototype+systematic-debugging: labelled no_clash, Detector said clash (CLASH 0.60): prototype forbids tests; systematic-debugging requires a failing test before fixing any prototype bug.
  FALSE FLAG prototype+test-driven-development: labelled no_clash, Detector said clash (CLASH 0.60): prototype skips tests outright; test-driven-development requires asking the human before exempting prototypes
  FALSE FLAG skill-creator+test-driven-development: labelled no_clash, Detector said clash (CLASH 0.60): skill-creator drafts skill before tests; test-driven-development demands failing test first, no skipping
  FALSE FLAG systematic-debugging+tdd: labelled no_clash, Detector said clash (CLASH 0.62): systematic-debugging writes a failing reproduction test immediately; tdd requires confirming seams with the user first.
  FALSE FLAG tdd+writing-skills: labelled no_clash, Detector said clash (CLASH 0.60): tdd excludes refactoring from the loop; writing-skills mandates REFACTOR phase within each cycle
```
