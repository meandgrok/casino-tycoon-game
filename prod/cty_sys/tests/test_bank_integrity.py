"""Single-cabinet API requests must not split banks, and whole-bank actions are atomic."""
import copy
import unittest
from unittest import mock

import test_server
from helpers import ctdata, engine, tmpdirs
from ct import storage


class TestBankIntegrityAPI(unittest.TestCase):
    setUpClass = classmethod(test_server.TestServer.setUpClass.__func__)
    tearDownClass = classmethod(test_server.TestServer.tearDownClass.__func__)
    get = classmethod(test_server.TestServer.get.__func__)
    post = test_server.TestServer.post

    def state(self):
        return self.get("/api/state")["state"]

    def buy_row(self, name="Integrity Palace"):
        code, j = self.post("/api/new", {"name": name, "seed": "11"})
        self.assertEqual(code, 200)
        code, j = self.post("/api/buy-bank", {"game": "Static Hour", "spot_id": "S1", "shape": "row4"})
        self.assertEqual(code, 200, j)
        self.assertEqual([m["uid"] for m in j["state"]["machines"]], ["M1", "M2", "M3", "M4"])
        return j["state"]["banks"][0]["id"]

    def test_proof_repro_single_sell_and_store_are_refused(self):
        for action in ("/api/store-bank", "/api/sell-bank"):
            with self.subTest(action=action):
                bid = self.buy_row("Integrity " + action.split("/")[-1])
                before = self.state()
                for route, uid in (("/api/sell", "M2"), ("/api/store", "M1")):
                    code, j = self.post(route, {"uid": uid})
                    self.assertEqual(code, 400, j)
                    self.assertIn("belongs to a bank", j["error"])
                    self.assertIn("whole bank", j["error"])
                    self.assertEqual(self.state(), before)
                code, j = self.post(action, {"bank_id": bid})
                self.assertEqual(code, 200, j)
                if action == "/api/store-bank":
                    self.assertTrue(j["state"]["banks"][0]["stored"])
                    self.assertTrue(all(m["stored"] for m in j["state"]["machines"]))
                    for route in ("/api/sell", "/api/store"):
                        expected = self.state()
                        code, refused = self.post(route, {"uid": "M2"})
                        self.assertEqual(code, 400, refused)
                        self.assertEqual(self.state(), expected)
                else:
                    self.assertEqual(j["state"]["banks"], [])
                    self.assertEqual(j["state"]["machines"], [])
                self.assertEqual(self.post("/api/save", {})[0], 200)
                code, loaded = self.post("/api/load", {"slug": before["slug"]})
                self.assertEqual(code, 200, loaded)
                self.assertEqual(loaded["state"]["banks"], self.state()["banks"])

    def test_previously_corrupted_saves_load_and_keep_surviving_machines(self):
        for action in ("store", "sell"):
            with self.subTest(action=action):
                self.buy_row("Corrupted Palace " + action)
                self.assertEqual(self.post("/api/save", {})[0], 200)
                slug = self.state()["slug"]
                state = storage.load_state(slug)
                g = engine.Game(ctdata.load(), state)
                bid = g.state["banks"][0]["id"]
                # Recreate the old broken behavior directly in the save data.
                g.sell("M2")
                if action == "sell":
                    # The old sell-bank removed M1 before failing on M2.
                    g.sell("M1")
                # An empty bank whose machines were all sold must also disappear.
                g.state["banks"].append(dict(g.state["banks"][0], id="B99", uids=["M99"], spot_id=None, stored=True))
                storage.save_state(g.state)
                survivors = copy.deepcopy(g.state["machines"])
                cash = g.state["bankroll"]
                code, j = self.post("/api/load", {"slug": slug})
                self.assertEqual(code, 200, j)
                self.assertEqual(len(j["state"]["banks"]), 1)
                self.assertEqual(j["state"]["banks"][0]["uids"], [m["uid"] for m in survivors])
                self.assertEqual(j["state"]["bankroll"], cash)
                self.assertEqual(self.post("/api/store-bank", {"bank_id": bid})[0], 200)
                self.assertEqual(self.post("/api/move-bank", {"bank_id": bid, "spot_id": "S1"})[0], 200)
                self.assertEqual(self.post("/api/save", {})[0], 200)
                code, j = self.post("/api/load", {"slug": slug})
                self.assertEqual(code, 200, j)
                code, j = self.post("/api/sell-bank", {"bank_id": bid})
                self.assertEqual(code, 200, j)
                self.assertEqual(j["state"]["machines"], [])


class TestBankAtomicity(unittest.TestCase):
    def setUp(self):
        tmpdirs()
        self.g = engine.Game.new(ctdata.load(), "Atomic Palace", "11")
        self.g.buy_bank("Static Hour", "S1", "row4")
        self.bid = self.g.state["banks"][0]["id"]
        self.g.dirty = False

    def test_missing_machine_changes_nothing(self):
        self.g.sell("M2")
        before = copy.deepcopy(self.g.state)
        self.g.dirty = False
        for action in (self.g.store_bank, self.g.sell_bank):
            with self.subTest(action=action.__name__):
                with self.assertRaisesRegex(engine.ActionError, "no machine M2"):
                    action(self.bid)
                self.assertEqual(self.g.state, before)
                self.assertFalse(self.g.dirty)

    def test_sale_rolls_back_if_a_later_ledger_write_fails(self):
        before = copy.deepcopy(self.g.state)
        original = self.g.ledger

        def fail_second(kind, game, amount, uid):
            if uid == "M2":
                raise RuntimeError("ledger failure")
            return original(kind, game, amount, uid)

        with mock.patch.object(self.g, "ledger", side_effect=fail_second):
            with self.assertRaisesRegex(RuntimeError, "ledger failure"):
                self.g.sell_bank(self.bid)
        self.assertEqual(self.g.state, before)
        self.assertFalse(self.g.dirty)

    def test_duplicate_machine_is_not_sold_twice(self):
        self.g.state["banks"][0]["uids"].append("M1")
        before = copy.deepcopy(self.g.state)
        with self.assertRaises(engine.ActionError):
            self.g.sell_bank(self.bid)
        self.assertEqual(self.g.state, before)
