#!/usr/bin/env python3
"""Generate the blind Bridges of the SKILLCLASH suite: usage: gen_bridges.py [--root DIR] [--only JOB ...] [--model M]

For every job without bridges/<job>/, one `claude -p` call (isolated like truce's own
Bridge drafting) with the Bridge prompt in docs/truce/prompts/bridge.md. It sees only the
two SKILL.md files and the Lead order from leads.json, never the task or the scoring rules.
Over 400 tokens (characters / 4), the shorten prompt runs once. The text is then approved
through the plugin's own `approve` command into bridges/<job>/data, the folder the
benchmark's Bridge arm is seeded from. Each job also gets bridge.md and meta.json.
This spends subscription quota: one call per job, two if shortened.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(HERE, ".."))
import run  # noqa: E402

CAP = 400


def prompt_template(name):
    with open(os.path.join(REPO, "docs", "truce", "prompts", name)) as f:
        text = f.read()
    return re.search(r"## Prompt\n\n```text\n(.*?)\n```", text, re.S).group(1)


def tokens(text):
    return -(-len(text) // 4)


def call_claude(prompt, model):
    """One isolated model call; returns stdout. Its session folder is removed."""
    cwd = os.path.realpath(tempfile.mkdtemp(prefix="truce-bridge-"))
    session = run.session_folder(cwd)
    try:
        cmd = ["claude", "-p", "--setting-sources", "project,local", "--disable-slash-commands",
               "--tools", "", "--no-session-persistence"] + (["--model", model] if model else [])
        env = dict(os.environ, TRUCE_INTERNAL="1")
        env.pop("CLAUDECODE", None)
        proc = subprocess.run(cmd, input=prompt, cwd=cwd, env=env, capture_output=True, text=True, timeout=120)
        if proc.returncode != 0 or not proc.stdout.strip():
            raise SystemExit("claude failed (exit %d): %s" % (proc.returncode, proc.stderr.strip()[-500:]))
        return proc.stdout.strip()
    finally:
        shutil.rmtree(session, ignore_errors=True)
        shutil.rmtree(cwd, ignore_errors=True)


def generate(root, job_id, lead_letter, model):
    jobs = os.path.join(root, "jobs", job_id)
    with open(os.path.join(jobs, "job.json")) as f:
        job = json.load(f)
    skills = [(job[letter], os.path.join(jobs, "skills", job[letter])) for letter in "AB"]
    generate_pair(os.path.join(root, "bridges"), job_id, skills, job[lead_letter], lead_letter, model)


def generate_pair(bridges, key, skills, lead, lead_letter, model):
    """Blind Bridge for one Pair: skills is [(name, folder)] for A and B, lead one of the names.
    Written to bridges/<key>/ (bridge.md, meta.json, data = the plugin's approved data folder)."""
    (name_a, _), (name_b, _) = skills
    other = name_b if lead == name_a else name_a
    text_of_skills = "\n\n".join("===== SKILL: %s =====\n%s" % (n, open(os.path.join(d, "SKILL.md")).read())
                                 for n, d in skills)
    prompt = (prompt_template("bridge.md").replace("{LEAD}", "%s > %s" % (lead, other))
              .replace("{NAMES}", "%s + %s" % (name_a, name_b)).replace("{CAP}", str(CAP))
              .replace("{SKILLS}", text_of_skills))
    text = call_claude(prompt, model)
    shortened = tokens(text) > CAP
    if shortened:
        text = call_claude(prompt_template("shorten.md").replace("{BRIDGE}", text)
                           .replace("{LENGTH}", str(tokens(text))).replace("{CAP}", str(CAP))
                           .replace("{CHARS}", str(CAP * 4)).replace("{TARGET}", str(CAP * 4 * 85 // 100)), model)
    stage = os.path.join(bridges, key + ".tmp")
    shutil.rmtree(stage, ignore_errors=True)
    os.makedirs(os.path.join(stage, "data"))
    with open(os.path.join(stage, "bridge.md"), "w") as f:
        f.write(text + "\n")
    with open(os.path.join(stage, "meta.json"), "w") as f:
        json.dump({"job": key, "lead": lead, "lead_letter": lead_letter, "tokens": tokens(text),
                   "over_cap": tokens(text) > CAP, "shortened": shortened, "model": model}, f, indent=1)
        f.write("\n")
    with tempfile.TemporaryDirectory(prefix="truce-approve-") as cwd:
        for n, d in skills:
            shutil.copytree(d, os.path.join(cwd, ".claude", "skills", n))
        subprocess.run([sys.executable, os.path.join(REPO, "plugins", "truce", "core", "truce.py"), "approve",
                        name_a, name_b, "--lead", lead], input=text, cwd=cwd, text=True, check=True,
                       env=dict(os.environ, CLAUDE_PLUGIN_DATA=os.path.join(stage, "data")),
                       stdout=subprocess.DEVNULL)
    os.replace(stage, os.path.join(bridges, key))


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--root", default=HERE)
    p.add_argument("--only", nargs="*")
    p.add_argument("--model")
    args = p.parse_args()
    with open(os.path.join(args.root, "leads.json")) as f:
        leads = json.load(f)["leads"]
    for job_id in sorted(os.listdir(os.path.join(args.root, "jobs"))):
        if args.only and job_id not in args.only:
            continue
        if os.path.isdir(os.path.join(args.root, "bridges", job_id)):
            continue
        generate(args.root, job_id, leads[job_id], args.model)
        print("generated", job_id)


if __name__ == "__main__":
    main()
