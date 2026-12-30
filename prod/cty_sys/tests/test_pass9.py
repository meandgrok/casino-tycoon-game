"""Pass 9: Customize (bets, floor tiers, carpets), Save + Casino & Rivals, guest wallets, interest + bet fit loop, performance spread,
solid cabinets with 4-directional aisle pathfinding. All saves go to temporary folders."""
import json
import os
import random
import re
import shutil
import socket
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.request

import yaml

from helpers import ROM, MATH, new_game, engine, ctdata, tmpdirs
from ct import storage

APP = os.path.join(ROM, "web", "app.js")
TYPES = list(engine.PLAYER_TYPES)


def run(g, n):
    for _ in range(n):
        g.run_day()


def bare(seed="909", name="P9 Casino"):
    return engine.Game.new(ctdata.load(MATH), name, seed)


class TestWallets(unittest.TestCase):
    def test_wallet_table(self):
        w = engine.WALLETS
        self.assertEqual(w["Grandma"], {"bankroll": [10, 20], "bet": [0.25, 1.0]})
        self.assertEqual(w["Tourist"]["bankroll"], [60, 150])
        self.assertEqual(w["Influencer"]["bet"], [1.0, 5.0])
        self.assertEqual(w["High Roller"], {"bankroll": [800, 1400], "bet": [5.0, 25.0]})
        self.assertEqual(w["Whale"], {"bankroll": [8000, 14000], "bet": [25.0, 100.0]})
        self.assertFalse([f for f in os.listdir(os.path.join(ROM, "ct")) if f.endswith(".json")])

    def test_bankrolls_and_bets_scale_by_archetype(self):
        g = bare("w1")
        for game, x, y, preset in (("Static Hour", 2, 1, "penny"), ("Night Market", 2, 3, "standard"), ("Wire Garden", 4, 1, "high"),
                                   ("Dust Archive", 4, 3, "vip"), ("Moon Pawnshop", 6, 1, "mid"), ("Lost & Found", 6, 3, "penny")):
            m = g.buy(game, x, y)
            g.set_bet(m["uid"], preset=preset)
        mins = {m["uid"]: (m["min_bet"], m["max_bet"]) for m in g.state["machines"]}
        bets = {t: [] for t in TYPES}
        for _ in range(4):
            g.run_day()
            for rec in g.last_timeline["guests"]:
                lo, hi = engine.WALLETS[rec["arch"]]["bankroll"]
                self.assertTrue(lo <= rec["bankroll"] <= hi, rec)
                for s in rec["sessions"]:
                    blo, bhi = engine.WALLETS[rec["arch"]]["bet"]
                    self.assertTrue(blo <= s["bet"] <= bhi, (rec["arch"], s["bet"]))
                    mn, mx = mins[s["uid"]]
                    self.assertTrue(mn <= s["bet"] <= mx, (s["uid"], s["bet"]))
                    self.assertEqual(s["cents"], s["spins"] * round(s["bet"] * 100))
                    bets[rec["arch"]].append(s["bet"])
        avg = {t: sum(v) / len(v) for t, v in bets.items() if v}
        self.assertLess(avg["Grandma"], avg["Tourist"])
        self.assertLess(avg["Tourist"], avg["High Roller"])
        self.assertLess(avg["High Roller"], avg["Whale"])
        self.assertGreaterEqual(avg["Whale"], 25)

    def test_guests_do_not_spend_everything(self):
        g = new_game("w2")
        run(g, 2)
        played = [r for r in g.last_timeline["guests"] if r["outcome"] == "played"]
        self.assertTrue(played)
        self.assertTrue(any(r["bankroll_left"] > 0.5 * r["bankroll"] for r in played))
        for r in played:
            self.assertGreaterEqual(r["bankroll_left"], 0)
            self.assertLessEqual(r["bankroll_left"], r["bankroll"])


class TestMachineBets(unittest.TestCase):
    def test_defaults_follow_the_title(self):
        g = new_game("b1")
        by = {m["game"]: (m["min_bet"], m["max_bet"]) for m in g.state["machines"]}
        self.assertEqual(by["Static Hour"], (0.25, 2.0))      # $0.50 sheet bet: penny
        self.assertEqual(by["Moon Pawnshop"], (1.0, 5.0))     # $1.50: standard
        self.assertEqual(by["Dust Archive"], (2.0, 15.0))     # $2.50: mid

    def test_presets_custom_and_validation(self):
        g = new_game("b2")
        m = g.set_bet("M1", preset="vip")
        self.assertEqual((m["min_bet"], m["max_bet"]), (25.0, 100.0))
        m = g.set_bet("M1", min_bet=5, max_bet=50)
        self.assertEqual((m["min_bet"], m["max_bet"]), (5.0, 50.0))
        self.assertEqual(engine.bet_preset_of(5.0, 50.0), "high")
        m = g.set_bet("M1", max_bet=10)
        self.assertEqual((m["min_bet"], m["max_bet"]), (5.0, 10.0))
        for kw in ({"min_bet": 20, "max_bet": 10}, {"min_bet": 0.1}, {"max_bet": 501}, {"min_bet": True}, {"min_bet": "5"},
                   {"preset": "nope"}, {"preset": "vip", "min_bet": 1}, {}, {"min_bet": float("nan")}):
            with self.assertRaises(engine.ActionError, msg=kw):
                g.set_bet("M1", **kw)
        with self.assertRaises(engine.ActionError):
            g.set_bet("M99", preset="vip")
        self.assertEqual((g.machine("M1")["min_bet"], g.machine("M1")["max_bet"]), (5.0, 10.0))

    def test_bets_round_trip_in_yaml_and_old_saves_get_defaults(self):
        tmp = tmpdirs()
        try:
            g = new_game("b3", name="Bet Yard")
            g.set_bet("M2", preset="high")
            storage.save_state(g.state)
            with open(os.path.join(os.environ["CT_SAVES_DIR"], "bet-yard.yaml"), encoding="utf-8") as fh:
                text = fh.read()
            self.assertIn("min_bet: 5.0", text)
            g2 = engine.Game(ctdata.load(MATH), storage.load_state("bet-yard"))
            self.assertEqual((g2.machine("M2")["min_bet"], g2.machine("M2")["max_bet"]), (5.0, 50.0))
            st = yaml.safe_load(text)
            for m in st["machines"]:
                m.pop("min_bet"); m.pop("max_bet")
            st.pop("floor_tier"); st.pop("carpet"); st.pop("carpets_owned")
            g3 = engine.Game(ctdata.load(MATH), st)
            self.assertEqual((g3.machine("M2")["min_bet"], g3.machine("M2")["max_bet"]), (1.0, 5.0))
            self.assertEqual((g3.state["floor_tier"], g3.state["carpet"]), (1, "classic-burgundy"))
            g3.run_day()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class TestFitLoop(unittest.TestCase):
    def test_bet_fit_gates_who_sits(self):
        g = bare("f1")
        for x, y in ((2, 1), (4, 1), (6, 1), (2, 3), (4, 3), (6, 3)):
            g.set_bet(g.buy("Static Hour", x, y)["uid"], preset="vip")       # $25 minimum: no Grandma, Tourist or Influencer can sit
        run(g, 2)
        for rec in g.last_timeline["guests"]:
            if rec["arch"] in ("Grandma", "Tourist", "Influencer"):
                self.assertEqual((rec["outcome"], rec["reason"]), ("walkout", "Bets too high"), rec["arch"])
        g2 = bare("f2")
        for x, y in ((2, 1), (4, 1), (6, 1)):
            g2.set_bet(g2.buy("Dust Archive", x, y)["uid"], preset="penny")  # $2 maximum: High Rollers and Whales never sit
        run(g2, 2)
        for rec in g2.last_timeline["guests"]:
            if rec["arch"] in ("High Roller", "Whale"):
                self.assertEqual((rec["outcome"], rec["reason"]), ("walkout", "Bets too small"))

    def test_multi_machine_loop_and_leave_reasons(self):
        g = new_game("f3")
        run(g, 3)
        tl = [r for d in range(1) for r in g.last_timeline["guests"]]
        played = [r for r in tl if r["outcome"] == "played"]
        self.assertTrue(any(len(r["sessions"]) > 1 for r in played))
        for r in played:
            self.assertIn(r["leave"], engine.LEAVE_REASONS)
            self.assertEqual(len(r["wants_log"]), max(s["wants"] for s in r["steps"]) + 1)
            for s in r["sessions"]:
                self.assertGreaterEqual(s["interest"], 1)
                self.assertGreater(s["bet_fit"], 0)
        multi = [r for r in played if len(r["sessions"]) > 1]
        self.assertTrue(any(r["sessions"][1]["wants"] == 1 for r in multi))       # a fresh round of interests for the next machine
        h = g.state["history"][-1]
        self.assertEqual(sum(h["guests"]["leave_reasons"].values()), h["guests"]["played"])

    def test_session_length_scales_with_fit(self):
        g = new_game("f4")
        run(g, 4)
        ss = [s for r in g.last_timeline["guests"] for s in r["sessions"]]
        hi = [s["spins"] for s in ss if s["interest"] >= 2.5 and s["bet_fit"] > 0.8]
        lo = [s["spins"] for s in ss if s["interest"] < 1.6 and s["bet_fit"] < 0.6]
        if hi and lo:
            self.assertGreater(sum(hi) / len(hi), sum(lo) / len(lo))


class TestReconcile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = new_game("r1")
        cls.g.buy("Moon Pawnshop", 4, 5)
        cls.g.set_bet("M2", preset="high")
        cls.g.set_bet("M6", preset="vip")
        run(cls.g, 4)

    def test_title_rows_use_the_real_average_bet(self):
        for h in self.g.state["history"]:
            for r in h["rows"]:
                us = [u for u in h["units"] if u["game"] == r["Game"]]
                spins, cents = sum(u["spins"] for u in us), sum(u["cents"] for u in us)
                if spins:
                    self.assertEqual(r["Avg Bet"], engine.avg_cents(cents, spins) / 100)
                self.assertEqual(r["Coin-In"], engine.money_in(r["Spins"], r["Avg Bet"]))

    def test_by_player_units_and_machine_reviews_reconcile_to_the_dollar(self):
        g = self.g
        for h in g.state["history"]:
            bp = h["by_player"]
            for k in ("Coin-In", "Coin-Out"):
                self.assertEqual(sum(x[k] for x in bp), h["total"][k])
            for x in bp:
                if x["Spins"] == 0:
                    self.assertEqual((x["Coin-In"], x["Coin-Out"]), (0, 0), x)
            rev = g.review(h["day"])
            for r in rev["rows"]:
                for k in ("Spins", "Coin-In", "Coin-Out", "Net Win"):
                    self.assertEqual(sum(u[k] for u in r["units"]), r[k])
                for u in r["units"]:
                    mr = g.machine_review(u["uid"])
                    line = next(x for x in mr["history"] if x["Day"] == h["day"])
                    self.assertEqual((line["Coin-In"], line["Coin-Out"], line["Net Win"]), (u["Coin-In"], u["Coin-Out"], u["Net Win"]))
                    rows = mr["by_player"]["days"][str(h["day"])]
                    self.assertEqual(rows[5]["Coin-In"], line["Coin-In"])
                    self.assertEqual(sum(x["Coin-In"] for x in rows[:5]), line["Coin-In"])

    def test_browser_money_matches_the_engine(self):
        with open(APP, encoding="utf-8") as fh:
            src = fh.read()
        fns = "\n".join(re.search(r"^const " + n + r" = .*$", src, re.M).group(0) for n in ("avgC", "moneyIn", "moneyOut"))
        rng = random.Random(9)
        cases = [(rng.randint(0, 5000), rng.randint(1, 20000) * 5, rng.choice([0.88, 0.915, 0.9235, 0.94, 0.97])) for _ in range(400)]
        cases += [(3, 50, 0.925), (7, 4250, 0.9), (1, 1, 0.5)]
        code = fns + "\nconst C = " + json.dumps(cases) + ";\nconsole.log(JSON.stringify(C.map(([s, c, r]) => { const a = avgC(c * s, s) / 100; const ci = moneyIn(s, a); return [a, ci, moneyOut(ci, r)]; })));"
        out = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)
        for (s, c, r), (a, ci, co) in zip(cases, out):
            ea = engine.avg_cents(c * s, s) / 100
            self.assertEqual((a, ci, co), (ea, engine.money_in(s, ea), engine.money_out(engine.money_in(s, ea), r)))


class TestSpread(unittest.TestCase):
    def test_matched_high_limit_machines_outearn_low_limit_ones(self):
        g = bare("s1")
        hi = g.buy("Dust Archive", 2, 1)["uid"]; g.set_bet(hi, preset="vip")          # Whale / High Roller wants: 6 reels, high vol
        hl = g.buy("Wire Garden", 2, 3)["uid"]; g.set_bet(hl, preset="high")
        lo = g.buy("Dust Archive", 4, 1)["uid"]; g.set_bet(lo, preset="penny")        # the same title, penny limits
        pn = g.buy("Static Hour", 4, 3)["uid"]; g.set_bet(pn, preset="penny")
        g.buy("Lost & Found", 6, 1); g.buy("Night Market", 6, 3)
        run(g, 6)
        life = {u: g.machine_review(u)["lifetime"] for u in (hi, hl, lo, pn)}
        for good in (hi, hl):
            for bad in (lo, pn):
                self.assertGreater(life[good]["Coin-In"], 3 * life[bad]["Coin-In"], (good, bad, life[good]["Coin-In"], life[bad]["Coin-In"]))
                self.assertGreater(life[good]["Net Win"], 3 * life[bad]["Net Win"], (good, bad))
        bp = g.by_player_report(6)["lifetime"]
        by = {r["Archetype"]: r for r in bp}
        self.assertGreater(by["Whale"]["Avg Bet"], 10 * by["Grandma"]["Avg Bet"])
        nets = sorted(r["Win/Unit/Day"] for r in g.review(6)["rows"])
        self.assertGreater(nets[-1], 4 * max(1, nets[0]))                               # not a flat floor


class TestFloorTiers(unittest.TestCase):
    def test_expand_unlock_cost_and_layout(self):
        g = new_game("e1")
        with self.assertRaises(engine.ActionError):
            g.expand_floor()                                   # East Wing unlocks on Day 2
        g.run_day()
        g.state["bankroll"] = 100
        with self.assertRaises(engine.ActionError):
            g.expand_floor()
        g.state["bankroll"] = 50000
        before = {m["uid"]: (m["x"], m["y"], engine.coord(m["x"], m["y"])) for m in g.state["machines"]}
        with self.assertRaises(engine.ActionError):
            g.expand_floor(3)
        r = g.expand_floor(2)
        self.assertEqual((r["cols"], r["rows"], g.state["bankroll"]), (11, 8, 30000))
        self.assertEqual({m["uid"]: (m["x"], m["y"], engine.coord(m["x"], m["y"])) for m in g.state["machines"]}, before)
        f = g.view()["floor"]
        self.assertEqual((f["cols"], f["rows"], f["tier"], f["entrance"]), (11, 8, 2, {"x": 5, "y": 8}))
        self.assertEqual({(b["x"], b["y"]): b["kind"] for b in f["blocked"]}, {(10, 0): "cashier", (0, 0): "palm", (0, 7): "palm"})
        self.assertEqual(f["cashier_queue"], {"x": 10, "y": 1})
        self.assertEqual(engine.coord(10, 7), "K8")
        g.buy("Static Hour", 8, 0)                             # the old cage tile is carpet now
        g.buy("Static Hour", 10, 7)
        with self.assertRaises(engine.ActionError):
            g.buy("Static Hour", 11, 2)
        self.assertEqual(g.state["day_ledger"][0]["kind"], "expand")
        g.run_day()
        self.assertEqual(g.state["history"][-1]["pnl"]["improvements"], 20000)
        g.state["day"] = 7; g.state["bankroll"] = 10 ** 6
        g.expand_floor(); g.expand_floor()
        self.assertEqual((g.layout()[0], g.layout()[1]), (15, 10))
        with self.assertRaises(engine.ActionError):
            g.expand_floor()

    def test_floor_and_carpet_round_trip_in_yaml(self):
        tmp = tmpdirs()
        try:
            g = new_game("e2", name="Tier Hall")
            g.run_day(); g.state["bankroll"] = 60000
            g.expand_floor(); g.set_carpet("royal-emerald")
            storage.save_state(g.state)
            st = storage.load_state("tier-hall")
            self.assertEqual((st["floor_tier"], st["carpet"], st["carpets_owned"]), (2, "royal-emerald", ["classic-burgundy", "royal-emerald"]))
            g2 = engine.Game(ctdata.load(MATH), st)
            self.assertEqual(g2.view()["floor"]["cols"], 11)
            self.assertFalse([f for f in os.listdir(os.environ["CT_SAVES_DIR"]) if f.endswith(".json")])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class TestCarpets(unittest.TestCase):
    def test_buy_own_switch_free(self):
        g = new_game("c1")
        b0 = g.state["bankroll"]
        self.assertEqual(g.set_carpet("midnight-sapphire")["paid"], 7500)
        self.assertEqual(g.state["bankroll"], b0 - 7500)
        self.assertEqual(g.set_carpet("classic-burgundy")["paid"], 0)
        self.assertEqual(g.set_carpet("midnight-sapphire")["paid"], 0)
        self.assertEqual(g.state["bankroll"], b0 - 7500)
        g.state["bankroll"] = 10
        with self.assertRaises(engine.ActionError):
            g.set_carpet("neon-miami-teal")
        with self.assertRaises(engine.ActionError):
            g.set_carpet("shag")
        cs = g.view()["floor"]["carpets"]
        self.assertEqual([c["id"] for c in cs], ["classic-burgundy", "royal-emerald", "midnight-sapphire", "velvet-gold-deco", "neon-miami-teal"])
        self.assertEqual([c["owned"] for c in cs], [True, False, True, False, False])


class TestAisles(unittest.TestCase):
    def test_path_is_orthogonal_and_never_crosses_a_cabinet(self):
        g = new_game("p1")
        g.buy("Static Hour", 3, 5); g.buy("Static Hour", 4, 4)     # a diagonal pair: no squeezing between them
        solid = {(m["x"], m["y"]) for m in g.floor_machines()} | set(g.layout()[2])
        rng = random.Random(3)
        open_ = sorted(g.open_tiles())
        for _ in range(200):
            a, b = rng.choice(open_), rng.choice(open_)
            p = g.find_path(a, b)
            self.assertIsNotNone(p)
            self.assertEqual((p[0], p[-1]), (a, b))
            for s, t in zip(p, p[1:]):
                self.assertEqual(abs(s[0] - t[0]) + abs(s[1] - t[1]), 1)
            self.assertFalse(set(p) & solid)
        p = g.find_path((3, 4), (4, 5))
        self.assertGreater(len(p), 3)                              # (3,4) -> (4,5) must walk around, not through the corner
        self.assertIsNone(g.find_path((3, 4), (3, 5)))             # a cabinet tile is never on a path

    def test_walled_off_machine_gets_no_plays(self):
        g = bare("p2")
        boxed = g.buy("Static Hour", 2, 2, "se")["uid"]            # screen tile C... (3,2): wall it in
        for x, y, f in ((4, 2, "se"), (3, 1, "ne"), (3, 3, "sw")):
            g.buy("Static Hour", x, y, f)
        front = g.buy("Static Hour", 6, 4, "nw")["uid"]           # faces into another cabinet
        g.buy("Static Hour", 5, 4, "sw")
        edge = g.buy("Static Hour", 8, 3, "se")["uid"]            # screen faces off the floor
        info = g.reach_info()
        self.assertFalse(info[boxed]["reachable"]); self.assertIn("Walled off", info[boxed]["why"])
        self.assertFalse(info[front]["reachable"]); self.assertIn("blocked", info[front]["why"])
        self.assertFalse(info[edge]["reachable"]); self.assertIn("off the floor", info[edge]["why"])
        v = {m["uid"]: m for m in g.view()["machines"]}
        self.assertFalse(v[boxed]["reach"]["reachable"])
        run(g, 3)
        for uid in (boxed, front, edge):
            self.assertEqual(sum(h["sessions"] for h in g.machine(uid)["history"]), 0, uid)
            self.assertFalse(any(s["uid"] == uid for r in g.last_timeline["guests"] for s in r["steps"]))
        self.assertTrue(any(h["sessions"] for m in g.floor_machines() for h in m["history"]))

    def test_detours_and_dead_ends_cost_flow(self):
        g = bare("p3")
        open_m = g.buy("Static Hour", 2, 4, "se")["uid"]
        self.assertEqual(g.reach_info()[open_m]["flow"], 1.0)
        nook = g.buy("Static Hour", 6, 1, "se")["uid"]              # (7,1) becomes a dead end
        g.buy("Static Hour", 7, 2, "se"); g.buy("Static Hour", 8, 1, "se")
        self.assertLess(g.reach_info()[nook]["flow"], 1.0)

    def test_check_steps_walk_the_aisle(self):
        g = new_game("p4")
        g.run_day()
        walks = [s["walk"] for r in g.last_timeline["guests"] for s in r["steps"] if s["type"] == "check"]
        self.assertTrue(walks and all(w >= 0 for w in walks) and max(walks) > 0)


class TestRivals(unittest.TestCase):
    def test_standing(self):
        g = new_game("v1")
        s0 = g.standing()
        self.assertEqual((s0["of"], len(s0["board"])), (4, 4))
        run(g, 3)
        s = g.standing()
        self.assertEqual(sorted(x["rank"] for x in s["board"]), [1, 2, 3, 4])
        you = s["you"]
        for k in ("bankroll", "net_win", "machines", "floor_tier", "carpet_tier", "win_unit_day", "reputation", "market_share", "rank"):
            self.assertIn(k, you)
        self.assertEqual(you["net_win"], sum(h["total"]["Net Win"] for h in g.state["history"]))
        r0 = {x["name"]: x for x in s0["board"]}
        for x in s["board"]:
            if not x["you"]:
                self.assertGreater(x["total"], r0[x["name"]]["total"])
                self.assertTrue(x["tagline"])


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


class TestPass9Api(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tmpdirs()
        cls.port = free_port()
        cls.proc = subprocess.Popen([sys.executable, os.path.join(ROM, "server.py"), "--host", "127.0.0.1", "--port", str(cls.port)],
                                    env=dict(os.environ, CT_QUIET="1"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            try:
                cls.get("/api/health"); break
            except Exception:
                time.sleep(0.1)

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate(); cls.proc.wait(5)
        shutil.rmtree(cls.tmp, ignore_errors=True)

    @classmethod
    def get(cls, path):
        with urllib.request.urlopen(f"http://127.0.0.1:{cls.port}{path}", timeout=10) as r:
            return json.loads(r.read())

    def post(self, path, body):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_flow(self):
        self.assertEqual(self.post("/api/new", {"name": "API Nine", "seed": "9"})[0], 200)
        self.assertEqual(self.post("/api/buy-bank", {"game": "Dust Archive", "spot_id": "S1", "shape": "endcap2"})[0], 200)
        c, j = self.post("/api/machine-bet", {"uid": "M1", "preset": "vip"})
        self.assertEqual((c, j["result"]["min_bet"], j["result"]["max_bet"]), (200, 25.0, 100.0))
        c, j = self.post("/api/machine-config", {"uid": "M1", "min_bet": 5, "max_bet": 50})
        self.assertEqual((c, j["state"]["machines"][0]["bet_preset"]), (200, "high"))
        self.assertEqual(self.post("/api/machine-bet", {"uid": "M1", "min_bet": 60, "max_bet": 50})[0], 400)
        self.assertEqual(self.post("/api/machine-bet", {"uid": "M1", "preset": "jumbo"})[0], 400)
        c, j = self.post("/api/carpet", {"carpet": "royal-emerald"})
        self.assertEqual((c, j["result"]["paid"], j["state"]["floor"]["carpet"]), (200, 3500, "royal-emerald"))
        self.assertEqual(self.post("/api/carpet", {"carpet": "plaid"})[0], 400)
        c, j = self.post("/api/customize", {"carpet": "classic-burgundy"})
        self.assertEqual((c, j["result"]["carpet"]["paid"]), (200, 0))
        self.assertEqual(self.post("/api/expand-floor", {})[0], 400)          # Day 1: East Wing not unlocked
        self.assertEqual(self.post("/api/customize", {})[0], 400)
        self.post("/api/run-day", {})
        c, j = self.post("/api/expand-floor", {"tier": 2})
        self.assertEqual((c, j["state"]["floor"]["cols"], j["state"]["floor"]["rows"]), (200, 11, 8))
        st = self.get("/api/rivals")["standing"]
        self.assertEqual(len(st["board"]), 4)
        p = self.get("/api/path?from=5,8&to=3,2")["path"]
        self.assertEqual((p[0], p[-1]), ([5, 8], [3, 2]))
        c, j = self.post("/api/save", {})
        self.assertEqual(c, 200)
        self.assertRegex(j["saved_at"], r"^\d\d:\d\d:\d\d$")
        path = os.path.join(os.environ["CT_SAVES_DIR"], "api-nine.yaml")
        with open(path, encoding="utf-8") as fh:
            st = yaml.safe_load(fh)
        self.assertEqual((st["floor_tier"], st["carpets_owned"], st["machines"][0]["min_bet"]), (2, ["classic-burgundy", "royal-emerald"], 5.0))
        self.assertEqual([f for f in os.listdir(os.environ["CT_SAVES_DIR"]) if not f.endswith(".yaml")], [])


if __name__ == "__main__":
    unittest.main()
