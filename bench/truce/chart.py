"""Draw the README benchmark chart from results.md.

Reads the SKILLCLASH compliance numbers from results.md and writes a light and
a dark SVG bar chart. `--check` exits 1 if the committed SVGs are out of date.

    python3 bench/truce/chart.py          # regenerate
    python3 bench/truce/chart.py --check  # verify (run by test_chart.py)
"""

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results.md"
OUT = {"light": HERE / "chart-light.svg", "dark": HERE / "chart-dark.svg"}

# results.md arm name -> chart label
BARS = [
    ("pair", "Both skills, no Bridge"),
    ("bridge", "With a truce Bridge"),
    ("SKILLCLASH merged", "Hand-merged skill file"),
]

THEMES = {
    "light": {"text": "#1f2328", "muted": "#59636e", "track": "#eaeef2", "bar": "#8c959f", "win": "#1a7f37"},
    "dark": {"text": "#e6edf3", "muted": "#9198a1", "track": "#21262d", "bar": "#6e7681", "win": "#3fb950"},
}


def read_compliance(text):
    """Return {arm: compliance %} from the SKILLCLASH table in results.md."""
    section = text.split("## SKILLCLASH", 1)[1].split("\n## ", 1)[0]
    found = {}
    for line in section.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) > 3 and cells[0] in dict(BARS):
            found[cells[0]] = float(cells[3])
    missing = [arm for arm, _ in BARS if arm not in found]
    if missing:
        raise ValueError(f"results.md SKILLCLASH table is missing arms: {missing}")
    return found


def render(values, theme):
    c = THEMES[theme]
    width, label_w, bar_w, row_h, top = 640, 190, 370, 44, 56
    height = top + row_h * len(BARS) + 30
    lo = 70.0  # axis starts at 70% so the gaps are readable; stated in the caption
    title = "Rule compliance with two clashing skills active"
    alt = "; ".join(f"{label}: {values[arm]:.1f}%" for arm, label in BARS)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{title}. {alt}">',
        f"<title>{title}. {alt}</title>",
        '<g font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif">',
        f'<text x="0" y="22" font-size="16" font-weight="600" fill="{c["text"]}">{title}</text>',
        f'<text x="0" y="42" font-size="12" fill="{c["muted"]}">'
        f"16 SKILLCLASH pairs, 48 runs per arm. Axis starts at {lo:.0f}%.</text>",
    ]
    for i, (arm, label) in enumerate(BARS):
        y = top + i * row_h
        v = values[arm]
        fill = c["win"] if arm == "bridge" else c["bar"]
        weight = "600" if arm == "bridge" else "400"
        w = bar_w * (v - lo) / (100 - lo)
        parts += [
            f'<text x="0" y="{y + 20}" font-size="13" font-weight="{weight}" fill="{c["text"]}">{label}</text>',
            f'<rect x="{label_w}" y="{y + 6}" width="{bar_w}" height="20" rx="4" fill="{c["track"]}"/>',
            f'<rect x="{label_w}" y="{y + 6}" width="{w:.1f}" height="20" rx="4" fill="{fill}"/>',
            f'<text x="{label_w + bar_w + 10}" y="{y + 21}" font-size="14" font-weight="{weight}" '
            f'fill="{c["text"]}">{v:.1f}%</text>',
        ]
    parts += ["</g>", "</svg>", ""]
    return "\n".join(parts)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="fail if the SVGs are out of date")
    args = ap.parse_args(argv)
    values = read_compliance(RESULTS.read_text(encoding="utf-8"))
    stale = []
    for theme, path in OUT.items():
        svg = render(values, theme)
        if args.check:
            if not path.exists() or path.read_text(encoding="utf-8") != svg:
                stale.append(path.name)
        else:
            path.write_bytes(svg.encode("utf-8"))  # LF on every OS; write_text(newline=) needs 3.10
    if stale:
        print(f"out of date: {', '.join(stale)}; run python3 bench/truce/chart.py", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
