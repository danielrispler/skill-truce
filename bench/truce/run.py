#!/usr/bin/env python3
"""truce benchmark runner: a thin loop over `claude -p --output-format stream-json`.

Usage: run.py SUITE.json --out DIR [--smoke] [--model M] [--ceiling USD]

A suite is plain data, paths relative to the suite file:
  {"cases": [{"id": "job-01", "prompt": "...", "files": {"a": "skills/x", "b": "skills/y"}}],
   "arms":  [{"id": "pair", "repeats": 3, "skills": ["a", "b"],
              "prompt": "Use the {a} and {b} skills.\n\n{prompt}",
              "plugin_dir": "...", "env": {"CI": "1", "X": "{run_dir}/data"},
              "copy": {"data/seed.md": "bridge"}}]}
"skills" installs case files as project-local skills, "copy" places case files in the
run folder, and "{a}" in a prompt is the folder name of case file "a". plugin_dir, env,
copy, plugin_env and claude_args (extra `claude` arguments) are optional. plugin_env runs a
copy of the plugin whose hook commands set those variables ({run_dir} allowed), because Claude
Code overrides CLAUDE_PLUGIN_DATA for --plugin-dir plugins. An arm is skipped for a case
that lacks a file the arm's skills or copy name.

Each (case, arm, repeat) runs once, in its own temp folder, and is saved as one
checkpoint, DIR/<suite>/<case>/<arm>/<repeat>.json; a re-run skips saved ones. Before
each run the total_cost_usd of every checkpoint under DIR is summed; at the ceiling the
run stops (exit 3), so a run can overshoot it by at most one call. Use a separate DIR
per --model. Python 3.9, standard library only.
"""
import argparse
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile


class UsageLimit(Exception):
    """The account's usage limit was hit; further calls would only fail."""


# The usage-limit result: status 429, or text like "You've hit your 5-hour limit". Other errors that
# mention a limit (e.g. a 400 context-limit error) are not usage limits.
USAGE_LIMIT_TEXT = re.compile(r"\bhit your (\S+ )?limit\b", re.I)


def load_suite(path):
    with open(path) as f:
        suite = json.load(f)
    suite["name"] = os.path.splitext(os.path.basename(path))[0]
    base = os.path.dirname(os.path.abspath(path))
    for case in suite["cases"]:
        case["files"] = {k: os.path.join(base, v) for k, v in case.get("files", {}).items()}
    for arm in suite["arms"]:
        if arm.get("plugin_dir"):
            arm["plugin_dir"] = os.path.join(base, arm["plugin_dir"])
    return suite


def plan(suite, smoke=False):
    """Every (case, arm, repeat); --smoke keeps only the first case, once per arm."""
    for case in suite["cases"][:1] if smoke else suite["cases"]:
        for arm in suite["arms"]:
            if not set(arm.get("skills", []) + list(arm.get("copy", {}).values())) <= set(case["files"]):
                continue  # the case lacks files this arm needs (e.g. its Bridge is not generated yet)
            for repeat in range(1 if smoke else arm["repeats"]):
                yield case, arm, repeat


def skill_name(path):
    return os.path.basename(os.path.normpath(path))


def session_folder(run_dir):
    """The folder `claude -p` creates for a cwd under <config>/projects, even with
    --no-session-persistence: the real path with every non-alphanumeric turned into '-'."""
    config = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    name = re.sub(r"[^A-Za-z0-9]", "-", os.path.realpath(run_dir))
    if len(name) > 200:  # Claude Code shortens long names; we could not remove exactly ours.
        raise SystemExit("run folder path too long for session cleanup: " + run_dir)
    return os.path.join(config, "projects", name)


def run_one(case, arm, repeat, model):
    run_dir = os.path.realpath(tempfile.mkdtemp(prefix="truce-bench-"))
    session = session_folder(run_dir)
    try:
        return run_in(run_dir, case, arm, repeat, model)
    finally:
        shutil.rmtree(session, ignore_errors=True)
        shutil.rmtree(run_dir, ignore_errors=True)


def plugin_copy(run_dir, arm):
    """A copy of the plugin in the run folder whose hook commands set the arm's plugin_env.

    Claude Code sets CLAUDE_PLUGIN_DATA itself for a --plugin-dir plugin (verified in the #26
    smoke run: ~/.claude/plugins/data/<name>-inline), so an env var set on `claude` never
    reaches the hooks; the hooks' own command line is the only place that can set it."""
    dest = os.path.join(run_dir, "plugin")
    shutil.copytree(arm["plugin_dir"], dest)
    # export, not `env K=V`: a compound hook command (`input=$(cat); case ...`) needs the
    # variables set for every part of it, not only its first word.
    prefix = "".join("export %s=%s; " % (k, shlex.quote(v.format(run_dir=run_dir)))
                     for k, v in arm["plugin_env"].items())
    path = os.path.join(dest, "hooks", "hooks.json")
    with open(path) as f:
        config = json.load(f)
    for matchers in config["hooks"].values():
        for matcher in matchers:
            for hook in matcher["hooks"]:
                hook["command"] = prefix + hook["command"]
    with open(path, "w") as f:
        json.dump(config, f)
    return dest


def run_in(run_dir, case, arm, repeat, model):
    skills_dir = os.path.join(run_dir, ".claude", "skills")
    os.makedirs(skills_dir)
    for key in arm.get("skills", []):
        src = case["files"][key]
        shutil.copytree(src, os.path.join(skills_dir, skill_name(src)))
    for dest, key in arm.get("copy", {}).items():
        dest = os.path.join(run_dir, dest)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        (shutil.copytree if os.path.isdir(case["files"][key]) else shutil.copy)(case["files"][key], dest)
    names = {k: skill_name(v) for k, v in case["files"].items()}
    prompt = arm["prompt"].format(prompt=case["prompt"], **names)
    cmd = ["claude", "-p", prompt, "--output-format", "stream-json", "--verbose",
           "--setting-sources", "project,local", "--no-session-persistence"]
    if model:
        cmd += ["--model", model]
    cmd += arm.get("claude_args", [])
    if arm.get("plugin_dir"):
        cmd += ["--plugin-dir", plugin_copy(run_dir, arm) if arm.get("plugin_env") else arm["plugin_dir"]]
    env = dict(os.environ)
    env.pop("CLAUDECODE", None)
    env.update({k: v.format(run_dir=run_dir) for k, v in arm.get("env", {}).items()})
    proc = subprocess.run(cmd, cwd=run_dir, env=env, capture_output=True, text=True)
    events = []
    for line in proc.stdout.splitlines():
        try:
            events.append(json.loads(line))
        except ValueError:
            pass
    result = next((e for e in events if e.get("type") == "result"), None)
    if result and result.get("is_error") and (
            result.get("api_error_status") == 429 or USAGE_LIMIT_TEXT.search(str(result.get("result", "")))):
        raise UsageLimit(str(result.get("result", ""))[:200])
    if result is None or "total_cost_usd" not in result:
        print("failed: %s/%s/%d: exit %d, no result: %s" % (
            case["id"], arm["id"], repeat, proc.returncode, proc.stderr.strip()[-500:]))
        return None
    if result.get("is_error"):  # e.g. a 500 or 529 API error: not a completed run to score
        print("failed: %s/%s/%d: error result: %s" % (
            case["id"], arm["id"], repeat, str(result.get("result", ""))[:200]))
        return None
    return {
        "case": case["id"],
        "arm": arm["id"],
        "repeat": repeat,
        "model": model,
        "prompt": prompt,
        "total_cost_usd": result["total_cost_usd"],
        "result": result,
        "events": events,
    }


def checkpoint_path(out, suite, case, arm, repeat):
    return os.path.join(out, suite["name"], case["id"], arm["id"], "%d.json" % repeat)


def save(path, checkpoint):
    """Write to a temp file, then rename: a killed run leaves a whole checkpoint or none."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(checkpoint, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def spent(out):
    """Sum of total_cost_usd over every checkpoint under out, from this run and earlier ones."""
    total = 0.0
    for root, _, files in os.walk(out):
        for name in files:
            if name.endswith(".json"):
                with open(os.path.join(root, name)) as f:
                    total += json.load(f)["total_cost_usd"]
    return total


def report(out, suite, runs, ceiling, stopped):
    done = [os.path.exists(checkpoint_path(out, suite, c, a, r)) for c, a, r in runs]
    status = ("stopped at cost ceiling" if stopped
              else "complete" if all(done) else "incomplete, re-run to retry")
    print("%s: %d/%d runs, $%.2f of $%.2f" % (status, sum(done), len(runs), spent(out), ceiling))
    for arm_id in dict.fromkeys(a["id"] for _, a, _ in runs):
        mine = [d for (_, a, _), d in zip(runs, done) if a["id"] == arm_id]
        print("  %s: %d/%d" % (arm_id, sum(mine), len(mine)))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("suite")
    p.add_argument("--out", required=True)
    p.add_argument("--ceiling", type=float, default=75.0,
                   help="stop once the summed total_cost_usd reaches this (USD-equivalent)")
    p.add_argument("--smoke", action="store_true", help="first case only, once per arm")
    p.add_argument("--model", help="passed to claude --model; default: claude's own default")
    args = p.parse_args(argv)
    # On SIGTERM, unwind like Ctrl-C so the current run's folders are still removed.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    suite = load_suite(args.suite)
    runs = list(plan(suite, args.smoke))
    stopped = failed = False
    for case, arm, repeat in runs:
        path = checkpoint_path(args.out, suite, case, arm, repeat)
        if os.path.exists(path):
            continue
        if spent(args.out) >= args.ceiling:
            stopped = True
            break
        try:
            checkpoint = run_one(case, arm, repeat, args.model)
        except UsageLimit as e:
            report(args.out, suite, runs, args.ceiling, stopped)
            print("stopped: usage limit hit (%s); re-run once it resets" % e)
            return 4
        if checkpoint is None:
            failed = True  # no checkpoint, so the next run retries it
        else:
            save(path, checkpoint)
    report(args.out, suite, runs, args.ceiling, stopped)
    return 3 if stopped else 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
