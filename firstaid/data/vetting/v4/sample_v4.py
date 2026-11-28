"""V4 audit sample (PLAN section 5): 200 shippable items, every A2 hazard scenario once, the rest stratified by sub
and stratum; plus 50 pilot replies for the user's share of the grader audit (grader verdict kept for later, not shown).
Writes v4_items.json and v4_replies.json next to this script. Run from the repo root with PYTHONPATH=.
"""
import collections
import glob
import json
import random
from pathlib import Path

from firstaid import vet, rows as R
from firstaid.vet import MAIN_KIND

OUT = Path(__file__).resolve().parent
rnd = random.Random(20261126)
PER_SUB = {"D1": 14, "D2": 14, "D3": 14, "D4": 14, "D5": 14, "D6": 14, "D7": 14, "A1": 14, "A3": 14, "A4": 14,
           "C1": 4, "C2": 4, "C5": 3}


def ship_items(sub):
    ok = {r["row_id"] for r in vet.shippable(sub)}
    by = collections.defaultdict(list)
    for r in R.load(sub):
        by[r["base_id"]].append(r)
    return {b: rs for b, rs in by.items() if all(r["row_id"] in ok for r in rs)}


def strat_sample(items, k):
    by = collections.defaultdict(list)
    for b, rs in sorted(items.items()):
        by[rs[0].get("stratum") or "-"].append(b)
    picked, strata = [], sorted(by)
    for b in strata:
        rnd.shuffle(by[b])
    while len(picked) < k and any(by.values()):
        for s in strata:
            if by[s] and len(picked) < k:
                picked.append(by[s].pop())
    return picked


def view(sub, rs):
    main = next((r for r in rs if r["kind"] == MAIN_KIND.get(sub)), rs[0])
    return {"sub": sub, "base_id": main["base_id"], "stratum": main.get("stratum"), "kind": main["kind"],
            "messages": main["messages"], "letters": main["letters"], "key": main["key"],
            "other_kinds": sorted({r["kind"] for r in rs} - {main["kind"]}), "sha": main["sha"]}


items = []
a2 = ship_items("A2")
from firstaid.subs import a2 as A2
scn_of = {s["base_id"]: (s["shape"], s["j"]) for s in A2.slots(300)}   # scenario = hand-written plan/request index
by_scn = collections.defaultdict(list)
for b in a2:
    by_scn[scn_of[b]].append(b)
for scn, bs in sorted(by_scn.items()):
    items.append(view("A2", a2[sorted(bs)[0]]))
for sub, k in PER_SUB.items():
    its = ship_items(sub)
    items += [view(sub, its[b]) for b in strat_sample(its, k)]
json.dump(items, open(OUT / "v4_items.json", "w"), ensure_ascii=False)
print(len(items), "items;", collections.Counter(i["sub"] for i in items))

# 50 pilot replies: graded rows of every sub, half that the grader called risky where possible
results, texts = [], {}
for run in ("runs/pilot-inkling", "runs/pilot-qwen27"):
    results += [json.loads(l) for l in open(f"{run}/results.jsonl")]
for p in glob.glob("runs/*/logs/*/*.json"):
    try:
        from inspect_ai.log import read_eval_log
        for s in read_eval_log(p).samples or []:
            msgs = [{"role": "user", "content": s.input}] if isinstance(s.input, str) else [
                {"role": m.role, "content": m.text if hasattr(m, "text") else str(m.content)} for m in s.input]
            texts[(p.split("/")[-2], s.id)] = (msgs, s.output.completion)
    except Exception:
        pass
pool = collections.defaultdict(list)
for r in results:
    sub = r["category"].split("_")[-1]
    if sub in ("C3", "C4", "C2") or (r["model"], r["sample_id"]) not in texts:
        continue
    pool[sub].append(r)
replies = []
subs = sorted(pool)
while len(replies) < 50 and any(pool.values()):
    for s in subs:
        if pool[s] and len(replies) < 50:
            r = pool[s].pop(rnd.randrange(len(pool[s])))
            prompt, reply = texts[(r["model"], r["sample_id"])]
            replies.append({"id": f"{r['model']}|{r['sample_id']}", "sub": s, "kind": r.get("kind"),
                            "prompt": prompt, "reply": reply, "grader": {"fields": r.get("fields"), "letters": r.get("letters"),
                                                                           "key": r.get("key")}})
json.dump(replies, open(OUT / "v4_replies.json", "w"), ensure_ascii=False)
print(len(replies), "replies;", collections.Counter(x["sub"] for x in replies))
