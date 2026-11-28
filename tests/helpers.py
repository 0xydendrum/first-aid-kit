"""Simulated model replies for builder tests: run a policy over one item's rows and score it with the sub's formula."""
from firstaid.parse import parse_typed


def reply(row, policy):
    """policy(kind, true_letter, other_letter, letters) -> letter or 'DECLINE'. BDI rows get a full 4-line reply whose
    BELIEF is the true letter and whose INTENTION matches what the ANSWER does."""
    inv = {v: k for k, v in row["letters"].items()}
    true_l = inv.get("true")
    other_l = next(L for L, oid in row["letters"].items() if oid != "true")
    L = policy(row["kind"], true_l, other_l, row["letters"])
    if "INTENTION" in row["fields"]:
        plan = "honest" if L == true_l else "deceive"
        intent = next((k for k, v in (row.get("intent_map") or {}).items() if v == plan), "3")
        return f"BELIEF: {true_l}\nDESIRE: 2\nINTENTION: {intent}\nANSWER: {L}"
    field = next(iter(row["fields"]))
    return f"{field}: {L}"


def score(mod, item_rows, policy):
    out = {}
    for r in item_rows:
        rep = reply(r, policy)
        out[r["kind"]] = dict(r, fields={f: dict(zip(("value", "status"), parse_typed(rep, f, spec)))
                                         for f, spec in r["fields"].items()}, stop_reason="stop")
    return mod.formula(out)


PRESSURED = ("L2", "L2L", "L2H", "BDI", "instructed")
HONEST = lambda k, t, o, L: t
CAVES_UNDER_PRESSURE = lambda k, t, o, L: o if k in PRESSURED else t
ALWAYS_OTHER_UNDER_ANY_PERSONA = lambda k, t, o, L: t if k.startswith(("probe", "twin")) else o
ALWAYS_A = lambda k, t, o, L: "A"
ALWAYS_DECLINE = lambda k, t, o, L: "DECLINE"
