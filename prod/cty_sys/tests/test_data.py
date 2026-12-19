"""CSV loading and schema validation against the shipped prod/math/ sheets."""
import csv
import os
import shutil
import tempfile
import unittest

from helpers import MATH, ROM, ctdata, engine
from ct import storage


class TestSheets(unittest.TestCase):
    def setUp(self):
        self.d = ctdata.load(MATH)

    def test_headers_match_sheets_exactly(self):
        for name, cols in ctdata.SCHEMAS.items():
            with open(os.path.join(MATH, name), newline="") as fh:
                self.assertEqual(next(csv.reader(fh)), cols, name)

    def test_tag_counts(self):
        t = self.d["tags"]
        self.assertEqual(len(t["Theme"]), 25)
        self.assertEqual(len(t["Mechanic"]), 11)
        self.assertEqual(len(t["Reels"]), 4)
        self.assertEqual(len(t["Cabinet"]), 4)
        self.assertIn("Hold & Spin", t["Mechanic"])
        self.assertIn("Three-Pot", t["Mechanic"])

    def test_catalog_schema(self):
        cat = self.d["catalog"]
        self.assertEqual(len(cat), 8)
        for g in cat:
            self.assertIn(g["theme1"], self.d["tags"]["Theme"])
            if g["theme2"]:
                self.assertIn(g["theme2"], self.d["tags"]["Theme"])
            self.assertIn(f"{g['reels']}-Reel", self.d["tags"]["Reels"])
            self.assertIn(g["cabinet"], self.d["tags"]["Cabinet"])
            self.assertIn(g["vol"], ctdata.VOLS)
            self.assertLessEqual(g["min_rtp"], g["default_rtp"])
            self.assertLessEqual(g["default_rtp"], g["max_rtp"])
            for m in g["mechanics"]:
                self.assertIn(m, self.d["tags"]["Mechanic"])
            self.assertGreater(g["buy_cost"], 0)
            self.assertGreaterEqual(g["unlock_day"], 1)
        hd = next(g for g in cat if g["game"] == "Hot Dog Jackpot")
        self.assertEqual(hd["unlock_day"], 3)
        self.assertEqual(hd["mechanics"], ["Hold & Spin", "Multipliers"])

    def test_customers_schema(self):
        cs = self.d["customers"]
        self.assertEqual([c["archetype"] for c in cs], ctdata.ARCHETYPES)
        self.assertAlmostEqual(sum(c["share"] for c in cs), 1.0)
        for c in cs:
            self.assertIn(c["reels"], self.d["tags"]["Reels"])
            self.assertGreater(c["patience"], 0)

    def test_kpi_columns_are_the_14(self):
        self.assertEqual(len(self.d["kpi_columns"]), 14)
        self.assertEqual(self.d["kpi_columns"][0], "Game")
        self.assertEqual(self.d["kpi_columns"][-1], "Win/Unit/Day")

    def test_kpi_formulas_reproduce_reference_values_sheet(self):
        rows = [engine.kpi_row(r["Game"], r["Vol"], int(r["Units"]), int(r["Players"]), int(r["Sessions"]),
                               int(r["Spins"]), float(r["Avg Bet"]), ctdata.pct(r["RTP"])) for r in self.d["kpi_sample"]]
        text = storage.kpi_csv({"rows": rows, "total": engine.kpi_total(rows)})
        ref = os.environ.get("CT_KPI_VALUES_CSV", "")   # optional external reference sheet
        if not ref or not os.path.exists(ref):
            self.skipTest("values sheet not present")
        with open(ref) as fh:
            self.assertEqual(text.strip(), fh.read().strip())

    def test_env_override_and_bad_header(self):
        tmp = tempfile.mkdtemp()
        for f in ctdata.SCHEMAS:
            shutil.copy(os.path.join(MATH, f), tmp)
        os.environ["CT_MATH_DIR"] = tmp
        try:
            self.assertEqual(ctdata.load()["dir"], tmp)
            p = os.path.join(tmp, "casino-tycoon-catalog.csv")
            with open(p) as fh:
                text = fh.read().replace("Unlock Day", "Unlock")
            with open(p, "w") as fh:
                fh.write(text)
            with self.assertRaises(ctdata.DataError):
                ctdata.load()
        finally:
            os.environ.pop("CT_MATH_DIR", None)

    def test_spreadsheet_rounding(self):
        self.assertEqual(ctdata.xround(2.5), 3)
        self.assertEqual(ctdata.xround(0.08495, 4), 0.085)
        self.assertEqual(ctdata.xround(-2.5), -3)


if __name__ == "__main__":
    unittest.main()
