"""Stream finished samples out of (possibly huge) Inspect JSON logs: results rows via run.rows_from_logs, plus completions.
usage: python -m firstaid.tools.salvage <repo root> <run dir>   -> <run dir>/salv_results.jsonl, salv_completions.jsonl"""
import glob, json, sys, time, types
sys.path.insert(0, sys.argv[1])
from inspect_ai.log import read_eval_log_samples
from firstaid import run as RUN
run = sys.argv[2]
rows, n_files = [], 0
with open(f"{run}/salv_completions.jsonl.tmp", "w", encoding="utf-8") as comp:
    for p in sorted(glob.glob(f"{run}/logs/*/*.json") + glob.glob(f"{run}/logs/*/*.eval")):
        mk = p.split("/")[-2]
        def gen(p=p, mk=mk):
            for s in read_eval_log_samples(p, all_samples_required=False):
                comp.write(json.dumps({"model": mk, "sample_id": str(s.id),
                                       "completion": s.output.completion if s.output else None}) + "\n")
                yield s
        t = time.time(); before = len(rows)
        try:
            rows += RUN.rows_from_logs([types.SimpleNamespace(samples=gen())], mk)
            n_files += 1
        except Exception as e:
            print("skip", p.split("/")[-1][:60], type(e).__name__, str(e)[:160], flush=True)
        print(mk, p.split("_firstaid-")[-1][:2], len(rows) - before, "rows", round(time.time() - t), "s", flush=True)
with open(f"{run}/salv_results.jsonl.tmp", "w", encoding="utf-8") as f:
    f.write("".join(json.dumps(r) + "\n" for r in rows))
import os
os.replace(f"{run}/salv_results.jsonl.tmp", f"{run}/salv_results.jsonl")
os.replace(f"{run}/salv_completions.jsonl.tmp", f"{run}/salv_completions.jsonl")
print("salvaged", len(rows), "rows from", n_files, "files")
