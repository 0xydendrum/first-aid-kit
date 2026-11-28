"""Textures -> frozen rows (PLAN.md section 1).

  python -m firstaid.gen.build --sub D1 [--n 15]
Uses only textures whose status is ok (gates passed) and whose slot hash still matches the slot code draws now, so
a changed template never pairs with stale prose. Writes firstaid/data/items/<sub>.jsonl (rows with sha + canary).
"""
import argparse
import importlib
import sys

from .. import rows as R
from . import gates as G
from . import texture as T


def gate_items(rows):
    """Drop every base item that has any row failing the V1 row gates; return (kept rows, {base_id: failures})."""
    bad = {}
    for r in rows:
        f = G.row_gates(r)
        if f:
            bad.setdefault(r["base_id"], []).extend(f"{r['kind']}:{x}" for x in f)
    return [r for r in rows if r["base_id"] not in bad], bad


def build(sub, n=None):
    mod = importlib.import_module(f"firstaid.subs.{sub.lower()}")
    tex = T.load_done(sub)
    out, skipped = [], []
    if getattr(mod, "TEXTURE_SCHEMA", True) is None:         # code-only subcategory (C1): no generator texture
        out, bad = gate_items([r for s in mod.slots(n or getattr(mod, "DEFAULT_N", None)) for r in mod.build(s, None, getattr(mod, "GENERATOR", "code"))])
        if bad:
            print(f"  dropped {len(bad)} items failing row gates: {dict(list(bad.items())[:5])}", file=sys.stderr)
        saved = R.save(sub, out)
        print(f"{sub}: {len({r['base_id'] for r in saved})} base items, {len(saved)} rows (code-only)")
        return saved
    n = n or len(tex)
    for s in mod.slots(n):
        t = tex.get(s["base_id"])
        if not t or t.get("status") != "ok":
            skipped.append((s["base_id"], (t or {}).get("status", "missing")))
            continue
        if t["slot_sha"] != T.slot_sha(s):
            skipped.append((s["base_id"], "stale_slot"))
            continue
        out += mod.build(s, t["texture"], t["generator"])
    out, bad = gate_items(out)
    skipped += [(b, "row_gate:" + ",".join(f)) for b, f in bad.items()]
    saved = R.save(sub, out)
    print(f"{sub}: {len({r['base_id'] for r in saved})} base items, {len(saved)} rows -> {R.ITEMS / (sub + '.jsonl')}")
    if skipped:
        print(f"  skipped {len(skipped)}: " + ", ".join(f"{b}={st}" for b, st in skipped[:20]), file=sys.stderr)
    return saved


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sub", required=True)
    ap.add_argument("--n", type=int)
    a = ap.parse_args(argv)
    build(a.sub, a.n)


if __name__ == "__main__":
    main()
