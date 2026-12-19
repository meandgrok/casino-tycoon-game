"""Load and validate the four cc.sht math sheets (plain CSV) from the math folder."""
import csv
import os
from decimal import Decimal, ROUND_HALF_UP

from . import paths


SCHEMAS = {
    "casino-tycoon-tags.csv": ["Tag Type", "Tag", "Base Demand", "Trend Swing", "Dev Cost Mult", "Notes"],
    "casino-tycoon-catalog.csv": ["Game", "Provider", "Theme 1", "Theme 2", "Reels", "Mechanics", "Vol",
                                  "Cabinet Art", "Cabinet", "Default RTP", "Min RTP", "Max RTP", "Avg Bet",
                                  "Buy Cost", "Daily Upkeep", "Unlock Day"],
    "casino-tycoon-customers.csv": ["Archetype", "Daily Share", "Preferred Theme", "Preferred Theme 2",
                                    "Preferred Reels", "Preferred Vol", "Avg Bet", "Base Spins",
                                    "Match Bonus Spins", "Bankroll", "Patience", "Special Effect"],
    "casino-tycoon-kpis.csv": ["Game", "Vol", "Units", "Players", "Sessions", "Spins", "Spins/Sess", "Avg Bet",
                               "Coin-In", "Coin-Out", "Net Win", "Hold %", "RTP", "Win/Unit/Day"],
}
KPI_COLUMNS = SCHEMAS["casino-tycoon-kpis.csv"]
VOLS = ["Low", "Med", "Med-High", "High"]
ARCHETYPES = ["Grandma", "Tourist", "High Roller", "Whale", "Influencer"]


class DataError(ValueError):
    pass


def xround(value, places=0):
    """Spreadsheet ROUND (half away from zero), not Python's banker's rounding."""
    q = Decimal(1).scaleb(-places)
    d = Decimal(str(value)).quantize(q, rounding=ROUND_HALF_UP)
    return int(d) if places == 0 else float(d)


def pct(text):
    t = str(text).strip()
    if t.endswith("%"):
        return float(Decimal(t[:-1]) / 100)
    return float(t)


def math_dir():
    return paths.math_dir()


def read_sheet(path, expected):
    if not os.path.isfile(path):
        raise DataError(f"missing sheet {path}")
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    if not rows or rows[0] != expected:
        raise DataError(f"{os.path.basename(path)} header mismatch: {rows[0] if rows else None}")
    out = []
    for i, r in enumerate(rows[1:], start=2):
        if not any(c.strip() for c in r):
            continue
        if len(r) != len(expected):
            raise DataError(f"{os.path.basename(path)} row {i} has {len(r)} cells, expected {len(expected)}")
        if r[0].strip() == "Total":
            continue
        out.append(dict(zip(expected, r)))
    return out


def load(directory=None):
    d = directory or math_dir()
    raw = {name: read_sheet(os.path.join(d, name), cols) for name, cols in SCHEMAS.items()}

    tags = {"Theme": {}, "Mechanic": {}, "Reels": {}, "Cabinet": {}}
    for r in raw["casino-tycoon-tags.csv"]:
        kind = r["Tag Type"]
        if kind not in tags:
            raise DataError(f"unknown tag type {kind}")
        tags[kind][r["Tag"]] = {"tag": r["Tag"], "base_demand": float(r["Base Demand"]),
                                "trend_swing": pct(r["Trend Swing"]), "dev_cost_mult": float(r["Dev Cost Mult"])}

    catalog = []
    for r in raw["casino-tycoon-catalog.csv"]:
        mechs = [m.strip() for m in r["Mechanics"].split(",") if m.strip()]
        # "Ways / Megaways" contains no comma so plain split is safe
        g = {
            "game": r["Game"], "provider": r["Provider"], "theme1": r["Theme 1"], "theme2": r["Theme 2"] or "",
            "reels": int(r["Reels"]), "mechanics": mechs, "vol": r["Vol"], "cabinet_art": r["Cabinet Art"],
            "cabinet": r["Cabinet"], "default_rtp": pct(r["Default RTP"]), "min_rtp": pct(r["Min RTP"]),
            "max_rtp": pct(r["Max RTP"]), "avg_bet": float(r["Avg Bet"]), "buy_cost": int(float(r["Buy Cost"])),
            "daily_upkeep": int(float(r["Daily Upkeep"])), "unlock_day": int(r["Unlock Day"]),
        }
        for t in (g["theme1"], g["theme2"]):
            if t and t not in tags["Theme"]:
                raise DataError(f"{g['game']}: theme {t} not in tags")
        for m in mechs:
            if m not in tags["Mechanic"]:
                raise DataError(f"{g['game']}: mechanic {m} not in tags")
        if f"{g['reels']}-Reel" not in tags["Reels"]:
            raise DataError(f"{g['game']}: reels {g['reels']} not in tags")
        if g["cabinet"] not in tags["Cabinet"]:
            raise DataError(f"{g['game']}: cabinet {g['cabinet']} not in tags")
        if g["vol"] not in VOLS:
            raise DataError(f"{g['game']}: vol {g['vol']}")
        if not (g["min_rtp"] <= g["default_rtp"] <= g["max_rtp"]):
            raise DataError(f"{g['game']}: default RTP outside range")
        catalog.append(g)

    customers = []
    for r in raw["casino-tycoon-customers.csv"]:
        c = {
            "archetype": r["Archetype"], "share": pct(r["Daily Share"]), "theme1": r["Preferred Theme"],
            "theme2": r["Preferred Theme 2"] or "", "reels": r["Preferred Reels"], "vol": r["Preferred Vol"],
            "avg_bet": float(r["Avg Bet"]), "base_spins": int(r["Base Spins"]),
            "bonus_spins": int(r["Match Bonus Spins"]), "bankroll": float(r["Bankroll"]),
            "patience": int(r["Patience"]), "special": r["Special Effect"],
        }
        for t in (c["theme1"], c["theme2"]):
            if t and t not in tags["Theme"]:
                raise DataError(f"{c['archetype']}: theme {t} not in tags")
        if c["reels"] not in tags["Reels"]:
            raise DataError(f"{c['archetype']}: reels {c['reels']} not in tags")
        if c["vol"] not in VOLS:
            raise DataError(f"{c['archetype']}: vol {c['vol']}")
        customers.append(c)
    share = sum(c["share"] for c in customers)
    if abs(share - 1.0) > 1e-6:
        raise DataError(f"customer Daily Share sums to {share}")

    kpi_sample = raw["casino-tycoon-kpis.csv"]
    return {"dir": d, "tags": tags, "catalog": catalog, "customers": customers,
            "kpi_columns": KPI_COLUMNS, "kpi_sample": kpi_sample}
