"""API smoke against a real server process on 127.0.0.1 (random free port)."""
import json
import os
import socket
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.request

from helpers import ROM, tmpdirs


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


class TestServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tmpdirs()
        cls.port = free_port()
        env = dict(os.environ, CT_QUIET="1")
        cls.proc = subprocess.Popen([sys.executable, os.path.join(ROM, "server.py"), "--host", "127.0.0.1", "--port", str(cls.port)],
                                    env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            try:
                cls.get("/api/health"); break
            except Exception:
                time.sleep(0.1)

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate(); cls.proc.wait(5)

    @classmethod
    def get(cls, path, raw=False):
        with urllib.request.urlopen(f"http://127.0.0.1:{cls.port}{path}", timeout=10) as r:
            body = r.read().decode()
            return (body, dict(r.headers)) if raw else json.loads(body)

    def post(self, path, body):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_flow(self):
        h = self.get("/api/health")
        self.assertTrue(h["ok"]); self.assertEqual(h["catalog"], 8)
        code, j = self.post("/api/new", {"name": "API Palace", "seed": "11"})
        self.assertEqual(code, 200); self.assertEqual(j["state"]["bankroll"], 48200)
        self.assertEqual(self.post("/api/buy", {"game": "Static Hour", "x": 1, "y": 1})[0], 200)
        self.assertEqual(self.post("/api/buy", {"game": "Hot Dog Jackpot", "x": 2, "y": 1})[0], 400)
        self.assertEqual(self.post("/api/buy", {"game": "Static Hour", "x": 1, "y": 1})[0], 400)
        code, j = self.post("/api/rtp", {"uid": "M1", "rtp": 0.99})
        self.assertEqual(j["result"]["rtp"], 0.97)
        code, j = self.post("/api/run-day", {})
        self.assertEqual(code, 200); self.assertEqual(j["day"], 1); self.assertEqual(j["state"]["day"], 2)
        self.assertTrue(j["timeline"]["guests"])
        text, hdr = self.get("/api/export.csv?day=1", raw=True)
        self.assertTrue(text.startswith("Game,Vol,Units,Players,Sessions,Spins,Spins/Sess,Avg Bet,Coin-In,Coin-Out,Net Win,Hold %,RTP,Win/Unit/Day\n"))
        self.assertIn("attachment", hdr["Content-Disposition"])
        code, j = self.post("/api/save", {})
        self.assertTrue(j["saved"].endswith("saves/api-palace.yaml"))
        self.assertTrue(os.path.isfile(os.path.join(os.environ["CT_SAVES_DIR"], "api-palace.yaml")))
        self.assertEqual(self.post("/api/spin", {})[0], 404)
        self.assertEqual(self.post("/api/load", {"slug": "api-palace"})[0], 200)
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/web/icons/save-disk.svg") as r:
            self.assertIn("svg", r.headers["Content-Type"])

    def raw_post(self, path, raw):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=raw, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_rtp_bad_values_are_clean_400s(self):
        self.post("/api/new", {"name": "Rtp Guard", "seed": "1"})
        self.post("/api/buy", {"game": "Static Hour", "x": 1, "y": 1})
        for raw in (b'{"uid":"M1","rtp":null}', b'{"uid":"M1"}', b'{"uid":"M1","rtp":"inf"}', b'{"uid":"M1","rtp":"-inf"}',
                    b'{"uid":"M1","rtp":NaN}', b'{"uid":"M1","rtp":Infinity}', b'{"uid":"M1","rtp":-Infinity}', b'{"uid":"M1","rtp":"abc"}',
                    b'{"uid":"M1","rtp":[0.9]}', b'{"uid":"M1","rtp":{}}', b'{"uid":"M1","rtp":true}', b'[1,2]', b'{"rtp":0.9}'):
            code, j = self.raw_post("/api/rtp", raw)
            self.assertEqual(code, 400, raw)
            self.assertIn("error", j)
        self.assertEqual(self.get("/api/health")["ok"], True)            # server still alive
        self.assertEqual(self.post("/api/rtp", {"uid": "M1", "rtp": 0.95})[0], 200)

    def test_bool_coords_and_decor_messages(self):
        self.post("/api/new", {"name": "Coord Guard", "seed": "1"})
        for path, body in (("/api/buy", {"game": "Static Hour", "x": True, "y": False}), ("/api/buy", {"game": "Static Hour", "x": 1, "y": True})):
            code, j = self.post(path, body)
            self.assertEqual(code, 400); self.assertIn("whole numbers", j["error"])
        self.assertEqual(self.post("/api/buy", {"game": "Static Hour", "x": 1, "y": 1})[0], 200)
        code, j = self.post("/api/move", {"uid": "M1", "x": False, "y": True})
        self.assertEqual(code, 400)
        for x, y in ((8, 0), (0, 0), (0, 6)):
            code, j = self.post("/api/buy", {"game": "Static Hour", "x": x, "y": y})
            self.assertEqual((code, j["error"]), (400, "blocked by decor"))
            code, j = self.post("/api/move", {"uid": "M1", "x": x, "y": y})
            self.assertEqual((code, j["error"]), (400, "blocked by decor"))
        code, j = self.post("/api/buy", {"game": "Static Hour", "x": 1, "y": 1})
        self.assertEqual((code, j["error"]), (400, "tile is taken"))

    def test_missing_save_is_404(self):
        code, j = self.post("/api/load", {"slug": "nope-nothing"})
        self.assertEqual(code, 404)
        self.assertEqual(j["error"], "No save named 'nope-nothing'")
        self.assertNotIn("Errno", j["error"])
        self.assertEqual(self.post("/api/load", {"slug": "../etc/passwd"})[0], 400)

    @staticmethod
    def read(path):
        with open(path) as fh:
            return fh.read()

    def test_save_collision_409_overwrite_and_rename(self):
        d = os.environ["CT_SAVES_DIR"]
        self.post("/api/new", {"name": "Twin Palace", "seed": "1"})
        self.post("/api/buy", {"game": "Static Hour", "x": 1, "y": 1})
        self.assertEqual(self.post("/api/save", {})[0], 200)                     # first save is fine
        self.assertEqual(self.post("/api/save", {})[0], 200)                     # same casino re-saves freely
        self.assertFalse(self.post("/api/run-day", {})[1]["state"]["unsaved"] is False)
        self.post("/api/save", {})
        # a different casino with the same name must not clobber it silently
        self.post("/api/new", {"name": "twin palace", "seed": "2"})
        before = self.read(os.path.join(d, "twin-palace.yaml"))
        code, j = self.post("/api/save", {})
        self.assertEqual(code, 409)
        self.assertEqual(j["exists"]["name"], "Twin Palace")
        self.assertEqual(j["exists"]["day"], 2)
        self.assertEqual(j["exists"]["path"], "saves/twin-palace.yaml")
        self.assertEqual(j["current"]["day"], 1)
        self.assertEqual(self.read(os.path.join(d, "twin-palace.yaml")), before)
        chk = self.get("/api/save-check")
        self.assertEqual(chk["exists"]["name"], "Twin Palace")
        self.assertEqual(chk["current"]["day"], 1)
        self.assertEqual(self.get("/api/save-check?name=Brand%20New%20Name")["exists"], None)
        self.assertEqual(self.get("/api/save-check?name=Twin%20Palace")["exists"]["slug"], "twin-palace")
        self.assertEqual(self.post("/api/save", {"overwrite": "yes"})[0], 409)   # only a real true counts
        # pick a different name instead
        code, j = self.post("/api/save", {"name": "Twin Palace 2"})
        self.assertEqual(code, 200); self.assertTrue(j["saved"].endswith("saves/twin-palace-2.yaml"))
        self.assertEqual(j["state"]["name"], "Twin Palace 2")
        self.assertEqual(self.read(os.path.join(d, "twin-palace.yaml")), before)
        self.assertEqual(self.post("/api/save", {"name": "Twin Palace"})[0], 409)  # renaming onto a taken name also asks
        self.assertEqual(self.post("/api/save", {"name": ""})[0], 400)
        # explicit overwrite
        self.post("/api/new", {"name": "Twin Palace", "seed": "3"})
        code, j = self.post("/api/save", {"overwrite": True})
        self.assertEqual(code, 200)
        self.assertNotEqual(self.read(os.path.join(d, "twin-palace.yaml")), before)
        # a casino loaded from a save owns it
        self.post("/api/load", {"slug": "twin-palace"})
        self.assertEqual(self.post("/api/save", {})[0], 200)

    def test_unsaved_flag_over_api(self):
        st = self.post("/api/new", {"name": "Dirty Flag", "seed": "1"})[1]["state"]
        self.assertFalse(st["unsaved"])
        st = self.post("/api/buy", {"game": "Static Hour", "x": 1, "y": 1})[1]["state"]
        self.assertTrue(st["unsaved"])
        self.assertFalse(self.post("/api/save", {})[1]["state"]["unsaved"])

    def test_rotate_api(self):
        self.post("/api/new", {"name": "Spin Hall", "seed": "3"})
        code, j = self.post("/api/buy", {"game": "Static Hour", "x": 1, "y": 1})
        self.assertEqual((code, j["result"]["facing"]), (200, "se"))
        st = self.post("/api/save", {})[1]["state"]
        self.assertFalse(st["unsaved"])
        code, j = self.post("/api/rotate", {"uid": "M1"})
        self.assertEqual((code, j["result"]["facing"]), (200, "sw"))
        self.assertTrue(j["state"]["unsaved"])
        self.assertEqual([self.post("/api/rotate", {"uid": "M1"})[1]["result"]["facing"] for _ in range(3)], ["nw", "ne", "se"])
        code, j = self.post("/api/rotate", {"uid": "M1", "facing": "ne"})
        self.assertEqual((code, j["result"]["facing"]), (200, "ne"))
        self.assertEqual(self.get("/api/state")["state"]["machines"][0]["facing"], "ne")
        for bad in ("up", "SW", 7, ["se"], ""):
            code, j = self.post("/api/rotate", {"uid": "M1", "facing": bad})
            self.assertEqual(code, 400, repr(bad)); self.assertIn("facing", j["error"])
        self.assertEqual(self.post("/api/rotate", {"uid": "M404"})[0], 400)
        self.assertEqual(self.post("/api/rotate", {})[0], 400)
        self.assertEqual(self.get("/api/state")["state"]["machines"][0]["facing"], "ne")

    def test_buy_and_move_take_an_optional_facing(self):
        self.post("/api/new", {"name": "Facing Floor", "seed": "4"})
        self.assertEqual(self.post("/api/buy", {"game": "Static Hour", "x": 1, "y": 1, "facing": "nw"})[1]["result"]["facing"], "nw")
        code, j = self.post("/api/buy", {"game": "Static Hour", "x": 2, "y": 1, "facing": "left"})
        self.assertEqual(code, 400); self.assertIn("facing", j["error"])
        self.assertEqual(len(self.get("/api/state")["state"]["machines"]), 1)
        self.assertEqual(self.post("/api/move", {"uid": "M1", "x": 3, "y": 3})[1]["result"]["facing"], "nw")
        self.assertEqual(self.post("/api/move", {"uid": "M1", "x": 4, "y": 4, "facing": "sw"})[1]["result"]["facing"], "sw")
        self.assertEqual(self.post("/api/move", {"uid": "M1", "x": 5, "y": 5, "facing": 9})[0], 400)
        m = self.get("/api/state")["state"]["machines"][0]
        self.assertEqual((m["x"], m["y"], m["facing"]), (4, 4, "sw"))

    def test_facing_survives_save_and_load_over_api(self):
        self.post("/api/new", {"name": "Spin Keep", "seed": "5"})
        self.post("/api/buy", {"game": "Static Hour", "x": 1, "y": 1, "facing": "ne"})
        self.post("/api/save", {})
        path = os.path.join(os.environ["CT_SAVES_DIR"], "spin-keep.yaml")
        with open(path, encoding="utf-8") as fh:
            self.assertIn("facing: ne", fh.read())
        self.post("/api/new", {"name": "Elsewhere", "seed": "6"})
        self.post("/api/load", {"slug": "spin-keep"})
        self.assertEqual(self.get("/api/state")["state"]["machines"][0]["facing"], "ne")
        # an old save with no facing key comes back facing se
        with open(path, encoding="utf-8") as fh:
            old = "".join(ln for ln in fh if "facing:" not in ln)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(old)
        self.post("/api/load", {"slug": "spin-keep"})
        self.assertEqual(self.get("/api/state")["state"]["machines"][0]["facing"], "se")

    def test_machine_review_api(self):
        self.post("/api/new", {"name": "Unit Hall", "seed": "7"})
        self.post("/api/buy", {"game": "Static Hour", "x": 1, "y": 1, "facing": "sw"})
        self.post("/api/buy", {"game": "Lost & Found", "x": 3, "y": 1})
        r = self.get("/api/machine-review?uid=M1")["review"]
        self.assertEqual((r["history"], r["latest"], r["lifetime"]), ([], None, None))
        self.assertEqual((r["unit"]["game"], r["unit"]["facing"], r["unit"]["x"], r["unit"]["y"]), ("Static Hour", "sw", 1, 1))
        self.post("/api/run-day", {}); self.post("/api/run-day", {})
        r = self.get("/api/machine-review?uid=M1")["review"]
        self.assertEqual([h["Day"] for h in r["history"]], [1, 2])
        self.assertEqual((r["latest"]["Day"], r["previous"]["Day"], r["lifetime"]["Days"]), (2, 1, 2))
        t = self.get("/api/machine-review?uid=M1&through=1")["review"]
        self.assertEqual(([h["Day"] for h in t["history"]], t["yesterday"]["Day"]), ([1], 1))
        for bad in ("/api/machine-review?uid=M404", "/api/machine-review", "/api/machine-review?uid=M1&through=-1", "/api/machine-review?uid=M1&through=abc"):
            with self.assertRaises(urllib.error.HTTPError, msg=bad) as cm:
                self.get(bad)
            self.assertEqual(cm.exception.code, 400, bad)
        self.assertEqual(self.get("/api/state")["state"]["last_day"]["day"], 2)

    def test_machine_history_survives_save_and_load_over_api(self):
        self.post("/api/new", {"name": "Unit Keep", "seed": "8"})
        self.post("/api/buy", {"game": "Static Hour", "x": 1, "y": 1})
        self.post("/api/run-day", {})
        before = self.get("/api/machine-review?uid=M1")["review"]
        self.post("/api/save", {})
        self.post("/api/new", {"name": "Elsewhere Two", "seed": "9"})
        self.post("/api/load", {"slug": "unit-keep"})
        self.assertEqual(self.get("/api/machine-review?uid=M1")["review"], before)
        path = os.path.join(os.environ["CT_SAVES_DIR"], "unit-keep.yaml")
        import yaml                                                # an older save: no history key on its machines
        with open(path, encoding="utf-8") as fh:
            doc = yaml.safe_load(fh)
        for m in doc["machines"]:
            m.pop("history")
        with open(path, "w", encoding="utf-8") as fh:
            yaml.safe_dump(doc, fh, sort_keys=False)
        self.post("/api/load", {"slug": "unit-keep"})
        r = self.get("/api/machine-review?uid=M1")["review"]
        self.assertEqual((r["history"], r["lifetime"]), ([], None))

    def test_new_with_a_theme_and_bad_themes_are_400(self):
        code, j = self.post("/api/new", {"name": "Neon Inn", "seed": "2", "ui_theme": "vegas-bakelite"})
        self.assertEqual(code, 200); self.assertEqual(j["state"]["ui_theme"], "vegas-bakelite")
        code, j = self.post("/api/new", {"name": "Plain Inn", "seed": "2"})
        self.assertEqual(code, 200); self.assertEqual(j["state"]["ui_theme"], "vegas-bakelite")
        for bad in ("art-deco", "neon", "", 7, None, ["art-deco"]):
            body = {"name": "Bad Inn", "seed": "2", "ui_theme": bad}
            if bad is None:
                continue                                                     # null = default, same as leaving it out
            code, j = self.post("/api/new", body)
            self.assertEqual(code, 400, repr(bad)); self.assertIn("ui_theme", j["error"])
        self.assertEqual(self.get("/api/state")["state"]["name"], "Plain Inn")   # a refused new keeps the open casino

    def test_there_is_no_theme_switch_api(self):
        # One look only: the old live theme switch endpoint is gone.
        self.post("/api/new", {"name": "Switch Inn", "seed": "3"})
        code, j = self.post("/api/theme", {"ui_theme": "vegas-bakelite"})
        self.assertEqual(code, 404)
        self.assertEqual(self.get("/api/state")["state"]["ui_theme"], "vegas-bakelite")
        self.post("/api/save", {})
        self.assertEqual(self.post("/api/load", {"slug": "switch-inn"})[1]["state"]["ui_theme"], "vegas-bakelite")
        saves = {x["slug"]: x["ui_theme"] for x in self.get("/api/saves")["saves"]}
        self.assertEqual(saves["switch-inn"], "vegas-bakelite")

    def test_guest_walks_endpoint(self):
        w = self.get("/api/guest-walks")["walks"]
        self.assertEqual(w["path"], "/pieces/guest-walks/"); self.assertEqual(w["cycle"], [0, 1, 2, 3]); self.assertEqual(w["cols"], 4)
        self.assertEqual(w["sheet"], [1024, 2048]); self.assertEqual(w["frame_ms"], 150); self.assertAlmostEqual(w["fps"], 1000 / 150)
        for g in w["guests"].values():
            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{w['path']}{g['sheet']}") as r:
                self.assertEqual(r.headers["Content-Type"], "image/png"); self.assertEqual(r.read(4), b"\x89PNG")

    def test_static_and_pieces(self):
        body, hdr = self.get("/", raw=True)
        self.assertIn("Casino Tycoon", body)
        self.assertNotIn("MOCK DATA", body)
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/pieces/floor_tile-carpet.png") as r:
            self.assertEqual(r.headers["Content-Type"], "image/png")
        with self.assertRaises(urllib.error.HTTPError):
            self.get("/pieces/../../math/casino-tycoon-kpis.csv", raw=True)


if __name__ == "__main__":
    unittest.main()
