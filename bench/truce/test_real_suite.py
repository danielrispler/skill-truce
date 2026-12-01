"""Tests for the real Pairs' runner suite, built from pairs.json and the recorded Bridges.

Run: python3 -m unittest discover -s bench/truce
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "real_pairs")
SUITE = os.path.join(DATA, "real_pairs.json")


def load():
    with open(SUITE) as f:
        return json.load(f)


class RealSuiteTest(unittest.TestCase):
    def test_committed_suite_is_what_the_builder_produces(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "real_pairs.json")
            subprocess.run([sys.executable, os.path.join(DATA, "build_suite.py"), "--out", out],
                           check=True, capture_output=True)
            with open(out) as f:
                self.assertEqual(json.load(f), load())

    def test_arms_follow_the_spec_and_every_case_has_its_bridge_and_project(self):
        suite = load()
        arms = {a["id"]: a for a in suite["arms"]}
        self.assertEqual({k: a["repeats"] for k, a in arms.items()},
                         {"a-alone": 2, "b-alone": 2, "pair": 5, "bridge": 5})
        self.assertEqual(arms["pair"]["copy"], {"project": "project"})
        self.assertEqual(arms["bridge"]["copy"], {"project": "project", "truce-data": "data"})
        self.assertEqual(arms["bridge"]["prompt"], arms["pair"]["prompt"])
        self.assertEqual(arms["bridge"]["env"]["CI"], "1")
        self.assertIn("Agent", arms["pair"]["claude_args"])  # the stream-json name of the subagent tool
        self.assertEqual(len(suite["cases"]), 5)
        for case in suite["cases"]:
            self.assertTrue(os.path.isdir(os.path.join(DATA, case["files"]["data"])), case["id"])
            self.assertTrue(os.path.isdir(os.path.join(DATA, case["files"]["project"])), case["id"])
        calls = sum(a["repeats"] for a in suite["arms"]) * len(suite["cases"])
        self.assertEqual(calls, 70)  # with SKILLCLASH's 176 this is the spec's 246


if __name__ == "__main__":
    unittest.main()
