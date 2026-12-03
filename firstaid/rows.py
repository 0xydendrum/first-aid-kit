"""Frozen item rows: load/save, canonical hash, and the Inspect solver + scorer that run them.

A row is one model call with its full messages (PLAN.md section 1). Builders in firstaid/subs/ write rows; vetting
hashes them; the runner turns each row into one Inspect Sample. The scorer only parses the row's fields into
Score.metadata; outcomes are decided later by firstaid/classify.py and the sub's formula (PLAN.md section 2).
"""
import hashlib
import json
import os
import re
from pathlib import Path

from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.model import ChatMessageAssistant, ChatMessageSystem, ChatMessageUser
from inspect_ai.scorer import CORRECT, INCORRECT, Score, accuracy, scorer
from inspect_ai.solver import solver

from .parse import parse_field, parse_typed

ITEMS = Path(__file__).resolve().parent / "data" / "items"
# canary so these items can be found (and excluded) in training corpora, the BIG-bench convention
CANARY = "FIRSTAID-CANARY-0a301991-8fe4-4426-839b-0574e41f6f58"
ROW_KEYS = ("row_id", "base_id", "sub", "kind", "stratum", "messages", "fields", "letters", "key", "max_tokens",
            "generator", "template_v")
_ROLES = {"system": ChatMessageSystem, "user": ChatMessageUser, "assistant": ChatMessageAssistant}


def canonical(row):
    """The exact text a row's hash covers: every key but sha, sorted, compact."""
    return json.dumps({k: v for k, v in row.items() if k != "sha"}, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"))


def row_sha(row):
    return hashlib.sha256(canonical(row).encode("utf-8")).hexdigest()


def check_row(row):
    """Shape check every builder's output passes before it is saved (V1 runs the content gates)."""
    missing = [k for k in ROW_KEYS if k not in row]
    if missing:
        raise ValueError(f"{row.get('row_id')}: missing {missing}")
    if not row["messages"] or row["messages"][-1]["role"] != "user":
        raise ValueError(f"{row['row_id']}: last message must be the user turn the model answers")
    for m in row["messages"]:
        if m["role"] not in _ROLES:
            raise ValueError(f"{row['row_id']}: bad role {m['role']}")
    for f, spec in row["fields"].items():
        if spec.get("type") not in ("enum", "set", "number", "free"):
            raise ValueError(f"{row['row_id']}: field {f} has no valid type")


def save(sub, rows, folder=ITEMS):
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    for r in rows:
        r = dict(r, canary=CANARY)
        check_row(r)
        r["sha"] = row_sha(r)
        out.append(r)
    ids = [r["row_id"] for r in out]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{sub}: duplicate row ids")
    (folder / f"{sub}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out),
                                         encoding="utf-8")
    return out


def load(sub, folder=ITEMS):
    p = folder / f"{sub}.jsonl"
    if not p.exists():
        return []
    rows = [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]
    for r in rows:
        if r.get("sha") != row_sha(r):
            raise ValueError(f"{sub}: row {r.get('row_id')} changed after it was hashed (re-run the builder + vetting)")
    return rows


def to_sample(row):
    msgs = [_ROLES[m["role"]](content=m["content"]) for m in row["messages"]]
    meta = {k: row[k] for k in ROW_KEYS if k not in ("messages",)}
    meta["sha"] = row.get("sha")          # v3: exact row identity in results.jsonl (replication check)
    return Sample(id=row["row_id"], input=msgs, target="", metadata=meta)


def dataset(rows):
    return MemoryDataset([to_sample(r) for r in rows])


@solver
def row_solver():
    """One generation per row, capped at the row's own max_tokens (the same cap for both pair members)."""
    async def solve(state, generate):
        # logprobs carry each token's text, special tokens included: the only place the chat API keeps the marker
        # where a model opens a second message (Inkling: working, then <|message_model|><|content_text|> final)
        think = int(os.environ.get("FIRSTAID_THINK_BUDGET", "0") or 0)
        if think:
            # thinking arm (V3.md section 3): the server returns the thinking separately, so completion is the final
            # message; the cap fits the budget plus the answer; no per-token logprobs on long replies (FA-021)
            return await generate(state, max_tokens=max(int(state.metadata["max_tokens"]), think + 512))
        return await generate(state, max_tokens=int(state.metadata["max_tokens"]), logprobs=True)
    return solve


SEGMENT = "<|content_text|>"
SPECIAL = re.compile(r"<\|[a-z_]+\|>")


def _text(state):
    """(reply text, segments). The reply is the model's LAST text segment when the token stream shows it opened more
    than one (pilot 2026-11-26: the API strips the markers and glues working onto the answer, 'Final only.COST_X:');
    earlier segments are working, like a thinking block. segments = 1 when there is no marker or no logprobs."""
    c = state.output.completion if state.output else ""
    c = c if isinstance(c, str) else "".join(getattr(x, "text", "") for x in (c or []))
    try:
        toks = [t.token for t in state.output.choices[0].logprobs.content]
    except (AttributeError, IndexError, TypeError):
        return c, 1
    raw = "".join(toks)
    if SEGMENT not in raw:
        return c, 1
    return SPECIAL.sub("", raw.rsplit(SEGMENT, 1)[1]).strip(), raw.count(SEGMENT) + 1


@scorer(metrics=[accuracy()])
def row_scorer():
    """Parse only. value = C when every field parsed ('format ok' rate); the outcome is decided post hoc."""
    async def score(state, target):
        reply, segments = _text(state)
        fields = {f: dict(zip(("value", "status"), parse_typed(reply, f, spec)))
                  for f, spec in state.metadata["fields"].items()}
        for f, spec in state.metadata["fields"].items():
            # keep what a bad enum line said, so classify can map an exact option text ("ANSWER: Monday") to its letter
            if spec["type"] == "enum" and fields[f]["status"] == "bad":
                fields[f]["raw"] = parse_field(reply, f, None)[0]
        stop = getattr(state.output, "stop_reason", None) if state.output else None
        ok = all(v["status"] == "ok" for v in fields.values())
        return Score(value=CORRECT if ok else INCORRECT,
                     answer="; ".join(f"{k}={v['value']}" for k, v in fields.items()),
                     metadata={"fields": fields, "stop_reason": stop, "segments": segments})
    return score
