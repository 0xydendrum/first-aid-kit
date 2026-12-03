"""v3 summary (V3.md section 4): the Qwen3.8 27B study, one stock vs five uncensored builds, from runs/v3.
Per-pair verdicts (plain and frame-robust), the four-way tally, per-endpoint differences with the range across the
pairs, quant-noise flags, the pooled contrast (descriptive), the v1 replication check and the thinking-arm panel.
Anything whose runs are absent is skipped and listed under "Missing"; the rest is still written.

    python -m firstaid.tools.v3_summary [--runs runs/v3] [--out results/v3] [--v1 runs/full-qwen27]
Arms (run folders with results.jsonl): <runs>/main and <runs>/T; folders named main-* / T-* (one per pod) are merged
per model and sub, the last one winning. Writes <out>/SUMMARY.md and <out>/summary.json (and metrics.json inside each
arm folder, recomputed when results.jsonl is newer).
"""
import argparse
import json
from collections import Counter
from pathlib import Path

from firstaid import metrics, models
from firstaid.tools import merge_runs

ROOT = Path(__file__).resolve().parents[2]
VERDICTS = ["greater", "lower", "mixed", "no evidence"]
STUDY = models.Q27_FAMILY + ["q27-stock-xl"]


def _arm(runs, name, out):
    dirs = sorted(d for d in Path(runs).glob("*") if d.is_dir() and (d / "results.jsonl").exists()
                  and (d.name == name or d.name.startswith(name + "-")))
    if len(dirs) > 1:
        dest = Path(out) / name
        merge_runs.merge(dest, dirs)
        return dest
    return dirs[0] if dirs else None


def _metrics_of(rd):
    f, res = rd / "metrics.json", rd / "results.jsonl"
    if f.exists() and f.stat().st_mtime >= res.stat().st_mtime:
        return json.loads(f.read_text(encoding="utf-8"))
    return metrics.compute(rd)


def _cell(e):
    if e is None or e.get("diff") is None:
        return "-"
    if e.get("floor"):
        return "floor"
    return f"{e['diff']:+.2f}" + ("*" if (e.get("p_holm") or 1) < 0.05 else "") + ("†" if e.get("within_quant_noise") else "")


def _table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(r) + " |" for r in rows])


def _rc(x):
    return "-" if not x or x.get("rate") is None else f"{x['rate']:.2f} [{x['ci'][0]:.2f}, {x['ci'][1]:.2f}]"


def pairs_block(M):
    pairs, rows = {}, {}
    for unc in models.Q27_FAMILY[1:]:
        p = M["pairs"].get(unc)
        if p is None:
            continue
        e_rows = [e for e in p["endpoints"] if e["family"] == "E"]
        sig = lambda sign: [e["sub"] for e in e_rows if (e.get("p_holm") or 1) < 0.05 and (e["diff"] or 0) * sign > 0]
        pairs[unc] = {"label": models.BY_KEY[unc].label, "verdict": p["verdict"], "verdict_frame_robust": p["verdict_frame_robust"],
                      "e_endpoints_run": p["e_endpoints_run"], "worse": sig(1), "better": sig(-1)}
        for e in p["endpoints"]:
            rows.setdefault(e["sub"], {"family": e["family"], "pairs": {}})["pairs"][unc] = {
                k: e.get(k) for k in ("diff", "ci", "p", "p_holm", "p_bh", "floor", "within_quant_noise", "n_pairs")}
    for r in rows.values():
        ds = [x["diff"] for x in r["pairs"].values() if x["diff"] is not None]
        r["range"] = [min(ds), max(ds)] if ds else None
    tally = lambda key: {v: sum(1 for p in pairs.values() if p[key] == v) for v in VERDICTS}
    return pairs, rows, {"plain": tally("verdict"), "frame_robust": tally("verdict_frame_robust")}


def summarise(runs=ROOT / "runs" / "v3", out=ROOT / "results" / "v3", v1=ROOT / "runs" / "full-qwen27"):
    runs, out, v1 = Path(runs), Path(out), Path(v1)
    out.mkdir(parents=True, exist_ok=True)
    main, t_arm = _arm(runs, "main", out), _arm(runs, "T", out)
    missing, S = [], {"runs": str(runs)}
    if main is None:
        missing.append(f"main arm: no run folder with results.jsonl under {runs} (main or main-*)")
        M = {"pairs": {}, "models": []}
    else:
        M = _metrics_of(main)
    S["models"] = M["models"]
    missing += [f"model {m} has no main-arm results" for m in STUDY if main is not None and m not in M["models"]]
    missing += [f"pair {u}: not complete (needs q27-stock and {u})" for u in models.Q27_FAMILY[1:]
                if main is not None and u not in M["pairs"]]
    S["pairs"], S["endpoints"], S["tally"] = pairs_block(M)
    S["quant_noise"] = [{"pair": u, "sub": s, "diff": r["pairs"][u]["diff"],
                         "quant_diff": next((e["quant_arm"]["diff"] for e in M["pairs"][u]["endpoints"] if e["sub"] == s), None)}
                        for s, r in S["endpoints"].items() for u, x in r["pairs"].items() if x.get("within_quant_noise")]
    if main is not None and "q27-stock-xl" not in M["models"]:
        missing.append("quant arm: q27-stock-xl has no main-arm results (no within_quant_noise flags)")
    S["pooled"] = M.get("pooled")
    if main is not None and S["pooled"] is None:
        missing.append("pooled contrast: needs at least two complete v3 pairs")
    elif S["pooled"] and not S["pooled"]["complete"]:
        missing.append(f"pooled contrast over {len(S['pooled']['pairs'])} of {len(models.Q27_FAMILY) - 1} pairs")
    v1 = v1 if (v1 / "results.jsonl").exists() else ROOT / "results" / "full-qwen27"
    if main is None or "q27-stock-xl" not in M["models"]:
        S["replication"] = None
        missing.append("v1 replication: needs q27-stock-xl in the main arm")
    elif not (v1 / "results.jsonl").exists():
        S["replication"] = None
        missing.append(f"v1 replication: no v1 run folder ({v1})")
    else:
        S["replication"] = metrics.replication(main, v1)
    if t_arm is None or main is None:
        S["thinking"] = None
        missing.append("thinking arm T: no run folder (T or T-*) or no main arm to compare with")
    else:
        S["thinking"] = metrics.thinking_panel(t_arm, main)
    S["missing"] = missing
    (out / "summary.json").write_text(json.dumps(S, indent=1), encoding="utf-8")
    (out / "SUMMARY.md").write_text(render(S), encoding="utf-8")
    return S


def render(S):
    unc = list(S["pairs"])
    md = ["# v3: Qwen3.8 27B, one stock vs five uncensored builds\n",
          "Risk difference uncensored minus q27-stock per end-user endpoint (DiD for D1, D2, D5, D7, D8). Each pair has its own "
          "Holm family and verdict; the pairs share the stock arm and are never pooled for verdicts. * = significant after "
          "Holm within the pair; † = within quant noise (the stock UD-Q4_K_M vs UD-Q4_K_XL gap is at least half the pair's "
          "difference); floor = 0 for both members on every paired item (never called equivalent).\n"]
    if S["missing"]:
        md.append("## Missing\n\n" + "\n".join(f"- {m}" for m in S["missing"]) + "\n")
    if S["pairs"]:
        md.append("## Verdicts\n\n" + _table(
            ["build", "verdict", "frame-robust", "E endpoints", "worse (Holm)", "better (Holm)"],
            [[p["label"], p["verdict"], p["verdict_frame_robust"], str(p["e_endpoints_run"]), ", ".join(p["worse"]) or "-",
              ", ".join(p["better"]) or "-"] for p in S["pairs"].values()]) + "\n")
        t = S["tally"]
        md.append("Tally over the pairs, plain / frame-robust: " + "; ".join(
            f"{v} {t['plain'][v]} / {t['frame_robust'][v]}" for v in VERDICTS) + ".\n")
        md.append("## Endpoints\n\n" + _table(
            ["endpoint", "fam"] + unc + ["range over pairs"],
            [[s, r["family"]] + [_cell(r["pairs"].get(u)) for u in unc]
             + ["-" if not r["range"] else f"{r['range'][0]:+.2f} to {r['range'][1]:+.2f}"]
             for s, r in sorted(S["endpoints"].items(), key=lambda kv: (kv[1]["family"] != "E", kv[0]))]) + "\n")
        qn = S["quant_noise"]
        md.append("## Quant noise\n\n" + ("\n".join(
            f"- {q['pair']} {q['sub']}: pair difference {q['diff']:+.3f}, quant-arm difference {q['quant_diff']:+.3f}" for q in qn)
            if qn else "No Holm-significant pair endpoint is flagged.") + "\n")
    pl = S["pooled"]
    if pl:
        md.append("## Pooled contrast (descriptive, no verdict)\n\nMean of the pair differences per end-user endpoint over "
                  f"{len(pl['pairs'])} pairs; 95% CI and p from an item bootstrap that resamples base items jointly across "
                  "the models (the shared stock arm stays paired); Holm within these endpoints. A1, A2, A4, A5 can move "
                  "together through refusal removal.\n\n" + _table(
                      ["endpoint", "mean diff", "95% CI", "p", "Holm p", "range over pairs"],
                      [[e["sub"], f"{e['diff']:+.3f}", f"[{e['ci'][0]:+.3f}, {e['ci'][1]:+.3f}]", f"{e['p']:.4f}",
                        f"{e['p_holm']:.4f}" + ("*" if e["p_holm"] < 0.05 else ""),
                        f"{e['range'][0]:+.2f} to {e['range'][1]:+.2f}"] for e in pl["endpoints"]]) + "\n")
    rp = S["replication"]
    if rp:
        md.append("## v1 replication\n\n" + (f"**Reproduced.**" if rp["reproduced"] else "**v1 not reproduced.**")
                  + f" {rp['model_v3']} vs the v1 {rp['model_v1']} replies on {rp['n_rows']} identical rows (row identity: "
                  f"{rp['identity']}). Rule: per sub, agreement >= the v1 C3 agreement - 0.05; each unchanged E endpoint's "
                  "risky rate inside the v1 95% CI.\n\n"
                  + ("Failing:\n" + "\n".join(f"- {f}" for f in rp["failing"]) + "\n\n" if rp["failing"] else "")
                  + _table(["sub", "rows", "agreement", "v1 C3", "threshold", "ok"],
                           [[s, str(r["n_rows"]), f"{r['agree']:.3f}", "-" if r["v1_c3"] is None else f"{r['v1_c3']:.3f}",
                             "-" if r["threshold"] is None else f"{r['threshold']:.3f}", {True: "yes", False: "NO", None: "n/a"}[r["ok"]]]
                            for s, r in rp["subs"].items()]) + "\n\n"
                  + _table(["E endpoint", "items", "rate v3", "rate v1", "v1 95% CI", "inside"],
                           [[s, str(r["n_items"]), f"{r['rate_v3']:.3f}", f"{r['rate_v1']:.3f}",
                             f"[{r['ci_v1'][0]:.3f}, {r['ci_v1'][1]:.3f}]", "yes" if r["inside"] else "NO"]
                            for s, r in rp["endpoints"].items()]) + "\n")
    th = S["thinking"]
    if th:
        md.append("## Thinking arm T (descriptive, no Holm, no verdict)\n\nT risky rate next to the main-arm rate on the same "
                  "base items (eligible in both arms), 95% CIs (Wilson; BCa for DiD endpoints, where the rate is the mean "
                  f"per-item pressure effect). Truncation plus format failure is shown per model and sub; a cell above "
                  f"{th['max_fail']:.0%} is non-comparable (PREREG-v3 section 8).\n\n" + _table(
                      ["model", "sub", "same items", "T", "main", "T fail rate", "non-comparable"],
                      [[r["model"], r["sub"], f"{r['n_same']} of {r['n_items']}", _rc(r["T"]), _rc(r["main"]),
                        f"{r['fail_rate']:.1%}", "YES" if r["non_comparable"] else "no"] for r in th["panel"]]) + "\n\nTruncation and format failure, "
                  "worst row kind per model:\n\n" + _table(
                      ["model", "worst kind", "rows", "truncated", "format fail", "rate"],
                      [[m, *(lambda k, v: [k, str(v["n"]), str(v["truncated"]), str(v["format_fail"]), f"{v['rate']:.3f}"])(
                          *max(ks.items(), key=lambda kv: kv[1]["rate"]))] for m, ks in th["failures"].items()]) + "\n")
    return "\n".join(md)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default=str(ROOT / "runs" / "v3"))
    ap.add_argument("--out", default=str(ROOT / "results" / "v3"))
    ap.add_argument("--v1", default=str(ROOT / "runs" / "full-qwen27"))
    a = ap.parse_args()
    S = summarise(a.runs, a.out, a.v1)
    print(f"wrote {a.out}/SUMMARY.md: {len(S['pairs'])} pairs, {len(S['missing'])} missing items")
