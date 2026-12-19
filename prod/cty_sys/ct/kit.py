"""The Upright v1 modular cabinet kit: reads v1/pieces/modular/upright-v1/upright.yaml (YAML only).

The browser composites each modular cabinet from the kit's layers (base + tinted body mask + tinted LED mask, inserts warped into
the quads, reels drawn into the reel window). This module only reads and checks the kit and maps its games to catalog titles."""
import os
import re

import yaml

KIT_REL = "modular/upright-v1"
KIT_FILE = "upright.yaml"
ANGLES = ("se", "sw", "nw", "ne")
LAYERS = ("base", "body-mask", "led-mask")
SLOTS = ("topper", "belly")
QUAD_NAMES = ("topper", "reel_window", "belly_glass")
# The four catalog titles on the Upright v1 chassis (the kit's games: block, by slug).
MODULAR_GAMES = ("Dolphin Reef", "Night Market", "Hot Dog Jackpot", "Dust Archive")
HEX = re.compile(r"#[0-9a-fA-F]{6}")


class KitError(ValueError):
    pass


def slug(title):
    return re.sub(r"[^a-z0-9]+", "-", title.lower().replace("&", "and")).strip("-")


def kit_dir(pieces_dir):
    return os.path.join(pieces_dir, KIT_REL)


def layer_files():
    return [f"upright_{a}_{k}.png" for a in ANGLES for k in LAYERS]


def insert_files():
    return [f"inserts/{slug(t)}_{s}.png" for t in MODULAR_GAMES for s in SLOTS]


def load(pieces_dir):
    """The kit as the client needs it: quads, files, defaults, insert sizes and per-title game settings. Raises KitError if broken."""
    d = kit_dir(pieces_dir)
    path = os.path.join(d, KIT_FILE)
    if not os.path.isfile(path):
        raise KitError(f"missing {KIT_REL}/{KIT_FILE}")
    with open(path, encoding="utf-8") as fh:
        y = yaml.safe_load(fh)
    if not isinstance(y, dict) or y.get("kit") != "upright-v1":
        raise KitError(f"{KIT_FILE} is not the upright-v1 kit")
    for f in layer_files():
        if not os.path.isfile(os.path.join(d, f)):
            raise KitError(f"missing {KIT_REL}/{f}")
    quads = {}
    for a in ("se", "sw"):
        q = y["quads"][a]
        for n in QUAD_NAMES:
            pts = q[n]
            if len(pts) != 4 or any(len(p) != 2 for p in pts):
                raise KitError(f"quad {a}.{n} needs 4 corners")
        quads[a] = {n: [[float(v) for v in p] for p in q[n]] for n in QUAD_NAMES}
    games = {}
    for title in MODULAR_GAMES:
        g = y["games"].get(slug(title))
        if not g:
            raise KitError(f"{KIT_FILE} has no game {slug(title)}")
        for k in ("body", "led", "screen_spill"):
            if not HEX.fullmatch(str(g.get(k, ""))):
                raise KitError(f"{slug(title)}.{k} must be #rrggbb")
        for k in ("topper_insert", "belly_insert"):
            if not os.path.isfile(os.path.join(d, g[k])):
                raise KitError(f"missing {KIT_REL}/{g[k]}")
        games[title] = {"slug": slug(title), "body": g["body"].lower(), "led": g["led"].lower(), "spill": g["screen_spill"].lower(),
                        "topper": g["topper_insert"], "belly": g["belly_insert"]}
    return {
        "kit": y["kit"], "path": f"/pieces/{KIT_REL}/", "canvas": [256, 512], "baseline": int(y["anchor"]["bottom_y"]),
        "files": {a: {"base": y["files"][a]["base"], "body_mask": y["files"][a]["body_mask"], "led_mask": y["files"][a]["led_mask"]} for a in ANGLES},
        "quads": quads,
        "insert_size": {"topper": list(y["insert_art"]["topper"]["size"]), "belly": list(y["insert_art"]["belly_glass"]["size"])},
        "default_led": str(y["defaults"]["led"]).lower(),
        "swatches": {"body": [v["body"].lower() for v in y["recolor_examples"].values()], "led": [v["led"].lower() for v in y["recolor_examples"].values()]},
        "games": games,
    }
