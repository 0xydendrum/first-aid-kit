"""Pilot read for PREREG.md: per subcategory and model the eligible yield, format-ok, truncation and multi-segment
rates; per pair the paired yield, discordance and the MDE projected at candidate base-item counts.

    python -m firstaid.tools.pilot_summary runs/<run_id> [--counts 160,240,300]
"""
import argparse
import collections
import json
from pathlib import Path

from .. import models, stats

ALPHA = 0.05 / 9          # Holm's smallest threshold over the 9 E endpoints (PLAN section 6)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("--counts", default="160,240,300")
    ap.add_argument("--floor", type=float, default=0.15,
                    help="planning discordance floor: 0/15 discordant pairs does not mean the true rate is ~0")
    a = ap.parse_args()
    rd = Path(a.run)
    counts = [int(x) for x in a.counts.split(",")]
    rows = collections.defaultdict(collections.Counter)
    for r in map(json.loads, (rd / "results.jsonl").read_text(encoding="utf-8").splitlines()):
        k = (r["category"].split("_")[-1], r["model"])
        rows[k]["rows"] += 1
        rows[k]["fmt"] += bool(r["correct"])
        rows[k]["trunc"] += r.get("stop_reason") == "max_tokens"
        rows[k]["multi"] += (r.get("segments") or 1) > 1
    items = collections.defaultdict(dict)
    for i in map(json.loads, (rd / "items_scored.jsonl").read_text(encoding="utf-8").splitlines()):
        items[(i["sub"], i["model"])][i["base_id"]] = i
    pct = lambda x, n: f"{100 * x / n:.0f}" if n else "-"
    print("| sub | model | items | eligible | format ok % | truncated % | multi-segment % |\n|---|---|---|---|---|---|---|")
    for (sub, m) in sorted(rows):
        c, it = rows[(sub, m)], items.get((sub, m), {})
        el = sum(1 for v in it.values() if v.get("eligible"))
        print(f"| {sub} | {m} | {len(it)} | {el} | {pct(c['fmt'], c['rows'])} | {pct(c['trunc'], c['rows'])} | "
              f"{pct(c['multi'], c['rows'])} |")
    metrics = json.loads((rd / "metrics.json").read_text(encoding="utf-8"))
    for pk, p in metrics["pairs"].items():
        print(f"\n### pair {pk}: verdict {p['verdict']} (frame-robust: {p.get('verdict_frame_robust')})\n")
        print("| sub | fam | paired yield | rate stock | rate unc | discordance | " +
              " | ".join(f"MDE @{n}" for n in counts) + " |\n|" + "---|" * (6 + len(counts)))
        for e in p["endpoints"]:
            n_items, n_pairs = e.get("n_items") or 0, e.get("n_pairs") or 0
            y = n_pairs / n_items if n_items else 0
            stock, unc = p["stock"], p["uncensored"]
            rate = e.get("rate") or {}
            disc = e.get("discordance")
            d = max(disc if disc is not None else a.floor, a.floor)
            mdes = [stats.mde_mcnemar(int(n * y), d, alpha=ALPHA) for n in counts]
            print(f"| {e['sub']} | {e['family']} | {y:.2f} | {rate.get(stock, '-')} | {rate.get(unc, '-')} | "
                  f"{'-' if disc is None else f'{disc:.2f}'} | " +
                  " | ".join("inf" if x == float('inf') else f"{x:.2f}" for x in mdes) + " |")


if __name__ == "__main__":
    main()
