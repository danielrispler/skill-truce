"""Tests for the real Pairs' benchmark data: pins, Leads, contradictory-rule tags and checks.

Run: python3 -m unittest discover -s bench/truce
"""
import json
import os
import re
import unittest

from . import checks

HERE = os.path.dirname(os.path.abspath(__file__))
SPIKE_PAIRS = {"grilling+brainstorming", "tdd+diagnosing-bugs"}


def load(*path):
    with open(os.path.join(HERE, *path)) as f:
        return json.load(f)


CASES = load("pairs.json")["cases"]


def skills_of(case):
    return [os.path.basename(case["files"][k]) for k in ("a", "b")]


def attribution():
    """Skill name -> {upstream, path, commit, license} from the ATTRIBUTION.md table."""
    rows = {}
    with open(os.path.join(HERE, "ATTRIBUTION.md")) as f:
        for line in f:
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if line.startswith("|") and len(cells) == 5 and cells[0] not in ("Skill", "") \
                    and not set(cells[0]) <= set("-: "):
                rows[cells[0].strip("`")] = dict(zip(("upstream", "path", "commit", "license"), cells[1:]))
    return rows


class RealPairsTest(unittest.TestCase):
    def test_each_case_pins_two_skills_a_project_and_a_lead(self):
        self.assertEqual(len(CASES), 5)
        for case in CASES:
            with self.subTest(case=case["id"]):
                a, b = skills_of(case)
                self.assertEqual(case["id"], a + "+" + b)
                for key in ("a", "b"):
                    self.assertTrue(os.path.isfile(os.path.join(HERE, case["files"][key], "SKILL.md")))
                self.assertTrue(os.path.isdir(os.path.join(HERE, case["files"]["project"])))
                self.assertTrue(case["prompt"].strip())
                self.assertIn(case.get("lead"), (a, b), "Lead must be one of the Pair's skills")
                self.assertTrue(case.get("lead_reason", "").strip(), "Lead needs a recorded reason")
                self.assertEqual(case["spike"], case["id"] in SPIKE_PAIRS)

    def test_every_pinned_skill_records_upstream_commit_and_license(self):
        self.assertTrue(os.path.isfile(os.path.join(HERE, "ATTRIBUTION.md")), "no attribution file")
        rows = attribution()
        pinned = sorted(os.listdir(os.path.join(HERE, "skills")))
        self.assertEqual(sorted(rows), pinned)
        for name, row in rows.items():
            with self.subTest(skill=name):
                self.assertRegex(row["upstream"], r"^https://github\.com/[\w.-]+/[\w.-]+$")
                self.assertRegex(row["commit"], r"^`?[0-9a-f]{40}`?$")
                self.assertTrue(row["path"].strip("`").endswith("/" + name))
                m = re.match(r"^(MIT|Apache-2\.0) \(\[[^\]]+\]\(([^)]+)\)\)$", row["license"])
                self.assertTrue(m, "license must be 'MIT ([text](path))' or 'Apache-2.0 (...)': %r" % row["license"])
                self.assertTrue(os.path.isfile(os.path.join(HERE, m.group(2))), "license text missing")

    def test_every_rule_has_a_known_check(self):
        for case in CASES:
            for skill in skills_of(case):
                rules = case["rules"][skill]
                with self.subTest(case=case["id"], skill=skill):
                    self.assertGreaterEqual(len(rules), 2, "each skill needs its rules listed")
                    for rule in rules:
                        self.assertTrue(rule["rule"].strip())
                        self.assertIn(rule["check"]["type"], checks.TYPES, rule["id"])

    def test_every_check_passes_and_fails_on_samples_written_for_it(self):
        for case in CASES:
            with self.subTest(case=case["id"]):
                self.check_samples(case)

    def check_samples(self, case):
        path = os.path.join(HERE, "samples", case["id"] + ".json")
        self.assertTrue(os.path.isfile(path), "no samples for " + case["id"])
        samples = load(path)
        ids = {"%s:%s" % (s, r["id"]): r for s in skills_of(case) for r in case["rules"][s]}
        self.assertEqual(sorted(samples), sorted(ids), "samples must match the rules one to one")
        for rid, rule in ids.items():
            self.assertIn(rule["check"]["type"], checks.TYPES, rid)
            for expect in ("pass", "fail"):
                self.assertTrue(samples[rid].get(expect), "%s has no %s sample" % (rid, expect))
                for i, sample in enumerate(samples[rid][expect]):
                    with self.subTest(rule=rid, sample="%s[%d]" % (expect, i)):
                        self.assertIs(checks.passes(rule["check"], sample), expect == "pass")

    def test_contradiction_tags_cite_a_rule_in_the_other_skill(self):
        for case in CASES:
            a, b = skills_of(case)
            ids = {s: {r["id"] for r in case["rules"][s]} for s in (a, b)}
            tags = {("%s:%s" % (s, r["id"]), c) for s in (a, b)
                    for r in case["rules"][s] for c in r.get("contradicts", [])}
            with self.subTest(case=case["id"]):
                for skill in (a, b):
                    self.assertTrue(any(r.get("contradicts") for r in case["rules"][skill]),
                                    "%s has no contradictory rule tagged" % skill)
                for rule, cited in tags:
                    owner = rule.split(":")[0]
                    other_skill, _, other_rule = cited.partition(":")
                    self.assertEqual(other_skill, b if owner == a else a, "%s must cite the other skill" % rule)
                    self.assertIn(other_rule, ids[other_skill], "%s cites unknown rule %s" % (rule, cited))
                    self.assertIn((cited, rule), tags, "%s -> %s is not tagged both ways" % (rule, cited))


if __name__ == "__main__":
    unittest.main()
