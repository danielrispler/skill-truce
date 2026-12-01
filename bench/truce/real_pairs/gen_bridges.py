#!/usr/bin/env python3
"""Generate the blind Bridges of the 5 real Pairs: usage: gen_bridges.py [--out DIR] [--only CASE ...] [--model M]

Same as skillclash/gen_bridges.py (the Bridge prompt, shortened once over 400 tokens, approved
through the plugin's own `approve`), but the Pairs and their Leads come from pairs.json, fixed
there before any Bridge existed. The model sees only the two SKILL.md files and the Lead order.
Writes <out>/<case>/{bridge.md,meta.json,data}; a case with a folder already is skipped.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "skillclash"))
import gen_bridges  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", default=os.path.join(HERE, "bridges"))
    p.add_argument("--only", nargs="*")
    p.add_argument("--model")
    args = p.parse_args()
    with open(os.path.join(HERE, "pairs.json")) as f:
        cases = json.load(f)["cases"]
    for case in cases:
        if (args.only and case["id"] not in args.only) or os.path.isdir(os.path.join(args.out, case["id"])):
            continue
        skills = [(os.path.basename(case["files"][k]), os.path.join(HERE, case["files"][k])) for k in "ab"]
        gen_bridges.generate_pair(args.out, case["id"], skills, case["lead"],
                                  "A" if case["lead"] == skills[0][0] else "B", args.model)
        print("generated", case["id"])


if __name__ == "__main__":
    main()
