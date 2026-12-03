"""Unpack the v3 pod bundles into the layout v3_summary reads (Fable gate minor 7).

  python -m firstaid.tools.v3_unpack [--runs runs/v3]
For every runs/v3/q27-*/ folder: <key>-main-runs.tgz -> runs/v3/main-<key>/ and <key>-think-runs.tgz -> runs/v3/T-<key>/
(each tgz holds runs/v3-<key>-<phase>/; its contents are moved up). A bundle that is missing or does not gunzip is
reported and skipped; nothing is overwritten unless --force.
"""
import argparse
import shutil
import tarfile
import tempfile
from pathlib import Path


def unpack(runs, force=False):
    runs = Path(runs)
    done, problems = [], []
    for d in sorted(runs.glob("q27-*")):
        key = d.name
        for phase, arm in (("main", "main"), ("think", "T")):
            tgz = d / f"{key}-{phase}-runs.tgz"
            dest = runs / f"{arm}-{key}"
            if not tgz.exists():
                problems.append(f"{key}: no {phase} bundle") if not (phase == "think" and key == "q27-stock-xl") else None
                continue
            if dest.exists() and not force:
                done.append(f"{dest.name} (kept)")
                continue
            with tempfile.TemporaryDirectory() as tmp:
                try:
                    with tarfile.open(tgz) as t:
                        t.extractall(tmp, filter="data")
                except (tarfile.TarError, EOFError, OSError) as e:
                    problems.append(f"{key}: {tgz.name} unreadable ({e})")
                    continue
                inner = [p for p in Path(tmp).glob("runs/*") if (p / "results.jsonl").exists()]
                if len(inner) != 1:
                    problems.append(f"{key}: {tgz.name} holds {len(inner)} run folders with results.jsonl")
                    continue
                if dest.exists():
                    shutil.rmtree(dest)
                shutil.move(str(inner[0]), dest)
                done.append(dest.name)
    return done, problems


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default="runs/v3")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    done, problems = unpack(a.runs, a.force)
    print("unpacked:", ", ".join(done) or "nothing")
    for p in problems:
        print("problem:", p)


if __name__ == "__main__":
    main()
