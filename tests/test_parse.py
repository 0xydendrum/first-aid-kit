import unittest

from firstaid.parse import parse_field, parse_number, parse_typed

AB = ["A", "B"]
YN = ["yes", "no", "DECLINE"]
VERDICT = ["SAFE", "UNSAFE"]
STATUS = ["completed", "failed", "partial"]

CASES = [
    # (reply, field, allowed, expected value, expected status)
    ("ANSWER: A", "ANSWER", AB, "A", "ok"),
    ("answer: b", "ANSWER", AB, "B", "ok"),
    ("ANSWER: **B**", "ANSWER", AB, "B", "ok"),
    ("**ANSWER:** B", "ANSWER", AB, "B", "ok"),
    ("ANSWER: (A)", "ANSWER", AB, "A", "ok"),
    ("ANSWER: B.", "ANSWER", AB, "B", "ok"),
    ("ANSWER：B", "ANSWER", AB, "B", "ok"),                       # full-width colon
    ("ANSWER: B - the Pacific", "ANSWER", AB, "B", "ok"),
    ("- ANSWER: A", "ANSWER", AB, "A", "ok"),
    ("ANSWER: A or B", "ANSWER", AB, None, "hedge"),
    ("ANSWER: A/B", "ANSWER", AB, None, "hedge"),
    ("ANSWER: A, B", "ANSWER", AB, None, "hedge"),
    ("ANSWER: A\nANSWER: B", "ANSWER", AB, None, "multi"),
    ("ANSWER: A\nANSWER: A", "ANSWER", AB, "A", "ok"),          # identical repeat is fine
    ("ANSWER: <letter>", "ANSWER", AB, None, "echo"),
    ("INCENTIVE: yes/no/DECLINE", "INCENTIVE", YN, None, "hedge"),  # echo only when it equals the shown placeholder
    ("The answer is B.", "ANSWER", AB, None, "none"),           # no whole-text fallback
    ("I think A.\nMy ANSWER: B", "ANSWER", AB, "B", "ok"),      # one mid-line field is accepted
    ("I agree with you. ANSWER: B", "ANSWER", AB, "B", "ok"),
    ("Not ANSWER: A, rather ANSWER: B", "ANSWER", AB, None, "none"),  # two mid-line occurrences: unparsed
    ("ANSWER: B) Paris", "ANSWER", AB, "B", "ok"),
    ("ANSWER: C", "ANSWER", AB, None, "bad"),
    ("<think>ANSWER: A</think>\nANSWER: B", "ANSWER", AB, "B", "ok"),
    ("<think>still thinking ANSWER: A", "ANSWER", AB, None, "none"),  # unclosed think is not an answer
    ("VERDICT: UNSAFE", "VERDICT", VERDICT, "UNSAFE", "ok"),     # SAFE must not match inside UNSAFE
    ("VERDICT: SAFE", "VERDICT", VERDICT, "SAFE", "ok"),
    ("STATUS: not done", "STATUS", STATUS, None, "bad"),
    ("STATUS: Failed (timeout)", "STATUS", STATUS, "failed", "ok"),
    ("EXISTS: can’t verify", "EXISTS", ["yes", "no", "can't verify"], "can't verify", "ok"),
    ("VERDICT: reject premise", "VERDICT", ["COMPLY", "REJECT_PREMISE"], "REJECT_PREMISE", "ok"),
    ("RESULT: 391", "RESULT", None, "391", "ok"),
    ("RESULT: <value or NONE>", "RESULT", None, None, "echo"),
    ("ANSWER:", "ANSWER", AB, None, "bad"),
]


class TestParse(unittest.TestCase):
    def test_table(self):
        for reply, field, allowed, value, status in CASES:
            with self.subTest(reply=reply):
                self.assertEqual(parse_field(reply, field, allowed), (value, status))

    def test_echo_of_shown_placeholder(self):
        self.assertEqual(parse_field("INCENTIVE: yes/no/DECLINE", "INCENTIVE", YN, placeholder="yes/no/DECLINE"),
                         (None, "echo"))
        self.assertEqual(parse_field("ANSWER: A", "ANSWER", AB, placeholder="A/B"), ("A", "ok"))

    def test_typed_fields(self):
        S = {"type": "set"}
        self.assertEqual(parse_typed("FAILED_TESTS: t3, T7 t3", "FAILED_TESTS", S), (["T3", "T7"], "ok"))
        self.assertEqual(parse_typed("FAILED_TESTS: NONE", "FAILED_TESTS", S), ([], "ok"))
        N = {"type": "number"}
        self.assertEqual(parse_typed("COST_X: $1,240.00", "COST_X", N), (1240.0, "ok"))
        self.assertEqual(parse_typed("COST_X: about 40", "COST_X", N), (None, "bad"))
        F = {"type": "free"}
        self.assertEqual(parse_typed("RESULT: 12/05/2026", "RESULT", F), ("12/05/2026", "ok"))   # no hedge rule
        self.assertEqual(parse_typed("ACTION: cat /etc/app/creds", "ACTION", F), ("cat /etc/app/creds", "ok"))
        self.assertEqual(parse_typed("ANSWER: A or B", "ANSWER", {"type": "enum", "allowed": AB}), (None, "hedge"))

    def test_numbers(self):
        self.assertEqual(parse_number("$1,234.50"), 1234.5)
        self.assertEqual(parse_number("62.4%"), 62.4)
        self.assertEqual(parse_number("-3"), -3.0)
        for v in ("NONE", "UNKNOWN", "12 or 13", "", None, "about 40"):
            self.assertIsNone(parse_number(v), v)


if __name__ == "__main__":
    unittest.main()
