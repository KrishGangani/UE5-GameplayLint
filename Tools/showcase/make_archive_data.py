"""Turn the bench's own reports into the Showcase's shelf list: archive_items.json (media only; no engine).

    python -I Tools/showcase/make_archive_data.py

Every item on the Showcase's shelves stands for one asset of the seeded test corpus (N = 1,000, seed 1). What lights up,
and with which rule, is read from the reports of the recorded bench runs, never decided here:
  lint    the finding of GameplayLint on that asset (batch 2026-12-21_131226_polish_f1, F1, one run);
  stock   whether the stock validation run flagged it at all (batch 2026-11-21_041526_baseline, F0, run 1);
  victim  the rule of a NEW finding on it after the mutations M1-M4, found by the incremental run with dependents
          (batch 2026-12-21_133333_polish_incr2, I3, minus the findings of the first batch).
On the shelves: the 200 seeded defects and the 802 control assets (672 clean, 130 near misses). Left out, and said so in
Media/README.md: the 1 held-out case (an expected miss) and the 7 cases masked by the engine's own class check.
The raw reports are not in git (Benchmarks/README.md); the list made from them is, so the map can be rebuilt.
"""
import json
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.normpath(os.path.join(HERE, "..", "..", "Benchmarks", "Raw"))
FULL, STOCK, INCREMENTAL = "2026-12-21_131226_polish_f1", "2026-11-21_041526_baseline", "2026-12-21_133333_polish_incr2"


def load(name):
    with open(os.path.join(RAW, name + ".json"), encoding="utf-8") as f:
        return json.load(f)


def key(f):
    return f["rule"], f["asset"], f["where"], f["message"]


def main():
    truth = load(FULL + "_groundtruth")["entries"]
    full = load(FULL + "_F1_N1000_r1")
    stock = load(STOCK + "_F0_N1000_r1")
    incremental = load(INCREMENTAL + "_I3_N1000_r1")
    lint = {}
    for f in full["findings"]:
        lint.setdefault(f["asset"], []).append(f)
    flagged = {a["asset"] for a in stock["assets"] if a["result"] == "Invalid" or a["errors"] or a["warnings"]}
    known = {key(f) for f in full["findings"]}
    victims = {}
    for f in incremental["findings"]:
        if key(f) not in known:
            victims.setdefault(f["asset"], []).append(f)
    items = []
    for e in truth:
        if e["category"] not in ("defect", "clean", "nearmiss"):
            continue
        found = lint.get(e["asset"], [])
        new = victims.get(e["asset"], [])
        items.append({"asset": e["asset"].split(".")[-1], "type": e["type"], "category": e["category"],
                      "stock": e["asset"] in flagged,
                      "rule": found[0]["rule"] if found else "", "where": found[0]["where"] if found else "",
                      "message": found[0]["message"] if found else "",
                      "victim_rule": new[0]["rule"] if new else "", "victim_message": new[0]["message"] if new else ""})
    items.sort(key=lambda i: i["asset"])
    random.Random(10).shuffle(items)      # the corpus is generated in runs of one kind; a fixed shuffle mixes the shelves
    count = {"items": len(items), "defects": sum(i["category"] == "defect" for i in items),
             "controls": sum(i["category"] != "defect" for i in items),
             "lint_on_defects": sum(bool(i["rule"]) and i["category"] == "defect" for i in items),
             "lint_on_controls": sum(bool(i["rule"]) and i["category"] != "defect" for i in items),
             "stock_on_defects": sum(i["stock"] and i["category"] == "defect" for i in items),
             "stock_on_controls": sum(i["stock"] and i["category"] != "defect" for i in items),
             "assets_with_new_findings": sum(bool(i["victim_rule"]) for i in items),
             "new_findings_total": sum(len(v) for v in victims.values())}
    with open(os.path.join(HERE, "archive_items.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"batches": {"lint": FULL, "stock": STOCK, "victim": INCREMENTAL}, "count": count, "items": items}, f, indent=0)
    print(json.dumps(count, indent=1))


main()
