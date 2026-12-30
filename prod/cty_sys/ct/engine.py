"""Casino Tycoon — Operator Demo v1 simulation engine.

The player is strictly the casino operator: they buy, place, move, store and sell
cabinets and set RTP. Guests are simulated; nobody ever spins as the player.
Every day is driven by Random(f"{seed}|day{n}") so runs are reproducible.
"""
import copy
import math
import os
import random
import re
from collections import deque
from decimal import Decimal

import yaml

from .data import xround, VOLS
from . import kit as ctkit

START_BANKROLL = 48200
DIFFICULTIES = {"easy": 75000, "medium": 48200, "hard": 25000}
DEFAULT_DIFFICULTY = "medium"
COLS, ROWS = 9, 7
BLOCKED = {(8, 0): "cashier", (0, 0): "palm", (0, 6): "palm"}
ENTRANCE = (4, 7)            # just off the front edge of the floor
DAY_TICKS = 600              # 10 open hours, 1 tick = 1 minute
LAST_ARRIVAL = 540
SPINS_PER_TICK = 8
CHECK_TICKS = 6
SELL_REFUND = 0.5
VOL_MULT = {"Low": 1.0, "Med": 1.6, "Med-High": 2.2, "High": 3.0}
RIVALS = [("The Gilded Gull", 1500), ("Lucky Lantern", 1150), ("Copper Crown", 900)]
NEWSLETTER_EVERY = 3
VERDICTS = ["HIT", "STEADY", "WATCH", "DOG", "NEW"]
PLAYER_TYPES = ("Grandma", "Tourist", "Influencer", "High Roller", "Whale")   # BY PLAYER rows, always all five, in this order

# ---------------------------------------------------------------- Pass 9: floor tiers, carpets, bets, wallets, aisles
FLOOR_TIERS = (
    {"tier": 1, "name": "Starter Floor", "cols": 9, "rows": 7, "cost": 0, "unlock_day": 1},
    {"tier": 2, "name": "East Wing", "cols": 11, "rows": 8, "cost": 20000, "unlock_day": 2},
    {"tier": 3, "name": "Grand Hall", "cols": 13, "rows": 9, "cost": 45000, "unlock_day": 4},
    {"tier": 4, "name": "Mega Floor", "cols": 15, "rows": 10, "cost": 90000, "unlock_day": 7},
)
CARPETS = (
    {"id": "classic-burgundy", "name": "Classic Burgundy", "tier": 1, "cost": 0},
    {"id": "royal-emerald", "name": "Royal Emerald", "tier": 2, "cost": 3500},
    {"id": "midnight-sapphire", "name": "Midnight Sapphire", "tier": 3, "cost": 7500},
    {"id": "velvet-gold-deco", "name": "Velvet Gold Deco", "tier": 4, "cost": 12500},
    {"id": "neon-miami-teal", "name": "Neon Miami Teal", "tier": 5, "cost": 20000},
)
DEFAULT_CARPET = "classic-burgundy"

# ---------------------------------------------------------------- Three-Quarter Look: fixed bank spots & 6 trope cabinets
TROPES = ("fruit", "wheel", "buffalo", "dragon", "pharaoh", "progressive")
TROPE_BY_GAME = {
    "Static Hour": "fruit",
    "Hot Dog Jackpot": "wheel",
    "Dolphin Reef": "buffalo",
    "Wire Garden": "buffalo",
    "Night Market": "dragon",
    "Lost & Found": "pharaoh",
    "Dust Archive": "pharaoh",
    "Moon Pawnshop": "progressive",
}
BANK_SHAPES = {
    "row4": {"id": "row4", "name": "Straight Row of 4", "seats": 4, "w": 4, "h": 1,
             "offsets": [[0, 0], [1, 0], [2, 0], [3, 0]], "shared_ticker": False, "marquee_back": False,
             "desc": "4 front-facing cabinets in one sleek row"},
    "endcap2": {"id": "endcap2", "name": "End-Cap Pair", "seats": 2, "w": 2, "h": 1,
                "offsets": [[0, 0], [1, 0]], "shared_ticker": False, "marquee_back": False,
                "desc": "2 front-facing cabinets with side stools"},
    "prog4": {"id": "prog4", "name": "Progressive Bank", "seats": 4, "w": 4, "h": 1,
              "offsets": [[0, 0], [1, 0], [2, 0], [3, 0]], "shared_ticker": True, "marquee_back": False,
              "desc": "4 front-facing cabinets under one shared jackpot ticker"},
    "carousel3": {"id": "carousel3", "name": "Jackpot Carousel", "seats": 3, "w": 3, "h": 1,
                  "offsets": [[0, 0], [1, 0], [2, 0]], "shared_ticker": False, "marquee_back": True,
                  "desc": "3 front-facing seats backed by a gold-star jackpot marquee"},
    "row6": {"id": "row6", "name": "Straight Row of 6", "seats": 6, "w": 6, "h": 1,
             "offsets": [[0, 0], [1, 0], [2, 0], [3, 0], [4, 0], [5, 0]], "shared_ticker": False, "marquee_back": False,
             "desc": "6 front-facing cabinets along the grand aisle"},
    "double10": {"id": "double10", "name": "Twin Forward Rows", "seats": 10, "w": 5, "h": 3,
                 "offsets": [[0, 0], [1, 0], [2, 0], [3, 0], [4, 0], [0, 2], [1, 2], [2, 2], [3, 2], [4, 2]],
                 "shared_ticker": False, "marquee_back": False,
                 "desc": "Two forward-facing rows of 5 with a walking aisle between them"},
}
BANK_SPOTS = (
    {"id": "S1", "name": "Main Row", "x": 2, "y": 1, "w": 4, "h": 1, "unlock_tier": 1,
     "shapes": ["row4", "prog4", "carousel3", "endcap2"], "default_shape": "row4"},
    {"id": "S2", "name": "West End-Cap", "x": 1, "y": 4, "w": 2, "h": 1, "unlock_tier": 2,
     "shapes": ["endcap2"], "default_shape": "endcap2"},
    {"id": "S3", "name": "Center Carousel", "x": 5, "y": 4, "w": 3, "h": 1, "unlock_tier": 2,
     "shapes": ["carousel3", "endcap2"], "default_shape": "carousel3"},
    {"id": "S4", "name": "East End-Cap", "x": 7, "y": 1, "w": 2, "h": 1, "unlock_tier": 2,
     "shapes": ["endcap2"], "default_shape": "endcap2"},
    {"id": "S5", "name": "Grand Row", "x": 1, "y": 6, "w": 6, "h": 1, "unlock_tier": 3,
     "shapes": ["row6", "row4", "prog4", "carousel3", "endcap2"], "default_shape": "row6"},
    {"id": "S6", "name": "East Progressive", "x": 9, "y": 4, "w": 4, "h": 1, "unlock_tier": 3,
     "shapes": ["prog4", "row4", "carousel3", "endcap2"], "default_shape": "prog4"},
    {"id": "S7", "name": "Twin Rows Hall", "x": 8, "y": 6, "w": 5, "h": 3, "unlock_tier": 4,
     "shapes": ["double10", "row4", "prog4", "carousel3", "endcap2"], "default_shape": "double10"},
    {"id": "S8", "name": "VIP Row", "x": 10, "y": 1, "w": 4, "h": 1, "unlock_tier": 4,
     "shapes": ["prog4", "row4", "carousel3", "endcap2"], "default_shape": "prog4"},
)
BANK_SPOT_BY_ID = {s["id"]: s for s in BANK_SPOTS}

BET_PRESETS = (
    {"id": "penny", "name": "Penny", "min_bet": 0.25, "max_bet": 2.0},
    {"id": "standard", "name": "Standard", "min_bet": 1.0, "max_bet": 5.0},
    {"id": "mid", "name": "Mid", "min_bet": 2.0, "max_bet": 15.0},
    {"id": "high", "name": "High Limit", "min_bet": 5.0, "max_bet": 50.0},
    {"id": "vip", "name": "VIP", "min_bet": 25.0, "max_bet": 100.0},
)
BET_STEPS = (0.25, 0.5, 1.0, 2.0, 3.0, 5.0, 10.0, 15.0, 25.0, 50.0, 100.0, 200.0, 500.0)
MIN_BET, MAX_BET = 0.25, 500.0
MAX_VISITS = 4                     # sessions a guest has the energy for in one visit (a Whale's big win can add a round)
LEAVE_REASONS = ("satisfied", "no_more_fit", "broke", "tired", "closing")
FRONT = {"se": (1, 0), "sw": (0, 1), "nw": (-1, 0), "ne": (0, -1)}   # a cabinet's screen side: guests stand on this tile
STEPS4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
WALK_TICKS_PER_TILE = 0.5           # aisle walking time beyond the first two tiles
RIVAL_INFO = {
    "The Gilded Gull": {"tagline": "Old-money waterfront palace", "high_limit": 0.45, "tier": 2, "units": 10},
    "Lucky Lantern": {"tagline": "Neon night-market hall packed with tourists", "high_limit": 0.2, "tier": 1, "units": 8},
    "Copper Crown": {"tagline": "Scrappy downtown upstart with penny rows", "high_limit": 0.08, "tier": 1, "units": 6},
}
WALLETS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wallets.yaml")


def load_wallets(path=WALLETS_FILE):
    """ct/wallets.yaml: per guest type, bankroll [low, high] and comfortable bet per spin [low, high], in dollars."""
    with open(path, encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}
    out = {}
    for t in PLAYER_TYPES:
        w = raw.get(t)
        if not isinstance(w, dict):
            raise ValueError(f"wallets.yaml: missing {t}")
        for k in ("bankroll", "bet"):
            v = w.get(k)
            if not (isinstance(v, list) and len(v) == 2 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v) and 0 < v[0] <= v[1]):
                raise ValueError(f"wallets.yaml: {t} {k} must be [low, high]")
        out[t] = {"bankroll": [float(w["bankroll"][0]), float(w["bankroll"][1])], "bet": [float(w["bet"][0]), float(w["bet"][1])]}
    return out


WALLETS = load_wallets()


def floor_layout(tier):
    """(cols, rows, blocked {(x, y): kind}, entrance) of a floor tier. The cashier cage sits on the right corner (last column, row 1),
    the palms on the two left corners, the door just off the front edge in the middle."""
    t = FLOOR_TIERS[tier - 1]
    c, r = t["cols"], t["rows"]
    return c, r, {(c - 1, 0): "cashier", (0, 0): "palm", (0, r - 1): "palm"}, (c // 2, r)


def check_tier(v):
    if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= len(FLOOR_TIERS):
        raise ActionError("floor_tier must be 1 to %d" % len(FLOOR_TIERS))
    return v


def default_bets(avg_bet):
    """A title's default bet range from its sheet Avg Bet (older saves without min_bet / max_bet load with this)."""
    p = BET_PRESETS[0] if avg_bet <= 0.8 else BET_PRESETS[1] if avg_bet <= 2.0 else BET_PRESETS[2] if avg_bet <= 4.0 else BET_PRESETS[3]
    return p["min_bet"], p["max_bet"]


def bet_preset_of(mn, mx):
    return next((p["id"] for p in BET_PRESETS if p["min_bet"] == mn and p["max_bet"] == mx), None)


def check_bet(v, name):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ActionError(f"{name} must be a number")
    v = xround(float(v), 2)
    if not MIN_BET <= v <= MAX_BET:
        raise ActionError(f"{name} must be between $0.25 and $500")
    return v


def to_cents(v):
    return int(xround(Decimal(str(v)) * 100))


def avg_cents(total, spins):
    """Average bet in whole cents, ROUND half up, in integer arithmetic (the browser does the same)."""
    return (2 * total + spins) // (2 * spins) if spins else 0


def money_in(spins, avg_bet):
    """=ROUND(Spins*Avg Bet,0), exact (decimal, not float)."""
    return xround(Decimal(str(avg_bet)) * spins)


def money_out(coin_in, rtp):
    """=ROUND(Coin-In*RTP,0), exact."""
    return xround(Decimal(int(coin_in)) * Decimal(str(rtp)))


class ActionError(ValueError):
    pass


def kpi_row(game, vol, units, players, sessions, spins, avg_bet, rtp):
    """One casino-tycoon-kpis.csv row; formulas copied from the sheet (ROUND = half away from zero)."""
    coin_in = money_in(spins, avg_bet)                     # =ROUND(F*H,0)
    coin_out = money_out(coin_in, rtp)                     # =ROUND(I*M,0)
    net = coin_in - coin_out                               # =I-J
    return {
        "Game": game, "Vol": vol, "Units": units, "Players": players, "Sessions": sessions, "Spins": spins,
        "Spins/Sess": xround(spins / sessions, 1) if sessions else 0,   # =ROUND(F/E,1)
        "Avg Bet": avg_bet, "Coin-In": coin_in, "Coin-Out": coin_out, "Net Win": net,
        "Hold %": xround(net / coin_in, 4) if coin_in else 0,          # =ROUND(K/I,4)
        "RTP": rtp,
        "Win/Unit/Day": xround(net / units) if units else 0,            # =ROUND(K/C,0)
    }


def kpi_total(rows):
    """Total row exactly as the sheet: SUMs, weighted Hold %, AVERAGEs for Spins/Sess, Avg Bet, RTP, Win/Unit/Day."""
    n = len(rows)
    S = lambda k: sum(r[k] for r in rows)
    A = lambda k, p: xround(S(k) / n, p) if n else 0
    ci = S("Coin-In") if n else 0
    return {"Game": "Total", "Vol": "", "Units": S("Units"), "Players": S("Players"), "Sessions": S("Sessions"),
            "Spins": S("Spins"), "Spins/Sess": A("Spins/Sess", 1), "Avg Bet": A("Avg Bet", 2),
            "Coin-In": ci, "Coin-Out": S("Coin-Out"), "Net Win": S("Net Win"),
            "Hold %": xround(S("Net Win") / ci, 4) if ci else 0,
            "RTP": A("RTP", 4), "Win/Unit/Day": A("Win/Unit/Day", 0)}


def allocate(total, exact):
    """Split the whole number `total` over the exact (float) shares so the parts add to it exactly: round each share, then move the
    leftover dollars one at a time (largest fractional part first when adding, smallest first when taking back; ties by position)."""
    parts = [int(math.floor(x + 1e-9)) for x in exact]
    frac = [x - p for x, p in zip(exact, parts)]
    delta = int(total) - sum(parts)
    order = sorted(range(len(parts)), key=lambda i: (-frac[i], i))
    if any(x > 0 for x in exact):                 # Pass 9: leftover dollars only go to shares that exist (no money on a type nobody was)
        order = [i for i in order if exact[i] > 0]
    i = 0
    while delta > 0:
        parts[order[i % len(order)]] += 1; delta -= 1; i += 1
    back = [k for k in reversed(order)]
    i = 0
    while delta < 0 and any(p > 0 for p in parts):
        k = back[i % len(back)]
        if parts[k] > 0:
            parts[k] -= 1; delta += 1
        i += 1
    return parts


def player_row(label, guests, players, sessions, spins, ci, co, avg_bet=None):
    """One BY PLAYER line from whole-number sums, with the same sheet formulas as kpi_row (ROUND half away from zero)."""
    net = ci - co
    return {"Archetype": label, "Guests": guests, "Players": players, "Sessions": sessions, "Spins": spins,
            "Spins/Sess": xround(spins / sessions, 1) if sessions else 0,
            "Avg Bet": avg_bet if avg_bet is not None else (xround(ci / spins, 2) if spins else 0),
            "Coin-In": ci, "Coin-Out": co, "Net Win": net, "Hold %": xround(net / ci, 4) if ci else 0}


def player_total(rows, avg_bet=None):
    S = lambda k: sum((r[k] or 0) for r in rows)
    g = None if any(r["Guests"] is None for r in rows) else S("Guests")
    return player_row("Total", g, S("Players"), S("Sessions"), S("Spins"), S("Coin-In"), S("Coin-Out"), avg_bet)


def player_sum(day_rows):
    """Add several days' five-row lists (None = a day with no player data) into one five-row list plus Total, or None."""
    days = [r for r in day_rows if r]
    if not days:
        return None
    out = []
    for i, t in enumerate(PLAYER_TYPES):
        pick = [d[i] for d in days]
        has_g = all(x["Guests"] is not None for x in pick)
        out.append(player_row(t, sum(x["Guests"] for x in pick) if has_g else None, sum(x["Players"] for x in pick), sum(x["Sessions"] for x in pick),
                              sum(x["Spins"] for x in pick), sum(x["Coin-In"] for x in pick), sum(x["Coin-Out"] for x in pick)))
    return out


def slugify(name):
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s or "casino"


COORD_COLS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def coord(x, y):
    """Chess-style floor coordinate: column letter from x (A = 0), row number from y (1 = 0). None off the floor / in storage."""
    if x is None or y is None or isinstance(x, bool) or isinstance(y, bool) or not 0 <= x < len(COORD_COLS) or y < 0:
        return None
    return f"{COORD_COLS[x]}{y + 1}"


FACINGS = ("se", "sw", "nw", "ne")     # cabinet screen-face directions, in rotate order
DEFAULT_FACING = "se"


def check_facing(facing):
    """Validate a facing value (exact lowercase string); returns it."""
    if not isinstance(facing, str) or facing not in FACINGS:
        raise ActionError("facing must be one of " + ", ".join(FACINGS))
    return facing


# Casino UI theme (the whole operator UI skin), saved per casino. There is one look, Vegas Bakelite: a save with no look, or any other value, opens in it.
THEMES = ("vegas-bakelite",)
DEFAULT_THEME = "vegas-bakelite"


def check_theme(theme):
    if not isinstance(theme, str) or theme not in THEMES:
        raise ActionError("ui_theme must be one of " + ", ".join(THEMES))
    return theme


# Modular (Upright v1) cabinet look. None = the game's default from the kit (body tint, LED tint, painted inserts).
LOOK_KEYS = ("body_color", "led_color", "topper_art", "belly_art")
ART_SLOTS = ("topper", "belly")
ART_REF = re.compile(r"[0-9a-f]{20}\.(png|jpg|webp)")


def is_modular(game):
    return game in ctkit.MODULAR_GAMES


def check_hex(v, name):
    """None (game default) or an exact #rrggbb colour; returns it lower-cased."""
    if v is None:
        return None
    if not isinstance(v, str) or not ctkit.HEX.fullmatch(v):
        raise ActionError(f"{name} must be a #rrggbb colour")
    return v.lower()


def check_art_ref(v, name):
    if v is None:
        return None
    if not isinstance(v, str) or not ART_REF.fullmatch(v):
        raise ActionError(f"{name} is not an uploaded art file")
    return v


class Game:
    def __init__(self, data, state):
        self.data = data
        self.state = state
        state["ui_theme"] = state["ui_theme"] if state.get("ui_theme") in THEMES else DEFAULT_THEME
        self.cat = {g["game"]: g for g in data["catalog"]}
        state["floor_tier"] = check_tier(state.get("floor_tier", 1))          # Pass 9: saves from before load on the starter floor
        if state.get("carpet", DEFAULT_CARPET) not in [c["id"] for c in CARPETS]:
            raise ActionError("unknown carpet " + str(state.get("carpet")))
        state["carpet"] = state.get("carpet", DEFAULT_CARPET)
        owned = state.get("carpets_owned") or [DEFAULT_CARPET]
        state["carpets_owned"] = [c["id"] for c in CARPETS if c["id"] in owned or c["id"] == state["carpet"] or c["id"] == DEFAULT_CARPET]
        for m in state.get("machines", []):       # saves from before rotation have no facing: they all face se
            m["facing"] = check_facing(m.get("facing", DEFAULT_FACING))
            if m.get("game") in self.cat and (m.get("min_bet") is None or m.get("max_bet") is None):   # Pass 9: older saves get the title's default range
                dmn, dmx = default_bets(self.cat[m["game"]]["avg_bet"])
                m["min_bet"] = dmn if m.get("min_bet") is None else m["min_bet"]
                m["max_bet"] = dmx if m.get("max_bet") is None else m["max_bet"]
            if "min_bet" in m:
                m["min_bet"], m["max_bet"] = check_bet(m["min_bet"], "min_bet"), check_bet(m["max_bet"], "max_bet")
                if m["min_bet"] > m["max_bet"]:
                    raise ActionError(f"{m.get('uid')}: min_bet is above max_bet")
            hist = m.setdefault("history", [])   # per-machine daily history; saves from before it was kept start empty
            if not isinstance(hist, list):
                raise ActionError(f"{m.get('uid')}: history must be a list")
            if is_modular(m.get("game")):          # saves from before the modular kit have no look: game defaults
                for k in LOOK_KEYS:
                    m[k] = (check_art_ref if k.endswith("_art") else check_hex)(m.get(k), f"{m.get('uid')}: {k}")
        state.setdefault("banks", [])
        state.setdefault("next_bank_id", len(state["banks"]) + 1)
        self.cat = {g["game"]: g for g in data["catalog"]}
        self.last_timeline = None
        self.dirty = False          # unsaved progress since the last save/load
        self.owns_save = None       # slug of the save file this casino was loaded from or last saved to

    # ------------------------------------------------------------------ setup
    @classmethod
    def new(cls, data, name, seed=None, ui_theme=None, difficulty=None):
        ui_theme = DEFAULT_THEME if ui_theme is None else check_theme(ui_theme)
        diff = DEFAULT_DIFFICULTY if difficulty in (None, "") else str(difficulty).strip().lower()
        if diff not in DIFFICULTIES:
            raise ActionError("difficulty must be easy, medium, or hard")
        start_cash = DIFFICULTIES[diff]
        name = (name or "").strip() or "My Casino"
        seed = str(seed).strip() if seed not in (None, "") else str(random.SystemRandom().randint(1000, 999999))
        state = {
            "version": 1, "name": name, "slug": slugify(name), "seed": seed, "day": 1,
            "difficulty": diff, "bankroll": start_cash, "start_bankroll": start_cash, "next_uid": 1,
            "machines": [], "trends": [], "returning_grandmas": 0, "day_ledger": [],
            "rivals": [{"name": n, "total": 0} for n, _ in RIVALS], "history": [], "newsletters": [],
            "ui_theme": ui_theme, "floor_tier": 1, "carpet": DEFAULT_CARPET, "carpets_owned": [DEFAULT_CARPET], "banks": [], "next_bank_id": 1,
        }
        return cls(data, state)

    # --------------------------------------------------------------- helpers
    def machine(self, uid):
        for m in self.state["machines"]:
            if m["uid"] == uid:
                return m
        raise ActionError(f"no machine {uid}")

    def floor_machines(self):
        return [m for m in self.state["machines"] if not m["stored"]]

    def layout(self):
        return floor_layout(self.state.get("floor_tier", 1))

    def occupied(self):
        occ = {tuple(k): v for k, v in self.layout()[2].items()}
        for m in self.floor_machines():
            occ[(m["x"], m["y"])] = m["uid"]
        return occ

    def check_tile(self, x, y, ignore_uid=None):
        for v in (x, y):
            if isinstance(v, bool) or not isinstance(v, int):
                raise ActionError("x and y must be whole numbers")
        cols, rows, blocked, _ = self.layout()
        if not (0 <= x < cols and 0 <= y < rows):
            raise ActionError("tile is off the floor")
        if (x, y) in blocked:
            raise ActionError("blocked by decor")
        what = self.occupied().get((x, y))
        if what is not None and what != ignore_uid:
            raise ActionError("tile is taken")

    def unlocked(self, game):
        return self.state["day"] >= self.cat[game]["unlock_day"]

    def clamp_rtp(self, game, rtp):
        if isinstance(rtp, bool) or not isinstance(rtp, (int, float)) or not math.isfinite(rtp):
            raise ActionError("rtp must be a finite number")
        g = self.cat[game]
        r = xround(float(rtp), 4)
        return min(max(r, g["min_rtp"]), g["max_rtp"])

    def theme_boost(self, theme, day):
        b = sum(t["boost"] for t in self.state["trends"] if t["theme"] == theme and t["from_day"] <= day <= t["to_day"])
        return min(b, 1.0)

    def active_trends(self, day):
        return [t for t in self.state["trends"] if t["from_day"] <= day <= t["to_day"]]

    def ledger(self, kind, game, amount, uid):
        self.state["day_ledger"].append({"kind": kind, "game": game, "amount": amount, "uid": uid})

    # --------------------------------------------------------------- actions
    def buy(self, game, x, y, facing=None):
        facing = DEFAULT_FACING if facing is None else check_facing(facing)
        if game not in self.cat:
            raise ActionError(f"unknown game {game}")
        g = self.cat[game]
        if not self.unlocked(game):
            raise ActionError(f"{game} unlocks on Day {g['unlock_day']}")
        if self.state["bankroll"] < g["buy_cost"]:
            raise ActionError("not enough cash")
        self.check_tile(x, y)
        uid = f"M{self.state['next_uid']}"
        self.state["next_uid"] += 1
        self.dirty = True
        m = {"uid": uid, "game": game, "x": x, "y": y, "stored": False, "rtp": g["default_rtp"], "facing": facing,
             "history": [], "bought_day": self.state["day"], "placed_day": self.state["day"]}
        m["min_bet"], m["max_bet"] = default_bets(g["avg_bet"])
        if is_modular(game):
            m.update({k: None for k in LOOK_KEYS})
        self.state["machines"].append(m)
        self.state["bankroll"] -= g["buy_cost"]
        self.ledger("buy", game, -g["buy_cost"], uid)
        return m

    def move(self, uid, x, y, facing=None):
        m = self.machine(uid)
        if facing is not None:
            check_facing(facing)
        self.check_tile(x, y, ignore_uid=uid)
        if m["stored"]:
            m["placed_day"] = self.state["day"]
        self.dirty = True
        m.update({"x": x, "y": y, "stored": False})
        if facing is not None:
            m["facing"] = facing
        return m

    def rotate(self, uid, facing=None):
        """Turn a cabinet: no facing = one step clockwise (se > sw > nw > ne > se); or set an explicit facing."""
        m = self.machine(uid)
        if facing is None:
            facing = FACINGS[(FACINGS.index(m.get("facing", DEFAULT_FACING)) + 1) % len(FACINGS)]
        else:
            check_facing(facing)
        m["facing"] = facing
        self.dirty = True
        return m

    def store(self, uid):
        m = self.machine(uid)
        self.dirty = True
        m.update({"stored": True, "x": None, "y": None})
        return m

    def sell(self, uid):
        m = self.machine(uid)
        refund = xround(self.cat[m["game"]]["buy_cost"] * SELL_REFUND)
        self.dirty = True
        self.state["machines"].remove(m)
        self.state["bankroll"] += refund
        self.ledger("sell", m["game"], refund, uid)
        return refund

    def set_rtp(self, uid, rtp):
        m = self.machine(uid)
        rtp = self.clamp_rtp(m["game"], rtp)
        self.dirty = True
        m["rtp"] = rtp
        return m

    def modular_machine(self, uid):
        m = self.machine(uid)
        if not is_modular(m["game"]):
            raise ActionError(f"{m['game']} is not a modular cabinet")
        return m

    def set_look(self, uid, changes):
        """Body / LED colour of a modular cabinet, clear custom insert art, or reset all of it to the game's default.
        changes: {body_color?: '#rrggbb'|None, led_color?: ..., topper_art?: None, belly_art?: None, reset?: True}"""
        m = self.modular_machine(uid)
        if not isinstance(changes, dict) or not changes:
            raise ActionError("nothing to change")
        bad = sorted(set(changes) - set(LOOK_KEYS) - {"reset"})
        if bad:
            raise ActionError("unknown look field: " + ", ".join(bad))
        reset = changes.get("reset", False)
        if reset is not True and "reset" in changes and reset is not False:
            raise ActionError("reset must be true or false")
        new = {k: m.get(k) for k in LOOK_KEYS}
        if reset is True:
            new = {k: None for k in LOOK_KEYS}
        for k in ("body_color", "led_color"):
            if k in changes:
                new[k] = check_hex(changes[k], k)
        for k in ("topper_art", "belly_art"):
            if k in changes:
                if changes[k] is not None:
                    raise ActionError(f"{k} can only be cleared here (null); upload art with /api/machine-art")
                new[k] = None
        m.update(new)
        self.dirty = True
        return m

    def check_art_slot(self, uid, slot):
        m = self.modular_machine(uid)
        if slot not in ART_SLOTS:
            raise ActionError("slot must be topper or belly")
        return m

    def set_art(self, uid, slot, ref):
        m = self.check_art_slot(uid, slot)
        m[f"{slot}_art"] = check_art_ref(ref, f"{slot}_art")
        self.dirty = True
        return m

    # ------------------------------------------------------- Pass 9: customize
    def set_bet(self, uid, min_bet=None, max_bet=None, preset=None):
        """Per-machine bet range: a preset id (penny, standard, mid, high, vip) or min_bet / max_bet in dollars ($0.25 to $500, min <= max)."""
        m = self.machine(uid)
        if preset is not None:
            if min_bet is not None or max_bet is not None:
                raise ActionError("send a preset or min_bet / max_bet, not both")
            p = next((p for p in BET_PRESETS if p["id"] == preset), None)
            if p is None:
                raise ActionError("preset must be one of " + ", ".join(p["id"] for p in BET_PRESETS))
            mn, mx = p["min_bet"], p["max_bet"]
        else:
            if min_bet is None and max_bet is None:
                raise ActionError("nothing to change")
            mn = check_bet(min_bet, "min_bet") if min_bet is not None else m["min_bet"]
            mx = check_bet(max_bet, "max_bet") if max_bet is not None else m["max_bet"]
        if mn > mx:
            raise ActionError("min_bet must not be above max_bet")
        m["min_bet"], m["max_bet"] = mn, mx
        self.dirty = True
        return m

    def expand_floor(self, tier=None):
        """Buy the next floor tier. Cabinets keep their tiles (the floor grows along its two front edges); the cashier cage and the
        palms move to the new corners and the door to the middle of the new front edge."""
        cur = self.state["floor_tier"]
        if cur >= len(FLOOR_TIERS):
            raise ActionError("the floor is already at its largest")
        nxt = FLOOR_TIERS[cur]
        if tier is not None and tier != nxt["tier"]:
            raise ActionError(f"the next floor tier is {nxt['tier']}")
        if self.state["day"] < nxt["unlock_day"]:
            raise ActionError(f"{nxt['name']} unlocks on Day {nxt['unlock_day']}")
        if self.state["bankroll"] < nxt["cost"]:
            raise ActionError("not enough cash")
        self.state["bankroll"] -= nxt["cost"]
        self.state["floor_tier"] = nxt["tier"]
        self.ledger("expand", nxt["name"], -nxt["cost"], None)
        self.dirty = True
        return {"floor_tier": nxt["tier"], "cols": nxt["cols"], "rows": nxt["rows"], "paid": nxt["cost"]}

    def set_carpet(self, carpet):
        """Lay a carpet style; one you do not own yet is bought first (owned styles switch back for free)."""
        c = next((c for c in CARPETS if c["id"] == carpet), None)
        if c is None:
            raise ActionError("carpet must be one of " + ", ".join(c["id"] for c in CARPETS))
        owned, paid = self.state["carpets_owned"], 0
        if carpet not in owned:
            if self.state["bankroll"] < c["cost"]:
                raise ActionError("not enough cash")
            paid = c["cost"]
            self.state["bankroll"] -= paid
            owned.append(carpet)
            self.ledger("carpet", c["name"], -paid, None)
        self.state["carpet"] = carpet
        self.dirty = True
        return {"carpet": carpet, "paid": paid}


    # ------------------------------------------------------- Three-Quarter Look: fixed-spot banks
    def bank(self, bank_id):
        for b in self.state.setdefault("banks", []):
            if b["id"] == bank_id:
                return b
        raise ActionError(f"no bank {bank_id}")

    def bank_spots_view(self):
        cols, rows, _, _ = self.layout()
        tier = self.state.get("floor_tier", 1)
        by_spot = {b["spot_id"]: b["id"] for b in self.state.get("banks", []) if b.get("spot_id") and not b.get("stored")}
        out = []
        for s in BANK_SPOTS:
            # Show every spot whose footprint fits inside the current room (including locked next-tier spots!)
            # Show unlocked spots + next-tier locked spots (keep S4 hidden on Tier 1 so Tier 1 has 2 clean padlock spots flanking the entrance)
            if s["x"] + s["w"] <= cols and s["y"] + s["h"] <= rows:
                if s["unlock_tier"] > tier + 1:
                    continue
                if tier == 1 and s["id"] == "S4":
                    continue
                out.append({
                    **s,
                    "locked": s["unlock_tier"] > tier,
                    "bank_id": by_spot.get(s["id"]),
                })
        return out

    def locked_spot_tiles(self):
        out = set()
        for s in self.bank_spots_view():
            if s["locked"]:
                for dx in range(s["w"]):
                    for dy in range(s["h"]):
                        out.add((s["x"] + dx, s["y"] + dy))
        return out

    def buy_bank(self, game, spot_id, shape=None, trope=None):
        if game not in self.cat:
            raise ActionError(f"unknown game {game}")
        g = self.cat[game]
        if not self.unlocked(game):
            raise ActionError(f"{game} unlocks on Day {g['unlock_day']}")
        spot = BANK_SPOT_BY_ID.get(spot_id)
        if not spot:
            raise ActionError(f"unknown bank spot {spot_id}")
        tier = self.state.get("floor_tier", 1)
        if spot["unlock_tier"] > tier:
            raise ActionError(f"{spot['name']} unlocks at Floor Tier {spot['unlock_tier']}")
        if any(b.get("spot_id") == spot_id and not b.get("stored") for b in self.state.setdefault("banks", [])):
            raise ActionError(f"{spot['name']} already has a bank")
        shape = shape or spot["default_shape"]
        if shape not in BANK_SHAPES or shape not in spot["shapes"]:
            raise ActionError(f"bank shape {shape} does not fit {spot['name']}")
        sh = BANK_SHAPES[shape]
        seats = sh["seats"]
        total_cost = seats * g["buy_cost"]
        if self.state["bankroll"] < total_cost:
            raise ActionError(f"not enough cash (need ${total_cost:,})")
        tr = trope if trope in TROPES else TROPE_BY_GAME.get(game, "fruit")
        # Verify all seat tiles are clear
        for dx, dy in sh["offsets"]:
            self.check_tile(spot["x"] + dx, spot["y"] + dy)
        bid = f"B{self.state.setdefault('next_bank_id', 1)}"
        self.state["next_bank_id"] += 1
        uids = []
        for idx, (dx, dy) in enumerate(sh["offsets"]):
            uid = f"M{self.state['next_uid']}"
            self.state["next_uid"] += 1
            m = {
                "uid": uid, "game": game, "x": spot["x"] + dx, "y": spot["y"] + dy,
                "stored": False, "rtp": g["default_rtp"], "facing": "sw",
                "history": [], "bought_day": self.state["day"], "placed_day": self.state["day"],
                "bank_id": bid, "spot_id": spot_id, "bank_shape": shape, "seat_index": idx, "trope": tr,
            }
            m["min_bet"], m["max_bet"] = default_bets(g["avg_bet"])
            if is_modular(game):
                m.update({k: None for k in LOOK_KEYS})
            self.state["machines"].append(m)
            self.state["bankroll"] -= g["buy_cost"]
            self.ledger("buy", game, -g["buy_cost"], uid)
            uids.append(uid)
        b = {
            "id": bid, "spot_id": spot_id, "shape": shape, "game": game,
            "uids": uids, "trope": tr, "stored": False,
            "jackpot_pool": 1000 if (sh["shared_ticker"] or sh["marquee_back"]) else 0,
        }
        self.state["banks"].append(b)
        self.dirty = True
        return b

    def move_bank(self, bank_id, target_spot_id):
        b = self.bank(bank_id)
        spot = BANK_SPOT_BY_ID.get(target_spot_id)
        if not spot:
            raise ActionError(f"unknown bank spot {target_spot_id}")
        tier = self.state.get("floor_tier", 1)
        if spot["unlock_tier"] > tier:
            raise ActionError(f"{spot['name']} unlocks at Floor Tier {spot['unlock_tier']}")
        if b["shape"] not in spot["shapes"]:
            raise ActionError(f"{BANK_SHAPES[b['shape']]['name']} does not fit {spot['name']}")
        if any(x["id"] != bank_id and x.get("spot_id") == target_spot_id and not x.get("stored") for x in self.state["banks"]):
            raise ActionError(f"{spot['name']} already has a bank")
        sh = BANK_SHAPES[b["shape"]]
        own_uids = set(b["uids"])
        occ = self.occupied()
        for dx, dy in sh["offsets"]:
            tx, ty = spot["x"] + dx, spot["y"] + dy
            what = occ.get((tx, ty))
            if what is not None and what not in own_uids:
                raise ActionError("spot tile is occupied")
        for idx, uid in enumerate(b["uids"]):
            m = self.machine(uid)
            dx, dy = sh["offsets"][idx]
            if m["stored"]:
                m["placed_day"] = self.state["day"]
            m.update({"x": spot["x"] + dx, "y": spot["y"] + dy, "stored": False, "facing": "sw",
                      "spot_id": target_spot_id, "bank_id": bank_id, "bank_shape": b["shape"], "seat_index": idx})
        b["spot_id"] = target_spot_id
        b["stored"] = False
        self.dirty = True
        return b

    def _checked_bank_machines(self, b):
        """Return every machine in a bank before a bank action changes anything."""
        uids = b.get("uids")
        if not isinstance(uids, list) or len(set(uids)) != len(uids):
            raise ActionError(f"bank {b['id']} has an invalid machine list; reload the save to repair it")
        machines = []
        for uid in uids:
            m = self.machine(uid)
            if m.get("bank_id") not in (None, b["id"]):
                raise ActionError(f"{uid} belongs to another bank")
            machines.append(m)
        return machines

    def store_bank(self, bank_id):
        b = self.bank(bank_id)
        machines = self._checked_bank_machines(b)
        for m in machines:
            m["stored"], m["x"], m["y"], m["spot_id"] = True, None, None, None
        b["spot_id"] = None
        b["stored"] = True
        self.dirty = True
        return b

    def sell_bank(self, bank_id):
        b = self.bank(bank_id)
        machines = self._checked_bank_machines(b)
        for m in machines:
            if m.get("game") not in self.cat:
                raise ActionError(f"unknown game {m.get('game')}")
        snapshot = copy.deepcopy(self.state)
        dirty = self.dirty
        try:
            refund = 0
            for m in machines:
                refund += self.sell(m["uid"])
            self.state["banks"] = [x for x in self.state["banks"] if x["id"] != bank_id]
        except Exception:
            self.state.clear()
            self.state.update(snapshot)
            self.dirty = dirty
            raise
        self.dirty = True
        return refund

    def repair_bank_references(self):
        """Drop references to machines that no longer exist, without refunds or removing any existing machine."""
        banks = self.state.setdefault("banks", [])
        existing = {m["uid"]: m for m in self.state.get("machines", [])}
        repaired = []
        kept = []
        for b in banks:
            uids = list(b.get("uids", []))
            present = [u for u in uids if u in existing]
            if present != uids:
                repaired.append(b["id"])
                b["uids"] = present
                if not present:
                    continue
                if b.get("game") not in {existing[u]["game"] for u in present}:
                    b["game"] = existing[present[0]]["game"]
                    b["trope"] = existing[present[0]].get("trope") or TROPE_BY_GAME.get(b["game"], "fruit")
            kept.append(b)
        if repaired:
            self.state["banks"] = kept
            self.dirty = True
        # Older versions allowed a single machine to be stored out of a floor bank.
        for b in self.state["banks"]:
            spot = BANK_SPOT_BY_ID.get(b.get("spot_id"))
            sh = BANK_SHAPES.get(b.get("shape"))
            for idx, uid in enumerate(b.get("uids", [])):
                m = existing[uid]
                if bool(m.get("stored")) == bool(b.get("stored")):
                    continue
                if b.get("stored"):
                    m.update({"stored": True, "x": None, "y": None, "spot_id": None})
                elif spot and sh:
                    occ = self.occupied()
                    tiles = [(spot["x"] + dx, spot["y"] + dy) for dx, dy in sh["offsets"]]
                    preferred = [tiles[idx]] if idx < len(tiles) else []
                    free = [t for t in preferred + tiles if t not in occ]
                    if not free:
                        continue
                    x, y = free[0]
                    m.update({"stored": False, "x": x, "y": y, "spot_id": spot["id"], "facing": "sw"})
                else:
                    continue
                if b["id"] not in repaired:
                    repaired.append(b["id"])
                self.dirty = True
        return repaired

    def set_bank_config(self, bank_id, rtp=None, min_bet=None, max_bet=None, preset=None, trope=None):
        b = self.bank(bank_id)
        if trope is not None:
            if trope not in TROPES:
                raise ActionError("unknown cabinet trope " + str(trope))
            b["trope"] = trope
        for uid in b["uids"]:
            if rtp is not None:
                self.set_rtp(uid, rtp)
            if min_bet is not None or max_bet is not None or preset is not None:
                self.set_bet(uid, min_bet, max_bet, preset)
            if trope is not None:
                self.machine(uid)["trope"] = trope
        self.dirty = True
        return b

    def _label_bank(self, b):
        games = []
        for uid in b.get("uids", []):
            game = self.machine(uid)["game"]
            if game not in games:
                games.append(game)
        if len(games) > 1:
            b["mixed"] = True
            b["label"] = "Mixed bank"
        elif b.get("mixed"):
            b.pop("mixed", None)
            b.pop("label", None)

    def force_front_facing(self):
        for m in self.state.get("machines", []):
            m["facing"] = "sw"
        for b in self.state.get("banks", []):
            if "facing" in b:
                b["facing"] = "sw"

    def migrate_to_banks(self):
        """Migrate legacy free-placed saves (v0.1.1 and earlier) into fixed-spot front-facing banks.
        Preserves every machine's uid, game, rtp, bets, and full daily history; overflow machines become stored banks."""
        self.repair_bank_references()
        banks = self.state.setdefault("banks", [])
        self.state.setdefault("next_bank_id", len(banks) + 1)
        banked_uids = {uid for b in banks for uid in b.get("uids", [])}
        unbanked = [m for m in self.floor_machines() if m["uid"] not in banked_uids]
        previously_stored = [m for m in self.state["machines"] if m["stored"] and m["uid"] not in banked_uids]
        for b in banks:
            self._label_bank(b)
        if any(m.get("facing") != "sw" for m in self.state["machines"]):
            self.force_front_facing()
            self.dirty = True
        if not unbanked and not previously_stored:
            return {"migrated": 0, "banks_created": 0, "stored_overflow": 0}
        groups = {}
        for m in unbanked:
            groups.setdefault(m["game"], []).append(m)
        ordered = sorted(groups.values(), key=lambda grp: -len(grp))
        tier = self.state.get("floor_tier", 1)
        taken_spots = {b["spot_id"] for b in banks if b.get("spot_id") and not b.get("stored")}
        avail_spots = [s for s in BANK_SPOTS if s["unlock_tier"] <= tier and s["id"] not in taken_spots]
        remaining = [m for grp in ordered for m in grp]
        migrated = 0
        banks_created = 0

        def regroup(machines):
            out = {}
            for m in machines:
                out.setdefault(m["game"], []).append(m)
            return sorted(out.values(), key=lambda grp: -len(grp))

        def add_bank(sh, take, spot=None):
            nonlocal banks_created
            used = {b["id"] for b in banks}
            while f"B{self.state['next_bank_id']}" in used:
                self.state["next_bank_id"] += 1
            bid = f"B{self.state['next_bank_id']}"
            self.state["next_bank_id"] += 1
            uids = []
            for idx, m in enumerate(take):
                m.update({"stored": spot is None,
                          "x": spot["x"] + sh["offsets"][idx][0] if spot else None,
                          "y": spot["y"] + sh["offsets"][idx][1] if spot else None,
                          "facing": "sw", "bank_id": bid, "spot_id": spot["id"] if spot else None,
                          "bank_shape": sh["id"], "seat_index": idx,
                          "trope": m.get("trope") or TROPE_BY_GAME.get(m["game"], "fruit")})
                uids.append(m["uid"])
            bank = {
                "id": bid, "spot_id": spot["id"] if spot else None, "shape": sh["id"], "game": take[0]["game"],
                "uids": uids, "trope": TROPE_BY_GAME.get(take[0]["game"], "fruit"), "stored": spot is None,
                "jackpot_pool": 1000 if (sh["shared_ticker"] or sh["marquee_back"]) else 0,
            }
            self._label_bank(bank)
            banks.append(bank)
            banks_created += 1

        # Fill the largest spots first so each bank can hold one game without leaving floor seats empty.

        plan = list(avail_spots)
        if len(remaining) > min((max(BANK_SHAPES[sid]["seats"] for sid in sp["shapes"]) for sp in avail_spots), default=0):
            plan.sort(key=lambda sp: -max(BANK_SHAPES[sid]["seats"] for sid in sp["shapes"]))
        for spot in plan:
            if not remaining:
                break
            n = len(remaining)
            cand_shapes = [BANK_SHAPES[sid] for sid in spot["shapes"]]
            fitting = [sh for sh in cand_shapes if sh["seats"] <= n]
            sh = max(fitting, key=lambda s: s["seats"]) if fitting else min(cand_shapes, key=lambda s: s["seats"])
            need = min(sh["seats"], n)
            game_groups = regroup(remaining)
            same = [grp for grp in game_groups if len(grp) >= need]
            if same:
                take = same[0][:need]
            else:
                # Mix only when no single game can fill the bank.
                take = [m for grp in game_groups for m in grp][:need]
            chosen = {m["uid"] for m in take}
            remaining = [m for m in remaining if m["uid"] not in chosen]
            add_bank(sh, take, spot)
            migrated += len(take)

        # Overflow and previously stored units become stored banks, one game per bank.
        stored_overflow = len(remaining)
        storage_groups = regroup(remaining + previously_stored)
        shapes = sorted((BANK_SHAPES[k] for k in ("endcap2", "carousel3", "row4", "row6", "double10")),
                        key=lambda x: x["seats"])
        # Keep stored banks small enough to fit at least one unlocked spot on this floor.
        usable = {sid for sp in BANK_SPOTS if sp["unlock_tier"] <= tier for sid in sp["shapes"]}
        usable_shapes = [x for x in shapes if x["id"] in usable] or shapes
        largest = usable_shapes[-1]["seats"]
        for grp in storage_groups:
            count = (len(grp) + largest - 1) // largest
            size, extra = divmod(len(grp), count)
            start = 0
            for i in range(count):
                length = size + (1 if i < extra else 0)
                take = grp[start:start + length]
                start += length
                sh = next(x for x in usable_shapes if x["seats"] >= len(take))
                add_bank(sh, take)
        self.dirty = True
        return {"migrated": migrated, "banks_created": banks_created, "stored_overflow": stored_overflow}

    # ------------------------------------------------------- Pass 9: aisles
    def open_tiles(self):
        """Walkable carpet: every tile that is on the floor and holds neither a cabinet nor decor (the cashier cage is solid too)."""
        cols, rows, blocked, _ = self.layout()
        solid = set(blocked) | {(m["x"], m["y"]) for m in self.floor_machines()}
        return {(x, y) for x in range(cols) for y in range(rows) if (x, y) not in solid}

    def walk_dist(self, start, open_=None):
        """Breadth-first tile distances from start over open tiles plus the door, 4-directional only (no diagonal corner cutting)."""
        allowed = (self.open_tiles() if open_ is None else open_) | {self.layout()[3]}
        start = tuple(start)
        if start not in allowed:
            return {}
        dist, q = {start: 0}, deque([start])
        while q:
            p = q.popleft()
            for dx, dy in STEPS4:
                n = (p[0] + dx, p[1] + dy)
                if n in allowed and n not in dist:
                    dist[n] = dist[p] + 1
                    q.append(n)
        return dist

    def find_path(self, a, b, open_=None):
        """Shortest 4-directional tile path a -> b (both included) through open aisles and the door, or None."""
        allowed = (self.open_tiles() if open_ is None else open_) | {self.layout()[3]}
        a, b = tuple(a), tuple(b)
        if a not in allowed or b not in allowed:
            return None
        prev, q = {a: None}, deque([a])
        while q:
            p = q.popleft()
            if p == b:
                out = []
                while p is not None:
                    out.append(p)
                    p = prev[p]
                return out[::-1]
            for dx, dy in STEPS4:
                n = (p[0] + dx, p[1] + dy)
                if n in allowed and n not in prev:
                    prev[n] = p
                    q.append(n)
        return None

    @staticmethod
    def approach_tile(m):
        dx, dy = FRONT[m.get("facing", DEFAULT_FACING)]
        return (m["x"] + dx, m["y"] + dy)

    def reach_info(self):
        """Per floor cabinet: its approach tile (the open tile in front of its screen), whether guests can walk there from the door,
        the aisle steps, the detour against a straight walk, and the traffic-flow factor (1.0 = open aisle; long detours and dead-end
        nooks shave it down to 0.75). Unreachable cabinets get flow 0 and a plain reason."""
        cols, rows, _, ent = self.layout()
        open_ = self.open_tiles()
        dist = self.walk_dist(ent, open_)
        out = {}
        for m in self.floor_machines():
            ap = self.approach_tile(m)
            on = 0 <= ap[0] < cols and 0 <= ap[1] < rows
            ok = on and ap in open_ and ap in dist
            info = {"approach": [ap[0], ap[1]], "approach_coord": coord(*ap) if on else None, "reachable": ok,
                    "steps": None, "detour": None, "flow": 0.0, "why": None}
            if ok:
                steps = dist[ap]
                detour = steps - (abs(ap[0] - ent[0]) + abs(ap[1] - ent[1]))
                exits = sum(1 for dx, dy in STEPS4 if (ap[0] + dx, ap[1] + dy) in open_ or (ap[0] + dx, ap[1] + dy) == ent)
                flow = max(0.8, 1 - 0.02 * detour) * (0.94 if exits <= 1 else 1.0)
                info.update({"steps": steps, "detour": detour, "flow": round(flow, 4)})
            else:
                info["why"] = ("Its screen faces off the floor" if not on else
                               "The tile in front of its screen is blocked" if ap not in open_ else
                               "Walled off: no open aisle reaches it from the door")
            out[m["uid"]] = info
        return out

    # ------------------------------------------------------------ simulation
    def _pick(self, rng, items, weights):
        total = sum(weights)
        r = rng.random() * total
        for it, w in zip(items, weights):
            r -= w
            if r <= 0:
                return it
        return items[-1]

    def _wants(self, rng, arch, day):
        themes = list(self.data["tags"]["Theme"].values())
        news = [t for t in self.active_trends(day) if t["source"] == "newsletter"]
        posts = [t for t in self.active_trends(day) if t["source"] == "influencer"]
        theme = None
        if arch["archetype"] == "Tourist" and news and rng.random() < 0.6:
            theme = news[-1]["theme"]                      # trend follower
        if theme is None and posts:
            hot = max(posts, key=lambda t: t["boost"])
            if rng.random() < min(0.35, hot["boost"] * 0.5):
                theme = hot["theme"]                       # influencer buzz pulls guests
        if theme is None:
            r = rng.random()
            if r < 0.55:
                theme = arch["theme1"]
            elif r < 0.75 and arch["theme2"]:
                theme = arch["theme2"]
            else:
                w = [t["base_demand"] * (1 + self.theme_boost(t["tag"], day)) for t in themes]
                theme = self._pick(rng, [t["tag"] for t in themes], w)
        reels = arch["reels"]
        if rng.random() >= 0.8:
            opts = [r for r in ("3-Reel", "5-Reel", "6-Reel") if r != arch["reels"]]
            reels = self._pick(rng, opts, [self.data["tags"]["Reels"][o]["base_demand"] for o in opts])
        vol = arch["vol"]
        if rng.random() >= 0.75:
            i = VOLS.index(vol)
            vol = VOLS[min(len(VOLS) - 1, max(0, i + (1 if rng.random() < 0.5 else -1)))]
        return {"theme": theme, "reels": reels, "vol": vol}

    def score(self, wants, arch, m):
        """Interest fit 0-3: theme, reels, volatility. (Pass 9: bet comfort is a separate test in fit().)"""
        g = self.cat[m["game"]]
        s = 0.0
        if wants["theme"] in (g["theme1"], g["theme2"]):
            s += 1
        if wants["reels"] == f"{g['reels']}-Reel":
            s += 1
        dv = abs(VOLS.index(wants["vol"]) - VOLS.index(g["vol"]))
        s += 1 if dv == 0 else (0.5 if dv == 1 else 0)
        return max(s, 0.0)

    def fit(self, wants, arch, m, desired, lo, hi):
        """Interest fit + bet fit for one guest at one cabinet (money in cents). No overlap between the cabinet's [min_bet, max_bet]
        and the guest's comfortable band = no sit. Otherwise the bet is the guest's wish pulled into the cabinet's range, and bet fit =
        how close that is to the wish (1 = exactly). score = interest + bet fit when interest >= 1, else 0."""
        interest = self.score(wants, arch, m)
        mn, mx = to_cents(m["min_bet"]), to_cents(m["max_bet"])
        miss = "low" if mx < lo else "high" if mn > hi else None
        if miss:
            return {"score": 0.0, "interest": interest, "bet_fit": 0.0, "bet_c": None, "bet_miss": miss}
        b = min(max(desired, mn), mx)
        bf = min(b, desired) / max(b, desired)
        return {"score": interest + bf if interest >= 1 else 0.0, "interest": interest, "bet_fit": bf, "bet_c": b, "bet_miss": None}

    def nominal_bet(self, m):
        g = self.cat[m["game"]]
        return min(max(g["avg_bet"], m.get("min_bet", g["avg_bet"])), m.get("max_bet", g["avg_bet"]))

    def _session_spins(self, rng, arch, m, f, bankroll, day, flow=1.0):
        """Session length: the archetype's base spins, more when interests match, scaled by bet comfort and the aisle's flow,
        RTP and trend; capped by what the guest can afford at this bet."""
        g = self.cat[m["game"]]
        sc = f["interest"]
        if sc >= 3:
            spins = arch["base_spins"] + arch["bonus_spins"]
        elif sc >= 2:
            spins = arch["base_spins"] + arch["bonus_spins"] * 0.5
        else:
            spins = arch["base_spins"]
        spins *= 1 + (m["rtp"] - g["default_rtp"]) * 6     # higher RTP = longer, happier sessions
        boost = max(self.theme_boost(g["theme1"], day), self.theme_boost(g["theme2"], day) if g["theme2"] else 0)
        spins *= 1 + boost * 0.5
        spins *= (0.6 + 0.4 * f["bet_fit"]) * flow
        spins *= rng.uniform(0.85, 1.15)
        burn = f["bet_c"] / 100 * (1 - m["rtp"]) * VOL_MULT[g["vol"]]
        cap = bankroll / burn if burn > 0 else spins
        return max(10, int(min(spins, cap))), burn

    def run_day(self):
        self.dirty = True
        st = self.state
        day = st["day"]
        rng = random.Random(f"{st['seed']}|day{day}")
        floor = self.floor_machines()
        archs = self.data["customers"]
        by_name = {a["archetype"]: a for a in archs}

        prev = st["history"][-1] if st["history"] else None
        sat = prev["guests"]["played"] / prev["guests"]["arrived"] if prev and prev["guests"]["arrived"] else 0.6
        rep = 0.85 + 0.3 * sat
        units = len(floor)
        trend_pull = 0.0
        for m in floor:
            g = self.cat[m["game"]]
            trend_pull = max(trend_pull, self.theme_boost(g["theme1"], day), self.theme_boost(g["theme2"], day) if g["theme2"] else 0)
        base = (20 + 12 * min(units, 40)) if units else 6
        arrivals = int(round(base * rep * (1 + 0.5 * trend_pull)))
        returning = st.get("returning_grandmas", 0)

        guests = []
        for i in range(arrivals):
            a = self._pick(rng, archs, [a["share"] for a in archs])
            guests.append({"arch": a["archetype"], "returning": False})
        for i in range(returning):
            guests.append({"arch": "Grandma", "returning": True})
        times = sorted(rng.randint(0, LAST_ARRIVAL) for _ in guests)
        rng.shuffle(guests)

        busy = {m["uid"]: 0 for m in floor}
        mstats = {m["uid"]: {"sessions": 0, "spins": 0, "cents": 0, "players": set(), "busy": 0, "by": {}} for m in floor}
        pstats = {t: {"players": set(), "sessions": 0, "spins": 0, "ci": 0, "co": 0.0} for t in PLAYER_TYPES}   # ci in cents
        timeline, posts, next_grandmas = [], [], 0
        walk_reasons, leave_reasons = {}, {}
        # Pass 9 aisles: cabinets are solid; guests walk 4-directionally over open tiles from the door. A cabinet whose screen tile
        # can't be reached is never played; long detours and dead-end nooks cost a little time and session length (flow).
        reach = self.reach_info()
        playable = [m for m in floor if reach[m["uid"]]["reachable"]]
        open_ = self.open_tiles()
        door = self.layout()[3]
        dmaps = {}

        def walk_ticks(a, b):
            if a == b:
                return 0
            if b not in dmaps:
                dmaps[b] = self.walk_dist(b, open_)
            d = dmaps[b].get(a, abs(a[0] - b[0]) + abs(a[1] - b[1]))
            return int(math.ceil(max(0, d - 2) * WALK_TICKS_PER_TILE))

        for gid, (g, t0) in enumerate(zip(guests, times)):
            arch = by_name[g["arch"]]
            wal = WALLETS[arch["archetype"]]
            wants = self._wants(rng, arch, day)
            if g["returning"]:
                wants = {"theme": arch["theme1"], "reels": arch["reels"], "vol": arch["vol"]}
            bank0 = xround(rng.uniform(*wal["bankroll"]), 2)
            rec = {"id": gid, "arch": arch["archetype"], "returning": g["returning"], "wants": wants, "wants_log": [wants],
                   "bankroll": bank0, "t_arrive": t0, "steps": [], "sessions": [], "outcome": "walkout", "reason": "", "leave": None, "post": None}
            bankroll = bank0
            lo, hi = to_cents(wal["bet"][0]), to_cents(wal["bet"][1])
            t, here = t0, door
            matched_well = False
            visit = 0
            while visit < MAX_VISITS:
                if visit:                                  # a fresh round of interests for the next machine
                    wants = self._wants(rng, arch, day)
                    rec["wants_log"].append(wants)
                free = [m for m in playable if busy[m["uid"]] <= t]
                if not free:
                    if visit == 0:
                        rec["reason"] = "Floor full" if playable else ("Can't reach a machine" if floor else "Empty floor")
                    else:
                        rec["leave"] = "no_more_fit"
                    break
                desired = int(round(math.exp(rng.uniform(math.log(lo), math.log(hi)))))
                pool = [(self.fit(wants, arch, m, desired, lo, hi), m) for m in free]
                checked = []
                for _ in range(min(arch["patience"], len(pool))):
                    pick = self._pick(rng, pool, [(1 + f["score"]) ** 2 * reach[m["uid"]]["flow"] for f, m in pool])
                    pool.remove(pick)
                    checked.append(pick)
                    ap = tuple(reach[pick[1]["uid"]]["approach"])
                    w = walk_ticks(here, ap)
                    rec["steps"].append({"type": "check", "uid": pick[1]["uid"], "t": t, "walk": w, "score": round(pick[0]["score"], 4), "wants": visit})
                    t += w + CHECK_TICKS
                    here = ap
                best_f, best_m = max(checked, key=lambda p: p[0]["score"])
                if best_f["score"] <= 0:
                    if visit == 0:
                        misses = {f["bet_miss"] for f, _ in checked}
                        rec["reason"] = "Bets too small" if misses == {"low"} else "Bets too high" if misses == {"high"} else "No match"
                    else:
                        rec["leave"] = "no_more_fit"
                    break
                ap = tuple(reach[best_m["uid"]]["approach"])
                t += walk_ticks(here, ap)
                here = ap
                spins, burn = self._session_spins(rng, arch, best_m, best_f, bankroll, day, reach[best_m["uid"]]["flow"])
                dur = max(1, math.ceil(spins / SPINS_PER_TICK))
                bigwin = arch["archetype"] == "Whale" and rng.random() < 0.3
                bet_c = best_f["bet_c"]
                sess = {"uid": best_m["uid"], "t_start": t, "t_end": t + dur, "spins": spins, "bet": bet_c / 100, "cents": spins * bet_c,
                        "score": round(best_f["score"], 4), "interest": best_f["interest"], "bet_fit": round(best_f["bet_fit"], 4),
                        "bigwin": bigwin, "wants": visit}
                rec["sessions"].append(sess)
                rec["steps"].append({"type": "sit", **sess})
                ms = mstats[best_m["uid"]]
                ms["sessions"] += 1
                ms["spins"] += spins
                ms["cents"] += spins * bet_c
                ms["players"].add(gid)
                mp = ms["by"].setdefault(arch["archetype"], {"players": set(), "sessions": 0, "spins": 0, "cents": 0})
                mp["players"].add(gid); mp["sessions"] += 1; mp["spins"] += spins; mp["cents"] += spins * bet_c
                ps = pstats[arch["archetype"]]
                ps["players"].add(gid); ps["sessions"] += 1; ps["spins"] += spins
                ps["ci"] += spins * bet_c; ps["co"] += spins * bet_c / 100 * best_m["rtp"]
                ms["busy"] += min(dur, DAY_TICKS - min(t, DAY_TICKS))
                busy[best_m["uid"]] = t + dur
                bankroll = max(0.0, bankroll - spins * burn * rng.uniform(0.6, 1.4))
                t += dur
                rec["outcome"], rec["reason"] = "played", ""
                matched_well = matched_well or best_f["interest"] >= 2
                if arch["archetype"] == "Influencer" and rec["post"] is None and best_f["interest"] >= 2:
                    gm = self.cat[best_m["game"]]
                    theme = wants["theme"] if wants["theme"] in (gm["theme1"], gm["theme2"]) else gm["theme1"]
                    rec["post"] = {"theme": theme, "game": best_m["game"]}
                    posts.append({"theme": theme, "game": best_m["game"]})
                visit += 1
                if bankroll < lo / 100 * 10:
                    rec["leave"] = "broke"
                    break
                if t >= DAY_TICKS:
                    rec["leave"] = "closing"
                    break
                if bigwin and rng.random() < 0.85:
                    continue                               # a big win keeps a Whale hunting
                if rng.random() < 0.4 + 0.1 * best_f["interest"]:
                    rec["leave"] = "satisfied"
                    break
            if rec["outcome"] == "played" and rec["leave"] is None:
                rec["leave"] = "tired"
            rec["bankroll_left"] = round(bankroll, 2)
            rec["t_leave"] = min(t + CHECK_TICKS, DAY_TICKS + 60)
            if rec["outcome"] == "walkout":
                walk_reasons[rec["reason"]] = walk_reasons.get(rec["reason"], 0) + 1
            else:
                leave_reasons[rec["leave"]] = leave_reasons.get(rec["leave"], 0) + 1
            if arch["archetype"] == "Grandma" and matched_well:
                next_grandmas += 1                         # loyal regular returns tomorrow
            timeline.append(rec)

        # influencer posts lift that theme's pull for the next 2 days. One influencer trend per theme:
        # a new post while that theme's trend still covers tomorrow extends it instead of stacking another.
        for p in posts:
            tag = self.data["tags"]["Theme"][p["theme"]]
            ex = [t for t in st["trends"] if t["source"] == "influencer" and t["theme"] == p["theme"] and t["to_day"] >= day + 1]
            if ex:
                t = ex[0]
                t["posts"] += 1
                t["to_day"] = max(t["to_day"], day + 2)
                t["boost"] = round(min(1.0, tag["trend_swing"] * (2 + 0.5 * (t["posts"] - 1))), 4)
            else:
                st["trends"].append({"theme": p["theme"], "boost": round(tag["trend_swing"] * 2, 4), "from_day": day + 1,
                                     "to_day": day + 2, "source": "influencer", "by": f"Influencer on {p['game']}", "posts": 1})

        report = self.kpi_report(floor, mstats, day)
        for m in floor:                                # one history line per cabinet per day it was on the floor
            ms = mstats[m["uid"]]
            m["history"].append({"day": day, "players": len(ms["players"]), "sessions": ms["sessions"],
                                 "spins": ms["spins"], "rtp": m["rtp"], "cents": ms["cents"],
                                 "avg_bet": avg_cents(ms["cents"], ms["spins"]) / 100 if ms["spins"] else self.nominal_bet(m),
                                 "min_bet": m["min_bet"], "max_bet": m["max_bet"],
                                 "by_player": {t: {"players": len(v["players"]), "sessions": v["sessions"], "spins": v["spins"], "cents": v["cents"]}
                                               for t, v in ms["by"].items()}})
        upkeep = sum(self.cat[m["game"]]["daily_upkeep"] for m in floor)
        net = report["total"]["Net Win"]
        start_bank = st["bankroll"]
        st["bankroll"] = start_bank + net - upkeep
        purchases = -sum(l["amount"] for l in st["day_ledger"] if l["kind"] == "buy")
        sales = sum(l["amount"] for l in st["day_ledger"] if l["kind"] == "sell")
        improvements = -sum(l["amount"] for l in st["day_ledger"] if l["kind"] in ("expand", "carpet"))
        upkeep_by_game = {}
        for m in floor:
            upkeep_by_game[m["game"]] = upkeep_by_game.get(m["game"], 0) + self.cat[m["game"]]["daily_upkeep"]
        played = sum(1 for r in timeline if r["outcome"] == "played")
        for r in st["rivals"]:
            b = dict(RIVALS)[r["name"]]
            r["total"] += int(round(b * (1 + 0.05 * day) * rng.uniform(0.8, 1.2)))
        arrived_by = {t: sum(1 for r in timeline if r["arch"] == t) for t in PLAYER_TYPES}
        ci_parts = allocate(report["total"]["Coin-In"], [pstats[t]["ci"] / 100 for t in PLAYER_TYPES])
        co_parts = allocate(report["total"]["Coin-Out"], [pstats[t]["co"] for t in PLAYER_TYPES])
        by_player = [{"Archetype": t, "Guests": arrived_by[t], "Players": len(pstats[t]["players"]), "Sessions": pstats[t]["sessions"],
                      "Spins": pstats[t]["spins"], "Coin-In": ci_parts[i], "Coin-Out": co_parts[i]} for i, t in enumerate(PLAYER_TYPES)]
        units = [{"uid": m["uid"], "game": m["game"], "x": m["x"], "y": m["y"], "coord": coord(m["x"], m["y"]), "rtp": m["rtp"],
                  "players": len(mstats[m["uid"]]["players"]), "sessions": mstats[m["uid"]]["sessions"], "spins": mstats[m["uid"]]["spins"],
                  "cents": mstats[m["uid"]]["cents"], "min_bet": m["min_bet"], "max_bet": m["max_bet"],
                  "avg_bet": avg_cents(mstats[m["uid"]]["cents"], mstats[m["uid"]]["spins"]) / 100 if mstats[m["uid"]]["spins"] else self.nominal_bet(m)}
                 for m in floor]
        entry = {
            "day": day, "rows": report["rows"], "total": report["total"], "by_player": by_player, "units": units,
            "occupancy": report["occupancy"],
            "pnl": {"bankroll_start": start_bank, "net_win": net, "upkeep": upkeep, "upkeep_by_game": upkeep_by_game,
                    "operating_profit": net - upkeep, "purchases": purchases, "sales": sales, "improvements": improvements,
                    "bankroll_end": st["bankroll"]},
            "guests": {"arrived": len(timeline), "played": played, "walked": len(timeline) - played,
                       "returning": returning, "walk_reasons": walk_reasons, "leave_reasons": leave_reasons},
            "posts": posts,
        }
        st["history"].append(entry)
        st["returning_grandmas"] = next_grandmas
        st["day_ledger"] = []
        newsletter = None
        if day % NEWSLETTER_EVERY == 0:
            newsletter = self.make_newsletter(day, rng)
        st["day"] = day + 1
        self.last_timeline = {"day": day, "ticks": DAY_TICKS, "guests": timeline}
        return {"day": day, "timeline": self.last_timeline, "report": self.review(day), "newsletter": newsletter}

    def last_day_totals(self):
        """Headline numbers of the most recent finished day (the idle FLOOR panel), or None before any day has run."""
        if not self.state["history"]:
            return None
        h = self.state["history"][-1]
        t = h["total"]
        return {"day": h["day"], "net_win": t["Net Win"], "coin_in": t["Coin-In"], "spins": t["Spins"],
                "hold": t["Hold %"], "players": t["Players"]}

    # ------------------------------------------------------------ per-machine KPIs
    @staticmethod
    def unit_row(h, avg_bet):
        """One cabinet-day as a KPI line: the same sheet formulas as kpi_row, for a single unit."""
        spins, sessions = h["spins"], h["sessions"]
        avg_bet = h.get("avg_bet", avg_bet)          # Pass 9: the cabinet's real average bet that day (older days: the sheet's)
        coin_in = money_in(spins, avg_bet)
        coin_out = money_out(coin_in, h["rtp"])
        net = coin_in - coin_out
        return {"Day": h["day"], "Players": h["players"], "Sessions": sessions, "Spins": spins,
                "Spins/Sess": xround(spins / sessions, 1) if sessions else 0, "Avg Bet": avg_bet,
                "Coin-In": coin_in, "Coin-Out": coin_out, "Net Win": net,
                "Hold %": xround(net / coin_in, 4) if coin_in else 0,
                "Target RTP": h["rtp"], "Actual RTP": xround(coin_out / coin_in, 4) if coin_in else 0,
                "Win/Unit/Day": net}

    def machine_review(self, uid, through=None):
        """Per-machine KPI Review: header facts, every day on the floor, yesterday/latest, and lifetime sums.
        `through` = last day to count (the live day-in-progress screen asks for today-1, since the sim has already run today)."""
        m = self.machine(uid)
        g = self.cat[m["game"]]
        if through is not None and (isinstance(through, bool) or not isinstance(through, int) or through < 0):
            raise ActionError("through must be a whole day number")
        ref = self.state["day"] if through is None else through + 1
        rows = [self.unit_row(h, g["avg_bet"]) for h in m["history"] if through is None or h["day"] <= through]
        # Pass 8: on a day this title had several cabinets, use the cabinet's share of the title's whole-dollar Coin-In / Coin-Out
        # (the same split as the KPI Review's unit sub-rows), so this review, the sub-row and the title row all agree to the dollar.
        days = {x["day"]: x for x in self.state["history"]}
        for r in rows:
            h = days.get(r["Day"])
            trow = next((x for x in h["rows"] if x["Game"] == m["game"]), None) if h and h.get("units") is not None else None
            if trow and trow["Units"] > 1:
                line = next((u for u in self.unit_lines(h, trow) if u["uid"] == uid), None)
                if line:
                    r.update({k: line[k] for k in ("Coin-In", "Coin-Out", "Net Win", "Hold %", "Actual RTP", "Win/Unit/Day")})
        life = None
        if rows:
            S = lambda k: sum(r[k] for r in rows)
            ci, co, net, spins, sess = S("Coin-In"), S("Coin-Out"), S("Net Win"), S("Spins"), S("Sessions")
            life = {"Day": None, "Days": len(rows), "Players": S("Players"), "Sessions": sess, "Spins": spins,
                    "Spins/Sess": xround(spins / sess, 1) if sess else 0, "Avg Bet": xround(ci / spins, 2) if spins else self.nominal_bet(m),
                    "Coin-In": ci, "Coin-Out": co, "Net Win": net, "Hold %": xround(net / ci, 4) if ci else 0,
                    "Target RTP": m["rtp"], "Actual RTP": xround(co / ci, 4) if ci else 0,
                    "Win/Unit/Day": xround(net / len(rows))}
        by_day = {r["Day"]: r for r in rows}
        hs = [h for h in m["history"] if through is None or h["day"] <= through]
        pdays = {h["day"]: self.unit_player_rows(h, g["avg_bet"], by_day[h["day"]]) for h in hs}
        plife = player_sum([(r[:5] if r else None) for r in pdays.values()])
        if plife:
            plife = plife + [player_total(plife)]
        by_player = {"types": list(PLAYER_TYPES), "days": {str(d): r for d, r in pdays.items()}, "lifetime": plife}
        latest = rows[-1] if rows else None
        return {"unit": {"uid": m["uid"], "game": m["game"], "provider": g["provider"], "cabinet": g["cabinet"],
                         "theme1": g["theme1"], "theme2": g["theme2"], "x": m["x"], "y": m["y"], "stored": m["stored"],
                         "coord": None if m["stored"] else coord(m["x"], m["y"]),
                         "facing": m.get("facing", DEFAULT_FACING), "rtp": m["rtp"], "avg_bet": self.nominal_bet(m),
                         "min_bet": m.get("min_bet"), "max_bet": m.get("max_bet"), "bet_preset": bet_preset_of(m.get("min_bet"), m.get("max_bet")),
                         "reach": None if m["stored"] else self.reach_info().get(m["uid"]),
                         "placed_day": m["placed_day"]},
                "day": ref, "history": rows, "latest": latest,
                "previous": by_day.get(latest["Day"] - 1) if latest else None,
                "yesterday": by_day.get(ref - 1), "lifetime": life, "by_player": by_player}

    # ------------------------------------------------------------------ KPIs
    def kpi_report(self, floor, mstats, day):
        titles = []
        for m in floor:
            if m["game"] not in titles:
                titles.append(m["game"])
        order = [g["game"] for g in self.data["catalog"]]
        titles.sort(key=order.index)
        rows, occ = [], {}
        for game in titles:
            g = self.cat[game]
            ms = [m for m in floor if m["game"] == game]
            units = len(ms)
            players = len(set().union(*[mstats[m["uid"]]["players"] for m in ms]))
            sessions = sum(mstats[m["uid"]]["sessions"] for m in ms)
            spins = sum(mstats[m["uid"]]["spins"] for m in ms)
            if spins:   # title RTP = spin-weighted RTP of its cabinets
                rtp = xround(sum(mstats[m["uid"]]["spins"] * m["rtp"] for m in ms) / spins, 4)
            else:
                rtp = xround(sum(m["rtp"] for m in ms) / units, 4)
            cents = sum(mstats[m["uid"]].get("cents", 0) for m in ms)
            avg_bet = avg_cents(cents, spins) / 100 if spins else self.nominal_bet(ms[0])   # Pass 9: the bets guests really placed
            rows.append(kpi_row(game, g["vol"], units, players, sessions, spins, avg_bet, rtp))
            occ[game] = xround(sum(mstats[m["uid"]]["busy"] for m in ms) / (units * DAY_TICKS), 4)
        return {"rows": rows, "total": kpi_total(rows), "occupancy": occ}

    def first_day_on_floor(self, game, day):
        """Earliest day this title has been continuously reporting up to `day`."""
        first = day
        for h in reversed(self.state["history"]):
            if h["day"] > day:
                continue
            if any(r["Game"] == game for r in h["rows"]):
                first = h["day"]
            else:
                break
        return first

    def verdict(self, row, floor_avg, day):
        if self.first_day_on_floor(row["Game"], day) == day:
            return "NEW"
        w = row["Win/Unit/Day"]
        upkeep = self.cat[row["Game"]]["daily_upkeep"]
        if w >= 1.3 * floor_avg and w > upkeep:
            return "HIT"
        if w >= 0.8 * floor_avg and w > upkeep:
            return "STEADY"
        if w >= 0.45 * floor_avg or w >= upkeep:
            return "WATCH"
        return "DOG"

    def review(self, day):
        """KPI review for one finished day: rows + verdicts + sparklines + P&L, ready for the 05 layout."""
        h = next((x for x in self.state["history"] if x["day"] == day), None)
        if h is None:
            raise ActionError(f"no report for Day {day}")
        avg = h["total"]["Win/Unit/Day"]
        prev = next((x for x in self.state["history"] if x["day"] == day - 1), None)
        rows = []
        for r in h["rows"]:
            spark = []
            for x in self.state["history"]:
                if day - 7 <= x["day"] <= day:
                    pr = next((y for y in x["rows"] if y["Game"] == r["Game"]), None)
                    spark.append({"day": x["day"], "net": pr["Net Win"] if pr else None})
            pv = next((y for y in prev["rows"] if y["Game"] == r["Game"]), None) if prev else None
            if pv is None:
                trend = "new"
            elif r["Net Win"] > pv["Net Win"] * 1.05:
                trend = "up"
            elif r["Net Win"] < pv["Net Win"] * 0.95:
                trend = "down"
            else:
                trend = "flat"
            rows.append({**r, "verdict": self.verdict(r, avg, day), "spark": spark, "trend": trend,
                         "occupancy": h["occupancy"].get(r["Game"], 0), "units": self.unit_lines(h, r)})
        return {"day": day, "rows": rows, "total": h["total"], "pnl": h["pnl"], "guests": h["guests"],
                "by_player": self.by_player_report(day),
                "posts": h["posts"], "prev_net": prev["total"]["Net Win"] if prev else None,
                "columns": self.data["kpi_columns"]}

    def unit_lines(self, h, row):
        """The cabinets behind one title row of a finished day, one KPI line each (sorted by floor coordinate).
        Sessions and Spins are the cabinets' own; Coin-In / Coin-Out are the title's whole-dollar figures split by each cabinet's
        exact share (spins x bet, x its RTP for Coin-Out) with largest-remainder rounding, so the lines add exactly to the title row.
        Players are per cabinet (a guest who played two of them counts on both). Days saved before Pass 8 have no unit list:
        the cabinets' own per-machine history fills in (cabinets sold since then are missing from that fallback)."""
        game, bet = row["Game"], self.cat[row["Game"]]["avg_bet"]
        if h.get("units") is not None:
            src = [u for u in h["units"] if u["game"] == game]
        else:
            src = []
            for m in self.state["machines"]:
                hh = next((x for x in m.get("history", []) if x["day"] == h["day"]), None)
                if m["game"] == game and hh:
                    src.append({"uid": m["uid"], "game": game, "x": None, "y": None, "coord": None, "rtp": hh["rtp"],
                                "players": hh["players"], "sessions": hh["sessions"], "spins": hh["spins"],
                                "cents": hh.get("cents"), "avg_bet": hh.get("avg_bet", bet)})
        if not src:
            return []
        wts = [u["cents"] / 100 if u.get("cents") is not None else u["spins"] * bet for u in src]   # Pass 9: real wagers
        ci = allocate(row["Coin-In"], wts)
        co = allocate(row["Coin-Out"], [w * u["rtp"] for w, u in zip(wts, src)])
        live = {m["uid"]: m for m in self.state["machines"]}
        out = []
        for i, u in enumerate(src):
            net = ci[i] - co[i]
            m = live.get(u["uid"])
            out.append({"uid": u["uid"], "coord": u["coord"], "x": u["x"], "y": u["y"], "on_record": m is not None,
                        "Units": 1, "Players": u["players"], "Sessions": u["sessions"], "Spins": u["spins"],
                        "Spins/Sess": xround(u["spins"] / u["sessions"], 1) if u["sessions"] else 0, "Avg Bet": u.get("avg_bet", bet),
                        "Coin-In": ci[i], "Coin-Out": co[i], "Net Win": net, "Hold %": xround(net / ci[i], 4) if ci[i] else 0,
                        "RTP": u["rtp"], "Actual RTP": xround(co[i] / ci[i], 4) if ci[i] else 0, "Win/Unit/Day": net})
        key = lambda u: (u["y"] if u["y"] is not None else 99, u["x"] if u["x"] is not None else 99, u["uid"])
        return sorted(out, key=key)

    @staticmethod
    def by_player_rows(h):
        """The five BY PLAYER lines (+ Total) for one history day, or None for a day saved before player stats existed."""
        bp = h.get("by_player")
        if not bp:
            return None
        by = {r["Archetype"]: r for r in bp}
        rows = []
        for t in PLAYER_TYPES:
            r = by.get(t) or {}
            rows.append(player_row(t, r.get("Guests", 0), r.get("Players", 0), r.get("Sessions", 0), r.get("Spins", 0), r.get("Coin-In", 0), r.get("Coin-Out", 0)))
        return rows + [player_total(rows)]

    def by_player_report(self, day):
        """BY PLAYER for the main KPI Review: that day, the day before, and lifetime through that day. Missing data is None."""
        hist = {x["day"]: x for x in self.state["history"]}
        def rows_for(d):
            return self.by_player_rows(hist[d]) if d in hist else None
        life = player_sum([(r[:5] if r else None) for r in (self.by_player_rows(x) for x in self.state["history"] if x["day"] <= day)])
        if life:
            life = life + [player_total(life)]
        return {"types": list(PLAYER_TYPES), "day": day, "latest": rows_for(day), "previous": rows_for(day - 1), "lifetime": life,
                "lifetime_days": sum(1 for x in self.state["history"] if x["day"] <= day and x.get("by_player"))}

    @staticmethod
    def unit_player_rows(h, avg_bet, unit):
        """One cabinet-day split by guest type: sessions and spins from the real sessions; money shares add exactly to the cabinet's own line."""
        bp = h.get("by_player")
        if not bp:
            return None
        spins = [bp.get(t, {}).get("spins", 0) for t in PLAYER_TYPES]
        real = "cents" in h                            # Pass 9 days keep each type's real wagers; older days split by spins
        wts = [bp.get(t, {}).get("cents", 0) / 100 if real else x * avg_bet for t, x in zip(PLAYER_TYPES, spins)]
        ci = allocate(unit["Coin-In"], wts)
        co = allocate(unit["Coin-Out"], [w * h["rtp"] for w in wts])
        ab = None if real else avg_bet
        rows = [player_row(t, None, bp.get(t, {}).get("players", 0), bp.get(t, {}).get("sessions", 0), spins[i], ci[i], co[i], ab) for i, t in enumerate(PLAYER_TYPES)]
        return rows + [player_total(rows, ab)]

    # ------------------------------------------------------------ newsletter
    def make_newsletter(self, day, rng):
        st = self.state
        recent = [h for h in st["history"] if day - NEWSLETTER_EVERY < h["day"] <= day]
        mine = sum(h["total"]["Net Win"] for h in st["history"])
        standings = [{"name": r["name"], "total": r["total"], "you": False} for r in st["rivals"]]
        standings.append({"name": st["name"], "total": mine, "you": True})
        standings.sort(key=lambda s: -s["total"])
        for i, s in enumerate(standings):
            s["rank"] = i + 1
        per_game = {}
        for h in recent:
            for r in h["rows"]:
                pg = per_game.setdefault(r["Game"], {"game": r["Game"], "net": 0, "units_days": 0, "spins": 0})
                pg["net"] += r["Net Win"]
                pg["units_days"] += r["Units"]
                pg["spins"] += r["Spins"]
        hottest = sorted(per_game.values(), key=lambda p: -(p["net"] / p["units_days"] if p["units_days"] else 0))[:3]
        for p in hottest:
            p["win_per_unit_day"] = xround(p["net"] / p["units_days"]) if p["units_days"] else 0
        posts = [p for h in recent for p in h["posts"]]
        tally = {}
        for p in posts:
            tally[p["theme"]] = tally.get(p["theme"], 0) + 1
        themes = self.data["tags"]["Theme"]
        if tally:
            theme = max(sorted(tally), key=lambda k: tally[k])
            source, by = "influencer", f"{tally[theme]} Influencer post{'s' if tally[theme] != 1 else ''}"
        else:
            names = sorted(themes)
            theme = self._pick(rng, names, [themes[n]["base_demand"] * themes[n]["trend_swing"] for n in names])
            source, by = "market", "Market chatter"
        boost = round(min(1.0, themes[theme]["trend_swing"] * 1.5), 4)
        trend = {"theme": theme, "boost": boost, "from_day": day + 1, "to_day": day + NEWSLETTER_EVERY,
                 "source": "newsletter", "by": by, "origin": source, "posts": tally.get(theme, 0)}
        st["trends"].append(trend)
        fits = [g["game"] for g in self.data["catalog"] if theme in (g["theme1"], g["theme2"])]
        issue = {"day": day, "issue": day // NEWSLETTER_EVERY, "standings": standings, "hottest": hottest,
                 "trend": trend, "fits": fits,
                 "headline": (f"{theme} is about to blow up" if source == "influencer" else f"Players are drifting toward {theme}"),
                 "posts": posts}
        st["newsletters"].append(issue)
        return issue

    # ------------------------------------------------------------ view model
    def floor_view(self):
        st = self.state
        cols, rows, blocked, ent = self.layout()
        tier = st["floor_tier"]
        tiers = [{**t, "owned": t["tier"] <= tier, "unlocked": st["day"] >= t["unlock_day"], "tiles": t["cols"] * t["rows"]} for t in FLOOR_TIERS]
        return {"cols": cols, "rows": rows, "blocked": [{"x": x, "y": y, "kind": k, "coord": coord(x, y)} for (x, y), k in blocked.items()],
                "entrance": {"x": ent[0], "y": ent[1]}, "cashier_queue": {"x": cols - 1, "y": 1},
                "tier": tier, "tier_name": FLOOR_TIERS[tier - 1]["name"], "tiers": tiers,
                "next_tier": tiers[tier] if tier < len(FLOOR_TIERS) else None,
                "carpet": st["carpet"], "carpets": [{**c, "owned": c["id"] in st["carpets_owned"]} for c in CARPETS],
                "name": FLOOR_TIERS[tier - 1]["name"], "tiles": cols * rows, "bet_presets": list(BET_PRESETS),
                "bank_spots": self.bank_spots_view(), "bank_shapes": BANK_SHAPES, "tropes": list(TROPES)}

    def standing(self):
        """Casino & Rivals: your casino's numbers beside the three rival houses (their numbers grow with the days played)."""
        st = self.state
        hist = st["history"]
        played = len(hist)
        floor = self.floor_machines()
        last = hist[-1] if hist else None
        mine_total = sum(h["total"]["Net Win"] for h in hist)
        units_days = sum(h["total"]["Units"] for h in hist)
        my_daily = last["total"]["Net Win"] if last else 0
        high = sum(1 for m in floor if m.get("max_bet", 0) >= 25)
        rep_ = (last["guests"]["played"] / last["guests"]["arrived"]) if last and last["guests"]["arrived"] else None
        carpet = next(c for c in CARPETS if c["id"] == st["carpet"])
        ft = FLOOR_TIERS[st["floor_tier"] - 1]
        rivals = []
        for r in st["rivals"]:
            info = RIVAL_INFO.get(r["name"], {"tagline": "", "high_limit": 0.2, "tier": 1, "units": 6})
            base = dict(RIVALS).get(r["name"], 1000)
            tier = min(len(FLOOR_TIERS), info["tier"] + played // 5)
            t = FLOOR_TIERS[tier - 1]
            units = info["units"] + int(played * 0.6 * base / 1000)
            rivals.append({"name": r["name"], "you": False, "tagline": info["tagline"], "total": r["total"],
                           "daily": int(round(base * (1 + 0.05 * max(played, 1)))), "floor": f"{t['cols']} × {t['rows']}", "floor_tier": tier,
                           "machines": units, "high_limit": info["high_limit"], "win_unit_day": int(round(base * (1 + 0.05 * max(played, 1)) / units))})
        you = {"name": st["name"], "you": True, "tagline": f"{ft['name']} · {carpet['name']} carpet", "total": mine_total, "daily": my_daily,
               "floor": f"{ft['cols']} × {ft['rows']}", "floor_tier": st["floor_tier"], "machines": len(floor),
               "high_limit": round(high / len(floor), 4) if floor else 0.0,
               "win_unit_day": xround(mine_total / units_days) if units_days else 0}
        board = sorted(rivals + [you], key=lambda x: (-x["total"], x["you"]))
        for i, x in enumerate(board):
            x["rank"] = i + 1
        pot = sum(max(0, x["daily"]) for x in board)
        return {"day": st["day"], "days_played": played, "rank": you["rank"], "of": len(board), "board": board,
                "you": {**you, "bankroll": st["bankroll"], "net_win": mine_total, "carpet": carpet["name"], "carpet_tier": carpet["tier"],
                        "floor_name": ft["name"], "high_limit_units": high, "reputation": None if rep_ is None else round(rep_, 4),
                        "market_share": round(max(0, my_daily) / pot, 4) if pot else 0.0}}

    def view(self):
        st = self.state
        day = st["day"]
        reach = self.reach_info()
        cat = []
        for g in self.data["catalog"]:
            cat.append({**g, "unlocked": day >= g["unlock_day"]})
        return {
            "name": st["name"], "slug": st["slug"], "seed": st["seed"], "day": day, "bankroll": st["bankroll"],
            "start_bankroll": st["start_bankroll"],
            "machines": [{**m, "trope": m.get("trope") or TROPE_BY_GAME.get(m.get("game"), "fruit"),
                          "coord": None if m["stored"] else coord(m["x"], m["y"]), "reach": reach.get(m["uid"]),
                          "bet_preset": bet_preset_of(m.get("min_bet"), m.get("max_bet"))} for m in st["machines"]],
            "banks": st.get("banks", []),
            "catalog": cat, "ui_theme": st["ui_theme"],
            "floor": self.floor_view(),
            "bet_presets": list(BET_PRESETS), "bet_steps": list(BET_STEPS), "wallets": WALLETS,
            "last_day": self.last_day_totals(),
            "trends": self.active_trends(day), "history_days": [h["day"] for h in st["history"]],
            "newsletters": [n["day"] for n in st["newsletters"]],
            "upkeep": sum(self.cat[m["game"]]["daily_upkeep"] for m in self.floor_machines()),
            "returning_grandmas": st.get("returning_grandmas", 0), "unsaved": self.dirty,
            "next_newsletter": ((day - 1) // NEWSLETTER_EVERY + 1) * NEWSLETTER_EVERY,
        }
