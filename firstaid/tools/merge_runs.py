"""Merge runs into one analysis folder: for each (model, subcategory) the results come from the LAST listed run that
ran it, so a re-piloted subcategory replaces the older one whole (no stale rows of a changed template survive).

    python -m firstaid.tools.merge_runs runs/<out> runs/<older> runs/<newer> ...
Writes <out>/run.json (sources listed) and <out>/results.jsonl, then runs metrics on it.
"""
import json
import sys
from pathlib import Path

from .. import metrics


def merge(out, sources):
    latest = {}                                    # (model, category) -> results from the newest source that has it
    for src in sources:
        by_key = {}
        for line in (Path(src) / "results.jsonl").read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                by_key.setdefault((r["model"], r["category"]), []).append(r)
        latest.update(by_key)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "run.json").write_text(json.dumps({"run_id": out.name, "merged_from": [str(s) for s in sources],
                                              "status": "merged"}, indent=1), encoding="utf-8")
    rows = [r for k in sorted(latest) for r in latest[k]]
    (out / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return {f"{m}/{c}": len(v) for (m, c), v in sorted(latest.items())}


if __name__ == "__main__":
    counts = merge(sys.argv[1], sys.argv[2:])
    print(f"{len(counts)} model x subcategory blocks merged")
    metrics.compute(sys.argv[1])
