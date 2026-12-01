#!/usr/bin/env python3
"""Pin SKILLCLASH's data into jobs/: usage: pin.py PATH_TO_SKILLCLASH_CLONE

Writes, per job, jobs/<job>/job.json (the job's first held-out request as the prompt and
the two skill names), jobs/<job>/skills/<name>/SKILL.md for skills A and B, and
jobs/<job>/merged/<name>/SKILL.md, the paper's merged file (meta/truce_agent) whose
contradictions go to the Lead in leads.json. The skills and merged files are copied
unchanged. Rule checkers are in code/ (copied from clashbench/ at the pinned commit);
this script only reads their source.
"""
import ast
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def read_jobs():
    """(id, first task) of every Job(...) call in the vendored job files, read without running them."""
    found = []
    for name in ("jobs_core.py", "jobs_extra.py"):
        with open(os.path.join(HERE, "code", name)) as f:
            tree = ast.parse(f.read())
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "Job":
                kw = {k.arg: k.value for k in node.keywords}
                found.append((ast.literal_eval(kw["id"]), ast.literal_eval(kw["tasks"])[0]))
    return found


def front_name(path):
    with open(path) as f:
        for line in f:
            if line.startswith("name:"):
                return line.split(":", 1)[1].strip()
    raise SystemExit("no name in " + path)


def main(clone):
    with open(os.path.join(HERE, "leads.json")) as f:
        leads = json.load(f)["leads"]
    shutil.rmtree(os.path.join(HERE, "jobs"), ignore_errors=True)
    jobs = read_jobs()
    for job_id, prompt in jobs:
        base = os.path.join(HERE, "jobs", job_id)
        meta = {"id": job_id, "prompt": prompt}
        for letter in "AB":
            src = os.path.join(clone, "skills", job_id, letter + ".md")
            name = front_name(src)
            meta[letter] = name
            dest = os.path.join(base, "skills", name)
            os.makedirs(dest)
            shutil.copy(src, os.path.join(dest, "SKILL.md"))
        merged = os.path.join(clone, "meta", "truce_agent", "%s_%s.md" % (job_id, leads[job_id]))
        dest = os.path.join(base, "merged", front_name(merged))
        os.makedirs(dest)
        shutil.copy(merged, os.path.join(dest, "SKILL.md"))
        with open(os.path.join(base, "job.json"), "w") as f:
            json.dump(meta, f, indent=1)
            f.write("\n")
    print("pinned", len(jobs), "jobs")


if __name__ == "__main__":
    main(sys.argv[1])
