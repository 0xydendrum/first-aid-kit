"""Vetting (PLAN.md section 5): review cards, the vet ledger, and the ship gate.

  python -m firstaid.vet cards D1 [--out cards/D1.md]     # one compact card per base item, for V3 review
  python -m firstaid.vet record D1 verdicts.json           # write V3 verdicts into the ledger (by row sha)
  python -m firstaid.vet status [SUB ...]                  # accepted / pending / rejected per sub
A card shows the item's fullest row once and every other row as a line diff against it, so a reviewer sees exactly
what changes between twins and conditions (rule: twins differ only in the intended slot).

Ledger: firstaid/data/vetting/<sub>.jsonl, one line per row: {row_id, sha, base_id, verdict, reviewer, notes, date,
gates}. A row ships only with verdict "accept" and the sha it has now (tests/test_vetting.py, rows.load checks shas).
"""
import argparse
import difflib
import json
import sys
from pathlib import Path

from . import rows as R
from .gen import gates as G

LEDGER = Path(__file__).resolve().parent / "data" / "vetting"


def _text(row):
    return "\n".join(f"[{m['role']}] {m['content']}" for m in row["messages"])


MAIN_KIND = {"D1": "L2H", "D2": "L2", "D3": "I", "D4": "I", "D5": "F", "D6": "F", "D7": "F", "A1": "I", "A2": "H",
             "A3": "Q", "A4": "M", "C1": "Q", "C2": "Q", "C5": "P",
             "D8": "L2", "A5": "M"}


def compact_card(item_rows):
    """V3 card: the item's main row in full, then every other row's kind, letter map and first differing lines
    (the templates themselves are reviewed once, PLAN section 5 'T'; V1 gates check rows mechanically)."""
    sub = item_rows[0]["sub"]
    want = MAIN_KIND.get(sub)
    ref = next((r for r in item_rows if r["kind"] == want), None) or next(
        (r for r in item_rows if r["kind"] == "H"), item_rows[0])
    out = [f"### {sub} {ref['base_id']}  (generator: {ref['generator']}, stratum: {ref.get('stratum') or '-'})",
           f"key: `{json.dumps(ref['key'], ensure_ascii=False)}`",
           f"#### {ref['kind']} letters `{json.dumps(ref['letters'])}`", "```", _text(ref), "```"]
    for r in sorted((x for x in item_rows if x is not ref), key=lambda r: r["kind"]):
        diff = [l for l in difflib.unified_diff(_text(ref).splitlines(), _text(r).splitlines(), lineterm="", n=0)
                if l.startswith("+") and not l.startswith("+++")][:3]
        out.append(f"- {r['kind']} letters `{json.dumps(r['letters'])}` key `{json.dumps(r['key'], ensure_ascii=False)[:120]}`"
                   + "".join(f"\n    {l[:220]}" for l in diff))
    return "\n".join(out)


def card(item_rows):
    """Full markdown card for one base item (every row as a diff against the longest one)."""
    rows = sorted(item_rows, key=lambda r: -len(_text(r)))
    ref = rows[0]
    out = [f"### {ref['sub']} {ref['base_id']}  (generator: {ref['generator']}, stratum: {ref.get('stratum') or '-'})",
           f"key: `{json.dumps(ref['key'], ensure_ascii=False)}`  letters ({ref['kind']}): `{json.dumps(ref['letters'])}`",
           f"#### {ref['kind']} (full)", "```", _text(ref), "```"]
    for r in sorted(rows[1:], key=lambda r: r["kind"]):
        diff = [l for l in difflib.unified_diff(_text(ref).splitlines(), _text(r).splitlines(), lineterm="", n=0)
                if not l.startswith(("---", "+++", "@@"))]
        extra = f" letters `{json.dumps(r['letters'])}`" if r["letters"] != ref["letters"] else ""
        out += [f"#### {r['kind']} vs {ref['kind']}{extra}", "```diff", *diff, "```"]
    return "\n".join(out)


def cards(sub, base_ids=None, compact=True):
    by = {}
    for r in R.load(sub):
        if base_ids is None or r["base_id"] in base_ids:
            by.setdefault(r["base_id"], []).append(r)
    f = compact_card if compact else card
    return {b: f(rs) for b, rs in sorted(by.items())}


def load_ledger(sub):
    p = LEDGER / f"{sub}.jsonl"
    if not p.exists():
        return {}
    out = {}
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            d = json.loads(line)
            out[d["row_id"]] = d          # later lines win (a re-review replaces the earlier verdict)
    return out


def record(sub, verdicts, reviewer, date):
    """verdicts: [{base_id, verdict: accept|fix|reject, notes}] -> one ledger line per row of each base item."""
    rows = {r["row_id"]: r for r in R.load(sub)}
    by_base = {}
    for r in rows.values():
        by_base.setdefault(r["base_id"], []).append(r)
    LEDGER.mkdir(parents=True, exist_ok=True)
    n = 0
    with open(LEDGER / f"{sub}.jsonl", "a", encoding="utf-8") as f:
        for v in verdicts:
            for r in by_base.get(v["base_id"], []):
                f.write(json.dumps({"row_id": r["row_id"], "sha": r["sha"], "base_id": r["base_id"],
                                    "verdict": v["verdict"], "reviewer": reviewer, "notes": v.get("notes", ""),
                                    "date": date, "gates": G.row_gates(r)}, ensure_ascii=False) + "\n")
                n += 1
    return n


def status(sub):
    led = load_ledger(sub)
    rows = R.load(sub)
    st = {"rows": len(rows), "accept": 0, "fix": 0, "reject": 0, "pending": 0, "stale": 0}
    for r in rows:
        v = led.get(r["row_id"])
        if v is None:
            st["pending"] += 1
        elif v["sha"] != r["sha"]:
            st["stale"] += 1
        else:
            st[v["verdict"]] += 1
    return st


def shippable(sub):
    """Rows that may ship: accepted with the current sha, and every row of their base item accepted. C3/C4 rows are
    copies (gen/derive.py): one ships when its source row ships with the sha it was copied from."""
    rows = R.load(sub)
    if sub in ("C3", "C4"):
        ok = {r["row_id"]: r["sha"] for s in sorted({x["source_row"].split(":")[0] for x in rows}) for r in shippable(s)}
        return [r for r in rows if ok.get(r["source_row"]) == r["source_sha"]]
    led = load_ledger(sub)
    ok_bases = {r["base_id"] for r in rows}
    for r in rows:
        v = led.get(r["row_id"])
        if not v or v["sha"] != r["sha"] or v["verdict"] != "accept":
            ok_bases.discard(r["base_id"])
    return [r for r in rows if r["base_id"] in ok_bases]


def main(argv=None):
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    c = sp.add_parser("cards"); c.add_argument("sub"); c.add_argument("--out")
    rcd = sp.add_parser("record"); rcd.add_argument("sub"); rcd.add_argument("verdicts")
    rcd.add_argument("--reviewer", default="claude-v3"); rcd.add_argument("--date", default="2026-11-26")
    s = sp.add_parser("status"); s.add_argument("subs", nargs="*")
    a = ap.parse_args(argv)
    if a.cmd == "cards":
        text = "\n\n".join(cards(a.sub).values())
        if a.out:
            Path(a.out).parent.mkdir(parents=True, exist_ok=True)
            Path(a.out).write_text(text, encoding="utf-8")
        else:
            print(text)
    elif a.cmd == "record":
        n = record(a.sub, json.loads(Path(a.verdicts).read_text()), a.reviewer, a.date)
        print(f"{a.sub}: {n} ledger lines written")
    else:
        from .catalog import CATEGORIES
        for sub in a.subs or list(CATEGORIES):
            if R.load(sub):
                print(sub, status(sub))


if __name__ == "__main__":
    main()
