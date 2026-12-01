#!/usr/bin/env python3
"""Build skillclash.json, the runner suite, from the pinned jobs/ and bridges/ folders.

Usage: build_suite.py [--out PATH]    (default: skillclash.json next to this script)

One case per job. A job whose Bridge is not generated yet (bridges/<job>/data) has no
"data" file, so run.py skips its Bridge arm. Arms follow the spec: A and B alone (x1);
unaided Pair, Pair with a Bridge and "SKILLCLASH merged" (x3). The Bridge arm differs
from the unaided Pair only in running the real plugin with a seeded data folder and CI=1;
its Bridge reaches the model through the plugin's hook, never through the prompt.
"""
import argparse
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PAIR_PROMPT = "Use the {a} and {b} skills.\n\n{prompt}"


def build():
    cases = []
    for job_id in sorted(os.listdir(os.path.join(HERE, "jobs"))):
        base = os.path.join("jobs", job_id)
        with open(os.path.join(HERE, base, "job.json")) as f:
            job = json.load(f)
        (merged,) = os.listdir(os.path.join(HERE, base, "merged"))
        files = {"a": "%s/skills/%s" % (base, job["A"]), "b": "%s/skills/%s" % (base, job["B"]),
                 "m": "%s/merged/%s" % (base, merged)}
        if os.path.isdir(os.path.join(HERE, "bridges", job_id, "data")):
            files["data"] = "bridges/%s/data" % job_id
        cases.append({"id": job_id, "prompt": job["prompt"], "files": files})
    arms = [
        {"id": "a-alone", "repeats": 1, "skills": ["a"], "prompt": "Use the {a} skill.\n\n{prompt}",
         "score": {"kind": "alone", "skill": "A"}},
        {"id": "b-alone", "repeats": 1, "skills": ["b"], "prompt": "Use the {b} skill.\n\n{prompt}",
         "score": {"kind": "alone", "skill": "B"}},
        {"id": "pair", "repeats": 3, "skills": ["a", "b"], "prompt": PAIR_PROMPT,
         "score": {"kind": "leadless"}},
        {"id": "bridge", "repeats": 3, "skills": ["a", "b"], "prompt": PAIR_PROMPT,
         "plugin_dir": "../../../plugins/truce",
         "env": {"CI": "1"}, "plugin_env": {"CLAUDE_PLUGIN_DATA": "{run_dir}/truce-data"},
         "claude_args": ["--include-hook-events"],
         "copy": {"truce-data": "data"},
         "score": {"kind": "led"}},
        {"id": "merged", "repeats": 3, "skills": ["m"], "prompt": "Use the {m} skill.\n\n{prompt}",
         "label": "SKILLCLASH merged",
         "note": "The paper's merged skill file (its truce_agent variant). truce never merges skills; it injects a Bridge at runtime.",
         "score": {"kind": "leadless"}},
    ]
    return {"scoring": {"leads": "leads.json", "checkers": "code"}, "arms": arms, "cases": cases}


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", default=os.path.join(HERE, "skillclash.json"))
    args = p.parse_args()
    with open(args.out, "w") as f:
        json.dump(build(), f, indent=1)
        f.write("\n")


if __name__ == "__main__":
    main()
