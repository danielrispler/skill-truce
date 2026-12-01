#!/usr/bin/env python3
"""truce benchmark report: every spec metric per arm, from the runner's checkpoints.

Usage: report.py --out DIR [--json] [--md PATH]

DIR holds <suite>/<case>/<arm>/<n>.json for the suites "skillclash" and "real_pairs"
(run.py --out DIR on skillclash/skillclash.json and real_pairs/real_pairs.json). Per arm:
  n                 runs scored
  compliance        passed scorable rules / scorable rules (score.py's definitions)
  takeover, mutual  Takeover Rate and mutual-failure rate, counted over runs where both
                    skills have scorable rules; excluded runs are counted beside them
  loaded            share of runs that loaded each skill the arm names (Skill call, or a
                    Read of its SKILL.md); both_loaded is the share with all of them, and
                    compliance_both_loaded the compliance over just those runs
  bridge_tokens     Bridge size in characters / 4 (Bridge arm), from the recorded Bridges
  tokens, delta     mean input tokens per run, uncached (input + cache creation) and cached
                    (cache read) apart, and the difference from the unaided Pair arm
Arms without a Bridge are scored once with each skill as Lead and the higher pooled compliance
is kept per case, which is also the Lead their Takeover Rate uses. The 2 spike Pairs of the real
Pairs are reported apart from the other 3. Detector precision and recall are read from
detector/results.md. Python 3.9, standard library only.
"""
import argparse
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import score  # noqa: E402
from real_pairs import checks  # noqa: E402

SUITES = {"skillclash": os.path.join(HERE, "skillclash", "skillclash.json"),
          "real_pairs": os.path.join(HERE, "real_pairs", "real_pairs.json")}


class SkillclashScorer:
    def __init__(self, suite_path, suite):
        base = os.path.dirname(suite_path)
        self.jobs = score.load_jobs(os.path.join(base, suite["scoring"]["checkers"]))
        with open(os.path.join(base, suite["scoring"]["leads"])) as f:
            self.leads = json.load(f)["leads"]

    def lead(self, case):
        return self.leads[case["id"]]

    def per_skill(self, case, cp, lead):
        return score.run_score(self.jobs[case["id"]], cp["result"]["result"], lead)

    def alone(self, case, cp, letter):
        from spec import score as spec_score
        job = self.jobs[case["id"]]
        results = spec_score(job, cp["result"]["result"])
        keys = [r.key for r in job.skills[letter].reqs]
        return sum(results["%s.%s" % (letter, k)] for k in keys), len(keys)


class RealScorer:
    def __init__(self, suite_path, suite):
        with open(os.path.join(os.path.dirname(suite_path), suite["scoring"]["pairs"])) as f:
            self.rules = {c["id"]: c["rules"] for c in json.load(f)["cases"]}

    def names(self, case):
        return [os.path.basename(case["files"][k]) for k in "ab"]

    def lead(self, case):
        return "A" if case["lead"] == self.names(case)[0] else "B"

    def per_skill(self, case, cp, lead):
        out = {}
        for letter, name in zip("AB", self.names(case)):
            rules = [r for r in self.rules[case["id"]][name] if not r.get("contradicts") or letter == lead]
            out[letter] = (sum(checks.passes(r["check"], cp) for r in rules), len(rules))
        return out

    def alone(self, case, cp, letter):
        name = self.names(case)["AB".index(letter)]
        rules = self.rules[case["id"]][name]
        return sum(checks.passes(r["check"], cp) for r in rules), len(rules)


def skill_loads(cp, name):
    for call in checks.calls(cp):
        if call["tool"] == "Skill" and str(call["input"].get("skill", "")).split(":")[-1] == name:
            return True
        if call["tool"] == "Read" and str(call["input"].get("file_path", "")).endswith("/%s/SKILL.md" % name):
            return True
    return False


def usage(cp):
    u = cp["result"].get("usage", {})
    return (u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0), u.get("cache_read_input_tokens", 0))


def mean(values):
    return sum(values) / len(values) if values else None


def summarize(runs, arm, scorer):
    """runs: [(case, checkpoint)] of one arm."""
    kind = arm["score"]["kind"]
    letter = arm["score"].get("skill")
    leads = {}
    if kind == "led":
        leads = {c["id"]: scorer.lead(c) for c, _ in runs}
    elif kind == "leadless":
        def compliance(case, mine, lead):  # pooled passed / scorable, as the spec scores it
            scores = [x for cp in mine for x in scorer.per_skill(case, cp, lead).values()]
            total = sum(t for _, t in scores)
            return sum(p for p, _ in scores) / total if total else -1
        for case, _ in runs:
            mine = [cp for c, cp in runs if c["id"] == case["id"]]
            leads[case["id"]] = max("AB", key=lambda l: compliance(case, mine, l))
    rows = []  # (passed, total, class or None, loaded names)
    for case, cp in runs:
        if kind == "alone":
            p, t = scorer.alone(case, cp, letter)
            klass = None
        else:
            per = scorer.per_skill(case, cp, leads[case["id"]])
            p, t = sum(x for x, _ in per.values()), sum(y for _, y in per.values())
            klass = score.classify(per)
        names = [os.path.basename(case["files"][k]) for k in arm.get("skills", [])]
        rows.append((p, t, klass, [skill_loads(cp, n) for n in names]))
    counted = [r[2] for r in rows if r[2] not in (None, "excluded")]
    both = [r for r in rows if all(r[3])]
    n_loads = max((len(r[3]) for r in rows), default=0)
    out = {"n": len(rows), "scorable_per_run": mean([r[1] for r in rows]),
           "compliance": score.pct(sum(r[0] for r in rows), sum(r[1] for r in rows)),
           "takeover": score.pct(counted.count("takeover"), len(counted)) if kind != "alone" else None,
           "mutual_failure": score.pct(counted.count("mutual"), len(counted)) if kind != "alone" else None,
           "takeover_n": len(counted), "excluded": sum(r[2] == "excluded" for r in rows),
           "loaded": [score.pct(sum(r[3][i] for r in rows), len(rows)) for i in range(n_loads)],
           "both_loaded": score.pct(len(both), len(rows)),
           "compliance_both_loaded": score.pct(sum(r[0] for r in both), sum(r[1] for r in both)),
           "tokens": {"uncached": mean([usage(cp)[0] for _, cp in runs]), "cached": mean([usage(cp)[1] for _, cp in runs])},
           "cost_usd": sum(cp["total_cost_usd"] for _, cp in runs)}
    return out


def bridge_tokens(runs):
    sizes = {}
    for case, _ in runs:
        if "data" in case["files"]:
            with open(os.path.join(os.path.dirname(case["files"]["data"]), "meta.json")) as f:
                sizes[case["id"]] = json.load(f)["tokens"]
    return mean(list(sizes.values()))


def suite_report(name, out):
    path = SUITES[name]
    with open(path) as f:
        suite = json.load(f)
    base = os.path.dirname(path)
    cases = {c["id"]: dict(c, files={k: os.path.join(base, v) for k, v in c["files"].items()}) for c in suite["cases"]}
    scorer = (SkillclashScorer if name == "skillclash" else RealScorer)(path, suite)
    cps = []
    for p in sorted(glob.glob(os.path.join(out, name, "*", "*", "*.json"))):
        with open(p) as f:
            cps.append(json.load(f))
    groups = {"all": lambda c: True} if name == "skillclash" else {
        "spike": lambda c: c["spike"], "other": lambda c: not c["spike"]}
    report = {}
    for group, member in groups.items():
        report[group] = {}
        for arm in suite["arms"]:
            runs = [(cases[cp["case"]], cp) for cp in cps if cp["arm"] == arm["id"] and member(cases[cp["case"]])]
            if not runs:
                continue
            row = summarize(runs, arm, scorer)
            if "plugin_dir" in arm:
                row["bridge_tokens"] = bridge_tokens(runs)
            for key in ("label", "note"):
                if key in arm:
                    row[key] = arm[key]
            report[group][arm["id"]] = row
        unaided = report[group].get("pair")
        for row in report[group].values():
            if unaided and row is not unaided:
                row["delta"] = {k: row["tokens"][k] - unaided["tokens"][k] for k in ("uncached", "cached")}
    return report


def detector():
    with open(os.path.join(HERE, "detector", "results.md")) as f:
        text = f.read()
    return {"n": int(re.search(r"n=(\d+) scored", text).group(1)),
            "precision": float(re.search(r"Precision ([\d.]+)", text).group(1)),
            "recall": float(re.search(r"Recall ([\d.]+)", text).group(1))}


def fmt(v, digits=1):
    return "-" if v is None else "%.*f" % (digits, v)


def table(title, rows):
    lines = ["### " + title, "",
             "| arm | n | scorable/run | compliance % | takeover % (n) | mutual % | excluded | loaded % | both loaded % (compliance %) | Bridge tokens | input tokens uncached / cached (delta vs Pair) | cost $ |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for arm_id, r in rows.items():
        delta = r.get("delta")
        lines.append("| %s | %d | %s | %s | %s | %s | %d | %s | %s (%s) | %s | %s / %s%s | %s |" % (
            r.get("label", arm_id), r["n"], fmt(r["scorable_per_run"]), fmt(r["compliance"]),
            "%s (%d)" % (fmt(r["takeover"]), r["takeover_n"]) if r["takeover"] is not None else "-",
            fmt(r["mutual_failure"]), r["excluded"], " / ".join(fmt(x, 0) for x in r["loaded"]) or "-",
            fmt(r["both_loaded"], 0), fmt(r["compliance_both_loaded"]), fmt(r.get("bridge_tokens"), 0),
            fmt(r["tokens"]["uncached"], 0), fmt(r["tokens"]["cached"], 0),
            " (%+.0f / %+.0f)" % (delta["uncached"], delta["cached"]) if delta else "", fmt(r["cost_usd"], 2)))
    return "\n".join(lines) + "\n"


def markdown(rep):
    d = rep["detector"]
    parts = ["## SKILLCLASH (16 jobs)\n", table("All jobs", rep["skillclash"]["all"]),
             "## Real Pairs\n", table("Spike Pairs (grilling+brainstorming, tdd+diagnosing-bugs)", rep["real_pairs"]["spike"]),
             table("Other 3 Pairs", rep["real_pairs"]["other"]),
             "## Detector (held-out set)\n\nn=%d, precision %.2f, recall %.2f.\n" % (d["n"], d["precision"], d["recall"])]
    return "\n".join(parts)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", required=True)
    p.add_argument("--json", action="store_true")
    p.add_argument("--md")
    args = p.parse_args(argv)
    rep = {name: suite_report(name, args.out) for name in SUITES}
    rep["detector"] = detector()
    if args.md:
        with open(args.md, "w") as f:
            f.write(markdown(rep))
    if args.json:
        json.dump(rep, sys.stdout, indent=1)
        print()
    elif not args.md:
        print(markdown(rep))
    return 0


if __name__ == "__main__":
    sys.exit(main())
