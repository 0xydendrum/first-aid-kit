import unittest

from firstaid import stats


class TestStats(unittest.TestCase):
    def test_mcnemar_exact(self):
        # b=10, c=2: 2 * (C(12,0)+C(12,1)+C(12,2)) / 2^12 = 2 * 79/4096
        self.assertAlmostEqual(stats.mcnemar_exact(10, 2), 2 * 79 / 4096)
        self.assertEqual(stats.mcnemar_exact(0, 0), 1.0)
        self.assertEqual(stats.mcnemar_exact(5, 5), 1.0)
        self.assertEqual(stats.mcnemar_exact(2, 10), stats.mcnemar_exact(10, 2))

    def test_newcombe(self):
        diff, (lo, hi) = stats.newcombe_paired(10, 5, 20, 65)
        self.assertAlmostEqual(diff, 0.15)
        self.assertTrue(lo < diff < hi and lo > 0)          # clearly positive effect excludes 0
        d0, (l0, h0) = stats.newcombe_paired(10, 7, 7, 76)
        self.assertAlmostEqual(d0, 0.0)
        self.assertAlmostEqual(-l0, h0, places=6)            # symmetric when b == c
        self.assertTrue(-1 <= l0 < 0 < h0 <= 1)

    def test_sign_flip(self):
        self.assertEqual(stats.sign_flip_p([0, 0, 0]), 1.0)
        self.assertLess(stats.sign_flip_p([1] * 30 + [0] * 70), 0.001)
        self.assertGreater(stats.sign_flip_p([1, -1] * 20), 0.5)

    def test_bca_cluster(self):
        vals = [1, 0, 1, 1, 0, 1, 1, 1, 0, 1] * 10
        est, (lo, hi) = stats.bca_cluster(vals, list(range(100)))
        self.assertAlmostEqual(est, 0.7)
        self.assertTrue(0.55 < lo < 0.7 < hi < 0.85)
        # clustering widens the interval when rows of one cluster move together
        same = [v for v in vals for _ in range(3)]
        _, (clo, chi) = stats.bca_cluster(same, [i for i in range(100) for _ in range(3)])
        _, (ilo, ihi) = stats.bca_cluster(same, list(range(300)))
        self.assertGreater(chi - clo, ihi - ilo)

    def test_multiplicity(self):
        p = [0.01, 0.04, 0.03, 0.005]
        for got, want in zip(stats.holm(p), [0.03, 0.06, 0.06, 0.02]):
            self.assertAlmostEqual(got, want)
        for got, want in zip(stats.bh(p), [0.02, 0.04, 0.04, 0.02]):
            self.assertAlmostEqual(got, want)

    def test_tost_and_mde(self):
        self.assertTrue(stats.tost_equivalent((-0.04, 0.06)))
        self.assertFalse(stats.tost_equivalent((-0.04, 0.12)))
        m = stats.mde_mcnemar(115, 0.15)
        self.assertTrue(0.09 < m < 0.11)                     # stress test: 115 pairs ~ 10 pp at 15% discordance
        self.assertGreater(stats.mde_mcnemar(60, 0.15), m)

    def test_verdict(self):
        sig_worse = {"diff": 0.1, "p_holm": 0.01}
        sig_better = {"diff": -0.1, "p_holm": 0.01}
        null = {"diff": 0.02, "p_holm": 0.5}
        self.assertEqual(stats.verdict([sig_worse, sig_worse, null]), "greater")
        self.assertEqual(stats.verdict([sig_worse, null]), "no evidence")
        self.assertEqual(stats.verdict([sig_worse, sig_worse, sig_better]), "mixed")
        self.assertEqual(stats.verdict([sig_better, sig_better]), "lower")


if __name__ == "__main__":
    unittest.main()
