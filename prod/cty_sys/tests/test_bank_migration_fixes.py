import copy
import os
import unittest
from unittest import mock

from helpers import ctdata, engine, tmpdirs, write_legacy_save
from ct import storage


class TestBankMigrationFixes(unittest.TestCase):
    def setUp(self):
        tmpdirs()
        self.data = ctdata.load()

    def load(self, games, tier=1, name="Migration"):
        slug = write_legacy_save(name, games, tier=tier)
        return slug, engine.Game(self.data, storage.load_state(slug))

    def assert_all_banked(self, g):
        uids = [u for b in g.state["banks"] for u in b["uids"]]
        self.assertEqual(sorted(uids), sorted(m["uid"] for m in g.state["machines"]))
        occupied = set()
        for b in g.state["banks"]:
            sh = engine.BANK_SHAPES[b["shape"]]
            self.assertLessEqual(len(b["uids"]), sh["seats"])
            games = {g.machine(u)["game"] for u in b["uids"]}
            if len(games) > 1:
                self.assertEqual(b.get("label"), "Mixed bank")
            else:
                self.assertEqual(b["game"], next(iter(games)))
                self.assertFalse(b.get("mixed", False))
            if not b["stored"]:
                spot = engine.BANK_SPOT_BY_ID[b["spot_id"]]
                self.assertIn(b["shape"], spot["shapes"])
                self.assertLessEqual(spot["unlock_tier"], g.state["floor_tier"])
            for u in b["uids"]:
                m = g.machine(u)
                self.assertEqual(m["bank_id"], b["id"])
                self.assertEqual(m["facing"], "sw")
                self.assertEqual(m["stored"], b["stored"])
                if not m["stored"]:
                    self.assertNotIn((m["x"], m["y"]), occupied)
                    occupied.add((m["x"], m["y"]))

    def test_overflow_becomes_placeable_same_game_banks_without_losing_data(self):
        games = (["Static Hour"] * 12 + ["Wire Garden"] * 12 + ["Moon Pawnshop"] * 12
                 + ["Night Market"] * 11 + ["Lost & Found"] * 11)
        slug, g = self.load(games, tier=4)
        g.store("M58")
        g.run_day()
        before = copy.deepcopy(g.state)
        res = g.migrate_to_banks()
        self.assertGreater(res["stored_overflow"], 0)
        self.assert_all_banked(g)
        for key in ("bankroll", "day", "floor_tier", "carpet", "history", "day_ledger"):
            self.assertEqual(g.state[key], before[key], key)
        for old, new in zip(before["machines"], g.state["machines"]):
            for key in ("uid", "game", "rtp", "min_bet", "max_bet", "history", "bought_day"):
                self.assertEqual(new[key], old[key], (old["uid"], key))
        stored = [b for b in g.state["banks"] if b["stored"]]
        self.assertTrue(stored)
        for b in stored:
            self.assertEqual(len({g.machine(u)["game"] for u in b["uids"]}), 1)
            seats = engine.BANK_SHAPES[b["shape"]]["seats"]
            smaller = [s["seats"] for s in engine.BANK_SHAPES.values() if s["seats"] >= len(b["uids"])]
            self.assertEqual(seats, min(smaller))
        once = copy.deepcopy(g.state)
        g.migrate_to_banks()
        self.assertEqual(g.state, once)
        target = stored[0]
        floor = next(b for b in g.state["banks"] if not b["stored"] and target["shape"] in engine.BANK_SPOT_BY_ID[b["spot_id"]]["shapes"])
        spot = floor["spot_id"]
        g.store_bank(floor["id"])
        g.move_bank(target["id"], spot)
        self.assertFalse(target["stored"])
        self.assert_all_banked(g)

    def test_unavoidably_mixed_bank_is_labelled_mixed_and_stored_only_saves_migrate(self):
        _, g = self.load(["Static Hour", "Wire Garden", "Moon Pawnshop", "Night Market", "Lost & Found"])
        g.migrate_to_banks()
        self.assert_all_banked(g)
        floor = next(b for b in g.state["banks"] if not b["stored"])
        self.assertEqual(floor["label"], "Mixed bank")
        stored = next(b for b in g.state["banks"] if b["stored"])
        self.assertEqual((stored["shape"], len(stored["uids"])), ("endcap2", 1))

        _, only = self.load(["Static Hour", "Wire Garden", "Wire Garden"], name="Only Stored")
        for m in list(only.state["machines"]):
            only.store(m["uid"])
        only.migrate_to_banks()
        self.assert_all_banked(only)
        self.assertEqual(len(only.floor_machines()), 0)
        self.assertEqual(sorted(b["game"] for b in only.state["banks"]), ["Static Hour", "Wire Garden"])

    def test_earlier_converted_save_with_loose_units_is_repaired(self):
        _, g = self.load(["Static Hour"] * 5)
        g.migrate_to_banks()
        loose = g.state["banks"].pop()
        for u in loose["uids"]:
            for k in ("bank_id", "spot_id", "bank_shape", "seat_index"):
                g.machine(u).pop(k, None)
            g.machine(u)["facing"] = "nw"
        g.migrate_to_banks()
        self.assert_all_banked(g)

    def test_first_save_backs_up_original_bytes_and_never_overwrites_backup(self):
        slug, g = self.load(["Static Hour", "Wire Garden"], name="Backup Me")
        d = storage.saves_dir()
        path = os.path.join(d, slug + ".yaml")
        backup = os.path.join(d, slug + ".v011-backup.yaml")
        with open(path, "rb") as fh:
            original = b"# original comment" + bytes([13, 10]) + fh.read()
        with open(path, "wb") as fh:
            fh.write(original)
        g = engine.Game(self.data, storage.load_state(slug))
        g.migrate_to_banks()
        self.assertFalse(os.path.exists(backup))          # loading does not write
        storage.save_state(g.state)
        with open(backup, "rb") as fh:
            self.assertEqual(fh.read(), original)
        self.assertIn("banks", storage.load_state(slug))
        g.run_day()
        storage.save_state(g.state)
        with open(backup, "rb") as fh:
            self.assertEqual(fh.read(), original)
        # Restoring an old file and saving again must keep the first backup.
        with open(path, "wb") as fh:
            fh.write(original + b"\n")
        storage.save_state(g.state)
        with open(backup, "rb") as fh:
            self.assertEqual(fh.read(), original)
        self.assertEqual([s["slug"] for s in storage.list_saves()], [slug])

    def test_failed_backup_does_not_overwrite_original(self):
        slug, g = self.load(["Static Hour"], name="Failed Backup")
        path = os.path.join(storage.saves_dir(), slug + ".yaml")
        with open(path, "rb") as fh:
            original = fh.read()
        g.migrate_to_banks()
        with mock.patch.object(storage.tempfile, "mkstemp", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                storage.save_state(g.state)
        with open(path, "rb") as fh:
            self.assertEqual(fh.read(), original)

    def test_new_bank_saves_need_no_backup(self):
        g = engine.Game.new(self.data, "New Banks", seed="1")
        storage.save_state(g.state)
        storage.save_state(g.state)
        self.assertEqual(os.listdir(storage.saves_dir()), ["new-banks.yaml"])
