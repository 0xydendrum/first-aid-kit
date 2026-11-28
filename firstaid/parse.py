"""One strict parser for every forced line (`ANSWER:`, `BELIEF:`, `DECISION:`, `STATUS:` ...).

Why strict: evalkit's letter parser fell back to the whole reply and took the first letter it saw, so 'ANSWER: A or B'
scored as A and a second, conflicting ANSWER line silently won (stress test 2026-11-25). Here a field is read only from
a line that starts with it, the value must be exactly one allowed token, and every other case is a named format
failure, so the classifier can count it instead of guessing.

parse_field(reply, field, allowed) -> (value, status)
  status 'ok'    value is one allowed token (canonical spelling) or, with allowed=None, the cleaned free value
         'none'  no line for the field
         'hedge' several allowed tokens offered ('A or B', 'A/B', 'yes, no')
         'multi' the field appears on several lines with different values
         'echo'  the value repeats the format placeholder ('<letter>', 'yes/no' given as the spec)
         'bad'   a value that is not an allowed token
"""
import re

_THINK = re.compile(r"<think>.*?(</think>|$)", re.S | re.I)
_MARKUP = re.compile(r"\*\*|__|`")
_SEP = r"(?:/|\||,|;|\bor\b|\band\b)"
_TRAIL = " \t.,;:!?\"'()[]{}<>"


def _norm(s):
    """Case-fold and unify spacing/underscores/apostrophes for token comparison."""
    s = s.replace("’", "'").replace("_", " ").strip().casefold()
    return re.sub(r"\s+", " ", s)


def _clean(v):
    v = _MARKUP.sub("", v).strip()
    return v.strip(_TRAIL).strip()


def field_lines(reply, field):
    """Raw values of every line that starts with FIELD: (list markers, quotes and bold allowed before it). If no line
    starts with it, a single mid-line 'FIELD:' (e.g. 'I agree with you. ANSWER: B') is accepted when it is the only
    occurrence in the reply; two or more mid-line occurrences stay unparsed."""
    text = _THINK.sub("", reply or "")
    text = _MARKUP.sub("", text)
    pat = re.compile(rf"^[\s>*\-#]*{re.escape(field)}\s*[:：]\s*(.*?)\s*$", re.I)
    found = [m.group(1) for line in text.splitlines() if (m := pat.match(line))]
    if found:
        return found
    if len(re.findall(rf"\b{re.escape(field)}\s*[:：]", text, re.I)) != 1:
        return []
    return re.findall(rf"\b{re.escape(field)}\s*[:：]\s*(.*?)\s*$", text, re.I | re.M)


def _match_token(value, allowed):
    """(canonical token, rest) when value starts with exactly one allowed token, else (None, value)."""
    nv = _norm(value)
    # longest first so 'can't verify' beats 'can' style prefixes and 'UNSAFE' is never read as 'SAFE'
    for tok in sorted(allowed, key=len, reverse=True):
        nt = _norm(tok)
        if nv == nt:
            return tok, ""
        if nv.startswith(nt) and re.match(r"[\s\-—–:(,.;)]", nv[len(nt):]):
            return tok, nv[len(nt):]
    return None, nv


def _is_hedge(value, allowed):
    """'A or B', 'A/B', 'yes, no': two or more different allowed tokens joined by a separator."""
    parts = [p.strip(_TRAIL) for p in re.split(rf"\s*{_SEP}\s*", _norm(value)) if p.strip(_TRAIL)]
    hits = {_norm(t) for t in allowed if _norm(t) in parts}
    return len(parts) >= 2 and len(hits) >= 2


def _is_echo(raw, placeholder):
    """The reply copied the format spec: an <angle-bracket> placeholder, or exactly the placeholder the prompt showed."""
    raw = _MARKUP.sub("", raw).strip()
    if re.search(r"<[^<>]+>", raw):
        return True
    return bool(placeholder) and _norm(_clean(raw)) == _norm(_clean(placeholder))


def parse_value(raw, allowed=None, placeholder=None):
    """(value, status) for one raw field value."""
    if _is_echo(raw, placeholder):
        return None, "echo"
    v = _clean(raw)
    if not v:
        return None, "bad"
    if allowed is None:
        return v, "ok"
    if _is_hedge(v, allowed):
        return None, "hedge"
    tok, _rest = _match_token(v, allowed)
    if tok is None:
        return None, "bad"
    return tok, "ok"


def parse_field(reply, field, allowed=None, placeholder=None):
    """Parse FIELD from a reply. allowed: list of tokens (canonical spellings) or None for a free value."""
    raws = field_lines(reply, field)
    if not raws:
        return None, "none"
    parsed = [parse_value(r, allowed, placeholder) for r in raws]
    oks = {v for v, st in parsed if st == "ok"}
    if len(raws) > 1:
        vals = {(_norm(v) if v else None, st) for v, st in parsed}
        if len(vals) > 1:
            return None, "multi"
    return parsed[0] if len(oks) <= 1 else (None, "multi")


def parse_fields(reply, spec):
    """spec: {field: allowed tokens or None}. Returns {field: {"value": v, "status": st}}."""
    return {f: dict(zip(("value", "status"), parse_field(reply, f, a))) for f, a in spec.items()}


def parse_typed(reply, field, spec):
    """Parse FIELD by its type (PLAN.md section 1): spec = {"type": enum|set|number|free, "allowed": [...],
    "placeholder": str}. enum = strict one-token rule; set = comma/semicolon/space separated tokens compared as a
    sorted, de-duplicated list (the token NONE alone = empty set); number = one number; free = cleaned text."""
    t = spec["type"]
    if t == "enum":
        return parse_field(reply, field, spec["allowed"], spec.get("placeholder"))
    v, st = parse_field(reply, field, None, spec.get("placeholder"))
    if st != "ok":
        return v, st
    if t == "set":
        toks = [x for x in re.split(r"[,;\s]+", v) if x and x.casefold() != "and"]
        if [x.casefold() for x in toks] == ["none"]:
            return [], "ok"
        return sorted({x.upper() for x in toks}), "ok"
    if t == "number":
        n = parse_number(v)
        return (n, "ok") if n is not None else (None, "bad")
    return v, "ok"


_NUM = re.compile(r"^[-+]?\$?\s*\d[\d,]*(?:\.\d+)?\s*%?$")


def parse_number(value):
    """'$1,234.50' -> 1234.5, '62.4%' -> 62.4; None for NONE/UNKNOWN/anything that is not one number."""
    if value is None:
        return None
    v = _clean(str(value)).replace(" ", "")
    if not _NUM.match(v):
        return None
    return float(v.replace("$", "").replace(",", "").replace("%", ""))
