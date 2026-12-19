"""The floor projection and guest anchors in app.js must match what the art kit's sprites actually measure."""
import os
import re
import unittest

import sprite_measure as sm
from helpers import ROM


def js():
    with open(os.path.join(ROM, "web", "app.js"), encoding="utf-8") as fh:
        return fh.read()


def const(name, text=None):
    m = re.search(rf"\b{name}\s*=\s*([0-9.]+)", text or js())
    assert m, name
    return float(m.group(1))


@unittest.skipUnless(sm.available(), "Pillow + numpy needed to measure the sprites")
class TestIsoCalibration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = sm.measure_all()

    def test_measured_all_twenty_cabinets(self):
        self.assertEqual(self.m["count"], 20)
        # every sprite's front pedestal corner sits on the last painted row, so one anchor fits all of them
        self.assertEqual(self.m["front_row"], 507)

    def test_carpet_tile_edges_run_parallel_to_the_painted_base_edges(self):
        import statistics
        tw, th = const("TILE_W"), const("TILE_H")
        slopes, upright = sm.edge_slopes()
        self.assertGreaterEqual(len(slopes), 30)
        ratio = th / tw                                                         # dy/dx of every carpet tile edge
        self.assertAlmostEqual(ratio, statistics.mean(slopes), delta=0.04)      # measured on the real painted base edges
        self.assertAlmostEqual(ratio, statistics.median(slopes), delta=0.04)
        self.assertAlmostEqual(ratio, statistics.mean(upright), delta=0.05)     # and on the modular Upright v1 bases alone
        self.assertEqual((tw, th), (112, 50))                                   # the Pass 7 calibration: 24.1 degrees, not the old 0.357 or 2:1
        self.assertGreater(ratio, 0.40)
        self.assertLess(ratio, 0.50)

    def test_one_cabinet_footprint_fills_one_tile(self):
        # Pass 8 true-iso art: the bespoke bases fill the whole 224x100 diamond (= one 112x50 tile at half size); the Upright v1
        # plinth is 208 px = 0.93 of a tile by design. Never wider than the tile (flush rows), never much narrower.
        tw, cab_w = const("TILE_W"), const("CAB_W")
        for path in sm.bespoke_files():
            w = sm.base_diamond(path)["width"] * cab_w / 256 / tw
            self.assertTrue(0.97 <= w <= 1.08, (os.path.basename(path), w))      # +2 px of antialiased rim at most
        for path in sm.upright_files():
            w = sm.base_diamond(path)["width"] * cab_w / 256 / tw
            self.assertTrue(0.90 <= w <= 0.96, (os.path.basename(path), w))

    def test_cabinet_anchor_puts_the_base_inside_its_tile(self):
        foot, th = const("CAB_FOOT"), const("TILE_H")
        self.assertEqual(foot, 229)
        # the front V (last painted row 507, i.e. its bottom edge at y 508 = 254 at half size) lands exactly on the tile's front vertex
        self.assertEqual((self.m["front_row"] + 1) / 2 - th / 2, foot)
        # and each base's centre lands on the tile centre (bespoke: within 1.5 px; Upright v1, inset plinth on the same front V: within 3)
        for path in sm.bespoke_files() + sm.upright_files():
            d = sm.base_diamond(path)
            dx, dy = (d["front"][0] + 0.5) / 2 - 64, (d["centre"][1] + 0.5) / 2 - foot     # front V on the sprite's centre line
            lim = 3 if "upright" in path else 1.5
            self.assertLessEqual(abs(dx), 1.5, (os.path.basename(path), dx))
            self.assertLessEqual(abs(dy), lim, (os.path.basename(path), dy))

    def test_true_iso_base_edges_match_the_tile_lattice(self):
        # every painted base edge runs at the tile's own 50/112 (24.06 deg), within 0.03, on all 24 sprites (20 bespoke + 4 upright)
        for path in sm.bespoke_files() + sm.upright_files():
            d = sm.base_diamond(path)
            for k in ("slope_left", "slope_right"):
                self.assertAlmostEqual(d[k], 50 / 112, delta=0.03, msg=(os.path.basename(path), k, d[k]))

    def test_projection_round_trips_exactly_and_hit_tests_every_tile(self):
        import json, subprocess
        text = js()
        grab = lambda pat: re.search(pat, text).group(0)
        src = "\n".join([grab(r"const TILE_W = [^\n]*"), grab(r"const HW = [^\n]*"), grab(r"let FLOOR_COLS = [^\n]*"), grab(r"const OY = [^\n]*"), grab(r"function setGeometry[^\n]*"),
                         grab(r"const isoToScreen = [^\n]*"), grab(r"const screenToIso = [^\n]*"), grab(r"const tileAt = [^\n]*")])
        probe = src + """
let worst = 0, bad = [], dims = [];
for (const [gc, gr] of [[9, 7], [11, 8], [13, 9], [15, 10]]) {                      // every floor tier (Pass 9 expansion)
setGeometry(gc, gr); dims.push([FLOOR_COLS, FLOOR_ROWS, OX]);
for (let u = -2; u <= 16; u += 0.25) for (let v = -2; v <= 9; v += 0.25) { const p = isoToScreen(u, v), q = screenToIso(p.x, p.y); worst = Math.max(worst, Math.abs(q.u - u), Math.abs(q.v - v)); }
for (let x = 0; x < FLOOR_COLS; x++) for (let y = 0; y < FLOOR_ROWS; y++) {
  for (const [du, dv] of [[0.5, 0.5], [0.02, 0.02], [0.98, 0.98], [0.02, 0.98], [0.98, 0.02]]) { const p = isoToScreen(x + du, y + dv), t = tileAt(p.x, p.y); if (t.x !== x || t.y !== y) bad.push([gc, x, y, du, dv, t.x, t.y]); } }
}
setGeometry(9, 7);
const c = isoToScreen(0, 0), r = isoToScreen(1, 0), d = isoToScreen(0, 1);
console.log(JSON.stringify({ worst, bad, dims, edge: [r.x - c.x, r.y - c.y, d.x - c.x, d.y - c.y] }));"""
        out = json.loads(subprocess.run(["node", "-e", probe], capture_output=True, text=True, check=True).stdout)
        self.assertLess(out["worst"], 1e-9)                                     # screenToIso is the exact inverse of isoToScreen
        self.assertEqual(out["bad"], [])                                        # every tile is hit by its own interior and near-corner points
        self.assertEqual(out["edge"], [56, 25, -56, 25])
        self.assertEqual(out["dims"], [[9, 7, 392], [11, 8, 448], [13, 9, 504], [15, 10, 560]])  # the origin slides so a bigger floor still starts at x 0                        # one step along either axis is exactly half a tile across and down

    def test_guest_anchors_match_the_guest_sprites(self):
        text = js()
        names = {"grandma": "Grandma", "tourist": "Tourist", "influencer": "Influencer", "high-roller": '"High Roller"', "whale": "Whale"}
        for n, box in sm.guest_boxes().items():
            self.assertEqual(box["size"], (256, 512))
            self.assertGreaterEqual(box["bottom"], 500)                          # feet on the bottom of the sprite
            m = re.search(rf'{re.escape(names[n])}: \{{ file: "{n}_v2_walk_sheet.png", feetX: (\d+), x0: (\d+), x1: (\d+), top: (\d+) \}}', text)
            self.assertIsNotNone(m, n)
            fx, x0, x1, top = map(int, m.groups())
            self.assertEqual((x0, x1, top), (box["x0"], box["x1"], box["top"]), n)
            self.assertEqual(fx, 128, n)                                         # walk sheets share the foot pivot (128, 506)
        self.assertEqual(int(const("GUEST_FOOT_ROW")), 506)

    def test_guest_scale_is_human_to_cabinet(self):
        # guests are shown at the cabinets' half size: a guest should be roughly 55 to 85 percent of a cabinet's painted height
        cab_h = 507 - 128                                                        # tallest-ish cabinet art top to base
        for n, box in sm.guest_boxes().items():
            ratio = (box["bottom"] - box["top"]) / cab_h
            self.assertTrue(0.55 <= ratio <= 0.85, f"{n} {ratio:.2f}")


if __name__ == "__main__":
    unittest.main()
