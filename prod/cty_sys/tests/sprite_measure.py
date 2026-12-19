"""Measure the art kit's cabinet sprites so the floor projection can be checked against them (needs Pillow + numpy)."""
import os

import sys

ROM = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROM)
from ct import paths  # noqa: E402

PIECES = paths.pieces_dir(ROM)
ARTS = ["wire-garden", "moon-pawnshop", "static-hour", "lost-and-found", "brass-arch"]
FACINGS = ["se", "sw", "nw", "ne"]


def available():
    try:
        import numpy, PIL  # noqa: F401
        return True
    except ImportError:
        return False


def footprint(path):
    """Base diamond of one 256x512 cabinet sprite: left foot corner, front (bottom) vertex, right foot corner.
    The back vertex is the parallelogram's fourth point. Returns pixel numbers in sprite space."""
    import numpy as np
    from PIL import Image
    a = np.array(Image.open(path).convert("RGBA"))[:, :, 3] > 128
    ys, xs = np.where(a)
    x0, x1, bot = int(xs.min()), int(xs.max()), int(ys.max())

    def lowest(lo, hi):
        yy, xx = np.where(a[:, lo:hi]); i = int(yy.argmax()); return int(xx[i]) + lo, int(yy[i])
    L, R = lowest(x0, x0 + 14), lowest(x1 - 13, x1 + 1)
    xb = int(xs[ys == bot].mean())
    wd, hd = R[0] - L[0], bot - (L[1] + R[1] - bot)
    return {"left": L, "front": (xb, bot), "right": R, "width": wd, "height": hd, "aspect": hd / wd,
            "slope_left": (bot - L[1]) / (xb - L[0]), "slope_right": (bot - R[1]) / (R[0] - xb),
            "centre_y": bot - hd / 2}


def measure_all(pieces=PIECES):
    rows = {f"{a}_{f}": footprint(os.path.join(pieces, f"cabinet_{a}_{f}.png")) for a in ARTS for f in FACINGS}
    n = len(rows)
    mean = lambda k: sum(r[k] for r in rows.values()) / n
    return {"count": n, "aspect": mean("aspect"), "width": mean("width"), "height": mean("height"), "centre_y": mean("centre_y"),
            "front_row": max(r["front"][1] for r in rows.values()), "rows": rows}


def guest_boxes(pieces=PIECES):
    """Opaque box of each guest over all 16 frames of its v2 walk sheet (frame space, 256x512)."""
    import numpy as np
    from PIL import Image
    out = {}
    for n in ("grandma", "tourist", "influencer", "high-roller", "whale"):
        a = np.array(Image.open(os.path.join(pieces, "guest-walks", f"{n}_v2_walk_sheet.png")).convert("RGBA"))[:, :, 3] > 40
        fr = [a[r * 512:(r + 1) * 512, c * 256:(c + 1) * 256] for r in range(4) for c in range(4)]
        bx = [(np.where(f)[1].min(), np.where(f)[1].max(), np.where(f)[0].min(), np.where(f)[0].max()) for f in fr]
        out[n] = {"size": fr[0].shape[::-1], "x0": int(min(b[0] for b in bx)), "x1": int(max(b[1] for b in bx)),
                  "top": int(min(b[2] for b in bx)), "bottom": int(max(b[3] for b in bx))}
    return out


def edge_slopes(pieces=PIECES):
    """dy/dx of the painted base edges (left and right of the front vertex) for every bespoke cabinet sprite and the four Upright v1 bases.
    This is what the carpet's tile edges have to run parallel to. Returns (all slopes, upright-only slopes)."""
    import numpy as np
    from PIL import Image
    files = [os.path.join(pieces, f"cabinet_{a}_{f}.png") for a in ARTS for f in FACINGS]
    files += [os.path.join(pieces, "modular", "upright-v1", f"upright_{f}_base.png") for f in FACINGS]
    out, upright = [], []
    for path in files:
        a = np.array(Image.open(path).convert("RGBA"))[:, :, 3] > 128
        W = a.shape[1]; ys = np.full(W, -1)
        for x in range(W):
            c = np.where(a[:, x])[0]
            if len(c):
                ys[x] = c.max()
        xs = np.where(ys >= 0)[0]; top = ys.max(); fv = int(np.mean(np.where(ys >= top - 1)[0])); L, R = int(xs.min()), int(xs.max())
        got = []
        for lo, hi, ok in ((L, fv, fv - L > 20), (fv, R, R - fv > 20)):
            if ok:
                a0, a1 = int(lo + 0.2 * (hi - lo)), int(hi - 0.2 * (hi - lo)); xx = np.arange(a0, a1 + 1); v = ys[a0:a1 + 1]; m = v >= 0
                got.append(abs(float(np.polyfit(xx[m], v[m], 1)[0])))
        out += got
        if "upright" in os.path.basename(path):
            upright += got
    return out, upright


def base_diamond(path, row=420):
    """Pass 8 (true-iso art): the painted base diamond from the bottom of the silhouette. Below `row` only the base is painted, so its
    left / right corners are the extreme columns there (lowest pixel of each), the front vertex is the last painted row, and the back
    vertex closes the parallelogram. Pixel indices in sprite space (256x512)."""
    import numpy as np
    from PIL import Image
    a = np.array(Image.open(path).convert("RGBA"))[:, :, 3] > 128
    ys, xs = np.where(a[row:]); ys = ys + row
    x0, x1 = int(xs.min()), int(xs.max())
    ly, ry, fy = int(ys[xs <= x0 + 1].max()), int(ys[xs >= x1 - 1].max()), int(ys.max())
    fx = float(xs[ys == fy].mean())
    back = ly + ry - fy
    return {"left": (x0, ly), "right": (x1, ry), "front": (fx, fy), "width": x1 - x0, "height": fy - back,
            "centre": ((x0 + x1) / 2, (fy + back) / 2), "slope_left": (fy - ly) / max(1, fx - x0), "slope_right": (fy - ry) / max(1, x1 - fx)}


def bespoke_files(pieces=PIECES):
    return [os.path.join(pieces, f"cabinet_{a}_{f}.png") for a in ARTS for f in FACINGS]


def upright_files(pieces=PIECES):
    return [os.path.join(pieces, "modular", "upright-v1", f"upright_{f}_base.png") for f in FACINGS]
