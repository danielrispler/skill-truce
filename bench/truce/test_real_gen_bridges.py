"""Tests for the real Pairs' blind Bridge generator, with the stub `claude` of test_gen_bridges.

Run: python3 -m unittest discover -s bench/truce
"""
import json
import os
import subprocess
import sys
import unittest

import test_gen_bridges as base

HERE = base.HERE

GEN = os.path.join(HERE, "real_pairs", "gen_bridges.py")
PAIRS = os.path.join(HERE, "real_pairs", "pairs.json")


class RealGenBridgesTest(base.GenBridgesTest):
    def gen(self, *only, **env):
        r = subprocess.run([sys.executable, GEN, "--out", os.path.join(self.tmp, "bridges"), "--only", *only],
                           env=dict(self.env, **env), capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    # inherited tests target the SKILLCLASH generator; only the ones below apply
    test_generates_a_blind_bridge_with_the_recorded_lead_and_seeds_truce_data = None
    test_an_over_cap_bridge_is_shortened_once_and_recorded = None

    def test_a_real_pair_gets_a_blind_bridge_with_its_recorded_lead(self):
        self.gen("grilling+brainstorming")
        (call,) = self.calls()
        self.assertIn("(highest first): brainstorming > grilling", call["prompt"])
        for name in ("grilling", "brainstorming"):
            self.assertIn("===== SKILL: %s =====" % name, call["prompt"])
        self.assertNotIn("meal planner", call["prompt"])  # blind: never sees the task
        job = os.path.join(self.tmp, "bridges", "grilling+brainstorming")
        with open(os.path.join(job, "meta.json")) as f:
            meta = json.load(f)
        self.assertEqual((meta["lead"], meta["lead_letter"]), ("brainstorming", "B"))
        shown = subprocess.run(
            [sys.executable, os.path.join(HERE, "..", "..", "plugins", "truce", "core", "truce.py"), "show",
             "grilling", "brainstorming"],
            env=dict(os.environ, CLAUDE_PLUGIN_DATA=os.path.join(job, "data")), capture_output=True, text=True)
        rec = json.loads(shown.stdout)
        self.assertEqual((rec["state"], rec["lead"]), ("bridged", "brainstorming"))
        self.assertEqual(os.listdir(os.path.join(self.home, ".claude", "projects")), [])
        self.gen("grilling+brainstorming")
        self.assertEqual(len(self.calls()), 1)


if __name__ == "__main__":
    unittest.main()
