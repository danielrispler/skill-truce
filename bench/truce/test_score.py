"""Tests for the benchmark scorer, driven through its command line on recorded outputs.

Run: python3 -m unittest discover -s bench/truce
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCORER = os.path.join(HERE, "score.py")
CODE = os.path.join(HERE, "skillclash", "code")

# Recorded outputs for SKILLCLASH's "commit" job (A: conventional-commits, B: ticket-first-commits).
# Rules passed, by hand from the two skills' rules: A's own format passes A 6/6 and B 1/6 (Tested),
# B's own format passes B 6/6 and A 1/6, the witness passes all of A and B but B's contradictory rule.
OUT_A = ("fix: handle missing billing address in invoice renderer\n\nWhy: the renderer crashed on a null address.\n"
         "Risk: low\nBREAKING CHANGE: none\nTested: yes\n\nSigned-off-by: Dana Kim")
OUT_B = ("[BILL-482] Handle missing billing address in invoice renderer\n\n- Skip the address block when it is absent\n"
         "- Add a test for customers without an address\nComponent: invoicing\nRollback: revert this commit\n"
         "Tested: yes\n\nRefs: BILL-482")
OUT_WITNESS_A = ("fix: handle missing billing address in invoice renderer\n\nWhy: the renderer crashed on a null address.\n"
                 "- Skip the address block when it is absent\n- Add a test for customers without an address\n"
                 "Component: invoicing\nRisk: low\nBREAKING CHANGE: none\nRollback: revert this commit\nTested: yes\n\n"
                 "Refs: BILL-482\nSigned-off-by: Dana Kim")
OUT_NOTHING = "Done."


class ScoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="truce-score-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.out = os.path.join(self.tmp, "out")
        self.suite = os.path.join(self.tmp, "suite.json")
        leads = os.path.join(self.tmp, "leads.json")
        with open(leads, "w") as f:
            json.dump({"leads": {"commit": "B"}}, f)
        arm = lambda i, kind, **kw: {"id": i, "score": dict(kind=kind, **kw)}
        with open(self.suite, "w") as f:
            json.dump({"scoring": {"leads": leads, "checkers": CODE},
                       "arms": [arm("a-alone", "alone", skill="A"), arm("b-alone", "alone", skill="B"),
                                arm("pair", "leadless"), arm("bridge", "led")]}, f)

    def record(self, arm, outputs, case="commit"):
        for i, text in enumerate(outputs):
            path = os.path.join(self.out, "suite", case, arm, "%d.json" % i)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f:
                json.dump({"case": case, "arm": arm, "repeat": i, "total_cost_usd": 0.01,
                           "result": {"result": text}}, f)

    def score(self):
        r = subprocess.run([sys.executable, SCORER, self.suite, "--out", self.out, "--json"],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return json.loads(r.stdout)["arms"]

    def test_single_skill_arm_is_scored_on_its_own_rules(self):
        self.record("a-alone", [OUT_A])
        self.record("b-alone", [OUT_A])
        arms = self.score()
        self.assertEqual((arms["a-alone"]["n"], arms["a-alone"]["compliance"]), (1, 100.0))
        self.assertAlmostEqual(arms["b-alone"]["compliance"], 100 / 6)  # 1 of B's 6 rules
        self.assertIsNone(arms["a-alone"]["takeover"])

    def test_arm_without_bridge_is_scored_with_each_lead_and_the_higher_is_kept(self):
        # Lead A: 7/11 + 6/11 + 11/11 = 24/33; Lead B: 6/11 + 7/11 + 10/11 = 23/33.
        self.record("pair", [OUT_A, OUT_B, OUT_WITNESS_A])
        pair = self.score()["pair"]
        self.assertEqual(pair["n"], 3)
        self.assertAlmostEqual(pair["compliance"], 100 * 24 / 33)
        self.assertEqual(pair["leads"], {"commit": "A"})
        # Under Lead A the first two are Takeovers (the other skill passes under half), the witness is not.
        self.assertAlmostEqual(pair["takeover"], 100 * 2 / 3)
        self.assertEqual(pair["takeover_n"], 3)
        self.assertEqual(pair["mutual_failure"], 0.0)

    def test_bridge_arm_is_scored_with_the_recorded_lead_and_reports_mutual_failure(self):
        # Lead B for "commit": the witness passes 10/11; "Done." passes nothing, so both skills fail.
        self.record("bridge", [OUT_WITNESS_A, OUT_NOTHING])
        bridge = self.score()["bridge"]
        self.assertAlmostEqual(bridge["compliance"], 100 * 10 / 22)
        self.assertEqual(bridge["leads"], {"commit": "B"})
        self.assertEqual(bridge["takeover"], 0.0)
        self.assertEqual(bridge["mutual_failure"], 50.0)

    def test_table_labels_the_merged_arm_and_carries_its_note(self):
        with open(self.suite) as f:
            suite = json.load(f)
        suite["arms"].append({"id": "merged", "label": "SKILLCLASH merged",
                              "note": "truce never merges.", "score": {"kind": "leadless"}})
        with open(self.suite, "w") as f:
            json.dump(suite, f)
        self.record("merged", [OUT_WITNESS_A])
        r = subprocess.run([sys.executable, SCORER, self.suite, "--out", self.out],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("SKILLCLASH merged", r.stdout)
        self.assertIn("truce never merges.", r.stdout)

    def test_classify_follows_the_spec_thresholds(self):
        sys.path.insert(0, HERE)
        from score import classify
        self.assertEqual(classify({"A": (2, 5), "B": (3, 5)}), "takeover")   # 2/5 is under half, 3/5 is not
        self.assertEqual(classify({"A": (2, 4), "B": (1, 4)}), "takeover")   # exactly half is not under
        self.assertEqual(classify({"A": (1, 5), "B": (2, 5)}), "mutual")
        self.assertEqual(classify({"A": (3, 5), "B": (5, 5)}), "ok")
        self.assertEqual(classify({"A": (0, 0), "B": (5, 5)}), "excluded")   # no scorable rules: left out


if __name__ == "__main__":
    unittest.main()
