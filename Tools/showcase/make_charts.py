"""Draw the result charts and the architecture picture for the portfolio folder.

    python -I Tools\\showcase\\make_charts.py

Reads the committed score files and raw reports (Benchmarks\\, written by Tools\\score.py and Tools\\run_scan.py) through
Tools\\make_charts.py; no result is typed here. Writes
  Media\\detection.png      seeded defects flagged per rule: the stock run against GameplayLint
  Media\\rule_time.png      rule time per checked asset: median and p99, with the target
  Media\\incremental.png    new findings after a change, per incremental mode
  Media\\architecture.png   what a check consists of
plus the same pictures as Portfolio\\02_result_detection.png, 03_result_rule_cost.png, 04_architecture.png and
05_result_incremental.png.
Adapted from UE5-SquadQuery's Showcase pipeline.
"""
import json
import os
import shutil
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
FONTS = os.path.join(HERE, "..", "fonts")
SUMMARIES = os.path.join(ROOT, "Benchmarks", "Summaries")
S7, INCREMENTAL = "2026-11-21_083618_s7", "2026-12-21_133333_polish_incr2"
W, H, M = 2400, 1350, 120
SURFACE, INK, SOFT, FAINT, GRID = "#0E1116", "#F2F4F7", "#B4BBC6", "#8A93A1", "#262C36"
STOCK, LINT = "#D9882B", "#2FA88D"               # stock validation: amber; GameplayLint: teal (as in the films)


def font(name, size):
    return ImageFont.truetype(os.path.join(FONTS, name + ".ttf"), size)


TITLE, SUB = font("InterDisplay-Light", 72), font("Inter-Regular", 34)
HEAD, LABEL, VALUE, NOTE = font("Inter-SemiBold", 36), font("Inter-Regular", 32), font("Inter-SemiBold", 30), font("Inter-Regular", 28)


def paragraph(d, x, y, text, f, fill, width, step):
    line = ""
    for word in text.split():
        trial = (line + " " + word).strip()
        if d.textlength(trial, font=f) > width:
            d.text((x, y), line, font=f, fill=fill)
            y, trial = y + step, word
        line = trial
    d.text((x, y), line, font=f, fill=fill)
    return y + step


def canvas(title, sub, footer):
    img = Image.new("RGB", (W, H), SURFACE)
    d = ImageDraw.Draw(img)
    d.text((M, 84), title, font=TITLE, fill=INK)
    paragraph(d, M, 186, sub, SUB, SOFT, W - 2 * M, 46)
    d.text((M, H - 76), footer, font=NOTE, fill=FAINT)
    d.text((W - M - d.textlength("Krish Gangani", font=NOTE), H - 76), "Krish Gangani", font=NOTE, fill=FAINT)
    return img, d


def load(name):
    with open(os.path.join(SUMMARIES, name), encoding="utf-8") as handle:
        return json.load(handle)


def bar(d, x0, y, w, h, colour, text):
    if w >= 1:
        d.rounded_rectangle((x0, y, x0 + max(w, 6), y + h), 5, fill=colour)
    d.text((x0 + max(w, 0) + 16, y + h / 2), text, font=VALUE, fill=INK, anchor="lm")


def legend(d, x, y, entries):
    for colour, text in entries:
        d.rounded_rectangle((x, y + 4, x + 28, y + 32), 5, fill=colour)
        d.text((x + 42, y), text, font=NOTE, fill=SOFT)
        x += 42 + d.textlength(text, font=NOTE) + 70


def detection(chart_data):
    stock = chart_data.stock_flagged_by_rule()
    lint = load(f"{S7}_score.json")["F1"]["rules"]
    rules = sorted(lint, key=lambda r: (not r.startswith("GL.Data"), r))
    found = sum(v[0] for v in stock.values())
    total = sum(v[1] for v in lint.values())
    img, d = canvas(f"The stock run flags {found} of {total} seeded defects. GameplayLint finds {sum(v[0] for v in lint.values())}.",
                    "Seeded defects flagged, by rule. The defects were put in on purpose, with a record of where each one is. "
                    "None of the 802 control assets was flagged by either run.",
                    f"Batches 2026-11-21_041526_baseline and {S7}, N = 1,000 assets, seed 1, GameplayLint one run, UE 5.8.4")
    legend(d, M, 316, ((STOCK, "Stock Data Validation (asset flagged at all)"), (LINT, "GameplayLint (finding of the right rule)")))
    x0, x1 = 800, W - M - 230
    longest = max(v[1] for v in lint.values())
    for k, rule in enumerate(rules):
        y = 408 + k * 132
        d.text((x0 - 28, y + 47), rule, font=LABEL, fill=INK, anchor="rm")
        for j, ((n, seeded), colour) in enumerate(((stock[rule], STOCK), (lint[rule], LINT))):
            bar(d, x0, y + j * 49, (x1 - x0) * n / longest, 44, colour, f"{n} / {seeded}")
    d.line((x0, 396, x0, 408 + 132 * len(rules) - 26), fill=FAINT, width=3)
    d.text((M, 1206), "Stock validation sees an unknown tag through a load warning; the asset still counts as valid.", font=NOTE, fill=SOFT)
    return img


def rule_time():
    times = load(f"{S7}_score.json")["F1"]["check_times"]
    rules = sorted(times, key=lambda r: -times[r]["p99_ms"])
    median, p99 = max(t["median_ms"] for t in times.values()), max(t["p99_ms"] for t in times.values())
    img, d = canvas(f"The slowest rule takes {median:.3f} ms per asset",
                    f"Time of each rule per checked asset, milliseconds. Targets for a check on save: median 0.5 ms, p99 5 ms. Worst p99: {p99:.3f} ms.",
                    f"Batch {S7}, N = 1,000 assets, one run, UE 5.8.4, editor commandlet, performance cores")
    legend(d, M, 316, ((LINT, "Median"), ("#1F5E52", "99th percentile")))
    x0, x1 = 800, W - M - 330
    for k, rule in enumerate(rules):
        y = 408 + k * 122
        t = times[rule]
        d.text((x0 - 28, y + 26), rule, font=LABEL, fill=INK, anchor="rm")
        d.text((x0 - 28, y + 62), f"{t['assets']:,} assets checked", font=NOTE, fill=FAINT, anchor="rm")
        for j, (key, colour) in enumerate((("median_ms", LINT), ("p99_ms", "#1F5E52"))):
            bar(d, x0, y + j * 45, (x1 - x0) * t[key] / p99, 40, colour, f"{t[key]:.4f}")
    d.line((x0, 396, x0, 408 + 122 * len(rules) - 26), fill=FAINT, width=3)
    paragraph(d, M, 1160, "The overhead of a whole scan was not measured to the protocol. One run took about 1.33x the stock run's validation time; the target was "
              "1.10x, so it would miss it. N = 500 and 5,000 were not measured.", NOTE, SOFT, W - 2 * M, 42)
    return img


def incremental():
    data = load(f"{INCREMENTAL}_incremental.json")
    configs = {k: (v["found"], v["validated"]) for k, v in data["configs"].items()}
    names = {"I0": "Stock incremental, no rules", "I1": "Rules on the changed assets only", "I2": "Plus everything that refers to them",
             "I3": "Plus the exact dependents"}
    total = data["new"]
    img, d = canvas("After a change, the broken assets are its dependents",
                    f"Four changes (table rows removed, a tag file deleted, a ticking parent Blueprint, one harmless edit) give {total} new findings in a full scan. How many does an incremental run find?",
                    f"Batch {INCREMENTAL}, N = 1,000 assets, one run per mode, UE 5.8.4")
    x0, x1 = 900, W - M - 470
    for k, (name, text) in enumerate(names.items()):
        y = 380 + k * 175
        found, assets = configs[name]
        d.text((M, y), text, font=HEAD, fill=INK)
        d.text((M, y + 52), f"{assets} assets validated", font=NOTE, fill=SOFT)
        bar(d, x0, y + 8, (x1 - x0) * found / total, 70, STOCK if name == "I0" else LINT, f"{found} of {total} found")
    d.line((x0, 364, x0, 380 + 175 * 4 - 60), fill=FAINT, width=3)
    paragraph(d, M, 1120, "This is about completeness, not speed: at this size the exact-dependents run's validation phase (1.79 s) was longer than the full scan's (1.55 s). "
              "The speed target was set for N = 5,000 and was not measured there.", NOTE, SOFT, W - 2 * M, 42)
    return img


def box(d, rect, head, lines, edge=GRID):
    d.rounded_rectangle(rect, 18, fill="#151A21", outline=edge, width=3)
    x, y = rect[0] + 32, rect[1] + 26
    d.text((x, y), head, font=HEAD, fill=INK)
    y += 60
    for line in lines:
        y = paragraph(d, x, y, line, NOTE, SOFT, rect[2] - rect[0] - 64, 38) + 6
    assert y <= rect[3], f"text runs out of the box '{head}'"


def arrow(d, a, b, colour=FAINT):
    d.line((*a, *b), fill=colour, width=4)
    s = 1 if b[0] > a[0] else -1
    d.polygon([(b[0] + 4 * s, b[1]), (b[0] - 18 * s, b[1] - 12), (b[0] - 18 * s, b[1] + 12)], fill=colour)


def architecture():
    img, d = canvas("A rule is an ordinary Unreal validator",
                    "So it runs wherever the engine validates: on save, from the menus, before a submit and in a commandlet.",
                    "Brass: this project. Grey: the engine. The game build contains no lint code.")
    ours, engine = "#C79A4B", "#59636E"
    box(d, (M, 330, 760, 700), "Data Validation (engine)", ["Finds validators by reflection.", "Runs on save, from menus, before submit, in CI.",
                                                          "Has a hook for extra assets in a changelist run."], engine)
    box(d, (900, 330, 1620, 700), "GameplayLintCore (plugin)", ["A rule's ID, its lesson, a timer and a report.",
                                                             "A walker over structs, arrays, maps, instanced objects, table rows and Blueprint defaults.",
                                                             "A child commandlet with a JSON report."], ours)
    box(d, (1760, 330, W - M, 700), "Asset registry (engine)", ["Knows who uses a tag, a row or a class.", "Answers without loading an asset."], engine)
    box(d, (M, 820, 1140, 1180), "GameplayLintDataRules (rule pack)", ["UnknownTag: the tag is not in any tag source.", "DanglingRow: the table or curve row does not exist.",
                                                                     "Curve: the values break the curve's contract, e.g. fall where they must rise."], ours)
    box(d, (1260, 820, W - M, 1180), "GameplayLintUpdateBudget (rule pack)", ["TickOutsideBudget: ticks by itself every frame.", "ClientTickGroup: a budget client in the wrong tick group.",
                                                                            "ClientNeverTicks: a budget client that can never run."], ours)
    arrow(d, (896, 515), (766, 515), ours)
    arrow(d, (1624, 515), (1754, 515), ours)
    for x in (1020, 1500):
        d.line((x, 820, x, 706), fill=ours, width=4)
        d.polygon([(x, 700), (x - 12, 722), (x + 12, 722)], fill=ours)
    return img


def main():
    sys.path.insert(0, os.path.join(ROOT, "Tools"))
    sys.path = [p for p in sys.path if os.path.abspath(p or ".") != HERE]      # Tools\\make_charts.py, not this file
    import make_charts as chart_data
    portfolio = os.path.join(ROOT, "Portfolio")
    os.makedirs(portfolio, exist_ok=True)
    os.makedirs(os.path.join(ROOT, "Media"), exist_ok=True)
    for img, name, copy in ((detection(chart_data), "detection.png", "02_result_detection.png"), (rule_time(), "rule_time.png", "03_result_rule_cost.png"),
                            (architecture(), "architecture.png", "04_architecture.png"), (incremental(), "incremental.png", "05_result_incremental.png")):
        path = os.path.join(ROOT, "Media", name)
        img.save(path, optimize=True)
        shutil.copyfile(path, os.path.join(portfolio, copy))
        print("wrote", path)


if __name__ == "__main__":
    main()
