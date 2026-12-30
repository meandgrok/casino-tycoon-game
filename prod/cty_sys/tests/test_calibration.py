
import re
import unittest
from pathlib import Path

from ct import engine

WEB = Path(__file__).resolve().parent.parent / "web"
APP_JS = WEB / "app.js"


class TestThreeQuarterCalibration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = APP_JS.read_text(encoding="utf-8")
        cls.assets = (WEB / "assets-map.js").read_text(encoding="utf-8")

    def test_three_quarter_tile_geometry(self):
        m = re.search(r"const TILE_W\s*=\s*(\d+),\s*TILE_H\s*=\s*(\d+)", self.src)
        self.assertIsNotNone(m)
        self.assertEqual(tuple(map(int, m.groups())), (86, 78))

    def test_projection_and_inverse_use_the_same_axes(self):
        for text in ["x: OX + u * TILE_W", "y: OY + v * TILE_H", "u: (x - OX) / TILE_W", "v: (y - OY) / TILE_H"]:
            self.assertIn(text, self.src)

    def test_all_six_cabinet_tropes_have_idle_and_lit_art(self):
        self.assertEqual(set(engine.TROPES), {"fruit", "wheel", "buffalo", "dragon", "pharaoh", "progressive"})
        for trope in engine.TROPES:
            for state in ("idle", "lit"):
                name = "cabinet_" + trope + "_" + state
                self.assertIn(name, self.assets)
                self.assertTrue((WEB / "assets/three-quarter/cabinets" / (name + "_2x.png")).is_file(), name)

    def test_cabinet_and_stool_anchors(self):
        self.assertIn("CAB_TQ_H * 500 / 576", self.src)
        self.assertIn("const STOOL_W = 39", self.src)
        self.assertIn('data-dir="front"', self.src)

    def test_guest_anchors_match_front_facing_sprites(self):
        self.assertIn("dx: anchor[0] * 2 * f, foot: anchor[1] * 2 * f", self.src)
        self.assertIn("foot: 256 * factor", self.src)
        self.assertIn("cabinet_seat: [80, 264]", self.assets)
        self.assertIn("patron_seat: [64, 132]", self.assets)
        self.assertIn("const anchor = window.CT_ASSETS.anchors.cabinet_seat;", self.src)
        self.assertTrue((WEB / "assets/three-quarter/patrons/patron_regular_seated_front_2x.png").is_file())
        for name in ["granny", "tourist", "highroller", "whale", "influencer"]:
            self.assertIn("patron_" + name + "_seated_front_2x.png", self.assets)
            self.assertTrue((WEB / "assets/three-quarter/patrons" / ("patron_" + name + "_seated_front_2x.png")).is_file())

    def test_fixed_spots_do_not_overlap_or_leave_the_floor(self):
        occupied = set()
        for sp in engine.BANK_SPOTS:
            tier = engine.FLOOR_TIERS[sp["unlock_tier"] - 1]
            self.assertLessEqual(sp["x"] + sp["w"], tier["cols"])
            self.assertLessEqual(sp["y"] + sp["h"], tier["rows"])
            for x in range(sp["x"], sp["x"] + sp["w"]):
                for y in range(sp["y"], sp["y"] + sp["h"]):
                    self.assertNotIn((x, y), occupied, sp["id"])
                    occupied.add((x, y))
        _, _, blocked, _ = engine.floor_layout(4)
        self.assertFalse(occupied.intersection(blocked))

    def test_all_mapped_production_assets_exist(self):
        paths = re.findall(r'TQ \+ "(/[^"]+\.png)"', self.assets)
        self.assertGreater(len(paths), 30)
        for rel in paths:
            self.assertTrue((WEB / "assets/three-quarter" / rel.lstrip("/")).is_file(), rel)


if __name__ == "__main__":
    unittest.main()
