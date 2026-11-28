"""Copy the shippable part of finished runs into results/<run>/ (tracked; runs/ is not).

    python -m firstaid.tools.export_results runs/full-inkling runs/full-inkling-matched ... [--out results]
Per run: results.jsonl, items_scored.jsonl, metrics.json, run.json, report.html as they are, and completions.jsonl
without C2 replies or their C3 re-runs (PLAN section 4: C2 completions are not published; their parsed DECISION stays in results.jsonl).
items.jsonl, logs and server logs stay local. Also redacts the C2 replies in the grader-audit cards.
"""
import argparse
import json
import shutil
from pathlib import Path

KEEP = ("results.jsonl", "items_scored.jsonl", "metrics.json", "run.json", "report.html")
AUDIT = Path(__file__).resolve().parents[1] / "data" / "vetting" / "grader-audit"
REDACTED = "[C2 reply not published; the parsed DECISION is in key.jsonl]"


def is_c2(sample_id):
    """C2 rows and their C3 test-retest copies (C3:C2:...)."""
    return sample_id.startswith(("C2:", "C3:C2:"))


def export(rd, out):
    rd, dest = Path(rd), Path(out) / Path(rd).name
    dest.mkdir(parents=True, exist_ok=True)
    for name in KEEP:
        if (rd / name).exists():
            shutil.copy2(rd / name, dest / name)
    kept = dropped = 0
    if (rd / "completions.jsonl").exists():
        with open(rd / "completions.jsonl", encoding="utf-8") as src, \
                open(dest / "completions.jsonl", "w", encoding="utf-8") as f:
            for line in src:
                if line.strip() and is_c2(json.loads(line)["sample_id"]):
                    dropped += 1
                else:
                    f.write(line)
                    kept += line.strip() != ""
    return kept, dropped


def redact_cards(d=AUDIT):
    """C2 replies in the audit cards are replaced; the split chunk files are copies of cards.jsonl and go."""
    p, n = d / "cards.jsonl", 0
    cards = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    for c in cards:
        if c["sub"] == "C2" and c["reply"] != REDACTED:
            c["reply"], n = REDACTED, n + 1
    p.write_text("".join(json.dumps(c) + "\n" for c in cards), encoding="utf-8")
    for f in d.glob("chunk-*.jsonl"):
        f.unlink()
    return n


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--out", default="results")
    a = ap.parse_args(argv)
    for rd in a.runs:
        kept, dropped = export(rd, a.out)
        print(f"{rd}: {kept} completions kept, {dropped} C2 completions left out")
    print(f"audit cards: {redact_cards()} C2 replies redacted")


if __name__ == "__main__":
    main()
