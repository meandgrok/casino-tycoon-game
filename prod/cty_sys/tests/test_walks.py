"""The 4-direction guest walk sheets (v2, 4-frame) in v1/pieces/guest-walks: YAML manifest + five 1024x2048 RGBA sheets, wired into app.js."""
import filecmp
import os
import re
import shutil
import struct
import tempfile
import unittest

from helpers import ROM, PIECES
from ct import walks

SOURCE = os.environ.get("CT_WALKS_SOURCE", "")   # optional folder of the original walk sheets
DIR = os.path.join(PIECES, "guest-walks")
SHEETS = [f"{g}_v2_walk_sheet.png" for g in walks.IDS]
MANIFEST = "guests_walk_v2.yaml"
COLS = 4


def png_head(path):
    with open(path, "rb") as fh:
        head = fh.read(33)
    assert head[:8] == b"\x89PNG\r\n\x1a\n", path
    w, h, depth, ctype = struct.unpack(">IIBB", head[16:26])
    return w, h, depth, ctype


class TestWalkKit(unittest.TestCase):
    def test_kit_is_yaml_and_five_rgba_sheets_with_no_json(self):
        names = set(os.listdir(DIR))
        self.assertEqual(names, {MANIFEST, *SHEETS})
        self.assertFalse([n for n in names if n.lower().endswith(".json")])
        for s in SHEETS:
            self.assertEqual(png_head(os.path.join(DIR, s)), (1024, 2048, 8, 6), s)      # 8-bit RGBA

    @unittest.skipUnless(SOURCE and os.path.isdir(SOURCE), "the source art folder is not on this machine")
    def test_byte_identical_to_approved_source_files(self):
        for n in (MANIFEST, *SHEETS):
            self.assertTrue(filecmp.cmp(os.path.join(DIR, n), os.path.join(SOURCE, n), shallow=False), n)

    def test_manifest_reads_as_the_client_needs_it(self):
        w = walks.load(PIECES)
        self.assertEqual(w["frame"], [256, 512]); self.assertEqual(w["sheet"], [1024, 2048]); self.assertEqual(w["cols"], 4)
        self.assertEqual(w["rows"], ["se", "sw", "nw", "ne"]); self.assertEqual(w["cycle"], [0, 1, 2, 3])
        self.assertEqual(w["frame_ms"], 150); self.assertAlmostEqual(w["fps"], 1000 / 150)
        self.assertEqual(set(w["guests"]), {"Grandma", "Tourist", "Influencer", "High Roller", "Whale"})
        for g in w["guests"].values():
            self.assertEqual(g["pivot"], [128, 506])
            self.assertEqual(g["sheet"], f"{g['id']}_v2_walk_sheet.png")
        # the screen mapping is a mirror: every heading lands on a distinct row
        self.assertEqual(sorted(w["screen_to_row"].values()), sorted(w["rows"]))

    def test_broken_manifests_are_refused(self):
        t = tempfile.mkdtemp(prefix="ct-walk-"); self.addCleanup(shutil.rmtree, t, True)
        with self.assertRaises(walks.WalkError):
            walks.load(t)                                                    # missing
        shutil.copytree(DIR, os.path.join(t, "guest-walks"))
        os.remove(os.path.join(t, "guest-walks", "whale_v2_walk_sheet.png"))
        with self.assertRaises(walks.WalkError):
            walks.load(t)                                                    # a sheet missing
        shutil.rmtree(os.path.join(t, "guest-walks")); shutil.copytree(DIR, os.path.join(t, "guest-walks"))
        mp = os.path.join(t, "guest-walks", MANIFEST)
        with open(mp, encoding="utf-8") as fh:
            text = fh.read()
        for bad in (text.replace("frame_ms: 150\n", "", 1), text.replace("cycle_order: [0, 1, 2, 3]", "cycle_order: [0, 1, 2, 4]", 1),
                    text.replace("sheet_size: 1024x2048", "sheet_size: 768x2048", 1)):
            self.assertNotEqual(bad, text)
            with open(mp, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(bad)
            with self.assertRaises(walks.WalkError):
                walks.load(t)                                                # no frame_ms / cycle off the grid / sheet size mismatch


class TestSheetPixels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import numpy as np
            from PIL import Image
        except ImportError:
            raise unittest.SkipTest("Pillow + numpy needed")
        cls.a = {g: np.array(Image.open(os.path.join(DIR, f"{g}_v2_walk_sheet.png")).convert("RGBA")) for g in walks.IDS}

    def frame(self, g, row, col):
        r = walks.ROWS.index(row)
        return self.a[g][r * 512:(r + 1) * 512, col * 256:(col + 1) * 256]

    def test_every_frame_stands_on_the_foot_pivot_row(self):
        import numpy as np
        for g in walks.IDS:
            for row in walks.ROWS:
                bottoms = []
                for col in range(COLS):
                    ys, xs = np.where(self.frame(g, row, col)[:, :, 3] > 40)
                    self.assertGreater(len(ys), 5000, f"{g} {row} f{col} is not an empty frame")
                    bottoms.append(int(ys.max()))
                    self.assertLessEqual(bottoms[-1], 506, f"{g} {row} f{col} sunk below the pivot")
                    self.assertGreaterEqual(bottoms[-1], 470, f"{g} {row} f{col} floats far off the pivot")
                self.assertIn(max(bottoms), (505, 506), f"{g} {row}: the lowest shoe of the cycle stands on y=506 {bottoms}")

    def test_rows_are_mirror_pairs_as_the_manifest_says(self):
        import numpy as np
        for g in walks.IDS:
            for a, b in (("sw", "se"), ("nw", "ne")):
                for col in range(COLS):
                    fa = self.frame(g, a, col)[:, :, 3].astype(int)
                    fb = self.frame(g, b, col)[:, :, 3].astype(int)[:, ::-1]
                    fb = np.roll(fb, 1, axis=1)                               # x -> 256 - x
                    self.assertLess(np.abs(fa - fb).mean(), 3.0, f"{g} {a}~flip({b}) f{col}")

    def test_app_js_figure_boxes_cover_every_frame(self):
        import numpy as np
        with open(os.path.join(ROM, "web", "app.js"), encoding="utf-8") as fh:
            js = fh.read()
        names = {"grandma": "Grandma", "tourist": "Tourist", "influencer": "Influencer", "high-roller": '"High Roller"', "whale": "Whale"}
        for g in walks.IDS:
            m = re.search(rf'{re.escape(names[g])}: \{{ file: "{g}_v2_walk_sheet.png", feetX: (\d+), x0: (\d+), x1: (\d+), top: (\d+) \}}', js)
            self.assertIsNotNone(m, g)
            fx, x0, x1, top = map(int, m.groups())
            self.assertEqual(fx, 128)                                         # the manifest's foot pivot
            boxes = []
            for row in walks.ROWS:
                for col in range(COLS):
                    ys, xs = np.where(self.frame(g, row, col)[:, :, 3] > 40)
                    boxes.append((xs.min(), xs.max(), ys.min()))
            self.assertEqual((x0, x1, top), (min(b[0] for b in boxes), max(b[1] for b in boxes), min(b[2] for b in boxes)), g)


class TestClientWiring(unittest.TestCase):
    def test_app_js_uses_the_manifest_cycle_and_mirror_rows(self):
        with open(os.path.join(ROM, "web", "app.js"), encoding="utf-8") as fh:
            js = fh.read()
        self.assertIn('fetch("/api/guest-walks")', js)
        self.assertIn("screen_to_row: { se: \"sw\", sw: \"se\", nw: \"ne\", ne: \"nw\" }", js)
        self.assertEqual(walks.SCREEN_TO_ROW, {"se": "sw", "sw": "se", "nw": "ne", "ne": "nw"})
        self.assertIn('const OPPOSITE = { se: "nw", sw: "ne", nw: "se", ne: "sw" }', js)
        self.assertIn("sheet: [1024, 2048], cols: 4", js)
        self.assertIn("cycle: [0, 1, 2, 3], frame_ms: 150, fps: 1000 / 150", js)
        self.assertNotIn("guest_grandma.png", js)                             # the single static sprites are retired


if __name__ == "__main__":
    unittest.main()
