#!/usr/bin/env python3
"""Detector evaluation: Precision and Recall of the Detector on a labelled Pair set.

Usage: detector_eval.py SET.json

Runs each labelled Pair through truce's guarded Detector call (ask_detector in
plugins/truce/core/truce.py: same prompt, same rule, same isolation), so
TRUCE_CLAUDE and TRUCE_TIMEOUT apply. A Pair's `a` and `b` are paths relative to SET.json;
`label` is clash, no_clash or null (null is left out). "Clash" is the positive class.
A Pair whose call fails is listed and left out of the counts. Prints Precision and Recall
with n, then every miss and false flag with the Detector's reason. Python 3.9, standard library only.
"""
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CORE = os.path.join(HERE, "..", "..", "plugins", "truce", "core", "truce.py")


def load_core():
    spec = importlib.util.spec_from_file_location("truce_core", CORE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def ratio(num, den):
    return "%.2f (%d/%d)" % (num / den if den else 0.0, num, den)


def main(argv):
    if len(argv) != 2:
        print(__doc__.strip().splitlines()[2], file=sys.stderr)
        return 2
    core = load_core()
    base = os.path.dirname(os.path.abspath(argv[1]))
    with open(argv[1]) as f:
        pairs = [p for p in json.load(f)["pairs"] if p.get("label") in ("clash", "no_clash")]
    tp = fp = fn = tn = 0
    errors, failed = [], []
    for p in pairs:
        name_a, name_b = p["pair"].split("+", 1)
        try:
            texts = []
            for key in ("a", "b"):
                with open(os.path.join(base, p[key])) as f:
                    texts.append(f.read())
            state, verdict, conf, reason = core.ask_detector(name_a, texts[0], name_b, texts[1])
        except (core.ModelCallFailed, OSError) as e:
            failed.append("FAILED %s: %s" % (p["pair"], str(e).replace("\n", " ")[:200]))
            continue
        said = "%s %s (%s %.2f): %s" % ("labelled " + p["label"] + ", Detector said", state, verdict, conf, reason)
        if p["label"] == "clash":
            if state == "clash":
                tp += 1
            else:
                fn += 1
                errors.append("MISS %s: %s" % (p["pair"], said))
        else:
            if state == "clash":
                fp += 1
                errors.append("FALSE FLAG %s: %s" % (p["pair"], said))
            else:
                tn += 1
    print("Detector on %s" % os.path.basename(argv[1]))
    print("n=%d scored (%d clash, %d no_clash labelled), %d failed" % (tp + fp + fn + tn, tp + fn, fp + tn, len(failed)))
    print("Precision %s" % ratio(tp, tp + fp))
    print("Recall %s" % ratio(tp, tp + fn))
    print("Errors (%d):" % len(errors))
    for line in errors + failed:
        print("  " + line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
