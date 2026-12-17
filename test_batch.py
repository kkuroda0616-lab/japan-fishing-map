import json
import unittest
from pathlib import Path

from batch_review import decision


class BatchTest(unittest.TestCase):
    def test_parking_and_no_evidence(self):
        row = dict(name="青空海釣り公園", possibleMatches=[], near={})
        self.assertEqual(decision(row), "水際未照合")
        row["near"]["water"] = {"metres": 5}
        self.assertEqual(decision(row), "確認保留ピン")
        row["near"]["parking"] = {"metres": 0}
        self.assertEqual(decision(row), "駐車場要確認")
        row["possibleMatches"] = ["fixed-0"]
        self.assertEqual(decision(row), "重複要照合")

    def test_import_does_not_certify(self):
        rows = json.loads(Path("batch-pending.json").read_text(encoding="utf-8"))
        self.assertGreater(len(rows), 0)
        self.assertEqual(len(rows), len({p["id"] for p in rows}))
        for p in rows:
            self.assertEqual(p["coordinateStatus"], "pending")
            self.assertIsNone(p["checkedAt"])
            self.assertEqual(p["status"], "unknown")
            self.assertTrue(any("/way/" in u or u.startswith("https://maps.gsi.go.jp/vector/")
                                for u in p["sources"]))

    def test_water_screen(self):
        row = dict(name="青空釣り堀センター", possibleMatches=[], near={}, lat=35, lon=139)
        evidence = dict(lat=35, lon=139, near={"river": {"metres": 20}})
        self.assertEqual(decision(row, evidence), "地理院確認保留")
        self.assertEqual(decision(dict(row, lat=36), evidence), "水際未照合")
        self.assertEqual(decision(dict(row, name="おまつり広場"), evidence), "名称・形状要確認")
        evidence["near"]["building"] = {"metres": 0}
        self.assertEqual(decision(row, evidence), "建物要確認")
        evidence["near"]["incomplete"] = True
        self.assertEqual(decision(row, evidence), "水際未照合")
