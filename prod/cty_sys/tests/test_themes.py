"""UI theme: there is one look, vegas-bakelite. New casinos open in it, it is saved in the casino's YAML,
and older saves or saves holding any other value load as vegas-bakelite."""
import os
from pathlib import Path
import shutil
import unittest

import yaml

from helpers import ROM, MATH, ctdata, engine, new_game, tmpdirs
from ct import storage


class TestThemeEngine(unittest.TestCase):
    def test_new_casino_defaults_to_vegas_bakelite(self):
        g = engine.Game.new(ctdata.load(MATH), "Plain", "1")
        self.assertEqual(g.state["ui_theme"], "vegas-bakelite")
        self.assertEqual(g.view()["ui_theme"], "vegas-bakelite")

    def test_new_casino_with_the_one_theme(self):
        self.assertEqual(engine.THEMES, ("vegas-bakelite",))
        g = engine.Game.new(ctdata.load(MATH), "Themed", "1", ui_theme="vegas-bakelite")
        self.assertEqual(g.view()["ui_theme"], "vegas-bakelite")

    def test_new_casino_rejects_unknown_themes(self):
        for bad in ("art-deco", "neon", "", "VEGAS-BAKELITE", 3, ["vegas-bakelite"], True):
            with self.assertRaises(engine.ActionError, msg=repr(bad)):
                engine.Game.new(ctdata.load(MATH), "Bad", "1", ui_theme=bad)

    def test_theme_choice_does_not_change_the_simulation(self):
        a = new_game("77", "Same Seed")
        b = engine.Game.new(ctdata.load(MATH), "Same Seed", "77", ui_theme="vegas-bakelite")
        for game, x, y in __import__("helpers").OPENING:
            b.buy(game, x, y)
        self.assertEqual(a.run_day()["report"]["pnl"], b.run_day()["report"]["pnl"])


class TestThemeSaves(unittest.TestCase):
    def setUp(self):
        self.tmp = tmpdirs()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_yaml_round_trip(self):
        g = engine.Game.new(ctdata.load(MATH), "Neon Lodge", "5", ui_theme="vegas-bakelite")
        path = storage.save_state(g.state)
        with open(path, encoding="utf-8") as fh:
            self.assertEqual(yaml.safe_load(fh)["ui_theme"], "vegas-bakelite")
        back = engine.Game(g.data, storage.load_state("neon-lodge"))
        self.assertEqual(back.view()["ui_theme"], "vegas-bakelite")

    def test_legacy_save_without_a_theme_loads_as_vegas_bakelite(self):
        g = new_game("9", "Old Lodge")
        del g.state["ui_theme"]
        storage.save_state(g.state)
        with open(storage.save_state(g.state), encoding="utf-8") as fh:
            self.assertNotIn("ui_theme", fh.read())
        self.assertEqual(storage.load_state("old-lodge")["ui_theme"], "vegas-bakelite")
        self.assertEqual(engine.Game(g.data, storage.load_state("old-lodge")).view()["ui_theme"], "vegas-bakelite")
        self.assertEqual({s["slug"]: s["ui_theme"] for s in storage.list_saves()}, {"old-lodge": "vegas-bakelite"})

    def test_save_list_carries_the_theme_badge(self):
        storage.save_state(engine.Game.new(ctdata.load(MATH), "Brass Hall", "1").state)
        storage.save_state(engine.Game.new(ctdata.load(MATH), "Neon Hall", "1", ui_theme="vegas-bakelite").state)
        self.assertEqual({s["slug"]: s["ui_theme"] for s in storage.list_saves()},
                         {"brass-hall": "vegas-bakelite", "neon-hall": "vegas-bakelite"})

    def test_a_hand_edited_bad_theme_falls_back_to_vegas_bakelite(self):
        g = new_game("3", "Typo Hall"); g.state["ui_theme"] = "vegas"
        storage.save_state(g.state)
        self.assertEqual({s["slug"]: s["ui_theme"] for s in storage.list_saves()}, {"typo-hall": "vegas-bakelite"})
        g.state["ui_theme"] = "art-deco"
        storage.save_state(g.state)
        self.assertEqual(storage.load_state("typo-hall")["ui_theme"], "vegas-bakelite")


class TestThemeFiles(unittest.TestCase):
    def test_the_theme_ships_offline_fonts_and_no_cdn(self):
        web = os.path.join(ROM, "web")
        with open(os.path.join(web, "themes.css"), encoding="utf-8") as fh:
            css = fh.read()
        self.assertIn("body.theme-vegas-bakelite", css)
        self.assertNotIn("body.theme-art-deco", css)
        bare = css.replace("xmlns='http://www.w3.org/2000/svg'", "")            # inline SVG namespaces are not requests
        self.assertNotIn("googleapis", css); self.assertNotIn("http://", bare); self.assertNotIn("https://", bare); self.assertNotIn("@import", css)
        import re
        fonts = re.findall(r'url\("?(fonts/[^\")]+)"?\)', css)
        self.assertGreaterEqual(len(fonts), 3)
        for f in fonts:
            self.assertTrue(os.path.isfile(os.path.join(web, f)), f)
        for f in re.findall(r'url\("?(themes/[^\")]+)"?\)', css):
            self.assertTrue(os.path.isfile(os.path.join(web, f)), f)
        with open(os.path.join(web, "index.html"), encoding="utf-8") as fh:
            html = fh.read()
        # index.html loads app.css and landscape.css; neither may pull fonts or styles from the internet
        self.assertIn("app.css", html); self.assertNotIn("googleapis", html)
        for name in ("app.css", "landscape.css"):
            sheet = (Path(web) / name).read_text(encoding="utf-8")
            self.assertNotIn("googleapis", sheet); self.assertNotIn("@import", sheet)
            for f in re.findall(r'url\(["\']?/web/(fonts/[^"\')]+)', sheet):
                self.assertTrue(os.path.isfile(os.path.join(web, f)), f)


if __name__ == "__main__":
    unittest.main()
