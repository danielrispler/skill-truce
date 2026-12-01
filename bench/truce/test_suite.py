"""Tests for the SKILLCLASH suite: its pinned data and the arms built from it.

Run: python3 -m unittest discover -s bench/truce
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "skillclash")
SUITE = os.path.join(DATA, "skillclash.json")


def load():
    with open(SUITE) as f:
        return json.load(f)


class SuiteTest(unittest.TestCase):
    def test_committed_suite_is_what_the_builder_produces(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "skillclash.json")
            subprocess.run([sys.executable, os.path.join(DATA, "build_suite.py"), "--out", out],
                           check=True, capture_output=True)
            with open(out) as f:
                self.assertEqual(json.load(f), load())

    def test_sixteen_jobs_one_prompt_each_with_both_skills_and_a_merged_file(self):
        cases = load()["cases"]
        self.assertEqual(len(cases), 16)
        for case in cases:
            for key in ("a", "b", "m"):
                self.assertTrue(os.path.isfile(os.path.join(DATA, case["files"][key], "SKILL.md")), case["id"])
            self.assertTrue(case["prompt"].startswith("Write "), case["id"])

    def test_arms_and_repeats_follow_the_spec(self):
        arms = {a["id"]: a for a in load()["arms"]}
        self.assertEqual({k: a["repeats"] for k, a in arms.items()},
                         {"a-alone": 1, "b-alone": 1, "pair": 3, "bridge": 3, "merged": 3})
        self.assertEqual(arms["merged"]["label"], "SKILLCLASH merged")
        self.assertIn("never merges", arms["merged"]["note"])

    def test_bridge_arm_gets_its_bridge_from_the_plugin_not_the_prompt(self):
        suite = load()
        arms = {a["id"]: a for a in suite["arms"]}
        bridge, pair = arms["bridge"], arms["pair"]
        self.assertEqual(bridge["prompt"], pair["prompt"])  # same wording as the unaided Pair
        self.assertEqual(bridge["env"]["CI"], "1")
        self.assertEqual(bridge["plugin_env"], {"CLAUDE_PLUGIN_DATA": "{run_dir}/truce-data"})
        self.assertIn("--include-hook-events", bridge["claude_args"])  # the checkpoint shows the injection
        self.assertEqual(bridge["copy"], {"truce-data": "data"})
        self.assertTrue(os.path.isfile(os.path.join(DATA, bridge["plugin_dir"], ".claude-plugin", "plugin.json")))
        for case in suite["cases"]:
            if "data" not in case["files"]:
                continue
            with open(os.path.join(DATA, case["files"]["data"], "..", "bridge.md")) as f:
                text = f.read().strip()
            self.assertNotIn(text[:60], case["prompt"])
            for arm in suite["arms"]:
                self.assertNotIn("SKILL BRIDGE", arm["prompt"])
        self.assertNotIn("plugin_dir", pair)


if __name__ == "__main__":
    unittest.main()
