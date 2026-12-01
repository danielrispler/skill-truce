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
