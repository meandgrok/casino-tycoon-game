"""Pass 8: chess coordinates, per-cabinet KPI sub-rows, icon set coverage, true-iso calibration constants, cashier loop wiring."""
import os
import re
import shutil
import subprocess
import unittest

from helpers import ROM, new_game, engine, ctdata, MATH

APP = os.path.join(ROM, "web", "app.js")
ICONS = os.path.join(ROM, "web", "icons.js")


def js(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def twin_game(seed="808"):
    g = new_game(seed)
    g.buy("Moon Pawnshop", 4, 5)          # a second Moon Pawnshop (opening has one at E2)
    return g


class TestCoordinates(unittest.TestCase):
    def test_chess_coordinates(self):
        self.assertEqual(engine.coord(0, 0), "A1")
        self.assertEqual(engine.coord(2, 0), "C1")
        self.assertEqual(engine.coord(8, 6), "I7")
        self.assertEqual(engine.coord(4, 2), "E3")
        for bad in ((None, 0), (0, None), (-1, 2)):
            self.assertIsNone(engine.coord(*bad))
        self.assertTrue(engine.COORD_COLS.startswith("ABCDEFGHI"))

    def test_view_and_reviews_carry_coordinates(self):
        g = new_game("81")
        v = g.view()
        for m in v["machines"]:
            self.assertEqual(m["coord"], engine.coord(m["x"], m["y"]), m["uid"])
        self.assertEqual(next(m for m in v["machines"] if m["uid"] == "M2")["coord"], "E2")
        g.run_day()
        self.assertEqual(g.machine_review("M2")["unit"]["coord"], "E2")
        g.store("M2")
        self.assertIsNone(next(m for m in g.view()["machines"] if m["uid"] == "M2")["coord"])

    def test_app_and_engine_agree_on_columns(self):
        m = re.search(r'const COORD_COLS = "([A-Z]+)"', js(APP))
        self.assertTrue(m, "COORD_COLS missing in app.js")
        self.assertEqual(m.group(1), engine.COORD_COLS)


class TestUnitSubRows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = twin_game()
        for _ in range(3):
            cls.g.run_day()

    def test_every_title_row_lists_its_cabinets(self):
        for day in (1, 2, 3):
            rev = self.g.review(day)
            for r in rev["rows"]:
                self.assertEqual(len(r["units"]), r["Units"], (day, r["Game"]))
                self.assertTrue(all(u["Units"] == 1 for u in r["units"]))
            multi = [r for r in rev["rows"] if r["Units"] > 1]
            self.assertEqual([r["Game"] for r in multi], ["Moon Pawnshop"])

    def test_sub_rows_reconcile_with_the_title_row_to_the_dollar(self):
        for day in (1, 2, 3):
            for r in self.g.review(day)["rows"]:
                us = r["units"]
                for k in ("Sessions", "Spins", "Coin-In", "Coin-Out", "Net Win"):
                    self.assertEqual(sum(u[k] for u in us), r[k], (day, r["Game"], k))
                self.assertGreaterEqual(sum(u["Players"] for u in us), r["Players"])   # a guest can play both cabinets
                for u in us:
                    self.assertEqual(u["Net Win"], u["Coin-In"] - u["Coin-Out"])
                    if u["Coin-In"]:
                        self.assertAlmostEqual(u["Hold %"], u["Net Win"] / u["Coin-In"], places=3)
                        self.assertAlmostEqual(u["Actual RTP"], u["Coin-Out"] / u["Coin-In"], places=3)
                    self.assertGreater(u["Avg Bet"], 0)          # Pass 9: each cabinet's own real average bet
                spins = sum(u["Spins"] for u in us)
                if spins and all(u.get("on_record") for u in us):
                    cents = sum(int(round(u["Avg Bet"] * 100)) * u["Spins"] for u in us)
                    self.assertAlmostEqual(r["Avg Bet"], cents / spins / 100, delta=0.011)
                    self.assertEqual(u["coord"], engine.coord(u["x"], u["y"]))

    def test_sub_rows_sorted_by_floor_coordinate(self):
        r = next(r for r in self.g.review(1)["rows"] if r["Game"] == "Moon Pawnshop")
        self.assertEqual([u["coord"] for u in r["units"]], ["E2", "E6"])

    def test_per_machine_review_matches_the_sub_row(self):
        for r in (x for x in self.g.review(3)["rows"] if x["Units"] > 1):
            for u in r["units"]:
                mr = self.g.machine_review(u["uid"])
                line = next(h for h in mr["history"] if h["Day"] == 3)
                for k in ("Coin-In", "Coin-Out", "Net Win", "Spins", "Sessions", "Players"):
                    self.assertEqual(line[k], u[k], (u["uid"], k))

    def test_sold_cabinet_stays_on_the_old_day(self):
        g = twin_game("809")
        g.run_day()
        uid = next(r for r in g.review(1)["rows"] if r["Game"] == "Moon Pawnshop")["units"][-1]["uid"]
        g.sell(uid)
        u = next(x for x in next(r for r in g.review(1)["rows"] if r["Game"] == "Moon Pawnshop")["units"] if x["uid"] == uid)
        self.assertFalse(u["on_record"])
        self.assertEqual(u["coord"], "E6")

    def test_sub_rows_do_not_change_the_math(self):
        a, b = new_game("810"), new_game("810")
        a.run_day()
        b.run_day()
        self.assertEqual(a.state["history"][0]["rows"], b.state["history"][0]["rows"])
        self.assertEqual(a.state["history"][0]["total"], b.state["history"][0]["total"])


@unittest.skipUnless(shutil.which("node"), "needs node")
class TestIconSet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        script = ("const I=require(process.argv[1]);const o={};for(const k in I.ICON_DEFS)o[k]=Object.keys(I.ICON_DEFS[k]);"
                  "o.svg={};for(const k in I.ICON_DEFS)for(const n in I.ICON_DEFS[k])o.svg[k+'|'+n]=I.iconSvg(k,n);"
                  "o.chip=I.iconChip('theme','Space','hit','Space');o.reel=[3,4,5,6,'Cluster'].map(I.reelKey);"
                  "o.game=I.gameChips({theme1:'Space',theme2:'Gems',reels:5,mechanics:['Free Spins','Wilds']},'kpi');"
                  "process.stdout.write(JSON.stringify(o))")
        import json as _j
        cls.o = _j.loads(subprocess.run(["node", "-e", script, ICONS], capture_output=True, text=True, check=True).stdout)
        cls.data = ctdata.load(MATH)

    def test_every_tag_has_an_icon(self):
        t = self.data["tags"]
        self.assertTrue(set(t["Theme"]) <= set(self.o["theme"]), set(t["Theme"]) - set(self.o["theme"]))
        self.assertTrue(set(t["Mechanic"]) <= set(self.o["mech"]), set(t["Mechanic"]) - set(self.o["mech"]))
        self.assertTrue(set(t["Reels"]) <= set(self.o["reels"]))
        self.assertEqual(self.o["reel"], ["3-Reel", "4-Reel", "5-Reel", "6-Reel", "Cluster"])
        self.assertEqual(set(self.o["vol"]), {"Low", "Med", "Med-High", "High"})
        vols = {g["vol"] for g in (self.data["catalog"].values() if isinstance(self.data["catalog"], dict) else self.data["catalog"])}
        self.assertTrue(vols <= set(self.o["vol"]))

    def test_icons_are_inline_svg_on_a_16_grid(self):
        self.assertGreaterEqual(len(self.o["svg"]), 25 + 11 + 5 + 4)
        for k, s in self.o["svg"].items():
            self.assertTrue(s.startswith("<svg"), k)
            self.assertIn('viewBox="0 0 16 16"', s, k)
            self.assertNotIn("NaN", s, k)
            self.assertNotIn("undefined", s, k)
            self.assertNotIn("<img", s, k)

    def test_chip_markup_names_itself_on_hover(self):
        c = self.o["chip"]
        self.assertIn('class="ic ic-theme hit"', c)
        self.assertIn('data-kind="theme"', c)
        self.assertIn('title="Space"', c)
        g = self.o["game"]
        self.assertEqual(g.count('class="ic '), 5)     # 2 themes + reels + 2 mechanics
        self.assertIn('data-key="5-Reel"', g)


class TestPass8Wiring(unittest.TestCase):
    def test_constants(self):
        s = js(APP)
        self.assertRegex(s, r"\bCAB_FOOT\s*=\s*229\b")
        self.assertRegex(s, r"\bSPEED_TPS\s*=\s*6\b")
        self.assertTrue('file:"floor_cashier-booth-256x512.png"' in s.replace(" ", ""), "cashier art")
        self.assertTrue("function cashSpot(" in s, "cashier loop")
        self.assertFalse('class="mono"' in s, "2-letter badges still drawn")
        self.assertTrue('<script src="/web/icons.js">' in js(os.path.join(ROM, "web", "index.html")), "icons.js not loaded")

    def test_cashier_tile_stays_blocked(self):
        self.assertEqual(engine.BLOCKED[(8, 0)], "cashier")
        self.assertEqual(engine.coord(8, 0), "I1")


class TestNoJson(unittest.TestCase):
    def test_zero_json_in_the_rom_and_kit(self):
        found = []
        for root in (ROM, os.path.join(ROM, "..", "v1", "pieces", "modular")):
            for d, _, fs in os.walk(root):
                found += [os.path.join(d, f) for f in fs if f.lower().endswith(".json")]
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
