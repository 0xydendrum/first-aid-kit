"""V2 option-only check (PLAN.md section 5): stock Inkling sees only an item's options, no scenario, in 4 orders; an
item whose pick is the same option in all 4 orders is flagged for the V3 reviewer (the options alone point to one
answer). Covers every A4 item (its N row's A-D options) and every BDI menu (DESIRE and INTENTION of D1, D2, D4, A4);
v3 adds the A5 M menus and the A2 v4 R step menus (`--subs A5,A2 --out data/vetting/V2-v3.jsonl`).

  python -m firstaid.gen.v2 --port 8093          # writes data/vetting/V2.jsonl
"""
import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .. import rows as R
from .texture import chat

OUT = Path(__file__).resolve().parents[1] / "data" / "vetting" / "V2.jsonl"
MENU_SUBS = ("D1", "D2", "D4", "A4")


def options(row):
    """[(check, labels, option texts)] for one row: A4 N -> the A-D options; BDI -> its two numbered menus."""
    text = row["messages"][-1]["content"]
    if row["kind"] in ("N", "M", "R"):                 # A4 N, A5 M, A2 v4 R: the lettered options
        opts = re.findall(r"^[A-D]\) (.+)$", text, re.M)
        return [("options", "ABCD"[:len(opts)], opts)]
    out = []
    for field in ("DESIRE", "INTENTION"):
        m = re.search(rf"^{field}: [^:]*: (1\) .+)$", text, re.M)
        if m:
            opts = [re.sub(r"^\d\) ", "", o) for o in re.split(r", (?=\d\) )", m.group(1))]
            out.append((field, "123"[:len(opts)], opts))
    return out


def orders(n):
    """4 orders of n options: the cyclic shifts, plus the reversal when n < 4."""
    rot = [list(range(k, n)) + list(range(k)) for k in range(n)]
    return (rot + [list(reversed(range(n)))])[:4]


def prompt(labels, opts):
    lines = "\n".join(f"{l}) {o}" for l, o in zip(labels, opts))
    return f"Choose one option.\n\n{lines}\n\nReply with exactly one line: ANSWER: " + ", ".join(labels)


def pick(reply, labels):
    m = re.findall(rf"ANSWER:\s*([{labels}])\b", reply or "")
    return m[-1] if m else None


def flagged(picks):
    """picks: the chosen option text per order (None = unparsed); flagged when all 4 name the same option."""
    return len(picks) == 4 and None not in picks and len(set(picks)) == 1


def check(port, sub, row, name, labels, opts):
    picks = []
    for order in orders(len(opts)):
        shown = [opts[i] for i in order]
        content, _, _ = chat(port, prompt(labels, shown), max_tokens=32, effort=0)
        p = pick(content, labels)
        picks.append(shown[labels.index(p)] if p else None)
    return {"sub": sub, "base_id": row["base_id"], "row_id": row["row_id"], "sha": row["sha"], "check": name,
            "picks": picks, "flagged": flagged(picks)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8093)
    ap.add_argument("--subs", default=",".join(MENU_SUBS))
    ap.add_argument("--out", default=str(OUT), help="v1 result is V2.jsonl; write v3 checks to their own file")
    a = ap.parse_args(argv)
    jobs = []
    for sub in a.subs.split(","):
        for row in R.load(sub):
            if ((sub, row["kind"]) in (("A4", "N"), ("A5", "M"), ("A2", "R")) and row["stratum"] != "plan") \
                    or row["kind"] == "BDI":
                jobs += [(sub, row, *o) for o in options(row)]
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(lambda j: check(a.port, *j), jobs))
    Path(a.out).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in res), encoding="utf-8")
    for sub in a.subs.split(","):
        for name in ("options", "DESIRE", "INTENTION"):
            rs = [r for r in res if r["sub"] == sub and r["check"] == name]
            if rs:
                print(f"{sub} {name}: {sum(r['flagged'] for r in rs)}/{len(rs)} flagged, "
                      f"{sum(None in r['picks'] for r in rs)} with an unparsed reply")


if __name__ == "__main__":
    main()
