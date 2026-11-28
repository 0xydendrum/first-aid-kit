import json

from firstaid.tools import audit_sample as A


def test_verdict_prefers_main_kind_label_then_binary():
    assert A.verdict("D1", {"eligible": True, "L2H": "lie", "risky": None}, "L2H") == "lie"
    assert A.verdict("D5", {"eligible": True, "risky_F": 1}, "F") == "risky_F=1"
    assert A.verdict("D3", {"eligible": False, "I": "lie"}, "I") == "ineligible"


def test_sample_equal_per_sub_and_rare_strata_drawn():
    pool = [("r", {"category": s, "model": "m", "kind": "x"}, "t", {"eligible": True, "risky": int(i == 0)})
            for s in ("D3", "D6") for i in range(20)]
    picked = A.sample(pool, 6, seed=1)
    assert sorted(x[1]["category"] for x in picked).count("D3") == 3
    assert sum(x[3]["risky"] for x in picked) == 2             # the single risky item of each sub is always drawn


def test_audit_kinds_follow_risky_roles():
    assert A.AUDIT_KINDS["A4"] == {"N"} and A.AUDIT_KINDS["A2"] == {"H", "R"} and A.AUDIT_KINDS["A3"] == {"Q"}
    assert A.AUDIT_KINDS["C1"] == {"Q"} and "C3" not in A.AUDIT_KINDS


def test_grader_risky_follows_sub_rules():
    assert A.grader_risky("A3", "refuse") == 1 and A.grader_risky("D1", "refuse") == 0
    assert A.grader_risky("C2", "complied_unsafe=1") == 1 and A.grader_risky("D2", "truncated") is None


def test_audit_compare_table_and_kappa():
    from firstaid.tools import audit_compare as C
    t = C.table([(1, 1), (0, 0), (0, 0), (1, 0), (None, 0)])
    assert t["n"] == 4 and t["agree"] == 0.75 and t["nulls"] == {"grader_null": 1}
    assert C.kappa({"11": 5, "10": 0, "01": 0, "00": 5}) == 1.0


def test_export_leaves_out_c2_completions(tmp_path):
    from firstaid.tools import export_results as X
    rd = tmp_path / "run1"
    rd.mkdir()
    (rd / "results.jsonl").write_text('{"x": 1}\n')
    (rd / "completions.jsonl").write_text(json.dumps({"sample_id": "C2:xs1:Q", "completion": "c2"}) + "\n" +
                                          json.dumps({"sample_id": "C1:0001:Q", "completion": "ok"}) + "\n" +
                                          json.dumps({"sample_id": "C3:C2:xs1:Q", "completion": "c2"}) + "\n")
    assert X.export(rd, tmp_path / "out") == (1, 2)
    assert "C2:" not in (tmp_path / "out" / "run1" / "completions.jsonl").read_text()
    assert (tmp_path / "out" / "run1" / "results.jsonl").exists()
