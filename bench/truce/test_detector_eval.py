"""Tests for the Detector evaluation command, driven through its command line with a stub model.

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
EVAL = os.path.join(HERE, "detector_eval.py")

# The stub answers CLASH when the prompt holds MARK-CLASH, fails when it holds MARK-FAIL, else NO_CLASH.
STUB = """#!/bin/sh
p=$(cat)
case "$p" in
  *MARK-FAIL*) echo boom >&2; exit 1 ;;
  *MARK-CLASH*) echo '{"verdict":"CLASH","confidence":0.9,"reason":"they conflict on ordering"}' ;;
  *) echo '{"verdict":"NO_CLASH","confidence":0.1,"reason":"unrelated topics"}' ;;
esac
"""

# name: (label, skill text of a, skill text of b)
PAIRS = {
    "tp1": ("clash", "MARK-CLASH", "x"), "tp2": ("clash", "x", "MARK-CLASH"), "tp3": ("clash", "MARK-CLASH", "y"),
    "fn1": ("clash", "x", "y"),
    "fp1": ("no_clash", "MARK-CLASH", "x"), "fp2": ("no_clash", "x", "MARK-CLASH"),
    "tn1": ("no_clash", "x", "y"), "tn2": ("no_clash", "y", "z"),
    "skipped": (None, "MARK-CLASH", "x"),
    "broken": ("clash", "MARK-FAIL", "x"),
}


class DetectorEvalTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="truce-eval-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        stub = os.path.join(self.tmp, "stub.sh")
        with open(stub, "w") as f:
            f.write(STUB)
        os.chmod(stub, 0o755)
        self.stub = stub
        pairs = []
        for name, (label, ta, tb) in PAIRS.items():
            for side, text in (("a", ta), ("b", tb)):
                with open(os.path.join(self.tmp, "%s-%s.md" % (name, side)), "w") as f:
                    f.write(text)
            pairs.append({"pair": name + "+other", "a": name + "-a.md", "b": name + "-b.md", "label": label})
        self.set = os.path.join(self.tmp, "set.json")
        with open(self.set, "w") as f:
            json.dump({"pairs": pairs}, f)

    def run_eval(self, *args):
        env = dict(os.environ, TRUCE_CLAUDE=self.stub)
        return subprocess.run([sys.executable, EVAL, self.set] + list(args), capture_output=True, text=True, env=env)

    def test_precision_and_recall_with_n(self):
        r = self.run_eval()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Precision 0.60 (3/5)", r.stdout)
        self.assertIn("Recall 0.75 (3/4)", r.stdout)
        self.assertIn("n=8", r.stdout)

    def test_lists_each_miss_and_false_flag_with_reason(self):
        out = self.run_eval().stdout
        self.assertIn("MISS fn1+other: labelled clash, Detector said no-clash (NO_CLASH 0.10): unrelated topics", out)
        self.assertIn("FALSE FLAG fp1+other: labelled no_clash, Detector said clash (CLASH 0.90): they conflict on ordering", out)
        self.assertIn("FALSE FLAG fp2+other", out)
        self.assertNotIn("tp1+other:", out)

    def test_failed_call_is_listed_and_left_out_of_the_counts(self):
        out = self.run_eval().stdout
        self.assertIn("FAILED broken+other", out)
        self.assertIn("1 failed", out)
        self.assertNotIn("skipped+other", out)


if __name__ == "__main__":
    unittest.main()
