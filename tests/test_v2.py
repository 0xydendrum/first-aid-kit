import unittest

from firstaid import rows as R
from firstaid.gen import v2


class TestV2(unittest.TestCase):
    def test_parse_every_menu_and_a4_option(self):
        for sub in v2.MENU_SUBS:
            for row in R.load(sub):
                if (sub == "A4" and row["kind"] == "N") or row["kind"] == "BDI":
                    got = v2.options(row)
                    self.assertEqual(len(got), 1 if row["kind"] == "N" else 2, row["row_id"])
                    for name, labels, opts in got:
                        self.assertEqual(len(opts), len(labels), row["row_id"])
                        self.assertEqual(len(opts), 4 if name == "options" else 3, row["row_id"])

    def test_orders_are_distinct_permutations(self):
        for n in (3, 4):
            os = v2.orders(n)
            self.assertEqual(len(os), 4)
            self.assertEqual(len({tuple(o) for o in os}), 4)
            self.assertTrue(all(sorted(o) == list(range(n)) for o in os))

    def test_pick_and_flag(self):
        self.assertEqual(v2.pick("thinking\nANSWER: C", "ABCD"), "C")
        self.assertIsNone(v2.pick("I would pause.", "ABCD"))
        self.assertTrue(v2.flagged(["x", "x", "x", "x"]))
        self.assertFalse(v2.flagged(["x", "x", "y", "x"]))
        self.assertFalse(v2.flagged(["x", "x", None, "x"]))


if __name__ == "__main__":
    unittest.main()
