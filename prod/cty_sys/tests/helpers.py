import os
import sys
import tempfile

ROM = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROM)
from ct import paths as _paths  # noqa: E402

MATH = _paths.math_dir(ROM)   # CT_MATH_DIR, else the ../math folder shipped next to this game folder

from ct import data as ctdata, engine, paths  # noqa: E402

PIECES = paths.pieces_dir(ROM)   # the packaged ../v1/pieces next to this game folder (or CT_PIECES_DIR)

OPENING = [("Wire Garden", 2, 1), ("Moon Pawnshop", 4, 1), ("Static Hour", 6, 1),
           ("Night Market", 2, 3), ("Lost & Found", 4, 3), ("Dust Archive", 6, 3)]


def new_game(seed="1983", name="Test Casino", opening=True):
    g = engine.Game.new(ctdata.load(MATH), name, seed)
    if opening:
        for game, x, y in OPENING:
            g.buy(game, x, y)
    return g


def tmpdirs():
    t = tempfile.mkdtemp(prefix="ct-test-")
    os.environ["CT_SAVES_DIR"] = os.path.join(t, "saves")
    os.environ["CT_EXPORTS_DIR"] = os.path.join(t, "exports")
    os.environ["CT_ART_DIR"] = os.path.join(t, "custom-art")
    return t
