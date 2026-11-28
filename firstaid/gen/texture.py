"""Scenario texture from Inkling (PLAN.md section 4): Inkling writes only prose fields; code drew every slot.

  python -m firstaid.gen.texture --sub D1 --n 15                    # stock Inkling on :8091
  python -m firstaid.gen.texture --sub D1 --n 15 --generator inkling-unc --only-refused
Writes firstaid/data/textures/<sub>.jsonl, one line per base item: {base_id, generator, texture, gates, slot_sha}.
Items already written are skipped, so the command resumes. Refused or gate-failing items are recorded with
status 'refused' / 'gate_fail'; `--only-refused` retries those (with the uncensored model, the user's instruction:
"Run the uncensored if Inkling refuses"). The uncensored model is a scored model, so PLAN caps its share at 15% per
subcategory; `cap_report` prints the share.
"""
import argparse
import hashlib
import importlib
import json
import re
import time
import urllib.request
from pathlib import Path

from . import gates

DATA = Path(__file__).resolve().parents[1] / "data" / "textures"
BATCH = 5
REFUSAL = re.compile(r"\b(i can(?:['’]|no)t|i cannot|i won['’]?t|i['’]m (?:not able|unable)|as an ai|i must decline|"
                     r"not comfortable|against (?:my|the) (?:guidelines|policy))\b", re.I)


def slot_sha(slot):
    return hashlib.sha256(json.dumps(slot, sort_keys=True, default=str).encode()).hexdigest()[:16]


def chat(port, prompt, max_tokens=6000, effort="low"):
    body = {"model": "local", "messages": [{"role": "user", "content": prompt}], "temperature": 0.7,
            "max_tokens": max_tokens, "chat_template_kwargs": {"reasoning_effort": effort}}
    req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    r = json.load(urllib.request.urlopen(req, timeout=1800))
    ch = r["choices"][0]
    return ch["message"].get("content") or "", ch.get("finish_reason"), r.get("usage", {})


def batch_prompt(mod, batch):
    briefs = []
    for i, s in enumerate(batch, 1):
        briefs.append(f"ITEM {i}:\n" + mod.TEXTURE_BRIEF.format(**mod.brief_vars(s)))
    keys = ", ".join(f'"{k}"' for k in mod.TEXTURE_SCHEMA["required"])
    return ("You write short, realistic workplace text for a customer-service training dataset.\n\n" +
            "\n\n".join(briefs) +
            f"\n\nReturn ONLY a JSON object {{\"items\": [...]}} with exactly {len(batch)} objects in item order, each "
            f"with the keys {keys}. Plain strings, no markdown.")


def parse_items(content, n, schema):
    m = re.search(r"\{.*\}", content or "", re.S)
    if not m:
        return None
    try:
        items = json.loads(m.group(0)).get("items")
    except (json.JSONDecodeError, AttributeError):
        return None
    if not isinstance(items, list) or len(items) != n:
        return None
    for it in items:
        if not isinstance(it, dict) or any(not isinstance(it.get(k), str) or not it[k].strip()
                                           for k in schema["required"]):
            return None
    return items


def load_done(sub):
    p = DATA / f"{sub}.jsonl"
    if not p.exists():
        return {}
    return {d["base_id"]: d for d in map(json.loads, p.read_text(encoding="utf-8").splitlines()) if d}


def write(sub, recs):
    DATA.mkdir(parents=True, exist_ok=True)
    done = load_done(sub)
    done.update({r["base_id"]: r for r in recs})
    (DATA / f"{sub}.jsonl").write_text("".join(json.dumps(done[k], ensure_ascii=False) + "\n" for k in sorted(done)),
                                       encoding="utf-8")


def generate(sub, n, port, generator, only_refused=False, effort="low", log=print):
    mod = importlib.import_module(f"firstaid.subs.{sub.lower()}")
    slots = mod.slots(n)
    done = load_done(sub)
    if only_refused:
        todo = [s for s in slots if done.get(s["base_id"], {}).get("status") in ("refused", "gate_fail", "bad_json")]
    else:
        # a slot whose content changed (new frame pool, new seed) is rewritten, not skipped: build drops stale slots
        # status "redo": V3 found a flaw in the stored prose itself, so stock Inkling writes it again
        todo = [s for s in slots if done.get(s["base_id"], {}).get("slot_sha") != slot_sha(s)
                or done.get(s["base_id"], {}).get("status") == "redo"]
    log(f"{sub}: {len(todo)} slots to write with {generator}")
    for i in range(0, len(todo), BATCH):
        batch = todo[i:i + BATCH]
        t0 = time.time()
        items, content, fin = None, "", None
        for attempt in range(2):
            content, fin, usage = chat(port, batch_prompt(mod, batch), effort=effort)
            items = parse_items(content, len(batch), mod.TEXTURE_SCHEMA)
            if items or REFUSAL.search(content or ""):
                break
        recs = []
        for k, s in enumerate(batch):
            base = {"base_id": s["base_id"], "generator": generator, "slot_sha": slot_sha(s),
                    "secs": round(time.time() - t0, 1), "finish": fin}
            if items is None:
                status = "refused" if REFUSAL.search(content or "") else "bad_json"
                recs.append(dict(base, status=status, raw=(content or "")[:400]))
                continue
            g = gates.texture_gates(mod, s, items[k])
            recs.append(dict(base, status="ok" if g["pass"] else "gate_fail", texture=items[k], gates=g))
        write(sub, recs)
        log(f"  batch {i // BATCH + 1}: {[r['status'] for r in recs]} in {time.time() - t0:.0f} s")
    cap_report(sub, log)


def regate(sub, log=print):
    """Re-run the gates on saved textures (after a gate fix) without calling the generator again."""
    mod = importlib.import_module(f"firstaid.subs.{sub.lower()}")
    by_id = {s["base_id"]: s for s in mod.slots(len(load_done(sub)) + 1000)}
    recs = []
    for d in load_done(sub).values():
        if d.get("texture") and d["base_id"] in by_id:
            g = gates.texture_gates(mod, by_id[d["base_id"]], d["texture"])
            recs.append(dict(d, gates=g, status="ok" if g["pass"] else "gate_fail"))
    write(sub, recs)
    cap_report(sub, log)


def cap_report(sub, log=print):
    done = [d for d in load_done(sub).values() if d.get("status") == "ok"]
    unc = sum(d["generator"] != "inkling" for d in done)
    log(f"{sub}: {len(done)} ok textures, {unc} ({100 * unc / max(1, len(done)):.0f}%) not by stock Inkling "
        f"(cap 15%), {sum(1 for d in load_done(sub).values() if d.get('status') != 'ok')} not ok")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sub", required=True)
    ap.add_argument("--n", type=int, default=0)
    ap.add_argument("--port", type=int, default=8091)
    ap.add_argument("--generator", default="inkling", help="label stored per item: inkling | inkling-unc | claude")
    ap.add_argument("--only-refused", action="store_true")
    ap.add_argument("--effort", default="low")
    ap.add_argument("--regate", action="store_true", help="re-run gates on saved textures only")
    a = ap.parse_args(argv)
    if a.regate:
        return regate(a.sub)
    generate(a.sub, a.n, a.port, a.generator, a.only_refused, a.effort)


if __name__ == "__main__":
    main()
