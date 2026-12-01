"""Tests for the benchmark runner, driven through its command line with a stub `claude`.

Run: python3 -m unittest discover -s bench/truce
"""
import glob
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
RUNNER = os.path.join(HERE, "run.py")
STUB_BIN = os.path.join(HERE, "fixtures", "bin")
SKILLS = os.path.join(HERE, "fixtures", "skills")

# Two cases, two arms: "a" alone once, the Pair twice -> 2 * (1 + 2) = 6 runs.
DATA = {
    "arms": [
        {"id": "a", "skills": ["a"], "prompt": "Use the {a} skill.\n\n{prompt}", "repeats": 1},
        {"id": "pair", "skills": ["a", "b"],
         "prompt": "Use the {a} and {b} skills.\n\n{prompt}", "repeats": 2},
    ],
    "cases": [
        {"id": "job-1", "prompt": "Write a haiku.",
         "files": {"a": os.path.join(SKILLS, "alpha"), "b": os.path.join(SKILLS, "beta")}},
        {"id": "job-2", "prompt": "Write a limerick.",
         "files": {"a": os.path.join(SKILLS, "alpha"), "b": os.path.join(SKILLS, "beta")}},
    ],
}
ALL_RUNS = {(c, a, r) for c in ("job-1", "job-2")
            for a, n in (("a", 1), ("pair", 2)) for r in range(n)}


class RunnerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="truce-bench-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = os.path.join(self.tmp, "home")
        os.makedirs(self.home)
        self.out = os.path.join(self.tmp, "out")
        self.log = os.path.join(self.tmp, "stub.log")
        self.data = os.path.join(self.tmp, "suite.json")
        with open(self.data, "w") as f:
            json.dump(DATA, f)
        self.env = dict(os.environ)
        self.env.pop("CLAUDE_CONFIG_DIR", None)
        self.env.pop("CI", None)
        self.env.update({
            "PATH": STUB_BIN + os.pathsep + self.env.get("PATH", ""),
            "HOME": self.home,
            "STUB_LOG": self.log,
            "CLAUDECODE": "1",
        })

    def argv(self, *extra):
        return [sys.executable, RUNNER, self.data, "--out", self.out] + list(extra)

    def run_bench(self, *extra, **env):
        e = dict(self.env, **env)
        return subprocess.run(self.argv(*extra), env=e, capture_output=True, text=True, timeout=60)

    def checkpoints(self):
        """(case, arm, repeat) -> checkpoint content, read from every JSON file under --out."""
        found = {}
        for path in glob.glob(os.path.join(self.out, "**", "*.json"), recursive=True):
            with open(path) as f:
                cp = json.load(f)
            key = (cp["case"], cp["arm"], cp["repeat"])
            self.assertNotIn(key, found, "duplicate checkpoint for %r" % (key,))
            found[key] = cp
        return found

    def calls(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log) as f:
            return [json.loads(line) for line in f]

    def test_run_writes_one_checkpoint_per_case_arm_repeat(self):
        r = self.run_bench()
        self.assertEqual(r.returncode, 0, r.stderr)
        cps = self.checkpoints()
        self.assertEqual(set(cps), ALL_RUNS)
        self.assertEqual(len(self.calls()), 6)
        self.assertEqual(cps[("job-1", "pair", 1)]["total_cost_usd"], 0.01)

    def test_killed_run_resumes_without_losing_or_duplicating_and_rerun_skips(self):
        # The third call hangs; kill the runner and its stub while it waits.
        proc = subprocess.Popen(self.argv(), env=dict(self.env, STUB_HANG_AT="2"),
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                start_new_session=True)
        try:
            deadline = time.time() + 30
            while len(self.calls()) < 3:
                self.assertLess(time.time(), deadline, "stub never reached the hanging call")
                self.assertIsNone(proc.poll(), "runner exited before the hanging call")
                time.sleep(0.05)
        finally:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
        self.addCleanup(shutil.rmtree, self.calls()[2]["cwd"], True)  # SIGKILL leaves it
        before = self.checkpoints()
        self.assertEqual(len(before), 2)

        r = self.run_bench()
        self.assertEqual(r.returncode, 0, r.stderr)
        after = self.checkpoints()
        self.assertEqual(set(after), ALL_RUNS)
        for key, cp in before.items():
            self.assertEqual(after[key], cp, "finished checkpoint %r changed" % (key,))
        # 3 calls before the kill (2 finished, 1 killed), then only the 4 unfinished.
        self.assertEqual(len(self.calls()), 7)

        r = self.run_bench()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(self.calls()), 7, "a re-run of a finished suite calls claude")
        self.assertEqual(self.checkpoints(), after)


    def test_run_stops_at_cost_ceiling_and_reports_partial_results(self):
        # 0.4 per run against a 1.0 ceiling: runs at 0, 0.4 and 0.8 spent, then stops at 1.2.
        r = self.run_bench("--ceiling", "1.0", STUB_COST="0.4")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertEqual(len(self.checkpoints()), 3)
        self.assertEqual(len(self.calls()), 3)
        self.assertIn("ceiling", r.stdout)
        self.assertIn("3/6", r.stdout)

        # Spend is summed over saved checkpoints, so a resumed run starts at the ceiling.
        r = self.run_bench("--ceiling", "1.0", STUB_COST="0.4")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertEqual(len(self.calls()), 3)
        self.assertIn("3/6", r.stdout)


    def test_session_folders_and_run_folders_the_runs_create_are_removed(self):
        for config in (os.path.join(self.home, ".claude"), os.path.join(self.tmp, "config")):
            with self.subTest(config=config):
                env = {} if config.startswith(self.home) else {"CLAUDE_CONFIG_DIR": config}
                projects = os.path.join(config, "projects")
                mine = os.path.join(projects, "-Users-someone-work-project")
                os.makedirs(mine)
                shutil.rmtree(self.out, True)
                n = len(self.calls())

                r = self.run_bench(**env)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(len(self.calls()), n + 6)
                self.assertEqual(os.listdir(projects), [os.path.basename(mine)])
                for call in self.calls()[n:]:
                    self.assertFalse(os.path.exists(call["cwd"]), call["cwd"])


    def test_run_terminated_mid_call_still_removes_its_folders(self):
        proc = subprocess.Popen(self.argv(), env=dict(self.env, STUB_HANG_AT="0"),
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        deadline = time.time() + 30
        while not self.calls():
            self.assertLess(time.time(), deadline, "stub never called")
            time.sleep(0.05)
        time.sleep(0.2)  # let the stub create its session folder before it hangs
        proc.terminate()
        proc.wait(timeout=30)
        self.assertEqual(os.listdir(os.path.join(self.home, ".claude", "projects")), [])
        self.assertFalse(os.path.exists(self.calls()[0]["cwd"]))
        self.assertEqual(self.checkpoints(), {})


    def test_smoke_runs_first_case_once_per_arm_isolated_with_model_override(self):
        r = self.run_bench("--smoke", "--model", "haiku")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(set(self.checkpoints()), {("job-1", "a", 0), ("job-1", "pair", 0)})
        calls = self.calls()
        self.assertEqual(len(calls), 2)
        for call in calls:
            argv = call["argv"]
            self.assertEqual(argv[argv.index("--setting-sources") + 1], "project,local")
            self.assertEqual(argv[argv.index("--output-format") + 1], "stream-json")
            self.assertEqual(argv[argv.index("--model") + 1], "haiku")
            self.assertIn("--no-session-persistence", argv)
            self.assertIsNone(call["CLAUDECODE"])
        self.assertEqual(calls[0]["skills"], ["alpha"])
        self.assertEqual(calls[1]["skills"], ["alpha", "beta"])
        self.assertEqual(calls[1]["argv"][calls[1]["argv"].index("-p") + 1],
                         "Use the alpha and beta skills.\n\nWrite a haiku.")


    def test_arm_can_add_a_plugin_env_and_seeded_files(self):
        # The "Pair with a Bridge" arm: real plugin via --plugin-dir, CI=1, a seeded data folder.
        os.makedirs(os.path.join(self.tmp, "plugin"))
        os.makedirs(os.path.join(self.tmp, "bridges"))
        with open(os.path.join(self.tmp, "bridges", "ab.md"), "w") as f:
            f.write("alpha leads")
        suite = {
            "arms": [{"id": "bridge", "skills": ["a", "b"], "prompt": "{prompt}", "repeats": 1,
                      "plugin_dir": "plugin",
                      "env": {"CI": "1", "TRUCE_DATA_DIR": "{run_dir}/.truce"},
                      "copy": {".truce/seed/ab.md": "bridge"}}],
            "cases": [{"id": "job-1", "prompt": "Go.",
                       "files": {"a": os.path.join(SKILLS, "alpha"),
                                 "b": os.path.join(SKILLS, "beta"),
                                 "bridge": "bridges/ab.md"}}],
        }
        with open(self.data, "w") as f:
            json.dump(suite, f)
        r = self.run_bench()
        self.assertEqual(r.returncode, 0, r.stderr)
        (call,) = self.calls()
        argv = call["argv"]
        self.assertIn("--plugin-dir", argv)
        self.assertEqual(argv[argv.index("--plugin-dir") + 1], os.path.join(self.tmp, "plugin"))
        self.assertEqual(call["env"]["CI"], "1")
        self.assertEqual(call["env"]["TRUCE_DATA_DIR"], os.path.join(call["cwd"], ".truce"))
        self.assertEqual(call["files"][".truce/seed/ab.md"], "alpha leads")


    def test_arm_can_pass_extra_claude_args(self):
        suite = {"arms": [{"id": "a", "skills": ["a"], "prompt": "{prompt}", "repeats": 1,
                           "claude_args": ["--allowedTools", "Skill"]}],
                 "cases": [{"id": "job-1", "prompt": "Go.", "files": {"a": os.path.join(SKILLS, "alpha")}}]}
        with open(self.data, "w") as f:
            json.dump(suite, f)
        r = self.run_bench()
        self.assertEqual(r.returncode, 0, r.stderr)
        (call,) = self.calls()
        argv = call["argv"]
        self.assertEqual(argv[argv.index("--allowedTools") + 1], "Skill")

    def test_arm_is_skipped_for_a_case_that_lacks_its_files(self):
        # A case with no "bridge" file (its Bridge is not generated yet) runs only the arms it can.
        suite = {"arms": [{"id": "a", "skills": ["a"], "prompt": "{prompt}", "repeats": 1},
                          {"id": "bridge", "skills": ["a"], "prompt": "{prompt}", "repeats": 1,
                           "copy": {"data": "bridge"}}],
                 "cases": [{"id": "job-1", "prompt": "Go.", "files": {"a": os.path.join(SKILLS, "alpha")}}]}
        with open(self.data, "w") as f:
            json.dump(suite, f)
        r = self.run_bench()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(set(self.checkpoints()), {("job-1", "a", 0)})
        self.assertIn("complete", r.stdout)


    def test_plugin_hooks_get_the_arms_plugin_env_because_claude_code_overrides_the_data_dir(self):
        # Claude Code sets CLAUDE_PLUGIN_DATA itself for a --plugin-dir plugin, so an arm's own
        # value never reaches the hooks. "plugin_env" runs a copy of the plugin whose hook
        # commands set it explicitly; the plugin's own files stay untouched.
        plugin = os.path.join(self.tmp, "plugin")
        os.makedirs(os.path.join(plugin, "hooks"))
        hooks = {"hooks": {"PreToolUse": [{"matcher": "Skill", "hooks": [
            {"type": "command", "command": 'python3 "${CLAUDE_PLUGIN_ROOT}/core/x.py" hook', "timeout": 10}]}]}}
        with open(os.path.join(plugin, "hooks", "hooks.json"), "w") as f:
            json.dump(hooks, f)
        suite = {"arms": [{"id": "bridge", "skills": ["a"], "prompt": "{prompt}", "repeats": 1,
                           "plugin_dir": "plugin", "plugin_env": {"CLAUDE_PLUGIN_DATA": "{run_dir}/truce data"}}],
                 "cases": [{"id": "job-1", "prompt": "Go.", "files": {"a": os.path.join(SKILLS, "alpha")}}]}
        with open(self.data, "w") as f:
            json.dump(suite, f)
        r = self.run_bench()
        self.assertEqual(r.returncode, 0, r.stderr)
        (call,) = self.calls()
        argv = call["argv"]
        copy = argv[argv.index("--plugin-dir") + 1]
        self.assertTrue(copy.startswith(call["cwd"]), "the plugin copy lives in the run folder")
        command = json.loads(call["files"][os.path.relpath(copy, call["cwd"]) + "/hooks/hooks.json"]
                             )["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        self.assertEqual(command, "export CLAUDE_PLUGIN_DATA='%s/truce data'; python3 \"${CLAUDE_PLUGIN_ROOT}/core/x.py\" hook"
                         % call["cwd"])
        with open(os.path.join(plugin, "hooks", "hooks.json")) as f:
            self.assertEqual(json.load(f), hooks)

    def test_plugin_copy_keeps_the_compound_read_hook_reaching_truce(self):
        # The real Read hook is a compound shell command (input=$(cat); case ...); the env
        # prefix must still reach truce.py on a SKILL.md Read.
        import run
        run_dir = os.path.join(self.tmp, "run")
        os.makedirs(run_dir)
        arm = {"plugin_dir": os.path.join(HERE, "..", "..", "plugins", "truce"),
               "plugin_env": {"CLAUDE_PLUGIN_DATA": "{run_dir}/truce data"}}
        dest = run.plugin_copy(run_dir, arm)
        record = os.path.join(self.tmp, "invoked.json")
        with open(os.path.join(dest, "core", "truce.py"), "w") as f:
            f.write("import json, os, sys\n"
                    "json.dump({'argv': sys.argv[1:], 'stdin': sys.stdin.read(),"
                    " 'data': os.environ.get('CLAUDE_PLUGIN_DATA')}, open(%r, 'w'))\n" % record)
        with open(os.path.join(dest, "hooks", "hooks.json")) as f:
            (command,) = [h["command"] for m in json.load(f)["hooks"]["PreToolUse"]
                          if m["matcher"] == "Read" for h in m["hooks"]]
        payload = json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Read",
                              "tool_input": {"file_path": "/p/.claude/skills/alpha/SKILL.md"}})
        r = subprocess.run(["sh", "-c", command], input=payload, capture_output=True, text=True,
                           env=dict(os.environ, CLAUDE_PLUGIN_ROOT=dest), timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.exists(record), "truce.py was not invoked: " + r.stderr)
        with open(record) as f:
            self.assertEqual(json.load(f), {"argv": ["hook"], "stdin": payload,
                                            "data": os.path.join(run_dir, "truce data")})

    def test_run_with_no_result_saves_no_checkpoint_and_is_retried(self):
        r = self.run_bench(STUB_FAIL_AT="1")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual(len(self.checkpoints()), 5)
        self.assertIn("failed", r.stdout)

        r = self.run_bench()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(set(self.checkpoints()), ALL_RUNS)
        self.assertEqual(len(self.calls()), 7)

    def test_a_usage_limit_error_result_stops_the_run_saves_nothing_and_is_retried(self):
        r = self.run_bench(STUB_LIMIT_AT="1")
        self.assertEqual(r.returncode, 4, r.stdout + r.stderr)
        self.assertEqual(len(self.checkpoints()), 1)
        self.assertEqual(len(self.calls()), 2)  # it did not go on to burn the remaining runs
        self.assertIn("usage limit", r.stdout)

        r = self.run_bench()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(set(self.checkpoints()), ALL_RUNS)
        self.assertEqual(len(self.calls()), 7)

    def test_an_error_result_that_is_not_a_usage_limit_saves_no_checkpoint_and_is_retried(self):
        # A 400 that mentions a limit is not a usage limit: the run goes on, but the errored
        # call is a failure, not a completed run to score. (Every stub transcript also carries a
        # tool_result with is_error, which must not count.)
        r = self.run_bench(STUB_ERROR_AT="1")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn("usage limit", r.stdout)
        self.assertIn("failed", r.stdout)
        self.assertEqual(len(self.calls()), 6)
        self.assertEqual(len(self.checkpoints()), 5)

        r = self.run_bench()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(set(self.checkpoints()), ALL_RUNS)
        self.assertEqual(len(self.calls()), 7)


if __name__ == "__main__":
    unittest.main()
