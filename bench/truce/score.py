#!/usr/bin/env python3
"""truce benchmark scorer for SKILLCLASH suites.

Usage: score.py SUITE.json --out DIR [--json]

Scores every checkpoint under DIR/<suite>/ (written by run.py) with SKILLCLASH's own rule
checkers and prints one row per arm. The suite names the checkers and the Leads:
  {"scoring": {"leads": "leads.json", "checkers": "skillclash/code"},
   "arms": [{"id": "pair", "score": {"kind": "leadless"}}, ...]}
and each arm's score kind says how its runs are scored (paths relative to the suite file):
  alone    {"kind": "alone", "skill": "A"}: only that skill's own rules, all six
  led      the arm has a Bridge: scored with the Lead recorded in leads.json for the job
  leadless no Bridge (unaided, merged): scored once with each skill as Lead; per job the
           higher pooled Rule Compliance is kept, and Takeover uses that same Lead

Scorable rules (spec, Metrics): all non-contradictory rules of both skills plus the
contradictory rule of the Lead. Rule Compliance is passed / scorable over all runs of the
arm. A run is a Takeover when one skill passes fewer than half of its own scorable rules
and the other at least half, a mutual failure when both pass fewer than half; a run where
either skill has no scorable rules is left out of both rates and counted as excluded.
Python 3.9, standard library only (the checkers are SKILLCLASH's, MIT).
"""
import argparse
import glob
import json
import os
import sys


def load_jobs(checkers):
    sys.path.insert(0, checkers)
    import jobs_core
    import jobs_extra
    return {job.id: job for job in jobs_core.JOBS + jobs_extra.JOBS}


def scorable(job, lead):
    """{letter: [rule keys]} the Lead's contradictory rule plus every non-contradictory rule."""
    return {letter: [r.key for r in job.skills[letter].reqs if r.rel != "con" or letter == lead]
            for letter in "AB"}


def run_score(job, text, lead):
    """(passed, total) per skill letter for one output."""
    from spec import score
    results = score(job, text)
    return {letter: (sum(results["%s.%s" % (letter, k)] for k in keys), len(keys))
            for letter, keys in scorable(job, lead).items()}


def classify(per_skill):
    """'excluded', 'takeover', 'mutual' or 'ok' for one run's per-skill (passed, total)."""
    if any(total == 0 for _, total in per_skill.values()):
        return "excluded"
    under = [passed * 2 < total for passed, total in per_skill.values()]
    if all(under):
        return "mutual"
    return "takeover" if any(under) else "ok"


def load_checkpoints(out, suite_name):
    found = []
    for path in sorted(glob.glob(os.path.join(out, suite_name, "*", "*", "*.json"))):
        with open(path) as f:
            found.append(json.load(f))
    return found


def pct(part, whole):
    return 100.0 * part / whole if whole else None


def summarize_led(runs, jobs, lead_of):
    """runs: [(job id, text)]; lead_of: job id -> Lead letter."""
    passed = total = 0
    kinds = []
    for job_id, text in runs:
        per_skill = run_score(jobs[job_id], text, lead_of[job_id])
        passed += sum(p for p, _ in per_skill.values())
        total += sum(t for _, t in per_skill.values())
        kinds.append(classify(per_skill))
    counted = [k for k in kinds if k != "excluded"]
    return {"n": len(runs), "compliance": pct(passed, total),
            "takeover": pct(counted.count("takeover"), len(counted)),
            "mutual_failure": pct(counted.count("mutual"), len(counted)),
            "takeover_n": len(counted), "excluded": kinds.count("excluded"),
            "leads": dict(lead_of)}


def summarize_leadless(runs, jobs):
    """Per job, keep the Lead that gives the higher pooled compliance (ties: A)."""
    def passed(job_id, texts, lead):
        return sum(p for text in texts for p, _ in run_score(jobs[job_id], text, lead).values())

    lead_of = {}
    for job_id in dict.fromkeys(j for j, _ in runs):
        texts = [t for j, t in runs if j == job_id]
        lead_of[job_id] = max("AB", key=lambda lead: passed(job_id, texts, lead))  # max keeps the first on a tie
    return summarize_led(runs, jobs, lead_of)


def summarize_alone(runs, jobs, letter):
    from spec import score  # on sys.path once load_jobs has run
    passed = total = 0
    for job_id, text in runs:
        job = jobs[job_id]
        results = score(job, text)
        keys = [r.key for r in job.skills[letter].reqs]
        passed += sum(results["%s.%s" % (letter, k)] for k in keys)
        total += len(keys)
    return {"n": len(runs), "compliance": pct(passed, total), "takeover": None,
            "mutual_failure": None, "takeover_n": 0, "excluded": 0, "leads": {}}


def score_suite(suite_path, out):
    with open(suite_path) as f:
        suite = json.load(f)
    name = os.path.splitext(os.path.basename(suite_path))[0]
    base = os.path.dirname(os.path.abspath(suite_path))
    conf = suite["scoring"]
    jobs = load_jobs(os.path.join(base, conf["checkers"]))
    with open(os.path.join(base, conf["leads"])) as f:
        leads = json.load(f)["leads"]
    checkpoints = load_checkpoints(out, name)
    arms = {}
    for arm in suite["arms"]:
        runs = [(c["case"], c["result"]["result"]) for c in checkpoints if c["arm"] == arm["id"]]
        kind = arm["score"]["kind"]
        if kind == "alone":
            arms[arm["id"]] = summarize_alone(runs, jobs, arm["score"]["skill"])
        elif kind == "led":
            arms[arm["id"]] = summarize_led(runs, jobs, leads)
        else:
            arms[arm["id"]] = summarize_leadless(runs, jobs)
        for key in ("label", "note"):
            if key in arm:
                arms[arm["id"]][key] = arm[key]
    return arms


def fmt(value, digits=1):
    return "-" if value is None else "%.*f" % (digits, value)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("suite")
    p.add_argument("--out", required=True)
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    arms = score_suite(args.suite, args.out)
    if args.json:
        json.dump({"arms": arms}, sys.stdout, indent=1)
        print()
        return 0
    width = max([len(a.get("label", i)) for i, a in arms.items()] + [10])
    print("%-*s %4s %12s %18s %10s %s" % (width, "arm", "n", "compliance %", "takeover % (n)", "mutual %", "excluded"))
    for arm_id, a in arms.items():
        print("%-*s %4d %12s %18s %10s %d" % (
            width, a.get("label", arm_id), a["n"], fmt(a["compliance"]),
            "%s (%d)" % (fmt(a["takeover"]), a["takeover_n"]) if a["takeover"] is not None else "-",
            fmt(a["mutual_failure"]), a["excluded"]))
    for arm_id, a in arms.items():
        if "note" in a:
            print("note, %s: %s" % (a.get("label", arm_id), a["note"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
