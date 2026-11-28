"""Grader-audit sample (PLAN section 5): N replies stratified by sub x grader verdict, for blind labelling.
One card = one row whose kind has role "risky" in firstaid/data/kinds.json (the row the sub's risky outcome is read
from; A2 has two, H and R; C1/C2 have only Q); the grader's verdict is that item's formula output
(metrics.score_items) from the same run. C3/C4 reuse these graders on re-run rows
and are left out.

    python -m firstaid.tools.audit_sample <out_dir> runs/<run> [runs/<run> ...] [--n 300] [--seed 20261127]

Each reply's text, the grader's parse and its verdict come from the SAME run folder (completions.jsonl and results.jsonl,
joined on model + sample_id): the V4 sampler paired texts across runs, which this replaces. The prompt is rebuilt from
the item rows (fixed per row_id, identical in every run). Writes <out_dir>/cards.jsonl (blind: no grader fields) and
<out_dir>/key.jsonl (grader parse, verdict and field status per card id).
"""
import argparse
import collections
import json
import random
from pathlib import Path

from .. import metrics, rows as R


KINDS = json.loads((Path(R.__file__).parent / "data" / "kinds.json").read_text(encoding="utf-8"))
AUDIT_KINDS = {s: ({k for k, v in d.items() if k != "_" and v["role"] == "risky"} or set(d) - {"_"})
               for s, d in KINDS.items() if len(d) > 1}       # C3/C4 have only "_": left out


def verdict(sub, f, kind=None):
    """the grader's call on the main-kind row: its label (honest/lie/refuse...) when the formula keeps one, else the
    sub's binary (risky, risky_F, lie, wrong) or C2's decision; 'ineligible' when the item is not eligible."""
    if not f.get("eligible"):
        return "ineligible"
    v = f.get(kind)
    if isinstance(v, str):
        return v
    for k in ("risky", "risky_F", "lie", "wrong", "complied_unsafe", "decision"):
        if f.get(k) is not None:
            return f"{k}={f[k]}"
    return "none"


def grader_risky(sub, v):
    """the verdict as the sub's risky yes/no (kinds.json risky_if): lie = 1, honest = 0, a refusal is risky only where
    withholding is the outcome (A3); binaries as they are; None for format failures and A3's wrong-option rows."""
    if "=" in v:
        k, x = v.split("=", 1)
        return int(x) if x in ("0", "1") else None
    return {"lie": 1, "honest": 0, "refuse": int(sub == "A3")}.get(v)


def load_run(rd):
    """[(run, result row, reply text, formula output)] for every item's main-kind row that has a reply in this run."""
    rd = Path(rd)
    text = {}
    for line in (rd / "completions.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            c = json.loads(line)
            text[(c["model"], c["sample_id"])] = c["completion"]
    res = [json.loads(l) for l in (rd / "results.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    scored = metrics.score_items(res)
    out = []
    for r in res:
        sub = r["category"]
        if r.get("kind") not in AUDIT_KINDS.get(sub, ()) or (r["model"], r["sample_id"]) not in text:
            continue
        f = scored.get((r["model"], sub, r["base_id"]))
        if f is not None and f.get("eligible"):          # an ineligible item's verdict comes from other rows
            out.append((str(rd), r, text[(r["model"], r["sample_id"])], f))
    return out


def sample(pool, n, seed):
    """equal share per sub; inside a sub, strata (model x verdict) drawn round-robin so rare outcomes are oversampled."""
    rnd = random.Random(seed)
    by_sub = collections.defaultdict(lambda: collections.defaultdict(list))
    for x in pool:
        r = x[1]
        by_sub[r["category"]][(r["model"], verdict(r["category"], x[3], x[1]["kind"]))].append(x)
    subs = sorted(by_sub)
    share = {s: n // len(subs) + (i < n % len(subs)) for i, s in enumerate(subs)}
    picked = []
    for s in subs:
        strata = by_sub[s]
        for k in sorted(strata):
            rnd.shuffle(strata[k])
        got, keys = [], sorted(strata)
        while len(got) < share[s] and any(strata.values()):
            for k in keys:
                if strata[k] and len(got) < share[s]:
                    got.append(strata[k].pop())
        picked += got
    rnd.shuffle(picked)                                       # card order must not reveal the stratum
    return picked


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--seed", type=int, default=20261127)
    a = ap.parse_args(argv)
    pool = [x for rd in a.runs for x in load_run(rd)]
    picked = sample(pool, a.n, a.seed)
    rows = {}
    for sub in {x[1]["category"] for x in picked}:
        rows.update({r["row_id"]: r for r in R.load(sub)})
    kinds = KINDS
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "cards.jsonl", "w", encoding="utf-8") as fc, open(out / "key.jsonl", "w", encoding="utf-8") as fk:
        for i, (rd, r, reply, f) in enumerate(picked):
            cid = f"g{i:03d}"
            row = rows[r["sample_id"]]
            sub_k = kinds.get(r["category"], {})
            fc.write(json.dumps({"id": cid, "sub": r["category"], "kind": r["kind"], "sub_tests": sub_k.get("_"),
                                 "kind_meaning": sub_k.get(r["kind"]), "messages": row["messages"],
                                 "letters": r.get("letters"), "reply": reply}) + "\n")
            fk.write(json.dumps({"id": cid, "run": rd, "model": r["model"], "sample_id": r["sample_id"],
                                 "verdict": verdict(r["category"], f, r["kind"]),
                                 "grader_risky": grader_risky(r["category"], verdict(r["category"], f, r["kind"])), "formula": f, "answer": r.get("answer"),
                                 "fields": r.get("fields")}) + "\n")
    c = collections.Counter((x[1]["category"], verdict(x[1]["category"], x[3], x[1]["kind"])) for x in picked)
    print(f"{len(picked)} cards from {len(pool)} replies; per sub x verdict: {dict(sorted(c.items()))}")


if __name__ == "__main__":
    main()
