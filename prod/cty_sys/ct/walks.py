"""The 4-direction guest walk sheets (v2, 4-frame): reads v1/pieces/guest-walks/guests_walk_v2.yaml (YAML only).

Each sheet is a 4x4 grid of 256x512 frames (1024x2048): columns f0..f3 (contact A, passing A, contact B, passing B), rows in the
manifest's row_order. The client picks a row from the guest's on-screen heading and plays cycle_order at 1000 / frame_ms fps
(scaled by day speed)."""
import os

import yaml

WALK_REL = "guest-walks"
WALK_FILE = "guests_walk_v2.yaml"
IDS = ("grandma", "tourist", "influencer", "high-roller", "whale")
ARCH = {"grandma": "Grandma", "tourist": "Tourist", "influencer": "Influencer", "high-roller": "High Roller", "whale": "Whale"}
ROWS = ("se", "sw", "nw", "ne")
# The sheet rows are labelled from the figure's own point of view, mirrored against the floor's (and the cabinets') screen compass:
# the "se" row is painted turned toward the viewer's lower LEFT, "nw" toward the upper RIGHT (checked by eye on all five sheets:
# backpack, beard and cane sides). So a guest heading screen-down-right on the floor (the floor's "se") uses the sheet's "sw" row.
SCREEN_TO_ROW = {"se": "sw", "sw": "se", "nw": "ne", "ne": "nw"}


class WalkError(ValueError):
    pass


def walk_dir(pieces_dir):
    return os.path.join(pieces_dir, WALK_REL)


def load(pieces_dir):
    """The manifest as the client needs it. Raises WalkError if the kit is missing or malformed."""
    d = walk_dir(pieces_dir)
    path = os.path.join(d, WALK_FILE)
    if not os.path.isfile(path):
        raise WalkError(f"missing {WALK_REL}/{WALK_FILE}")
    with open(path, encoding="utf-8") as fh:
        y = yaml.safe_load(fh)
    if not isinstance(y, dict):
        raise WalkError(f"{WALK_FILE} is not a mapping")
    fw, fh_ = (int(v) for v in str(y.get("frame_size", "")).split("x"))
    sw, sh = (int(v) for v in str(y.get("sheet_size", "")).split("x"))
    cols, rows = (int(v) for v in str(y.get("grid", "")).split("x"))
    if (fw * cols, fh_ * rows) != (sw, sh):
        raise WalkError("frame_size x grid does not match sheet_size")
    if tuple(y.get("row_order", ())) != ROWS:
        raise WalkError(f"row_order must be {list(ROWS)}")
    cycle = [int(c) for c in y.get("cycle_order", ())]
    if not cycle or any(c < 0 or c >= cols for c in cycle):
        raise WalkError("cycle_order must index the columns")
    frame_ms = float(y.get("frame_ms", 0))
    if frame_ms <= 0:
        raise WalkError("frame_ms must be a positive number of milliseconds per frame")
    guests = {}
    for g in y.get("guests", ()):
        gid = g.get("id")
        if gid not in IDS:
            continue
        if not os.path.isfile(os.path.join(d, g["sheet"])):
            raise WalkError(f"missing {WALK_REL}/{g['sheet']}")
        guests[ARCH[gid]] = {"id": gid, "sheet": g["sheet"], "pivot": [int(g["foot_pivot"]["x"]), int(g["foot_pivot"]["y"])],
                             "height": int(g.get("sprite_height_px", 0))}
    if set(guests) != set(ARCH.values()):
        raise WalkError(f"{WALK_FILE} must list all five guests")
    return {"path": f"/pieces/{WALK_REL}/", "frame": [fw, fh_], "sheet": [sw, sh], "cols": cols, "rows": list(ROWS),
            "cycle": cycle, "frame_ms": frame_ms, "fps": 1000.0 / frame_ms, "screen_to_row": dict(SCREEN_TO_ROW), "guests": guests}
