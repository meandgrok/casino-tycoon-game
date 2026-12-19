"""Deterministic multi-day simulation, KPI formulas, RTP clamping, unlocks, P&L, trends and newsletters."""
import random
import unittest

from helpers import new_game, engine, ctdata

DAYS = 14


def run(g, days=DAYS):
    return [g.run_day() for _ in range(days)]


class TestDeterminism(unittest.TestCase):
    def test_same_seed_same_days(self):
        a, b = new_game("777"), new_game("777")
        ra, rb = run(a), run(b)
        self.assertEqual(a.state["history"], b.state["history"])
        self.assertEqual(a.state["bankroll"], b.state["bankroll"])
        self.assertEqual([r["timeline"] for r in ra], [r["timeline"] for r in rb])

    def test_different_seed_differs(self):
        a, b = new_game("1"), new_game("2")
        run(a, 3); run(b, 3)
        self.assertNotEqual(a.state["history"], b.state["history"])


class TestKpis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = new_game("2026")
        cls.g.set_rtp("M1", 0.95)
        cls.out = run(cls.g)

    def test_fourteen_days_ran(self):
        self.assertEqual(len(self.g.state["history"]), DAYS)
        self.assertEqual(self.g.state["day"], DAYS + 1)

    def test_row_formulas_every_day(self):
        x = ctdata.xround
        for h in self.g.state["history"]:
            self.assertTrue(h["rows"])
            for r in h["rows"]:
                self.assertEqual(r["Spins/Sess"], x(r["Spins"] / r["Sessions"], 1) if r["Sessions"] else 0)
                self.assertEqual(r["Coin-In"], x(r["Spins"] * r["Avg Bet"]))
                self.assertEqual(r["Coin-Out"], x(r["Coin-In"] * r["RTP"]))
                self.assertEqual(r["Net Win"], r["Coin-In"] - r["Coin-Out"])
                self.assertEqual(r["Hold %"], x(r["Net Win"] / r["Coin-In"], 4) if r["Coin-In"] else 0)
                self.assertEqual(r["Win/Unit/Day"], x(r["Net Win"] / r["Units"]))
                self.assertLessEqual(r["Players"], r["Sessions"])
                g = self.g.cat[r["Game"]]
                self.assertGreaterEqual(r["RTP"], g["min_rtp"])
                self.assertLessEqual(r["RTP"], g["max_rtp"])
                ms = [m for m in self.g.state["machines"] if m["game"] == r["Game"]]   # Pass 9: the bets guests really placed, inside the cabinets' ranges
                self.assertGreaterEqual(r["Avg Bet"], min(m["min_bet"] for m in ms))
                self.assertLessEqual(r["Avg Bet"], max(m["max_bet"] for m in ms))

    def test_total_formulas_every_day(self):
        x = ctdata.xround
        for h in self.g.state["history"]:
            rows, t, n = h["rows"], h["total"], len(h["rows"])
            for k in ("Units", "Players", "Sessions", "Spins", "Coin-In", "Coin-Out", "Net Win"):
                self.assertEqual(t[k], sum(r[k] for r in rows), k)
            self.assertEqual(t["Hold %"], x(t["Net Win"] / t["Coin-In"], 4))
            self.assertEqual(t["Spins/Sess"], x(sum(r["Spins/Sess"] for r in rows) / n, 1))
            self.assertEqual(t["Avg Bet"], x(sum(r["Avg Bet"] for r in rows) / n, 2))
            self.assertEqual(t["RTP"], x(sum(r["RTP"] for r in rows) / n, 4))
            self.assertEqual(t["Win/Unit/Day"], x(sum(r["Win/Unit/Day"] for r in rows) / n, 0))

    def test_custom_rtp_flows_into_kpis(self):
        wg = self.g.state["history"][0]["rows"][0]
        self.assertEqual(wg["Game"], "Wire Garden")
        self.assertEqual(wg["RTP"], 0.95)

    def test_bankroll_pnl(self):
        hist = self.g.state["history"]
        self.assertEqual(hist[0]["pnl"]["bankroll_start"], 48200 - 38000)
        self.assertEqual(hist[0]["pnl"]["purchases"], 38000)
        for h in hist:
            p = h["pnl"]
            self.assertEqual(p["upkeep"], 300)
            self.assertEqual(p["net_win"], h["total"]["Net Win"])
            self.assertEqual(p["bankroll_end"], p["bankroll_start"] + p["net_win"] - p["upkeep"])
        for a, b in zip(hist, hist[1:]):
            self.assertEqual(b["pnl"]["bankroll_start"], a["pnl"]["bankroll_end"])
        self.assertEqual(self.g.state["bankroll"], hist[-1]["pnl"]["bankroll_end"])

    def test_verdicts(self):
        r1 = self.g.review(1)
        self.assertTrue(all(r["verdict"] == "NEW" for r in r1["rows"]))
        seen = set()
        for d in range(2, DAYS + 1):
            for r in self.g.review(d)["rows"]:
                self.assertIn(r["verdict"], engine.VERDICTS)
                seen.add(r["verdict"])
                self.assertLessEqual(len(r["spark"]), 8)
        self.assertNotIn("NEW", seen)
        self.assertTrue(seen & {"HIT", "STEADY"})

    def test_guests_from_all_archetypes(self):
        archs = {g["arch"] for o in self.out for g in o["timeline"]["guests"]}
        self.assertEqual(archs, set(ctdata.ARCHETYPES))
        for o in self.out:
            for g in o["timeline"]["guests"]:
                self.assertEqual(set(g["wants"]), {"theme", "reels", "vol"})
                if g["outcome"] == "walkout":
                    self.assertTrue(g["reason"])
                    self.assertFalse(g["sessions"])
                for s in g["sessions"]:
                    self.assertGreaterEqual(s["score"], 1)

    def test_newsletters_every_three_days(self):
        ns = self.g.state["newsletters"]
        self.assertEqual([n["day"] for n in ns], [3, 6, 9, 12])
        self.assertEqual([n["issue"] for n in ns], [1, 2, 3, 4])
        for n in ns:
            self.assertEqual(len(n["standings"]), 4)
            self.assertEqual(sum(1 for s in n["standings"] if s["you"]), 1)
            self.assertEqual([s["rank"] for s in n["standings"]], [1, 2, 3, 4])
            self.assertTrue(n["hottest"])
            t = n["trend"]
            self.assertIn(t["theme"], self.g.data["tags"]["Theme"])
            self.assertEqual((t["from_day"], t["to_day"]), (n["day"] + 1, n["day"] + 3))
            self.assertGreater(t["boost"], 0)
        for o in self.out:
            self.assertEqual(o["newsletter"] is not None, o["day"] % 3 == 0)

    def test_influencer_posts_create_two_day_trends(self):
        posted = [h for h in self.g.state["history"] if h["posts"]]
        self.assertTrue(posted, "expected at least one Influencer post in 14 days")
        for h in posted:
            for p in h["posts"]:
                tr = [t for t in self.g.state["trends"] if t["source"] == "influencer" and t["theme"] == p["theme"]
                      and t["from_day"] <= h["day"] + 1 and t["to_day"] >= h["day"] + 2]
                self.assertEqual(len(tr), 1)          # one merged trend covers tomorrow and the day after
                self.assertGreater(self.g.theme_boost(p["theme"], h["day"] + 1), 0)
        inf_news = [n for n in self.g.state["newsletters"] if n["trend"]["origin"] == "influencer"]
        self.assertTrue(inf_news, "a newsletter trend should be Influencer-triggered")


    def test_no_stacked_same_theme_influencer_trends(self):
        """QA: Day 4 carried three overlapping Food entries. Now at most one per theme per source covers any day."""
        trends = self.g.state["trends"]
        for day in range(1, DAYS + 4):
            seen = {}
            for t in trends:
                if t["from_day"] <= day <= t["to_day"]:
                    key = (t["theme"], t["source"])
                    seen[key] = seen.get(key, 0) + 1
            self.assertTrue(all(n == 1 for n in seen.values()), (day, seen))
        for day in range(1, DAYS + 4):
            self.assertLessEqual(self.g.theme_boost("Food", day), 1.0)


class TestTrendMerge(unittest.TestCase):
    def test_repeat_posts_extend_one_trend(self):
        merged = 0
        for seed in ("12", "13", "14", "15", "16"):
            g = new_game(seed)
            for _ in range(12):
                g.run_day()
            infl = [t for t in g.state["trends"] if t["source"] == "influencer"]
            for a in infl:
                self.assertLessEqual(a["boost"], 1.0)
                self.assertGreaterEqual(a["to_day"], a["from_day"] + 1)
                for b in infl:
                    if a is not b and a["theme"] == b["theme"]:
                        self.assertTrue(a["to_day"] < b["from_day"] or b["to_day"] < a["from_day"], (seed, a, b))
            merged += sum(1 for t in infl if t["posts"] > 1)
        self.assertGreater(merged, 0, "expected at least one trend extended by a repeat post")


class TestTrendDemand(unittest.TestCase):
    def test_influencer_trend_genuinely_boosts_wants(self):
        g = new_game("5")
        tourist = next(c for c in g.data["customers"] if c["archetype"] == "High Roller")
        def share(day):
            rng = random.Random(99)
            return sum(g._wants(rng, tourist, day)["theme"] == "Food" for _ in range(4000)) / 4000
        base = share(1)
        g.state["trends"].append({"theme": "Food", "boost": 0.5, "from_day": 2, "to_day": 3, "source": "influencer", "by": "t", "posts": 1})
        self.assertGreater(share(2), base + 0.1)
        self.assertAlmostEqual(share(4), base, delta=0.02)

    def test_tourists_follow_newsletter_trend(self):
        g = new_game("6")
        t = next(c for c in g.data["customers"] if c["archetype"] == "Tourist")
        g.state["trends"].append({"theme": "Egypt", "boost": 0.15, "from_day": 4, "to_day": 6, "source": "newsletter", "by": "x"})
        rng = random.Random(1)
        s = sum(g._wants(rng, t, 5)["theme"] == "Egypt" for _ in range(2000)) / 2000
        self.assertGreater(s, 0.5)

    def test_trend_on_floor_raises_arrivals(self):
        a, b = new_game("8"), new_game("8")
        b.state["trends"].append({"theme": "Fantasy", "boost": 0.6, "from_day": 1, "to_day": 1, "source": "newsletter", "by": "x"})
        self.assertGreater(b.run_day()["report"]["guests"]["arrived"], a.run_day()["report"]["guests"]["arrived"])


class TestRotation(unittest.TestCase):
    def test_new_cabinets_default_to_se(self):
        g = new_game()
        self.assertTrue(all(m["facing"] == "se" for m in g.state["machines"]))
        self.assertEqual(g.view()["machines"][0]["facing"], "se")

    def test_rotate_cycles_clockwise_and_marks_unsaved(self):
        g = new_game()
        g.dirty = False
        seen = [g.rotate("M1")["facing"] for _ in range(5)]
        self.assertEqual(seen, ["sw", "nw", "ne", "se", "sw"])
        self.assertTrue(g.dirty)
        self.assertEqual(g.machine("M2")["facing"], "se")      # other cabinets untouched

    def test_explicit_facing_and_bad_facing(self):
        g = new_game()
        for f in engine.FACINGS:
            self.assertEqual(g.rotate("M1", f)["facing"], f)
        g.dirty = False
        for bad in ("north", "SE", "", "up", 3, True, ["se"], {"a": 1}):
            with self.assertRaises(engine.ActionError, msg=repr(bad)):
                g.rotate("M1", bad)
        self.assertFalse(g.dirty)
        self.assertEqual(g.machine("M1")["facing"], "ne")      # a rejected value changes nothing
        with self.assertRaises(engine.ActionError):
            g.rotate("M99")

    def test_buy_with_facing(self):
        g = new_game(opening=False)
        self.assertEqual(g.buy("Static Hour", 1, 1, "nw")["facing"], "nw")
        self.assertEqual(g.buy("Static Hour", 2, 1)["facing"], "se")
        cash = g.state["bankroll"]
        with self.assertRaises(engine.ActionError):
            g.buy("Static Hour", 3, 1, "west")
        self.assertEqual(g.state["bankroll"], cash)             # a bad facing is rejected before any cash moves
        self.assertEqual(len(g.state["machines"]), 2)

    def test_move_with_facing_and_keeps_it_otherwise(self):
        g = new_game(opening=False)
        g.buy("Static Hour", 1, 1, "sw")
        self.assertEqual(g.move("M1", 2, 2)["facing"], "sw")
        self.assertEqual(g.move("M1", 3, 3, "ne")["facing"], "ne")
        with self.assertRaises(engine.ActionError):
            g.move("M1", 4, 4, "sideways")
        m = g.machine("M1")
        self.assertEqual((m["x"], m["y"], m["facing"]), (3, 3, "ne"))
        g.store("M1")
        self.assertEqual(g.move("M1", 4, 4)["facing"], "ne")    # storage keeps the angle

    def test_legacy_machines_without_facing_load_as_se(self):
        g = new_game()
        st = g.state
        for m in st["machines"]:
            del m["facing"]
        g2 = engine.Game(g.data, st)
        self.assertTrue(all(m["facing"] == "se" for m in g2.state["machines"]))
        st["machines"][0]["facing"] = "backwards"
        with self.assertRaises(engine.ActionError):
            engine.Game(g.data, st)

    def test_facing_only_changes_the_aisle(self):
        # Pass 9: facing picks the tile guests stand on (the screen side), so it can change walking and traffic flow, never the sheet math.
        a, b = new_game("55"), new_game("55")
        for m in b.state["machines"]:
            b.rotate(m["uid"], "nw")
        self.assertEqual([tuple(b.reach_info()[m["uid"]]["approach"]) for m in b.state["machines"]],
                         [(m["x"] - 1, m["y"]) for m in b.state["machines"]])
        run(a, 3); run(b, 3)
        for g in (a, b):
            for h in g.state["history"]:
                for r in h["rows"]:
                    self.assertEqual(r["Coin-In"], ctdata.xround(r["Spins"] * r["Avg Bet"]))
                    self.assertEqual(r["Net Win"], r["Coin-In"] - r["Coin-Out"])


class TestMachineKpis(unittest.TestCase):
    def test_fresh_machine_has_no_history(self):
        g = new_game()
        r = g.machine_review("M1")
        self.assertEqual(g.machine("M1")["history"], [])
        self.assertEqual((r["history"], r["latest"], r["previous"], r["yesterday"], r["lifetime"]), ([], None, None, None, None))
        u = r["unit"]
        self.assertEqual((u["uid"], u["game"], u["x"], u["y"], u["facing"]), ("M1", "Wire Garden", 2, 1, "se"))
        self.assertEqual(u["rtp"], g.cat["Wire Garden"]["default_rtp"])
        with self.assertRaises(engine.ActionError):
            g.machine_review("M99")

    def test_each_day_appends_one_line_per_cabinet_on_the_floor(self):
        g = new_game("21")
        run(g, 3)
        for m in g.state["machines"]:
            self.assertEqual([h["day"] for h in m["history"]], [1, 2, 3])
        g.store("M2")
        g.run_day()
        self.assertEqual(len(g.machine("M2")["history"]), 3)    # stored cabinets are not on the floor
        self.assertEqual(len(g.machine("M1")["history"]), 4)

    def test_machine_rows_reconcile_with_the_title_kpi_rows(self):
        g = new_game("22")
        out = g.run_day()
        total = out["report"]["total"]
        reviews = [g.machine_review(m["uid"]) for m in g.state["machines"]]
        self.assertEqual(sum(r["latest"]["Spins"] for r in reviews), total["Spins"])
        self.assertEqual(sum(r["latest"]["Sessions"] for r in reviews), total["Sessions"])
        self.assertEqual(sum(r["latest"]["Players"] for r in reviews), total["Players"])      # one cabinet per title in the opening
        self.assertEqual(sum(r["latest"]["Net Win"] for r in reviews), total["Net Win"])
        self.assertEqual(sum(r["latest"]["Coin-In"] for r in reviews), total["Coin-In"])
        for r in reviews:
            row = next(x for x in out["report"]["rows"] if x["Game"] == r["unit"]["game"])
            for ours, theirs in (("Spins", "Spins"), ("Coin-In", "Coin-In"), ("Coin-Out", "Coin-Out"), ("Net Win", "Net Win"), ("Hold %", "Hold %"), ("Spins/Sess", "Spins/Sess")):
                self.assertEqual(r["latest"][ours], row[theirs], (r["unit"]["game"], ours))

    def test_lifetime_yesterday_and_through(self):
        g = new_game("23")
        run(g, 4)
        r = g.machine_review("M1")
        rows = r["history"]
        self.assertEqual([x["Day"] for x in rows], [1, 2, 3, 4])
        self.assertEqual((r["latest"]["Day"], r["previous"]["Day"]), (4, 3))
        life = r["lifetime"]
        self.assertEqual(life["Days"], 4)
        for k in ("Players", "Sessions", "Spins", "Coin-In", "Coin-Out", "Net Win"):
            self.assertEqual(life[k], sum(x[k] for x in rows), k)
        self.assertEqual(life["Win/Unit/Day"], data_round(life["Net Win"] / 4))
        self.assertAlmostEqual(life["Actual RTP"], life["Coin-Out"] / life["Coin-In"], places=4)
        self.assertAlmostEqual(life["Hold %"] + life["Actual RTP"], 1, places=3)
        # the live-day screen asks for 'through yesterday' while the sim has already run today
        t = g.machine_review("M1", through=2)
        self.assertEqual([x["Day"] for x in t["history"]], [1, 2])
        self.assertEqual((t["yesterday"]["Day"], t["lifetime"]["Days"], t["day"]), (2, 2, 3))
        for bad in (-1, "2", 1.5, True):
            with self.assertRaises(engine.ActionError, msg=repr(bad)):
                g.machine_review("M1", through=bad)

    def test_actual_rtp_tracks_the_target_and_fresh_day_is_clean(self):
        g = new_game("24")
        g.set_rtp("M1", 0.9)
        r = g.run_day(); m = g.machine_review("M1")["latest"]
        self.assertEqual(m["Target RTP"], g.machine("M1")["rtp"])
        self.assertAlmostEqual(m["Actual RTP"], m["Target RTP"], delta=0.002)
        g2 = new_game(opening=False)
        g2.buy("Static Hour", 1, 1)
        g2.run_day()                                            # a cabinet nobody sat at still gets a clean zero line, no division errors
        z = g2.machine_review("M1")
        self.assertEqual(len(z["history"]), 1)
        row = z["latest"]
        if row["Spins"] == 0:
            self.assertEqual((row["Coin-In"], row["Net Win"], row["Hold %"], row["Actual RTP"], row["Spins/Sess"]), (0, 0, 0, 0, 0))

    def test_old_machines_without_history_load_empty(self):
        g = new_game()
        st = g.state
        for m in st["machines"]:
            del m["history"]
        g2 = engine.Game(g.data, st)
        self.assertTrue(all(m["history"] == [] for m in g2.state["machines"]))
        g2.run_day()
        self.assertEqual(len(g2.machine("M1")["history"]), 1)

    def test_last_day_totals_for_the_idle_floor_panel(self):
        g = new_game("25")
        self.assertIsNone(g.view()["last_day"])
        out = g.run_day()
        ld = g.view()["last_day"]
        t = out["report"]["total"]
        self.assertEqual((ld["day"], ld["net_win"], ld["coin_in"], ld["spins"], ld["hold"]), (1, t["Net Win"], t["Coin-In"], t["Spins"], t["Hold %"]))

    def test_history_does_not_change_the_math(self):
        a, b = new_game("26"), new_game("26")
        run(a, 3)
        for m in b.state["machines"]:
            m["history"] = [{"day": 0, "players": 9, "sessions": 9, "spins": 9, "rtp": 0.9}]
        run(b, 3)
        self.assertEqual(a.state["history"], b.state["history"])


def data_round(v):
    from ct.data import xround
    return xround(v)


class TestOperatorActions(unittest.TestCase):
    def test_rtp_clamped_to_csv_range(self):
        g = new_game()
        wg = g.cat["Wire Garden"]
        self.assertEqual(g.set_rtp("M1", 0.50)["rtp"], wg["min_rtp"])
        self.assertEqual(g.set_rtp("M1", 1.20)["rtp"], wg["max_rtp"])
        self.assertEqual(g.set_rtp("M1", 0.9333)["rtp"], 0.9333)
        for m in g.state["machines"]:
            gm = g.cat[m["game"]]
            self.assertEqual(g.set_rtp(m["uid"], 0)["rtp"], gm["min_rtp"])
            self.assertEqual(g.set_rtp(m["uid"], 9)["rtp"], gm["max_rtp"])

    def test_higher_rtp_longer_sessions(self):
        lo, hi = new_game("31"), new_game("31")
        for m in lo.state["machines"]:
            lo.set_rtp(m["uid"], 0)
        for m in hi.state["machines"]:
            hi.set_rtp(m["uid"], 1)
        run(lo, 5); run(hi, 5)
        sps = lambda g: sum(h["total"]["Spins"] for h in g.state["history"]) / sum(h["total"]["Sessions"] for h in g.state["history"])
        self.assertGreater(sps(hi), sps(lo))

    def test_unlock_day_gating(self):
        g = new_game()
        with self.assertRaises(engine.ActionError):
            g.buy("Hot Dog Jackpot", 0, 3)
        self.assertFalse(next(c for c in g.view()["catalog"] if c["game"] == "Hot Dog Jackpot")["unlocked"])
        g.run_day(); g.run_day()
        self.assertEqual(g.state["day"], 3)
        self.assertTrue(next(c for c in g.view()["catalog"] if c["game"] == "Hot Dog Jackpot")["unlocked"])
        m = g.buy("Hot Dog Jackpot", 0, 3)
        self.assertEqual(m["bought_day"], 3)

    def test_tiles_and_cash(self):
        g = new_game()
        for x, y in [(-1, 0), (9, 0), (0, 7), (8, 0), (0, 0), (2, 1)]:
            with self.assertRaises(engine.ActionError):
                g.buy("Static Hour", x, y)
        g.state["bankroll"] = 100
        with self.assertRaises(engine.ActionError):
            g.buy("Static Hour", 1, 5)

    def test_move_store_sell_and_upkeep(self):
        g = new_game()
        g.move("M1", 7, 5)
        self.assertEqual((g.machine("M1")["x"], g.machine("M1")["y"]), (7, 5))
        with self.assertRaises(engine.ActionError):
            g.move("M2", 6, 1)
        g.store("M2")
        self.assertTrue(g.machine("M2")["stored"])
        bank = g.state["bankroll"]
        refund = g.sell("M3")
        self.assertEqual(refund, 2100)
        self.assertEqual(g.state["bankroll"], bank + 2100)
        r = g.run_day()
        self.assertEqual(r["report"]["pnl"]["upkeep"], 60 + 45 + 40 + 65)
        self.assertEqual(r["report"]["pnl"]["sales"], 2100)
        self.assertNotIn("Moon Pawnshop", [x["Game"] for x in r["report"]["rows"]])
        g.move("M2", 1, 5)
        self.assertEqual(g.machine("M2")["placed_day"], 2)

    def test_rtp_rejects_non_numbers(self):
        g = new_game()
        before = g.machine("M1")["rtp"]
        for bad in (None, "inf", "-inf", "nan", "abc", float("nan"), float("inf"), float("-inf"), True, False, [], {}, [0.9]):
            with self.assertRaises(engine.ActionError, msg=repr(bad)):
                g.set_rtp("M1", bad)
        self.assertEqual(g.machine("M1")["rtp"], before)
        self.assertEqual(g.set_rtp("M1", 0.9)["rtp"], 0.9)
        self.assertEqual(g.set_rtp("M1", 1)["rtp"], g.cat["Wire Garden"]["max_rtp"])

    def test_bool_and_non_int_coords_rejected(self):
        g = new_game()
        for x, y in [(True, False), (True, 5), (1, True), (1.0, 5), ("1", 5), (None, 5), (1, None)]:
            with self.assertRaises(engine.ActionError, msg=repr((x, y))):
                g.buy("Static Hour", x, y)
            with self.assertRaises(engine.ActionError):
                g.move("M1", x, y)
        self.assertEqual(len(g.state["machines"]), 6)
        self.assertEqual((g.machine("M1")["x"], g.machine("M1")["y"]), (2, 1))

    def test_decor_tiles_say_blocked_by_decor(self):
        g = new_game()
        for x, y in [(8, 0), (0, 0), (0, 6)]:
            for call in (lambda: g.buy("Static Hour", x, y), lambda: g.move("M1", x, y)):
                with self.assertRaises(engine.ActionError) as c:
                    call()
                self.assertEqual(str(c.exception), "blocked by decor")
        with self.assertRaises(engine.ActionError) as c:
            g.buy("Static Hour", 2, 1)
        self.assertEqual(str(c.exception), "tile is taken")

    def test_dirty_flag(self):
        g = new_game(opening=False)
        self.assertFalse(g.view()["unsaved"])
        g.buy("Static Hour", 1, 1)
        self.assertTrue(g.view()["unsaved"])

    def test_no_spin_for_the_player(self):
        g = new_game()
        self.assertFalse([a for a in dir(g) if not a.startswith("_") and ("spin" in a.lower() or a.lower().startswith("play"))])


if __name__ == "__main__":
    unittest.main()
