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


def write_legacy_save(name, games, seed="4", tier=1):
    """Write a v0.1.1-format save with free-placed machines and return its slug."""
    from ct import storage
    import yaml
    g = engine.Game.new(ctdata.load(MATH), name, seed)
    g.state["floor_tier"] = tier
    g.state["bankroll"] = 1000000
    cols, rows, _, _ = g.layout()
    free = [(x, y) for y in range(rows) for x in range(cols)]
    it = iter(free)
    for i, game in enumerate(games):
        while True:
            x, y = next(it)
            try:
                g.buy(game, x, y, ("se", "nw", "ne", "sw")[i % 4])
                break
            except engine.ActionError as err:
                if str(err) not in ("blocked by decor", "tile is taken"):
                    raise
    g.state.pop("banks", None)
    g.state.pop("next_bank_id", None)
    os.makedirs(storage.saves_dir(), exist_ok=True)
    with open(os.path.join(storage.saves_dir(), g.state["slug"] + ".yaml"), "w", encoding="utf-8") as fh:
        yaml.safe_dump(g.state, fh, sort_keys=False, allow_unicode=True)
    return g.state["slug"]
