#!/usr/bin/env python3
"""Build real_pairs.json, the runner suite of the 5 real Pairs, from pairs.json and bridges/.

Usage: build_suite.py [--out PATH]    (default: real_pairs.json next to this script)

Arms follow the spec: A and B alone (x2), the unaided Pair and the Pair with a Bridge (x5).
The Bridge arm differs from the unaided Pair only in running the real plugin with a seeded
data folder and CI=1; its Bridge reaches the model through the hook, never the prompt.
Every arm gets the project folder as "project" and the permission arguments the checks
need (headless `claude -p` otherwise refuses Write, Bash and Skill).
"""
import argparse
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PAIR_PROMPT = "Use the {a} and {b} skills.\n\n{prompt}"
PERMISSIONS = ["--allowedTools", "Write", "Edit", "MultiEdit", "Bash", "Skill", "Task", "Agent", "Read", "Glob", "Grep"]


def build():
    with open(os.path.join(HERE, "pairs.json")) as f:
        pairs = json.load(f)["cases"]
    cases = []
    for case in pairs:
        files = dict(case["files"], data="bridges/%s/data" % case["id"])
        cases.append({k: v for k, v in dict(case, files=files).items() if k != "rules"})
    project = {"project": "project"}
    arms = [
        {"id": "a-alone", "repeats": 2, "skills": ["a"], "prompt": "Use the {a} skill.\n\n{prompt}",
         "copy": project, "claude_args": PERMISSIONS, "score": {"kind": "alone", "skill": "A"}},
        {"id": "b-alone", "repeats": 2, "skills": ["b"], "prompt": "Use the {b} skill.\n\n{prompt}",
         "copy": project, "claude_args": PERMISSIONS, "score": {"kind": "alone", "skill": "B"}},
        {"id": "pair", "repeats": 5, "skills": ["a", "b"], "prompt": PAIR_PROMPT,
         "copy": project, "claude_args": PERMISSIONS, "score": {"kind": "leadless"}},
        {"id": "bridge", "repeats": 5, "skills": ["a", "b"], "prompt": PAIR_PROMPT,
         "plugin_dir": "../../../plugins/truce",
         "env": {"CI": "1"}, "plugin_env": {"CLAUDE_PLUGIN_DATA": "{run_dir}/truce-data"},
         "claude_args": PERMISSIONS + ["--include-hook-events"],
         "copy": dict(project, **{"truce-data": "data"}),
         "score": {"kind": "led"}},
    ]
    return {"scoring": {"pairs": "pairs.json"}, "arms": arms, "cases": cases}


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", default=os.path.join(HERE, "real_pairs.json"))
    args = p.parse_args()
    with open(args.out, "w") as f:
        json.dump(build(), f, indent=1)
        f.write("\n")


if __name__ == "__main__":
    main()
