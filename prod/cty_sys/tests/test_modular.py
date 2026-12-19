"""Upright v1 modular cabinet kit: runtime files, kit loader, cabinet look (engine, storage, API, YAML)."""
import json
import math
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

import yaml

from helpers import ROM, MATH, new_game, tmpdirs
from imgbytes import png, jpeg_header, webp_vp8x
from ct import data as ctdata, engine, kit, paths, storage

PIECES = os.environ.get("CT_PIECES_DIR") or paths.pieces_dir(ROM)
KIT = os.path.join(PIECES, kit.KIT_REL)
SOURCE = os.environ.get("CT_KIT_SOURCE", "")      # optional folder of the signed-off true-iso art kit (Pass 8)
BESPOKE_SOURCE = os.environ.get("CT_BESPOKE_SOURCE", "")   # optional folder of the bespoke cabinet source art


def read_yaml(path):
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def write_yaml(path, doc):
    with open(path, "w", encoding="utf-8") as fh:
        yaml.safe_dump(doc, fh, sort_keys=False)


def png_info(path):
    with open(path, "rb") as fh:
        head = fh.read(33)
    kind, w, h = storage.sniff_image(head + b"\x00" * 8)
    return kind, w, h, head[25]          # colour type: 6 = RGBA, 2 = RGB


class TestKitFiles(unittest.TestCase):
    def test_runtime_kit_is_inside_pieces(self):
        self.assertTrue(os.path.isfile(os.path.join(KIT, "upright.yaml")))
        for f in kit.layer_files():
            kind, w, h, ct = png_info(os.path.join(KIT, f))
            self.assertEqual((kind, w, h, ct), ("png", 256, 512, 6), f)
        self.assertEqual(len(kit.layer_files()), 12)

    def test_eight_inserts_at_the_kit_sizes(self):
        y = read_yaml(os.path.join(KIT, "upright.yaml"))
        want = {"topper": tuple(y["insert_art"]["topper"]["size"]), "belly": tuple(y["insert_art"]["belly_glass"]["size"])}
        files = kit.insert_files()
        self.assertEqual(len(files), 8)
        for f in files:
            kind, w, h, _ = png_info(os.path.join(KIT, f))
            self.assertEqual((kind, (w, h)), ("png", want["topper" if f.endswith("_topper.png") else "belly"]), f)

    def test_no_json_in_kit_or_rom(self):
        for root in (KIT, ROM):
            for d, _, fs in os.walk(root):
                self.assertFalse([f for f in fs if f.lower().endswith(".json")], d)

    def test_copied_files_match_source_art(self):
        if not SOURCE or not os.path.isdir(SOURCE):
            self.skipTest("kit source folder not on this machine")
        for f in ["upright.yaml"] + kit.layer_files() + kit.insert_files():
            with open(os.path.join(KIT, f), "rb") as a, open(os.path.join(SOURCE, f), "rb") as b:
                self.assertEqual(a.read(), b.read(), f)

    def test_kit_loader(self):
        k = kit.load(PIECES)
        self.assertEqual(k["kit"], "upright-v1")
        self.assertEqual(k["baseline"], 507)
        self.assertEqual(sorted(k["games"]), sorted(kit.MODULAR_GAMES))
        y = read_yaml(os.path.join(KIT, "upright.yaml"))
        self.assertEqual(sorted(y["games"]), sorted(kit.slug(t) for t in kit.MODULAR_GAMES))
        self.assertEqual(set(k["quads"]), {"se", "sw"})
        for a in ("se", "sw"):
            self.assertEqual(k["quads"][a]["topper"], y["quads"][a]["topper"])
            for n in kit.QUAD_NAMES:
                self.assertEqual(len(k["quads"][a][n]), 4)
        cat = {g["game"] for g in ctdata.load(MATH)["catalog"]}
        self.assertTrue(set(kit.MODULAR_GAMES) <= cat)
        self.assertEqual(k["games"]["Dolphin Reef"]["body"], "#0e4458")

    def test_kit_loader_refuses_a_broken_kit(self):
        with tempfile.TemporaryDirectory(prefix="ct-kit-") as t:
            with self.assertRaises(kit.KitError):
                kit.load(t)

    def test_chassis_sits_on_the_same_footprint_as_the_bespoke_cabinets(self):
        from sprite_measure import available, base_diamond
        if not available():
            self.skipTest("needs Pillow + numpy")
        for a in kit.ANGLES:
            d = base_diamond(os.path.join(KIT, f"upright_{a}_base.png"))
            self.assertEqual(d["front"][1], 507, a)                               # front V on the shared baseline
            self.assertAlmostEqual(d["front"][0], 128, delta=3, msg=a)
            self.assertAlmostEqual(d["width"], 208, delta=3, msg=a)                # plinth_width_px: 208 (0.93 of the 224 diamond)
            self.assertAlmostEqual((d["left"][0] + d["right"][0]) / 2, 128, delta=1.5, msg=a)
            for k in ("slope_left", "slope_right"):
                self.assertAlmostEqual(d[k], 50 / 112, delta=0.02, msg=(a, k))

    def test_true_iso_kit_yaml(self):
        y = read_yaml(os.path.join(KIT, "upright.yaml"))
        with open(os.path.join(KIT, "upright.yaml"), encoding="utf-8") as fh:
            self.assertIn("TRUE ISO", fh.readline())
        self.assertEqual(y["anchor"]["bottom_y"], 507)
        self.assertIn("(128,507)", y["projection"]["base_edge_slope"].replace(" ", ""))
        self.assertEqual(y["projection"]["plinth_width_px"], 208)
        aspect = lambda q: (math.dist(q[0], q[1]) + math.dist(q[3], q[2])) / (math.dist(q[0], q[3]) + math.dist(q[1], q[2]))
        want = {k: float(v.split(":")[0]) for k, v in y["insert_art"]["quad_aspect_on_cabinet"].items()}
        for a in ("se", "sw"):
            q = y["quads"][a]
            for n in kit.QUAD_NAMES:
                tl, tr, br, bl = q[n]
                self.assertLess(tl[0], tr[0], (a, n))                              # TL left of TR, BL left of BR: the art is never mirrored
                self.assertLess(bl[0], br[0], (a, n))
                self.assertLess(tl[1], bl[1], (a, n))
            self.assertAlmostEqual(aspect(q["topper"]), want["topper"], delta=0.08)
            self.assertAlmostEqual(aspect(q["belly_glass"]), want["belly_glass"], delta=0.04)
            self.assertAlmostEqual(aspect(q["reel_window"]), want["reel_window"], delta=0.04)
        # sw is the left-right mirror of se in position (x -> 256 - x), but with its corners re-ordered so the art reads right-way-round
        for n in kit.QUAD_NAMES:
            se, sw = y["quads"]["se"][n], y["quads"]["sw"][n]
            for i, j in ((0, 1), (1, 0), (2, 3), (3, 2)):
                self.assertAlmostEqual(256 - se[i][0], sw[j][0], delta=0.25, msg=n)
                self.assertAlmostEqual(se[i][1], sw[j][1], delta=0.25, msg=n)

    def test_bespoke_true_iso_cabinets_are_source_art_files(self):
        from sprite_measure import ARTS, FACINGS
        names = [f"cabinet_{a}_{f}.png" for a in ARTS for f in FACINGS]
        self.assertEqual(len(names), 20)
        for n in names:
            kind, w, h, ct = png_info(os.path.join(PIECES, n))
            self.assertEqual((kind, w, h, ct), ("png", 256, 512, 6), n)
            if BESPOKE_SOURCE and os.path.isdir(BESPOKE_SOURCE):
                with open(os.path.join(PIECES, n), "rb") as a, open(os.path.join(BESPOKE_SOURCE, n), "rb") as b:
                    self.assertEqual(a.read(), b.read(), n)

    def test_compositor_crops_inserts_to_the_quad_shape(self):
        with open(os.path.join(ROM, "web", "modular.js"), encoding="utf-8") as fh:
            js = fh.read()
        self.assertIn("function modQuadAspect(q)", js)
        self.assertIn('modQuadAspect(MOD.kit.quads.se[slot === "topper" ? "topper" : "belly_glass"])', js)


class TestLookEngine(unittest.TestCase):
    def setUp(self):
        self.g = new_game(opening=False)
        self.g.buy("Dolphin Reef", 1, 1)
        self.g.buy("Static Hour", 2, 1)

    def test_buy_gives_modular_cabinets_default_look(self):
        m, s = self.g.machine("M1"), self.g.machine("M2")
        self.assertEqual({k: m[k] for k in engine.LOOK_KEYS}, dict.fromkeys(engine.LOOK_KEYS))
        self.assertFalse(any(k in s for k in engine.LOOK_KEYS))

    def test_set_colours_and_reset(self):
        self.g.dirty = False
        m = self.g.set_look("M1", {"body_color": "#ECE2C8", "led_color": "#285aff"})
        self.assertEqual((m["body_color"], m["led_color"]), ("#ece2c8", "#285aff"))
        self.assertTrue(self.g.dirty)
        self.g.set_look("M1", {"led_color": None})
        self.assertEqual((m["body_color"], m["led_color"]), ("#ece2c8", None))
        m["topper_art"] = "0123456789abcdef0123.png"
        self.g.set_look("M1", {"reset": True})
        self.assertEqual({k: m[k] for k in engine.LOOK_KEYS}, dict.fromkeys(engine.LOOK_KEYS))

    def test_bad_look_input(self):
        for bad in ({"body_color": "red"}, {"body_color": "#12345"}, {"led_color": 123}, {"body_color": "#gg0000"}, {"shine": 1}, {},
                    {"topper_art": "../../etc/passwd"}, {"belly_art": "0123456789abcdef0123.png"}, {"reset": "yes"}):
            with self.assertRaises(engine.ActionError, msg=str(bad)):
                self.g.set_look("M1", bad)
        with self.assertRaises(engine.ActionError):
            self.g.set_look("M2", {"body_color": "#ffffff"})     # Static Hour is not modular
        with self.assertRaises(engine.ActionError):
            self.g.set_look("M9", {"body_color": "#ffffff"})

    def test_art_refs(self):
        m = self.g.set_art("M1", "topper", "0123456789abcdef0123.webp")
        self.assertEqual(m["topper_art"], "0123456789abcdef0123.webp")
        self.g.set_look("M1", {"topper_art": None})
        self.assertIsNone(m["topper_art"])
        for slot, ref in (("side", "0123456789abcdef0123.png"), ("belly", "x.png"), ("belly", "0123456789abcdef0123.gif")):
            with self.assertRaises(engine.ActionError):
                self.g.set_art("M1", slot, ref)
        with self.assertRaises(engine.ActionError):
            self.g.check_art_slot("M2", "topper")

    def test_older_states_get_default_look_and_bad_values_are_refused(self):
        st = self.g.state
        for k in engine.LOOK_KEYS:
            st["machines"][0].pop(k)
        g2 = engine.Game(self.g.data, st)
        self.assertIsNone(g2.machine("M1")["body_color"])
        st["machines"][0]["led_color"] = "blue"
        with self.assertRaises(engine.ActionError):
            engine.Game(self.g.data, st)


class TestArtStorage(unittest.TestCase):
    def setUp(self):
        self.tmp = tmpdirs()

    def test_sniffs_png_jpeg_webp(self):
        self.assertEqual(storage.sniff_image(png(30, 12)), ("png", 30, 12))
        self.assertEqual(storage.sniff_image(jpeg_header(640, 480)), ("jpeg", 640, 480))
        self.assertEqual(storage.sniff_image(webp_vp8x(1088, 400)), ("webp", 1088, 400))

    def test_refuses_other_files(self):
        for bad in (b"GIF89a" + b"\x00" * 40, b"hello world, not an image at all....", b"", png(1, 1)[:20], b"\x00" * 64, jpeg_header(0, 10),
                    png(9000, 1)[:33] + b"\x00" * 8):
            with self.assertRaises(ValueError):
                storage.sniff_image(bad)
        with self.assertRaises(ValueError):
            storage.sniff_image(png(2, 2) + b"\x00" * (storage.MAX_ART_BYTES))

    def test_save_art_by_content_hash(self):
        raw = png(8, 8)
        ref = storage.save_art(raw)
        self.assertRegex(ref, r"^[0-9a-f]{20}\.png$")
        self.assertEqual(storage.save_art(raw), ref)
        self.assertEqual(os.listdir(storage.art_dir()), [ref])
        self.assertTrue(storage.art_dir().startswith(self.tmp))
        self.assertTrue(storage.save_art(webp_vp8x(4, 4)).endswith(".webp"))

    def test_look_round_trips_through_yaml(self):
        g = new_game(opening=False, name="Look Keep")
        g.buy("Night Market", 1, 1)
        g.set_look("M1", {"body_color": "#147846", "led_color": "#8cffc8"})
        g.set_art("M1", "belly", storage.save_art(png(16, 8)))
        storage.save_state(g.state)
        with open(os.path.join(os.environ["CT_SAVES_DIR"], "look-keep.yaml"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("body_color: '#147846'", text)
        st = storage.load_state("look-keep")
        m = engine.Game(g.data, st).machine("M1")
        self.assertEqual((m["body_color"], m["led_color"], m["topper_art"]), ("#147846", "#8cffc8", None))
        self.assertRegex(m["belly_art"], r"^[0-9a-f]{20}\.png$")


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


class TestLookApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tmpdirs()
        cls.port = free_port()
        cls.proc = subprocess.Popen([sys.executable, os.path.join(ROM, "server.py"), "--host", "127.0.0.1", "--port", str(cls.port)],
                                    env=dict(os.environ, CT_QUIET="1"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(60):
            try:
                cls.req("GET", "/api/health"); break
            except Exception:
                time.sleep(0.1)

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate(); cls.proc.wait(5)

    @classmethod
    def req(cls, method, path, body=None, raw=None, ctype="application/json"):
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        r = urllib.request.Request(f"http://127.0.0.1:{cls.port}{path}", data=data, method=method, headers={"Content-Type": ctype})
        try:
            with urllib.request.urlopen(r, timeout=10) as resp:
                b = resp.read()
                return resp.status, (json.loads(b) if resp.headers["Content-Type"].startswith("application/json") else b)
        except urllib.error.HTTPError as e:
            b = e.read()
            return e.code, (json.loads(b) if b.startswith(b"{") else b)

    def setUp(self):
        self.req("POST", "/api/new", {"name": "Look Api", "seed": "4"})
        self.req("POST", "/api/buy", {"game": "Dust Archive", "x": 1, "y": 1, "facing": "sw"})
        self.req("POST", "/api/buy", {"game": "Wire Garden", "x": 3, "y": 1})

    def test_kit_endpoint(self):
        code, j = self.req("GET", "/api/kit")
        self.assertEqual(code, 200)
        self.assertEqual(sorted(j["kit"]["games"]), sorted(kit.MODULAR_GAMES))
        self.assertEqual(j["kit"]["path"], "/pieces/modular/upright-v1/")
        code, b = self.req("GET", "/pieces/modular/upright-v1/upright_sw_led-mask.png")
        self.assertEqual((code, b[:4]), (200, b"\x89PNG"))
        code, b = self.req("GET", "/pieces/modular/upright-v1/upright.yaml")
        self.assertEqual(code, 200)

    def test_look_endpoint(self):
        code, j = self.req("POST", "/api/machine-look", {"uid": "M1", "body_color": "#6E1628", "led_color": "#ffbe3c"})
        self.assertEqual(code, 200)
        m = next(x for x in j["state"]["machines"] if x["uid"] == "M1")
        self.assertEqual((m["body_color"], m["led_color"]), ("#6e1628", "#ffbe3c"))
        self.assertTrue(j["state"]["unsaved"])
        for bad in ({"uid": "M1", "body_color": "crimson"}, {"uid": "M1", "led_color": "#fff"}, {"uid": "M1"}, {"uid": "M1", "glow": "#ffffff"},
                    {"uid": "M2", "body_color": "#ffffff"}, {"uid": "M7", "body_color": "#ffffff"}, {"uid": "M1", "topper_art": "abc.png"}):
            code, j = self.req("POST", "/api/machine-look", bad)
            self.assertEqual(code, 400, bad); self.assertIn("error", j)
        code, j = self.req("POST", "/api/machine-look", {"uid": "M1", "reset": True})
        m = next(x for x in j["state"]["machines"] if x["uid"] == "M1")
        self.assertEqual((code, m["body_color"], m["led_color"]), (200, None, None))

    def test_art_upload_serve_clear(self):
        raw = png(64, 24, lambda x, y: (255, 0, 0) if x < 32 else (0, 0, 255))
        code, j = self.req("POST", "/api/machine-art?uid=M1&slot=topper", raw=raw, ctype="image/png")
        self.assertEqual(code, 200, j)
        ref = j["art"]
        self.assertRegex(ref, r"^[0-9a-f]{20}\.png$")
        self.assertEqual(next(x for x in j["state"]["machines"] if x["uid"] == "M1")["topper_art"], ref)
        self.assertTrue(os.path.isfile(os.path.join(os.environ["CT_ART_DIR"], ref)))
        code, b = self.req("GET", f"/custom-art/{ref}")
        self.assertEqual((code, b), (200, raw))
        code, j = self.req("POST", "/api/machine-art?uid=M1&slot=belly", raw=jpeg_header(800, 300), ctype="image/jpeg")
        self.assertEqual(code, 200); self.assertTrue(j["art"].endswith(".jpg"))
        code, j = self.req("POST", "/api/machine-look", {"uid": "M1", "topper_art": None})
        m = next(x for x in j["state"]["machines"] if x["uid"] == "M1")
        self.assertEqual((m["topper_art"], m["belly_art"] is not None), (None, True))

    def test_art_upload_refusals(self):
        before = sorted(os.listdir(os.environ["CT_ART_DIR"])) if os.path.isdir(os.environ["CT_ART_DIR"]) else []
        good = png(10, 10)
        for path, raw in (("/api/machine-art?uid=M1&slot=topper", b"GIF89a" + b"\x00" * 64),
                          ("/api/machine-art?uid=M1&slot=topper", b"<svg xmlns='http://www.w3.org/2000/svg'></svg>" * 2),
                          ("/api/machine-art?uid=M1&slot=side", good),
                          ("/api/machine-art?uid=M2&slot=topper", good),
                          ("/api/machine-art?uid=M9&slot=belly", good),
                          ("/api/machine-art?slot=belly", good)):
            code, j = self.req("POST", path, raw=raw, ctype="image/png")
            self.assertEqual(code, 400, path); self.assertIn("error", j)
        code, j = self.req("POST", "/api/machine-art?uid=M1&slot=topper", raw=b"", ctype="image/png")
        self.assertEqual(code, 400)
        after = sorted(os.listdir(os.environ["CT_ART_DIR"])) if os.path.isdir(os.environ["CT_ART_DIR"]) else []
        self.assertEqual(after, before)            # nothing written for a refused upload
        for bad in ("/custom-art/../saves/x.yaml", "/custom-art/nothere.png", "/custom-art/0123456789abcdef0123.png"):
            code, _ = self.req("GET", bad)
            self.assertEqual(code, 404, bad)

    def test_look_saves_and_older_saves_load(self):
        _, j = self.req("POST", "/api/machine-art?uid=M1&slot=belly", raw=png(20, 10), ctype="image/png")
        ref = j["art"]
        self.req("POST", "/api/machine-look", {"uid": "M1", "body_color": "#34343a", "led_color": "#ff28c8"})
        self.assertEqual(self.req("POST", "/api/save", {})[0], 200)
        path = os.path.join(os.environ["CT_SAVES_DIR"], "look-api.yaml")
        doc = read_yaml(path)
        m = doc["machines"][0]
        self.assertEqual((m["body_color"], m["led_color"], m["topper_art"], m["belly_art"]), ("#34343a", "#ff28c8", None, ref))
        self.assertNotIn("body_color", doc["machines"][1])
        self.req("POST", "/api/new", {"name": "Elsewhere", "seed": "1"})
        code, j = self.req("POST", "/api/load", {"slug": "look-api"})
        m = j["state"]["machines"][0]
        self.assertEqual((code, m["body_color"], m["belly_art"]), (200, "#34343a", ref))
        for x in doc["machines"]:                    # an older save: no look fields at all
            for k in engine.LOOK_KEYS:
                x.pop(k, None)
        write_yaml(path, doc)
        code, j = self.req("POST", "/api/load", {"slug": "look-api"})
        m = j["state"]["machines"][0]
        self.assertEqual((code, [m[k] for k in engine.LOOK_KEYS]), (200, [None] * 4))
        doc["machines"][0]["body_color"] = "not-a-colour"
        write_yaml(path, doc)
        code, j = self.req("POST", "/api/load", {"slug": "look-api"})
        self.assertEqual(code, 400)


if __name__ == "__main__":
    unittest.main()
