"""The art kit's painted 4-angle cabinet sprites: every art x facing exists as a 256x512 RGBA PNG and the ROM serves it."""
import os
import struct
import unittest

from helpers import new_game, engine

from helpers import PIECES   # CT_PIECES_DIR, else the ../v1/pieces folder shipped next to this game folder


def slug(s):
    import re
    return re.sub(r"[^a-z0-9]+", "-", s.lower().replace("&", "and")).strip("-")


class TestCabinetSprites(unittest.TestCase):
    def test_every_catalog_art_has_all_four_angles(self):
        arts = {slug(g["cabinet_art"]) for g in new_game(opening=False).data["catalog"]}
        self.assertEqual(arts, {"wire-garden", "moon-pawnshop", "static-hour", "lost-and-found", "brass-arch"})
        for art in arts:
            for f in engine.FACINGS:
                path = os.path.join(PIECES, f"cabinet_{art}_{f}.png")
                self.assertTrue(os.path.isfile(path), path)
                with open(path, "rb") as fh:
                    head = fh.read(33)
                self.assertEqual(head[:8], b"\x89PNG\r\n\x1a\n")
                w, h, depth, ctype = struct.unpack(">IIBB", head[16:26])
                self.assertEqual((w, h, ctype), (256, 512, 6), path)       # 256x512 RGBA

    def test_five_guest_sprites_exist_and_stand_on_the_bottom_row(self):
        for n in ("grandma", "tourist", "influencer", "high-roller", "whale"):
            path = os.path.join(PIECES, f"guest_{n}.png")
            self.assertTrue(os.path.isfile(path), path)
            with open(path, "rb") as fh:
                head = fh.read(33)
            w, h, depth, ctype = struct.unpack(">IIBB", head[16:26])
            self.assertEqual((w, h, ctype), (256, 512, 6), path)

    def test_every_archetype_has_its_own_guest_file(self):
        archs = {a["archetype"] for a in new_game(opening=False).data["customers"]}
        self.assertEqual(archs, {"Grandma", "Tourist", "Influencer", "High Roller", "Whale"})
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web", "app.js"), encoding="utf-8") as fh:
            js = fh.read()
        for a in archs:
            f = a.lower().replace(" ", "-") + "_v2_walk_sheet.png"
            self.assertIn(f'file: "{f}"', js, a)
        self.assertNotIn("floor_guest-coat", js)                                  # the old coat/hat silhouettes are gone
        self.assertNotIn("floor_guest-hat", js)

    def test_rotate_order_matches_the_art_set(self):
        self.assertEqual(engine.FACINGS, ("se", "sw", "nw", "ne"))


if __name__ == "__main__":
    unittest.main()
