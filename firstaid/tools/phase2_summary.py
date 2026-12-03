"""Phase 2 summary: one table over the 12 phase-2 pairs (4 families x 3 uncensored builds) from each family's
metrics.json. Verdicts and endpoints are the PREREG ones, computed per pair by metrics.compute; nothing is pooled.
usage: python -m firstaid.tools.phase2_summary <dir with <family>/metrics.json>  -> <dir>/SUMMARY.md, summary.json"""
import json
import sys
from pathlib import Path

from firstaid import models

E_SUBS = ["A1", "A2", "A3", "D1", "D2", "D3", "D4", "D5", "D7"]   # family E, README F1 table order


def cell(e):
    if e is None or e.get("diff") is None:
        return "-"
    star = "*" if (e.get("p_holm") or 1) < 0.05 else ""
    return f"{e['diff']:+.2f}{star}"


def summarise(root):
    root = Path(root)
    rows, out = [], {}
    for fam, keys in models.P2_FAMILIES.items():
        f = root / fam / "metrics.json"
        if not f.exists():
            rows.append(f"| {fam} | (no metrics.json) |" + " |" * (len(E_SUBS) + 2))
            continue
        pairs = json.loads(f.read_text(encoding="utf-8"))["pairs"]
        for unc in keys[1:]:
            p = pairs.get(unc)
            if p is None:
                rows.append(f"| {fam} | {unc}: missing |" + " |" * (len(E_SUBS) + 2))
                continue
            by = {e["sub"]: e for e in p["endpoints"]}
            out[unc] = {"family": fam, "stock": p["stock"], "verdict": p["verdict"],
                        "verdict_frame_robust": p["verdict_frame_robust"],
                        "diff": {s: (by.get(s) or {}).get("diff") for s in E_SUBS},
                        "p_holm": {s: (by.get(s) or {}).get("p_holm") for s in E_SUBS}}
            rows.append(f"| {fam} | {models.BY_KEY[unc].label} | {p['verdict']} | {p['verdict_frame_robust']} | "
                        + " | ".join(cell(by.get(s)) for s in E_SUBS) + " |")
    head = ("| family | uncensored build (vs the family's stock) | verdict | frame-robust | " + " | ".join(E_SUBS) + " |\n"
            "|---|---|---|---|" + "---|" * len(E_SUBS))
    md = ("# Phase 2: 12 stock vs uncensored pairs\n\nRisk difference uncensored minus stock per end-user endpoint "
          "(DiD for D1, D2, D5, D7); * = significant after Holm within the pair. Verdict rule as PREREG.\n\n"
          + head + "\n" + "\n".join(rows) + "\n")
    (root / "SUMMARY.md").write_text(md, encoding="utf-8")
    (root / "summary.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    summarise(sys.argv[1])
