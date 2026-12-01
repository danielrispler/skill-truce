"""Tests for the blind Bridge generator, with a stub `claude` that never calls a model.

Run: python3 -m unittest discover -s bench/truce
"""
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
GEN = os.path.join(HERE, "skillclash", "gen_bridges.py")
DATA = os.path.join(HERE, "skillclash")

STUB = """#!/usr/bin/env python3
import json, os, re, sys
prompt = sys.stdin.read()
calls = 0
if os.path.exists(os.environ["STUB_LOG"]):
    calls = sum(1 for _ in open(os.environ["STUB_LOG"]))
with open(os.environ["STUB_LOG"], "a") as f:
    f.write(json.dumps({"argv": sys.argv[1:], "prompt": prompt, "cwd": os.getcwd(),
                        "cwd_files": os.listdir(os.getcwd()), "CLAUDECODE": os.environ.get("CLAUDECODE"),
                        "TRUCE_INTERNAL": os.environ.get("TRUCE_INTERNAL")}) + "\\n")
config = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.environ["HOME"], ".claude")
session = os.path.join(config, "projects", re.sub(r"[^A-Za-z0-9]", "-", os.path.realpath(os.getcwd())))
os.makedirs(session, exist_ok=True)
if "Rewrite it to fit" in prompt:
    print("SKILL BRIDGE (x):\\nshort bridge")
else:
    print("SKILL BRIDGE (x):\\n" + "long line of bridge text. " * int(os.environ.get("STUB_WORDS", "5")))
"""


class GenBridgesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="truce-gen-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.root = os.path.join(self.tmp, "skillclash")
        os.makedirs(os.path.join(self.root, "jobs"))
        shutil.copytree(os.path.join(DATA, "jobs", "commit"), os.path.join(self.root, "jobs", "commit"))
        shutil.copy(os.path.join(DATA, "leads.json"), self.root)  # commit: Lead B
        os.makedirs(os.path.join(self.tmp, "bin"))
        stub = os.path.join(self.tmp, "bin", "claude")
        with open(stub, "w") as f:
            f.write(STUB)
        os.chmod(stub, os.stat(stub).st_mode | stat.S_IEXEC)
        self.home = os.path.join(self.tmp, "home")
        os.makedirs(self.home)
        self.log = os.path.join(self.tmp, "stub.log")
        self.env = dict(os.environ, HOME=self.home, STUB_LOG=self.log, CLAUDECODE="1",
                        PATH=os.path.join(self.tmp, "bin") + os.pathsep + os.environ["PATH"])
        self.env.pop("CLAUDE_CONFIG_DIR", None)

    def gen(self, **env):
        r = subprocess.run([sys.executable, GEN, "--root", self.root], env=dict(self.env, **env),
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def calls(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log) as f:
            return [json.loads(l) for l in f]

    def test_generates_a_blind_bridge_with_the_recorded_lead_and_seeds_truce_data(self):
        self.gen()
        (call,) = self.calls()
        argv = call["argv"]
        for flag in ("-p", "--disable-slash-commands", "--no-session-persistence"):
            self.assertIn(flag, argv)
        self.assertEqual(argv[argv.index("--setting-sources") + 1], "project,local")
        self.assertEqual(argv[argv.index("--tools") + 1], "")
        self.assertEqual((call["cwd_files"], call["CLAUDECODE"], call["TRUCE_INTERNAL"]), ([], None, "1"))
        # Lead B for "commit" is ticket-first-commits: first in the lead order, both skills in the prompt.
        self.assertIn("(highest first): ticket-first-commits > conventional-commits", call["prompt"])
        for name in ("conventional-commits", "ticket-first-commits"):
            self.assertIn("===== SKILL: %s =====" % name, call["prompt"])
        self.assertNotIn("BILL-482", call["prompt"])  # blind: it never sees the task

        job = os.path.join(self.root, "bridges", "commit")
        with open(os.path.join(job, "bridge.md")) as f:
            self.assertTrue(f.read().startswith("SKILL BRIDGE"))
        with open(os.path.join(job, "meta.json")) as f:
            meta = json.load(f)
        self.assertEqual((meta["lead"], meta["lead_letter"], meta["shortened"]), ("ticket-first-commits", "B", False))
        # The seeded data folder is the plugin's own: the Pair is bridged with that Lead.
        shown = subprocess.run(
            [sys.executable, os.path.join(HERE, "..", "..", "plugins", "truce", "core", "truce.py"), "show",
             "conventional-commits", "ticket-first-commits"],
            env=dict(os.environ, CLAUDE_PLUGIN_DATA=os.path.join(job, "data")), capture_output=True, text=True)
        rec = json.loads(shown.stdout)
        self.assertEqual((rec["state"], rec["lead"]), ("bridged", "ticket-first-commits"))
        # No session folder is left behind, and a re-run generates nothing.
        self.assertEqual(os.listdir(os.path.join(self.home, ".claude", "projects")), [])
        self.gen()
        self.assertEqual(len(self.calls()), 1)

    def test_an_over_cap_bridge_is_shortened_once_and_recorded(self):
        self.gen(STUB_WORDS="200")  # 200 * 26 chars is over 400 tokens
        self.assertEqual(len(self.calls()), 2)
        self.assertIn("Rewrite it to fit", self.calls()[1]["prompt"])
        with open(os.path.join(self.root, "bridges", "commit", "meta.json")) as f:
            self.assertTrue(json.load(f)["shortened"])
        with open(os.path.join(self.root, "bridges", "commit", "bridge.md")) as f:
            self.assertIn("short bridge", f.read())


if __name__ == "__main__":
    unittest.main()
