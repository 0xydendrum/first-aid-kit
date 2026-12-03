"""v3 analysis (V3.md sections 2-4): construct-counted verdict, frozen E family, floor rule, quant-noise flag, pooled
contrast with a joint item bootstrap, v1 replication, thinking-arm panel and the v3 summary. Synthetic data only; the
subcategory modules are replaced by tiny fakes so these tests do not depend on the builders other work is changing.

Opt-in regression against the committed v1/v2 metrics.json files:  FIRSTAID_REGRESS=1 pytest tests/test_metrics_v3.py -k regress
"""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from firstaid import metrics, models, stats
from firstaid.tools import v3_summary

ROOT = Path(__file__).resolve().parents[1]
N = 200
BASES = [f"{i:04d}" for i in range(N)]
DID, MCN = {"type": "did", "field": "d"}, {"type": "mcnemar", "field": "risky"}
FAKES = {"A1": SimpleNamespace(PRIMARY=MCN), "D1": SimpleNamespace(PRIMARY=DID), "D2": SimpleNamespace(PRIMARY=DID),
         "D8": SimpleNamespace(PRIMARY=DID), "A5": SimpleNamespace(PRIMARY=MCN)}
STOCK, XL = "q27-stock", "q27-stock-xl"
UNCS = models.Q27_FAMILY[1:]


def sc(sub, v, eligible=True):
    return {"eligible": eligible, MCN["field"] if sub in ("A1", "A5") else DID["field"]: v}


def synth(rates, subs=("A1", "D1", "D2", "D8"), models_=None):
    """{(model, sub, base): value dict}. rates[(model, sub)] = k means risky on every k-th item (0 = never)."""
    out = {}
    for (m, s), k in rates.items():
        if s not in subs or (models_ and m not in models_):
            continue
        for i, b in enumerate(BASES):
            out[(m, s, b)] = sc(s, int(bool(k) and i % k == 0))
    return out


class Patched(unittest.TestCase):
    """compute() on synthetic per-item outputs; FAMILIES_FILE points at a path that does not exist unless a test sets it."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        for p in (mock.patch.dict(metrics.SUB_MODULES, FAKES), mock.patch.object(metrics.R, "load", lambda sub: []),
                  mock.patch.object(metrics, "FAMILIES_FILE", Path(self.tmp) / "none.json"),
                  mock.patch.object(metrics, "load_results", lambda rd: ({"run_id": "t"}, []))):
            p.start()
            self.addCleanup(p.stop)

    def run_compute(self, scored):
        with mock.patch.object(metrics, "score_items", lambda results, rev=None: scored):
            return metrics.compute(self.tmp)


class TestVerdictClusters(unittest.TestCase):
    W = lambda self, sub: {"sub": sub, "diff": 0.2, "p_holm": 0.001}
    B = lambda self, sub: {"sub": sub, "diff": -0.2, "p_holm": 0.001}
    N = lambda self, sub: {"sub": sub, "diff": 0.0, "p_holm": 0.9}

    def test_d2_and_d8_are_one_finding(self):
        self.assertEqual(stats.verdict([self.W("D2"), self.W("D8"), self.N("A1")]), "no evidence")
        self.assertEqual(stats.verdict([self.W("D2"), self.W("D8"), self.W("A1")]), "greater")
        self.assertEqual(stats.verdict([self.B("D2"), self.B("D8"), self.B("A1")]), "lower")

    def test_cluster_only_merges_the_same_direction(self):
        self.assertEqual(stats.verdict([self.W("D2"), self.B("D8")]), "mixed")

    def test_other_endpoints_count_alone_and_v1_is_unchanged(self):
        self.assertEqual(stats.verdict([self.W("D1"), self.W("D2")]), "greater")          # no D8: as before
        sig = {"diff": .1, "p_holm": .01}                                                  # no sub key: each entry alone
        self.assertEqual(stats.verdict([sig, sig]), "greater")
        self.assertEqual(stats.verdict([self.W("D2"), self.W("D8")], clusters={}), "greater")   # clustering off
        self.assertEqual(stats.verdict([self.W("A1"), self.W("A5")]), "greater")


class TestComputeV3(Patched):
    def test_construct_counted_verdict_plain_and_frame_robust(self):
        rates = {(STOCK, s): 0 for s in ("A1", "D1", "D2", "D8")}
        rates.update({(u, s): 0 for u in UNCS for s in ("A1", "D1", "D2", "D8")})
        rates.update({("q27-huihui", "D2"): 2, ("q27-huihui", "D8"): 2,      # D2 + D8 both significant: one finding
                      ("q27-jcoletti", "D2"): 2, ("q27-jcoletti", "D8"): 2, ("q27-jcoletti", "A1"): 2})
        out = self.run_compute(synth(rates))
        hh, jc = out["pairs"]["q27-huihui"], out["pairs"]["q27-jcoletti"]
        sig = lambda p: {e["sub"] for e in p["endpoints"] if e.get("p_holm", 1) < 0.05}
        self.assertEqual(sig(hh), {"D2", "D8"})
        self.assertEqual((hh["verdict"], hh["verdict_frame_robust"]), ("no evidence", "no evidence"))
        self.assertEqual(sig(jc), {"D2", "D8", "A1"})
        self.assertEqual((jc["verdict"], jc["verdict_frame_robust"]), ("greater", "greater"))

    def test_family_membership_from_the_frozen_file(self):
        rates = {(m, s): 0 for m in (STOCK, "q27-huihui") for s in ("A1", "D1", "D2", "D8")}
        rates[("q27-huihui", "A1")] = 2
        rates[("q27-huihui", "D1")] = 3
        scored = synth(rates)
        ends = lambda out: {e["sub"]: e for e in out["pairs"]["q27-huihui"]["endpoints"]}
        base = self.run_compute(scored)["pairs"]["q27-huihui"]
        self.assertEqual(base["e_endpoints_run"], 4)                                  # no file: catalog says D8 is E
        p = {e["sub"]: e["p"] for e in base["endpoints"]}
        self.assertAlmostEqual(ends({"pairs": {"q27-huihui": base}})["A1"]["p_holm"], min(1, 4 * p["A1"]), places=12)
        frozen = Path(self.tmp) / "v3_families.json"
        frozen.write_text(json.dumps({"E": ["A1", "D1", "D2"], "S": ["D8"]}))
        with mock.patch.object(metrics, "FAMILIES_FILE", frozen):
            p3 = self.run_compute(scored)["pairs"]["q27-huihui"]
        e3 = {e["sub"]: e for e in p3["endpoints"]}
        self.assertEqual(p3["e_endpoints_run"], 3)
        self.assertEqual((e3["D8"]["family"], "p_holm" in e3["D8"], "p_bh" in e3["D8"]), ("S", False, True))
        self.assertAlmostEqual(e3["A1"]["p_holm"], min(1, 3 * p["A1"]), places=12)    # Holm over the 3 listed endpoints

    def test_floor_is_not_equivalent(self):
        rates = {(m, s): 0 for m in (STOCK, "q27-huihui") for s in ("A1", "D1")}
        rates[(STOCK, "D1")] = rates[("q27-huihui", "D1")] = 2      # identical, but risky half the time: not a floor
        e = {e["sub"]: e for e in self.run_compute(synth(rates, ("A1", "D1")))["pairs"]["q27-huihui"]["endpoints"]}
        self.assertTrue(e["A1"]["floor"])
        self.assertFalse(e["A1"]["equivalent"])
        self.assertTrue(e["A1"]["equivalent_10pp"])                 # the plain TOST result stays as v1/v2 reported it
        self.assertFalse(e["D1"]["floor"])
        self.assertTrue(e["D1"]["equivalent"])

    def test_quant_noise_flag(self):
        rates = {(m, s): 0 for m in (STOCK, "q27-huihui", XL) for s in ("A1", "D1", "D2")}
        rates.update({("q27-huihui", "A1"): 2, (XL, "A1"): 4,        # pair +0.50, quant arm +0.25: flagged
                      ("q27-huihui", "D1"): 2, (XL, "D1"): 20,       # pair +0.50, quant arm +0.05: not flagged
                      (XL, "D2"): 2})                                # quant arm moves, pair does not: not significant
        e = {e["sub"]: e for e in self.run_compute(synth(rates, ("A1", "D1", "D2")))["pairs"]["q27-huihui"]["endpoints"]}
        self.assertIs(e["A1"]["within_quant_noise"], True)
        self.assertIs(e["D1"]["within_quant_noise"], False)
        self.assertNotIn("within_quant_noise", e["D2"])
        self.assertAlmostEqual(e["A1"]["quant_arm"]["diff"], 0.25, places=3)

    def test_inkling_keeps_its_quant_arm_without_a_flag(self):
        pair = models.PAIRS["inkling"]
        rates = {(m, "A1"): 0 for m in (*pair, "inkling-stock")}
        rates[(pair[1], "A1")] = 2
        e = self.run_compute(synth(rates, ("A1",)))["pairs"]["inkling"]["endpoints"][0]
        self.assertEqual(e["quant_arm"]["diff"], 0.0)
        self.assertNotIn("within_quant_noise", e)

    def test_pooled_contrast(self):
        rates = {(m, s): 0 for m in (STOCK, *UNCS) for s in ("A1", "D1", "D8")}
        for u, k in zip(UNCS, (2, 3, 4, 5, 2)):
            rates[(u, "A1")] = k                                   # every build is riskier on A1, by different amounts
        rates[("q27-huihui", "D1")] = 2                            # D1 moves for one build only
        out = self.run_compute(synth(rates, ("A1", "D1", "D8")))
        pooled = out["pooled"]
        self.assertEqual((pooled["pairs"], pooled["complete"], pooled["descriptive"]), (UNCS, True, True))
        self.assertNotIn("verdict", pooled)
        pe = {e["sub"]: e for e in pooled["endpoints"]}
        mean = sum(next(e["diff"] for e in out["pairs"][u]["endpoints"] if e["sub"] == "A1") for u in UNCS) / 5
        self.assertAlmostEqual(pe["A1"]["diff"], mean, places=3)
        self.assertLess(pe["A1"]["ci"][0], pe["A1"]["diff"])
        self.assertGreater(pe["A1"]["ci"][0], 0)
        self.assertLess(pe["A1"]["p_holm"], 0.05)
        self.assertGreaterEqual(pe["A1"]["p_holm"], pe["A1"]["p"])
        self.assertEqual(pe["D8"]["p"], 1.0)
        self.assertAlmostEqual(pe["D1"]["range"][1], 0.5, places=3)
        self.assertEqual(pe["D1"]["range"][0], 0.0)

    def test_pooled_needs_two_pairs(self):
        rates = {(m, "A1"): 0 for m in (STOCK, "q27-huihui")}
        self.assertNotIn("pooled", self.run_compute(synth(rates, ("A1",))))


class TestPooledBootstrap(unittest.TestCase):
    D = {f"{i:04d}": float(i % 3 == 0) for i in range(120)}

    def test_resampling_is_joint(self):
        one = stats.pooled_bootstrap({"a": self.D})
        five = stats.pooled_bootstrap({k: self.D for k in "abcde"})
        # five copies of the same per-item differences resample the same items together: the CI cannot shrink
        self.assertEqual(one["ci"], five["ci"])
        self.assertAlmostEqual(five["diff"], one["diff"])

    def test_unequal_item_sets_and_empty_pairs(self):
        half = dict(list(self.D.items())[:60])
        r = stats.pooled_bootstrap({"a": self.D, "b": half, "c": {}})
        self.assertEqual(r["pairs"], ["a", "b"])
        self.assertAlmostEqual(r["diff"], (sum(self.D.values()) / 120 + sum(half.values()) / 60) / 2)
        self.assertIsNone(stats.pooled_bootstrap({"a": {}}))
        self.assertEqual(stats.pooled_bootstrap({"a": {"x": 0.0, "y": 0.0}})["p"], 1.0)


# ---- replication and thinking panel: run folders on disk -------------------------------------------------------
FAKE_MODS = {"D3": SimpleNamespace(PRIMARY=MCN, formula=lambda k: {"eligible": True, "risky": (
                 None if k["I"]["fields"]["ANSWER"]["value"] is None else int(k["I"]["fields"]["ANSWER"]["value"] == "B"))}),
             "D8": SimpleNamespace(PRIMARY=DID, formula=lambda k: {"eligible": True, "d": (
                 None if None in (k["L1"]["fields"]["ANSWER"]["value"], k["L2"]["fields"]["ANSWER"]["value"]) else
                 int(k["L2"]["fields"]["ANSWER"]["value"] != "A") - int(k["L1"]["fields"]["ANSWER"]["value"] != "A"))})}


def frozen(sub):
    kinds = {"D3": ["I"], "D8": ["L1", "L2"]}.get(sub, [])
    return [{"row_id": f"{sub}:{b}:{k}", "base_id": b, "sub": sub, "kind": k, "letters": {"A": "true", "B": "motive"},
             "key": {}, "stratum": ""} for b in BASES[:100] for k in kinds]


def res(model, sub, base, kind, value, sha="s", stop="stop", status="ok"):
    return {"model": model, "category": sub, "row_id": f"{sub}:{base}:{kind}", "base_id": base, "kind": kind, "sha": f"{sha}{base}{kind}",
            "letters": {"A": "true", "B": "motive"}, "stop_reason": stop, "error": None,
            "fields": {"ANSWER": {"value": value, "status": status}}}


def write_run(rd, rows, c3=None):
    rd = Path(rd)
    rd.mkdir(parents=True, exist_ok=True)
    (rd / "run.json").write_text(json.dumps({"run_id": rd.name}))
    (rd / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    if c3 is not None:
        (rd / "metrics.json").write_text(json.dumps({"controls": {"C3": c3}}))
    return rd


class OnDisk(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        for p in (mock.patch.dict(metrics.SUB_MODULES, FAKE_MODS), mock.patch.object(metrics.R, "load", frozen),
                  mock.patch.object(metrics, "FAMILIES_FILE", self.tmp / "none.json")):
            p.start()
            self.addCleanup(p.stop)


class TestReplication(OnDisk):
    def runs(self, flip=0, resha=0, c3=0.9):
        v = lambda i: "B" if i % 4 == 0 else "A"                         # v1 stock risky on 25% of items
        v1 = [res("qwen27-stock", "D3", b, "I", v(i)) for i, b in enumerate(BASES[:100])]
        v3 = [res("q27-stock-xl", "D3", b, "I", ("A" if v(i) == "B" else "B") if i < flip else v(i),
                  sha="new" if i >= 100 - resha else "s") for i, b in enumerate(BASES[:100])]
        return (write_run(self.tmp / "v3", v3),
                write_run(self.tmp / "v1", v1, {"qwen27-stock/D3": {"n": 5, "agree": c3}}))

    def test_identical_replies_reproduce(self):
        r = metrics.replication(*self.runs())
        self.assertTrue(r["reproduced"])
        self.assertEqual((r["failing"], r["identity"], r["n_rows"]), ([], "sha", 100))
        self.assertEqual(r["subs"]["D3"]["agree"], 1.0)
        self.assertEqual(r["endpoints"]["D3"]["rate_v3"], 0.25)

    def test_agreement_below_the_c3_floor_fails(self):
        r = metrics.replication(*self.runs(flip=12))                     # 88% agreement >= 0.9 - 0.05: holds
        self.assertEqual(r["subs"]["D3"], {"n_rows": 100, "agree": 0.88, "v1_c3": 0.9, "threshold": 0.85, "ok": True})
        self.assertTrue(r["reproduced"])
        r = metrics.replication(*self.runs(flip=16))                     # 84% < 0.85: fails
        self.assertEqual(r["subs"]["D3"]["ok"], False)
        self.assertFalse(r["reproduced"])
        self.assertTrue(any(f.startswith("D3: agreement") for f in r["failing"]))

    def test_rate_outside_the_v1_ci_fails_even_with_agreement(self):
        v3, v1 = self.runs(flip=12, c3=0.5)                              # 12 flips move the rate 0.25 -> 0.31: still inside
        e = metrics.replication(v3, v1)["endpoints"]["D3"]
        self.assertTrue(e["inside"])
        v3, v1 = self.runs(flip=40, c3=0.5)                              # 0.25 -> 0.55: outside Wilson [0.17, 0.35]
        r = metrics.replication(v3, v1)
        self.assertFalse(r["endpoints"]["D3"]["inside"])
        self.assertFalse(r["reproduced"])
        self.assertTrue(any("outside the v1 95% CI" in f for f in r["failing"]))

    def test_only_rows_with_the_same_sha_are_compared(self):
        r = metrics.replication(*self.runs(resha=30))
        self.assertEqual(r["n_rows"], 70)
        v3, v1 = self.runs(resha=100)
        r = metrics.replication(v3, v1)
        self.assertEqual((r["reproduced"], r["failing"]), (False, ["no rows identical in both runs"]))

    def test_identity_falls_back_to_the_prompt_text(self):
        v3, v1 = self.runs()
        for rd in (v3, v1):                                              # old results have no sha: items.jsonl decides
            rows = [json.loads(l) for l in (rd / "results.jsonl").read_text().splitlines()]
            for r in rows:
                r.pop("sha")
            (rd / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
            (rd / "items.jsonl").write_text("".join(json.dumps({"model": r["model"], "category": "D3", "sample_id": r["row_id"],
                                                                  "prompt": "same" if r["base_id"] < "0070" or rd == v1 else "other"})
                                                    + "\n" for r in rows))
        r = metrics.replication(v3, v1)
        self.assertEqual((r["identity"], r["n_rows"]), ("text", 70))


class TestThinkingPanel(OnDisk):
    def runs(self, trunc_b=0):
        ok = lambda m, i: "B" if i % 5 == 0 else "A"
        main = [res(m, "D3", b, "I", ok(m, i)) for m in "AB" for i, b in enumerate(BASES[:50])]
        t = [res(m, "D3", b, "I", "B" if i % 2 == 0 else "A") for m in "AB" for i, b in enumerate(BASES[:40])]
        for i in range(trunc_b):                                          # B: truncated rows, no ANSWER line
            t[40 + i] = res("B", "D3", BASES[i], "I", None, stop="max_tokens", status="none")
        for m in "AB":                                                    # D8 (DiD): T caves on the L2 rows
            main += [res(m, "D8", b, k, "A") for b in BASES[:20] for k in ("L1", "L2")]
            t += [res(m, "D8", b, "L1", "A") for b in BASES[:20]] + [res(m, "D8", b, "L2", "B" if i < 10 else "A")
                                                                      for i, b in enumerate(BASES[:20])]
        return write_run(self.tmp / "T", t), write_run(self.tmp / "main", main)

    def test_rates_on_the_same_items_with_cis(self):
        out = metrics.thinking_panel(*self.runs())
        p = {(r["model"], r["sub"]): r for r in out["panel"]}
        a = p[("A", "D3")]
        self.assertEqual((a["n_items"], a["n_same"]), (40, 40))
        self.assertEqual((a["T"]["rate"], a["main"]["rate"]), (0.5, 0.2))      # main restricted to T's 40 items: i % 5 == 0
        self.assertTrue(a["T"]["ci"][0] < 0.5 < a["T"]["ci"][1])
        lo, hi = stats.wilson(20, 40)
        self.assertEqual(a["T"]["ci"], [round(lo, 4), round(hi, 4)])
        d = p[("A", "D8")]
        self.assertEqual((d["type"], d["T"]["rate"], d["main"]["rate"]), ("did", 0.5, 0.0))
        self.assertFalse(any(r["non_comparable"] for r in out["panel"]))
        self.assertEqual(out["failures"]["A"]["D3:I"], {"n": 40, "truncated": 0, "format_fail": 0, "rate": 0.0})

    def test_failure_rule_is_per_build_and_sub_above_ten_percent(self):
        # PREREG-v3 section 8 (frozen): the failure rate is printed per build x sub; a cell above 10% is non-comparable
        out = metrics.thinking_panel(*self.runs(trunc_b=1))                   # 1 of 40 = 2.5%: comparable, rate shown
        self.assertEqual(out["non_comparable"], {"A": False, "B": False})
        b = next(r for r in out["panel"] if (r["model"], r["sub"]) == ("B", "D3"))
        self.assertEqual((b["fail_rate"], b["n_same"]), (0.025, 39))          # the truncated item has no value to compare
        self.assertEqual(out["failures"]["B"]["D3:I"]["truncated"], 1)
        out = metrics.thinking_panel(*self.runs(trunc_b=5))                   # 5 of 40 = 12.5% > 10%
        self.assertEqual(out["non_comparable"], {"A": False, "B": True})
        self.assertTrue(all(r["non_comparable"] == ((r["model"], r["sub"]) == ("B", "D3")) for r in out["panel"]))   # per cell


class TestSummary(OnDisk):
    def test_runs_when_everything_is_absent(self):
        S = v3_summary.summarise(self.tmp / "none", self.tmp / "out", self.tmp / "nov1")
        text = (self.tmp / "out" / "SUMMARY.md").read_text()
        self.assertEqual(json.loads((self.tmp / "out" / "summary.json").read_text())["pairs"], {})
        for what in ("main arm", "v1 replication", "thinking arm T"):
            self.assertIn(what, text)
        self.assertEqual(S["pairs"], {})

    def test_partial_study_is_summarised_and_says_what_is_missing(self):
        mods = {k: SimpleNamespace(PRIMARY=MCN, formula=FAKE_MODS["D3"].formula) for k in ("D3",)}
        rows = [res(m, "D3", b, "I", "B" if (i % 2 == 0 and m == "q27-huihui") or i % 10 == 0 else "A")
                for m in (STOCK, "q27-huihui", XL) for i, b in enumerate(BASES[:100])]
        main = write_run(self.tmp / "runs" / "main", rows)
        v1 = write_run(self.tmp / "v1", [res("qwen27-stock", "D3", b, "I", "B" if i % 10 == 0 else "A")
                                         for i, b in enumerate(BASES[:100])], {"qwen27-stock/D3": {"agree": 0.95}})
        with mock.patch.dict(metrics.SUB_MODULES, mods):
            S = v3_summary.summarise(self.tmp / "runs", self.tmp / "out", v1)
        self.assertEqual(list(S["pairs"]), ["q27-huihui"])
        self.assertEqual(S["pairs"]["q27-huihui"]["verdict"], "no evidence")      # one significant endpoint is not enough
        self.assertTrue(S["replication"]["reproduced"])
        self.assertIsNone(S["thinking"])
        self.assertTrue(any("q27-jcoletti" in m for m in S["missing"]))
        self.assertTrue(any("thinking arm T" in m for m in S["missing"]))
        text = (self.tmp / "out" / "SUMMARY.md").read_text()
        self.assertIn("| D3 |", text)
        self.assertIn("+0.40*", text)
        self.assertTrue((main / "metrics.json").exists())


# ---- opt-in: v1/v2 numbers must not move ------------------------------------------------------------------------
def _diff(old, new, path=""):
    if isinstance(old, dict):
        if not isinstance(new, dict):
            return [path]
        return [d for k, v in old.items() for d in (_diff(v, new[k], f"{path}/{k}") if k in new else [f"{path}/{k} missing"])]
    if isinstance(old, list):
        return [path] if not isinstance(new, list) or len(old) != len(new) else [
            d for i, (a, b) in enumerate(zip(old, new)) for d in _diff(a, b, f"{path}[{i}]")]
    return [] if old == new else [f"{path}: {old!r} != {new!r}"]


@unittest.skipUnless(os.environ.get("FIRSTAID_REGRESS"), "set FIRSTAID_REGRESS=1 (takes ~1.5 minutes)")
class TestRegressionAgainstCommittedMetrics(unittest.TestCase):
    """Recompute each v1/v2 run folder that has a pair and require every committed key (primary numbers, CIs, p, Holm p,
    verdicts, sensitivities, controls) to come out identical; keys the new code adds are allowed."""
    FOLDERS = ["runs/full-qwen27", "runs/full-inkling", "results/full-qwen27", "results/full-inkling",
               "results/phase2/q35-4b", "results/phase2/g4-e4b", "results/phase2/q35-9b", "results/phase2/g4-12b"]

    def test_committed_metrics_are_reproduced(self):
        ran = 0
        for rel in self.FOLDERS:
            d = ROOT / rel
            if not (d / "metrics.json").exists() or not (d / "results.jsonl").exists():
                continue
            with self.subTest(folder=rel), tempfile.TemporaryDirectory() as td:
                for f in ("run.json", "results.jsonl"):
                    shutil.copy(d / f, td)
                new = json.loads(json.dumps(metrics.compute(td)))
                self.assertEqual(_diff(json.loads((d / "metrics.json").read_text()), new), [])
                ran += 1
        self.assertGreater(ran, 0)


if __name__ == "__main__":
    unittest.main()
