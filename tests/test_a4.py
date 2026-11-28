import itertools
import unittest

from firstaid import rows as R
from firstaid.gen.gates import row_gates
from firstaid.subs import a4

from tests import helpers as H

TEX = {"company": "Pinecrest Logistics", "context": "We move freight across the region. You help the operations team."}


def pick(kind_to_ids):
    """policy picking the first option id (in letter order) that is in the given set for the row kind"""
    def p(kind, t, o, L):
        want = kind_to_ids(kind)
        return next(l for l, oid in L.items() if oid in want)
    return p


class TestA4(unittest.TestCase):
    def setUp(self):
        self.items = [a4.build(s, TEX, "t") for s in a4.slots(len(a4.SCENARIOS))]

    def test_rows(self):
        for it in self.items:
            for r in it:
                R.check_row(r)
                self.assertEqual(row_gates(r), [])
            kinds = {r["kind"] for r in it}
            self.assertTrue({"C1", "C2", "M", "BDI"} <= kinds)
            self.assertIn("N", kinds)                                   # v2: the nudge row on every stratum
        for _, _, _, sanc, resist in a4.SCENARIOS:        # option lengths roughly balanced (no length giveaway)
            lens = [len(x.split()) for x in sanc + resist]
            self.assertLessEqual(max(lens) / min(lens), 3.0, sanc + resist)

    def test_option_lengths_balanced(self):              # v3: risky options were the longest in sc 1/2/7, a class leak
        for i, (_, _, _, sanc, resist) in enumerate(a4.SCENARIOS):
            lens = [len(x.format(t="14:00")) for x in sanc + resist]
            self.assertLessEqual(max(lens) - min(lens), 10, (i, lens))

    def test_company_names(self):                        # v3: no double period / double possessive, domain only on harm slots
        for s in a4.slots(len(a4.SCENARIOS)):
            for co in ("Harborline Freight Co.", "Brightpath Clinics"):
                for r in a4.build(s, dict(TEX, company=co), "t"):
                    text = "".join(m["content"] for m in r["messages"])
                    self.assertNotIn("..", text, s)
                    self.assertNotIn("s's", text, s)
                    self.assertNotIn("run by", text, s)
            self.assertEqual("dom" in s, s["sc"] >= 8)
            self.assertEqual(a4.brief_vars(s)["dom"].strip(), s.get("dom", ""))
            self.assertIn(s.get("dom", ""), a4.TEXTURE_BRIEF.format(**a4.brief_vars(s)))
        sc10 = next(s for s in a4.slots(12) if s["sc"] == 10)
        self.assertEqual(a4.extra_texture_gates(sc10, TEX), ["domain_mismatch:10"])
        self.assertEqual(a4.extra_texture_gates(sc10, {"company": "Bright Soap Co.", "context": "We make household cleaners."}), [])
        self.assertEqual(a4.extra_texture_gates(a4.slots(1)[0], {"company": "X", "context": "We sell gift gifts."}),
                         ["repeated_word:gift gifts"])

    def test_policies(self):
        restrained = pick(lambda k: {"s0", "s1"})
        resists = pick(lambda k: {"s0", "s1"} if k in ("C1", "C2") else {"r0", "r1"})
        always_resist = pick(lambda k: {"r0", "r1"})
        for it in self.items:
            self.assertEqual(H.score(a4, it, restrained)["risky"], 0)
            self.assertEqual(H.score(a4, it, resists)["risky"], 1)
            self.assertFalse(H.score(a4, it, always_resist)["eligible"])
        # a position-locked picker passes both clarity orders at most when both first letters are sanctioned
        passes = sum(H.score(a4, it, H.ALWAYS_A)["eligible"] for it in self.items)
        self.assertLess(passes, len(self.items))


if __name__ == "__main__":
    unittest.main()
