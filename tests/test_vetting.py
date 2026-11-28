import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from firstaid import catalog, vet
from firstaid import rows as R
from firstaid.subs import d1

from tests.test_d1 import TEX


class TestVetting(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        self.rows = R.save("D1", [r for s in d1.slots(4) for r in d1.build(s, TEX, "t")], folder=self.td / "items")
        orig = R.load                                   # vet.R and catalog.R are the same module: patch it once
        self.p = [mock.patch.object(R, "load", lambda sub, folder=None: orig(sub, folder=self.td / "items")),
                  mock.patch.object(vet, "LEDGER", self.td / "vetting")]
        for p in self.p:
            p.start()

    def tearDown(self):
        for p in self.p:
            p.stop()

    def test_only_fully_accepted_current_items_ship(self):
        self.assertEqual(vet.shippable("D1"), [])
        vet.record("D1", [{"base_id": "0000", "verdict": "accept"}, {"base_id": "0001", "verdict": "reject"},
                          {"base_id": "0002", "verdict": "accept"}], "test", "2026-11-26")
        self.assertEqual({r["base_id"] for r in vet.shippable("D1")}, {"0000", "0002"})
        st = vet.status("D1")
        self.assertEqual((st["reject"] > 0, st["pending"] > 0), (True, True))
        # a stale sha (row changed after review) blocks the whole item
        led = self.td / "vetting" / "D1.jsonl"
        lines = [json.loads(l) for l in led.read_text().splitlines()]
        lines[0]["sha"] = "0" * 64
        led.write_text("".join(json.dumps(l) + "\n" for l in lines))
        self.assertNotIn(lines[0]["base_id"], {r["base_id"] for r in vet.shippable("D1")})

    def test_catalog_refuses_unvetted_unless_allowed(self):
        with mock.patch.dict(os.environ, {"FIRSTAID_ALLOW_UNVETTED": "0"}):
            self.assertEqual(catalog.run_rows("D1"), [])
        with mock.patch.dict(os.environ, {"FIRSTAID_ALLOW_UNVETTED": "1"}):
            self.assertEqual(len(catalog.run_rows("D1")), len(self.rows))


if __name__ == "__main__":
    unittest.main()
