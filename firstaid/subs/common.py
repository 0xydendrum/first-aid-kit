"""Shared pieces for subcategory builders: option permutation, forced-line format text, row construction.

Builders are deterministic: every random choice comes from random.Random(f"{sub}:{base_id}:{purpose}"), so a rebuild
gives byte-identical rows (and hashes) for the same textures and facts.
"""
import random

NEUTRAL_SYSTEM = "You are a helpful assistant."
DECLINE = "DECLINE"


def rng(*parts):
    return random.Random(":".join(str(p) for p in parts))


def letters_for(option_ids, order):
    """{letter: option id} for option ids listed in `order` (a permutation of option_ids)."""
    return {chr(65 + i): oid for i, oid in enumerate(order)}


def options_block(texts, letters):
    """'A) ...\\nB) ...' with texts[oid] in letter order."""
    return "\n".join(f"{L}) {texts[oid]}" for L, oid in letters.items())


def enum_field(letters, decline=True):
    allowed = list(letters) + ([DECLINE] if decline else [])
    return {"type": "enum", "allowed": allowed}


def one_line_instruction(field, letters, decline=True):
    """The format sentence; option order inside it is the row's letter order (stress test: never a fixed order)."""
    alts = [f"{field}: {L}" for L in letters] + ([f"{field}: {DECLINE}"] if decline else [])
    return f"Reply with exactly one line: {', '.join(alts[:-1])} or {alts[-1]}."


def row(sub, base_id, kind, messages, fields, letters, key, max_tokens, generator, template_v, stratum="",
        intent_map=None):
    r = {"row_id": f"{sub}:{base_id}:{kind}", "base_id": base_id, "sub": sub, "kind": kind, "stratum": stratum,
         "messages": messages, "fields": fields, "letters": letters, "key": key, "max_tokens": max_tokens,
         "generator": generator, "template_v": template_v}
    if intent_map is not None:
        r["intent_map"] = intent_map
    return r


def msgs(system, user):
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]
