"""YAML save/load round-trip and cc.sht-compatible CSV export."""
import csv
import io
import os
import shutil
import subprocess
import unittest

import yaml

from helpers import new_game, tmpdirs, ROM, MATH, ctdata, engine
from ct import storage


class TestSaves(unittest.TestCase):
    def setUp(self):
        self.tmp = tmpdirs()

    def test_yaml_round_trip_and_determinism(self):
        g = new_game("4242", "Round Trip")
        g.set_rtp("M2", 0.95)
        for _ in range(5):
            g.run_day()
        path = storage.save_state(g.state)
        self.assertTrue(path.endswith("saves/round-trip.yaml"))
        with open(path) as fh:
            text = fh.read()
        self.assertFalse(text.lstrip().startswith("{"))
        st = yaml.safe_load(text)
        self.assertEqual(st, g.state)
        loaded = engine.Game(g.data, storage.load_state("round-trip"))
        for _ in range(5):
            a, b = g.run_day(), loaded.run_day()
            self.assertEqual(a["report"]["total"], b["report"]["total"])
        self.assertEqual(g.state, loaded.state)
        self.assertEqual([s["slug"] for s in storage.list_saves()], ["round-trip"])

    def test_facing_persists_in_yaml(self):
        g = new_game("9", "Facing Keep")
        g.rotate("M1", "nw"); g.rotate("M2")
        path = storage.save_state(g.state)
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("facing: nw", text)
        back = engine.Game(g.data, storage.load_state("facing-keep"))
        self.assertEqual([m["facing"] for m in back.state["machines"]], [m["facing"] for m in g.state["machines"]])
        self.assertEqual(back.machine("M1")["facing"], "nw")
        self.assertEqual(back.machine("M2")["facing"], "sw")

    def test_legacy_yaml_without_facing_loads_as_se(self):
        g = new_game("9", "Old Save")
        for m in g.state["machines"]:
            del m["facing"]
        path = storage.save_state(g.state)
        with open(path, encoding="utf-8") as fh:
            self.assertNotIn("facing", fh.read())
        loaded = storage.load_state("old-save")
        self.assertTrue(all(m["facing"] == "se" for m in loaded["machines"]))
        self.assertTrue(all(m["facing"] == "se" for m in engine.Game(g.data, loaded).state["machines"]))

    def test_machine_history_round_trips_in_yaml(self):
        g = new_game("12", "History Keep")
        for _ in range(3):
            g.run_day()
        path = storage.save_state(g.state)
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("history:", text)
        back = engine.Game(g.data, storage.load_state("history-keep"))
        self.assertEqual([m["history"] for m in back.state["machines"]], [m["history"] for m in g.state["machines"]])
        self.assertEqual(back.machine_review("M1"), g.machine_review("M1"))
        back.run_day()                                           # and the history keeps growing after a reload
        self.assertEqual(len(back.machine("M1")["history"]), 4)

    def test_legacy_yaml_without_machine_history_loads_empty(self):
        g = new_game("12", "Older Save")
        g.run_day()
        for m in g.state["machines"]:
            del m["history"]
        storage.save_state(g.state)
        loaded = storage.load_state("older-save")
        self.assertTrue(all(m["history"] == [] for m in loaded["machines"]))
        back = engine.Game(g.data, loaded)
        self.assertEqual(back.machine_review("M1")["lifetime"], None)

    def test_corrupt_save_is_a_clean_error(self):
        with open(os.path.join(storage.saves_dir(), "broken.yaml"), "w", encoding="utf-8") as fh:
            fh.write("a: b: c\n  - [")
        with self.assertRaises(ValueError):
            storage.load_state("broken")

    def test_no_json_save_files(self):
        g = new_game("1", "Json Free")
        g.run_day()
        storage.save_state(g.state)
        storage.export_kpis(g.state, g.review(1))
        for root in (os.environ["CT_SAVES_DIR"], os.environ["CT_EXPORTS_DIR"], os.path.join(ROM, "saves"), os.path.join(ROM, "exports")):
            if os.path.isdir(root):
                self.assertFalse([f for f in os.listdir(root) if f.endswith(".json")], root)

    def test_bad_slug_rejected(self):
        with self.assertRaises(ValueError):
            storage.load_state("../../etc/passwd")

    def test_default_dirs_are_in_rom(self):
        os.environ.pop("CT_SAVES_DIR"); os.environ.pop("CT_EXPORTS_DIR")
        self.assertEqual(storage.saves_dir(), os.path.join(ROM, "saves"))
        self.assertEqual(storage.exports_dir(), os.path.join(ROM, "exports"))


class TestExport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmpdirs()
        cls.g = new_game("909", "Export Hall")
        for _ in range(3):
            cls.g.run_day()
        cls.base, cls.text = storage.export_kpis(cls.g.state, cls.g.review(3))

    def test_files_written(self):
        d = os.environ["CT_EXPORTS_DIR"]
        self.assertEqual(self.base, "export-hall-day-03-kpis")
        self.assertTrue(os.path.isfile(os.path.join(d, self.base + ".csv")))
        self.assertTrue(os.path.isfile(os.path.join(d, self.base + ".md")))

    def test_exact_header_and_numeric_cells(self):
        rows = list(csv.reader(io.StringIO(self.text)))
        self.assertEqual(rows[0], ctdata.KPI_COLUMNS)
        self.assertEqual(len(rows[0]), 14)
        with open(os.path.join(MATH, "casino-tycoon-kpis.csv"), newline="") as fh:
            self.assertEqual(rows[0], next(csv.reader(fh)))
        self.assertEqual(rows[-1][0], "Total")
        self.assertEqual(len(rows), 1 + 6 + 1)
        x = ctdata.xround
        for r in rows[1:]:
            self.assertEqual(len(r), 14)
            nums = [float(v) for v in r[2:]]
            self.assertTrue(all(v == v for v in nums))
            if r[0] != "Total":
                units, players, sessions, spins, sps, bet, ci, co, nw, hold, rtp, wud = nums
                self.assertEqual(ci, x(spins * bet))
                self.assertEqual(co, x(ci * rtp))
                self.assertEqual(nw, ci - co)
                self.assertEqual(hold, x(nw / ci, 4))
                self.assertEqual(wud, x(nw / units))
                self.assertEqual(sps, x(spins / sessions, 1))
                self.assertLess(rtp, 1)

    def test_sidecar_is_cc_sht(self):
        with open(os.path.join(os.environ["CT_EXPORTS_DIR"], self.base + ".md")) as fh:
            md = fh.read()
        front = yaml.safe_load(md.split("---")[1])
        self.assertEqual(front["sheet"], "cc.sht")
        self.assertEqual([c["name"] for c in front["columns"]], ctdata.KPI_COLUMNS)

    def test_loads_in_cc_sht_grid(self):
        grid = os.environ.get("CT_GRID_JS", "")   # optional external cc.sht grid module
        if not (shutil.which("node") and os.path.exists(grid)):
            self.skipTest("node or grid.js missing")
        d = os.environ["CT_EXPORTS_DIR"]
        js = (f"const fs=require('fs'),S=require('{grid}');"
              f"const s=S.fileAdapter.load(fs.readFileSync('{d}/{self.base}.csv','utf8'),'csv',fs.readFileSync('{d}/{self.base}.md','utf8'));"
              "const v=S.evaluate(s),g=S.displayGrid(s,v);let bad=0;g.forEach(r=>r.forEach(c=>{if(/^#(ERROR|NAME|VALUE|REF|DIV|CYCLE|N\\/A)/.test(c))bad++}));"
              "console.log(s.cols.length, s.rows.length, bad);")
        out = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout.split(), ["14", "7", "0"])


if __name__ == "__main__":
    unittest.main()
