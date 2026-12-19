"""BY PLAYER stats (five guest types) in review(day) and machine_review: reconciliation, YAML round-trip, legacy saves."""
import unittest

from helpers import new_game, tmpdirs, engine  # first: ct falls back to the bundled PyYAML
import yaml
from ct import storage

TYPES = ["Grandma", "Tourist", "Influencer", "High Roller", "Whale"]


def money_ok(tc, rows, total_row):
    """The five lines add up exactly to the Total line, which is how the report ties to the day / cabinet totals."""
    for k in ("Players", "Sessions", "Spins", "Coin-In", "Coin-Out", "Net Win"):
        tc.assertEqual(sum(r[k] for r in rows[:5]), rows[5][k], k)
    for k in ("Sessions", "Spins", "Coin-In", "Coin-Out", "Net Win"):
        tc.assertEqual(rows[5][k], total_row[k], k)


class TestByPlayer(unittest.TestCase):
    def setUp(self):
        self.tmp = tmpdirs()
        self.g = new_game("1983", "By Player")
        for _ in range(4):
            self.g.run_day()

    def test_allocate_adds_exactly(self):
        for total, exact in [(10, [3.3, 3.3, 3.4]), (7, [2.5, 2.5, 2.5]), (5, [0.2, 0.2, 0.2]), (3, [2.9, 2.9, 2.9]), (0, [0, 0, 0]), (9, [4.4, 4.4, 4.4])]:
            parts = engine.allocate(total, exact)
            self.assertEqual(sum(parts), total, (total, exact, parts))
            self.assertTrue(all(p >= 0 for p in parts))

    def test_review_has_all_five_types_and_reconciles_with_the_day(self):
        for day in range(1, 5):
            r = self.g.review(day)
            bp = r["by_player"]
            self.assertEqual(bp["types"], TYPES)
            self.assertEqual([x["Archetype"] for x in bp["latest"]], TYPES + ["Total"])
            money_ok(self, bp["latest"], r["total"])
            self.assertEqual(bp["latest"][5]["Guests"], r["guests"]["arrived"])     # every guest who arrived has a type
            self.assertEqual(bp["latest"][5]["Players"], r["guests"]["played"])     # distinct guests who sat down
            if day > 1:
                self.assertEqual(bp["previous"], self.g.review(day - 1)["by_player"]["latest"])
            else:
                self.assertIsNone(bp["previous"])

    def test_lifetime_is_the_sum_of_the_days(self):
        bp = self.g.review(4)["by_player"]
        for k in ("Guests", "Players", "Sessions", "Spins", "Coin-In", "Coin-Out", "Net Win"):
            self.assertEqual(bp["lifetime"][5][k], sum(self.g.review(d)["by_player"]["latest"][5][k] for d in range(1, 5)), k)
        self.assertEqual(bp["lifetime_days"], 4)
        self.assertEqual(bp["lifetime"][5]["Coin-In"], sum(self.g.review(d)["total"]["Coin-In"] for d in range(1, 5)))

    def test_machine_review_splits_each_cabinet_by_type_and_reconciles(self):
        for m in self.g.state["machines"]:
            mr = self.g.machine_review(m["uid"])
            bp = mr["by_player"]
            self.assertEqual(bp["types"], TYPES)
            for h in mr["history"]:
                rows = bp["days"][str(h["Day"])]
                self.assertEqual([x["Archetype"] for x in rows], TYPES + ["Total"])
                money_ok(self, rows, h)
                self.assertEqual(rows[5]["Players"], sum(x["Players"] for x in rows[:5]))
                for x in rows:                       # Pass 9: each type's own average bet (its real wagers), inside the cabinet's range
                    if x["Spins"]:
                        self.assertAlmostEqual(x["Avg Bet"], x["Coin-In"] / x["Spins"], delta=0.0051)    # the real average wager, to the cent
            life = bp["lifetime"]
            self.assertEqual(life[5]["Coin-In"], mr["lifetime"]["Coin-In"])
            self.assertEqual(life[5]["Net Win"], mr["lifetime"]["Net Win"])
            self.assertEqual(life[5]["Sessions"], mr["lifetime"]["Sessions"])

    def test_machine_review_through_a_day_only_counts_up_to_it(self):
        mr = self.g.machine_review("M1", 2)
        self.assertEqual(sorted(int(d) for d in mr["by_player"]["days"]), [1, 2])
        self.assertEqual(mr["by_player"]["lifetime"][5]["Sessions"], mr["lifetime"]["Sessions"])

    def test_yaml_round_trip_keeps_by_player_and_is_plain_data(self):
        path = storage.save_state(self.g.state)
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("by_player:", text)
        self.assertEqual(yaml.safe_load(text), self.g.state)
        back = engine.Game(self.g.data, storage.load_state("by-player"))
        self.assertEqual(back.review(4)["by_player"], self.g.review(4)["by_player"])
        self.assertEqual(back.machine_review("M1")["by_player"], self.g.machine_review("M1")["by_player"])
        back.run_day()                                             # keeps growing after a reload
        self.assertEqual(len(back.state["history"][-1]["by_player"]), 5)

    def test_legacy_saves_without_player_stats_load_clean(self):
        for h in self.g.state["history"]:
            del h["by_player"]
        for m in self.g.state["machines"]:
            for h in m["history"]:
                del h["by_player"]
        storage.save_state(self.g.state)
        back = engine.Game(self.g.data, storage.load_state("by-player"))
        bp = back.review(3)["by_player"]
        self.assertIsNone(bp["latest"]); self.assertIsNone(bp["previous"]); self.assertIsNone(bp["lifetime"]); self.assertEqual(bp["lifetime_days"], 0)
        mr = back.machine_review("M1")
        self.assertTrue(all(v is None for v in mr["by_player"]["days"].values()))
        self.assertIsNone(mr["by_player"]["lifetime"])
        back.run_day()                                             # a new day on an old save has data for that day only
        self.assertEqual(back.review(5)["by_player"]["lifetime_days"], 1)
        money_ok(self, back.review(5)["by_player"]["latest"], back.review(5)["total"])


if __name__ == "__main__":
    unittest.main()
