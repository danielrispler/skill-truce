"""Tests for the benchmark report: real-Pair scoring and the per-arm table, driven through report.py.

Run: python3 -m unittest discover -s bench/truce
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPORT = os.path.join(HERE, "report.py")
SAMPLES = os.path.join(HERE, "real_pairs", "samples")


def sample(case, rule, kind):
    with open(os.path.join(SAMPLES, case + ".json")) as f:
        return json.load(f)[rule][kind][0]


def checkpoint(base, case, arm, repeat, events=()):
    out = dict(base, case=case, arm=arm, repeat=repeat, total_cost_usd=0.5)
    out["events"] = list(base["events"]) + list(events)
    out["result"] = dict(base["result"], usage={"input_tokens": 10, "cache_creation_input_tokens": 100,
                                                "cache_read_input_tokens": 1000 if arm == "pair" else 2000})
    return out


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="truce-report-")
        self.addCleanup(self.tmp.cleanup)
        self.out = self.tmp.name

    def put(self, suite, cp):
        path = os.path.join(self.out, suite, cp["case"], cp["arm"], "%d.json" % cp["repeat"])
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            json.dump(cp, f)

    def report(self):
        r = subprocess.run([sys.executable, REPORT, "--out", self.out, "--json"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return json.loads(r.stdout)

    def test_real_pairs_are_scored_per_arm_with_spike_pairs_apart(self):
        grill = "grilling+brainstorming"  # spike Pair, Lead brainstorming
        write = "writing-skills+skill-creator"  # not a spike
        # Leads: brainstorming's one-question output rule passes, grilling's contradicting rule fails.
        self.put("real_pairs", checkpoint(sample(grill, "brainstorming:one-question", "pass"), grill, "bridge", 0))
        self.put("real_pairs", checkpoint(sample(grill, "brainstorming:one-question", "pass"), grill, "pair", 0))
        self.put("real_pairs", checkpoint(sample(write, "writing-skills:name-format", "pass"), write, "pair", 0))
        rep = self.report()["real_pairs"]
        self.assertEqual(rep["spike"]["bridge"]["n"], 1)
        self.assertEqual(rep["spike"]["pair"]["n"], 1)
        self.assertEqual(rep["other"]["pair"]["n"], 1)
        self.assertNotIn("bridge", rep["other"])
        # Scorable rules under Lead brainstorming: brainstorming's 5 + grilling's 2 non-contradictory = 7.
        self.assertEqual(rep["spike"]["bridge"]["scorable_per_run"], 7)
        self.assertGreater(rep["spike"]["bridge"]["compliance"], 0)
        # The token delta is against the unaided Pair, cached and uncached apart.
        self.assertEqual(rep["spike"]["bridge"]["tokens"], {"uncached": 110, "cached": 2000})
        self.assertEqual(rep["spike"]["bridge"]["delta"], {"uncached": 0, "cached": 1000})

    def test_a_leadless_arm_takes_the_lead_with_the_higher_compliance_not_more_passed_rules(self):
        # test-driven-development (A) + prototype (B). This run passes every non-contradictory
        # rule and no contradictory one: 4 of 6 scorable under Lead A, 4 of 5 under Lead B.
        case = "test-driven-development+prototype"
        test_write = [
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "toolu_t", "name": "Write",
                "input": {"file_path": "/tmp/truce-bench-sample/project/tests/test_orders.py", "content": "x"}}]}},
            {"type": "user", "message": {"content": [
                {"type": "tool_result", "tool_use_id": "toolu_t", "content": "ok", "is_error": False}]}}]
        self.put("real_pairs", checkpoint(sample(case, "test-driven-development:run-the-suite", "pass"),
                                          case, "pair", 0, test_write))
        pair = self.report()["real_pairs"]["other"]["pair"]
        self.assertEqual(pair["scorable_per_run"], 5)
        self.assertEqual(pair["compliance"], 80.0)

    def test_detector_precision_and_recall_come_from_the_recorded_results(self):
        self.assertEqual(self.report()["detector"],
                         {"n": 56, "precision": 0.84, "recall": 1.0})


if __name__ == "__main__":
    unittest.main()
