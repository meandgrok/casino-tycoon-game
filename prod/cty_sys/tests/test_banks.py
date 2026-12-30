import unittest
from ct import data as ct_data, engine


class TestBanksAndMigration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = ct_data.load()

    def test_buy_move_store_sell_bank(self):
        g = engine.Game.new(self.data, "Velvet Moon", seed="42", difficulty="medium")
        start_cash = g.state["bankroll"]
        # Tier 1 has S1 unlocked, S2 & S3 locked
        spots = {s["id"]: s for s in g.bank_spots_view()}
        self.assertFalse(spots["S1"]["locked"])
        self.assertTrue(spots["S2"]["locked"])
        self.assertTrue(spots["S3"]["locked"])
        # Buying on locked spot fails
        with self.assertRaises(engine.ActionError):
            g.buy_bank("Static Hour", "S2", "endcap2")
        # Buy row4 of Static Hour ($4200 * 4 = $16800)
        b = g.buy_bank("Static Hour", "S1", "row4")
        self.assertEqual(len(b["uids"]), 4)
        self.assertEqual(g.state["bankroll"], start_cash - 4 * 4200)
        # Every seat faces front ("sw" => approach tile is (x, y+1))
        for uid in b["uids"]:
            m = g.machine(uid)
            self.assertEqual(m["facing"], "sw")
            self.assertEqual(m["trope"], "fruit")
        # Run a day — all 4 seats reachable & generate normal KPIs
        out = g.run_day()
        self.assertEqual(out["report"]["total"]["Units"], 4)
        # Config whole bank at once
        g.set_bank_config(b["id"], rtp=0.95, preset="mid", trope="dragon")
        for uid in b["uids"]:
            m = g.machine(uid)
            self.assertAlmostEqual(m["rtp"], 0.95)
            self.assertEqual(m["trope"], "dragon")
        # Store and sell bank
        g.store_bank(b["id"])
        self.assertTrue(all(g.machine(uid)["stored"] for uid in b["uids"]))
        refund = g.sell_bank(b["id"])
        self.assertEqual(refund, int(4 * 4200 * 0.5))
        self.assertEqual(len(g.state["banks"]), 0)

    def test_all_six_bank_shapes_on_mega_floor(self):
        g = engine.Game.new(self.data, "Mega Glam", seed="77", difficulty="easy")
        g.state["bankroll"] = 500000
        g.state["day"] = 10
        g.expand_floor(2)
        g.expand_floor(3)
        g.expand_floor(4)
        g.buy_bank("Static Hour", "S1", "row4")
        g.buy_bank("Hot Dog Jackpot", "S2", "endcap2")
        g.buy_bank("Moon Pawnshop", "S3", "carousel3")
        g.buy_bank("Night Market", "S5", "row6")
        g.buy_bank("Dolphin Reef", "S6", "prog4")
        g.buy_bank("Lost & Found", "S7", "double10")
        self.assertEqual(len(g.floor_machines()), 4 + 2 + 3 + 6 + 4 + 10)
        reach = g.reach_info()
        self.assertTrue(all(r["reachable"] for r in reach.values()), [k for k, v in reach.items() if not v["reachable"]])
        out = g.run_day()
        self.assertGreater(out["report"]["total"]["Spins"], 0)

    def test_migrate_legacy_v011_save(self):
        g = engine.Game.new(self.data, "Old Save", seed="99", difficulty="medium")
        # Simulate v0.1.1 free-placed machines (including rotated backs like nw/ne!)
        g.buy("Static Hour", 1, 1, "nw")
        g.buy("Static Hour", 2, 2, "ne")
        g.buy("Moon Pawnshop", 3, 3, "se")
        g.buy("Night Market", 4, 4, "sw")
        g.buy("Lost & Found", 5, 5, "nw")
        g.run_day()
        # Strip banks field like a v0.1.1 save
        g.state.pop("banks", None)
        res = g.migrate_to_banks()
        self.assertEqual(res["banks_created"], 2)  # one floor bank on S1 and one stored overflow bank
        self.assertEqual(res["migrated"], 4)
        self.assertEqual(res["stored_overflow"], 1)  # 5th machine safely stored
        # All migrated machines face front and keep their Day 1 history
        for m in g.floor_machines():
            self.assertEqual(m["facing"], "sw")
            self.assertEqual(len(m["history"]), 1)


if __name__ == "__main__":
    unittest.main()
