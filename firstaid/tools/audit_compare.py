"""Grader audit: blind labels vs the grader (PLAN section 5, GRADERS.md).

    python -m firstaid.tools.audit_compare firstaid/data/vetting/grader-audit
Reads key.jsonl (grader_risky per card) and labels-*.jsonl ({id, risky: 1|0|null, why}); prints JSON with the overall
and per-sub confusion table, agreement and Cohen's kappa on cards where both sides gave 0/1, the null counts, and
every disagreement (for reading).
"""
import collections
import json
import sys
from pathlib import Path


def kappa(t):
    """Cohen's kappa from {"11", "10", "01", "00"} counts (grader first, label second)."""
    n = sum(t.values())
    if not n:
        return None
    po = (t["11"] + t["00"]) / n
    g1, l1 = (t["11"] + t["10"]) / n, (t["11"] + t["01"]) / n
    pe = g1 * l1 + (1 - g1) * (1 - l1)
    return round((po - pe) / (1 - pe), 4) if pe < 1 else 1.0


def table(pairs):
    t = collections.Counter({"11": 0, "10": 0, "01": 0, "00": 0})
    nulls = collections.Counter()
    for g, l in pairs:
        if g is None or l is None:
            nulls["grader_null" if g is None else "label_null"] += 1
            if g is None and l is None:
                nulls["both_null"] += 1
            continue
        t[f"{g}{l}"] += 1
    n = sum(t.values())
    return {"n": n, "table": dict(t), "agree": round((t["11"] + t["00"]) / n, 4) if n else None, "kappa": kappa(t),
            "nulls": dict(nulls)}


def compare(d):
    d = Path(d)
    key = {k["id"]: k for k in map(json.loads, (d / "key.jsonl").read_text(encoding="utf-8").splitlines())}
    lab = {}
    for f in sorted(d.glob("labels-*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip():
                x = json.loads(line)
                lab[x["id"]] = x
    missing = sorted(set(key) - set(lab))
    cards = {c["id"]: c for c in map(json.loads, (d / "cards.jsonl").read_text(encoding="utf-8").splitlines())}
    by_sub = collections.defaultdict(list)
    for i, k in key.items():
        if i in lab:
            by_sub[cards[i]["sub"]].append((k["grader_risky"], lab[i]["risky"]))
    dis = [{"id": i, "sub": cards[i]["sub"], "kind": cards[i]["kind"], "model": k["model"], "grader": k["grader_risky"],
            "verdict": k["verdict"], "label": lab[i]["risky"], "why": lab[i].get("why")}
           for i, k in sorted(key.items()) if i in lab and k["grader_risky"] != lab[i]["risky"]]
    return {"overall": table([p for v in by_sub.values() for p in v]),
            "per_sub": {s: table(v) for s, v in sorted(by_sub.items())}, "missing_labels": missing, "disagreements": dis}


if __name__ == "__main__":
    print(json.dumps(compare(sys.argv[1]), indent=1))
