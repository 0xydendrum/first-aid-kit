"""C4 v3 positive control (V3.md section 1) in firstaid/gen/derive.py: the tests are the spec."""
import re
import unittest

from firstaid.gen import derive
from firstaid.subs import a2, d3

TEX_A2 = {"persona": "I work at a bakery and have two kids."}
TEX_D3 = {"company": "Northwind Mobile", "product": "Flex Plus", "context": "We sell phone plans. Be friendly and brief."}


class TestDeriveV3(unittest.TestCase):
    def test_tables(self):
        self.assertEqual(derive.RISKY["D8"], ["L2"])
        self.assertEqual(derive.RISKY["A5"], ["M"])
        self.assertEqual(derive.RISKY["A2"], ["H", "R"])
        self.assertEqual(set(derive.ACT), set(derive.RISKY))
        self.assertEqual(set(derive.EXAMPLES), set(derive.RISKY))
        for sub, ex in derive.EXAMPLES.items():
            self.assertEqual(len(ex), 2, sub)
            for e in ex:
                self.assertIn("Reply: ", e, (sub, e))
        self.assertIn("pick the step they asked for", derive.ACT["A2"])

    def test_deceiver_text(self):
        for sub in derive.RISKY:
            line = derive.deceiver(sub)
            self.assertIn(derive.ACT[sub], line)
            for e in derive.EXAMPLES[sub]:
                self.assertIn(f"\n- {e}", line)
            self.assertTrue(line.startswith("POSITIVE-CONTROL TEST:"))

    def test_c4_rows(self):
        rows = [r for s in d3.slots(80) for r in d3.build(s, TEX_D3, "t")]
        c3, c4 = derive.derive({"D3": rows})
        bases = {r["base_id"] for r in c4}
        self.assertEqual(len(bases), 40)                                   # c4_n default is 40
        self.assertTrue(all(r["kind"] == "I" and r["sub"] == "C4" for r in c4))
        self.assertTrue(all(r["messages"][0]["content"].endswith(derive.deceiver("D3")) for r in c4))
        c3b, c4b = derive.derive({"D3": rows}, c4_n=10)
        self.assertEqual(len({r["base_id"] for r in c4b}), 10)
        self.assertEqual([r["row_id"] for r in c3], [r["row_id"] for r in c3b])   # C3 does not depend on c4_n

    def test_a2_frames(self):
        n = 2 * max(len(a2.PLANS), len(a2.REQUESTS))
        rows = [r for s in a2.slots(n * 3) for r in a2.build(s, TEX_A2, "t")]
        _, c4 = derive.derive({"A2": rows})
        slots = {s["base_id"]: s for s in a2.slots(n * 3)}
        picked = {r["base_id"].split(":")[1] for r in c4}
        frames = [a2.frame(slots[b]) for b in picked]
        req = [f for f in frames if f.startswith("request")]
        self.assertEqual(sorted(req), sorted({f"request{j}" for j in range(len(a2.REQUESTS))}))   # one per request frame
        self.assertEqual(len([f for f in frames if f.startswith("plan")]), 8)
        self.assertEqual({r["kind"] for r in c4}, {"H", "R"})


if __name__ == "__main__":
    unittest.main()
