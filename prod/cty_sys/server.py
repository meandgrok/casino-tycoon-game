#!/usr/bin/env python3
"""Casino Tycoon — Operator Demo v1 local web ROM server.

Usage: python3 server.py --host 127.0.0.1 --port 43400
Env:   CT_MATH_DIR   the 4 cc.sht CSV sheets   (default ../math next to this game folder, shipped in prod/math)
       CT_PIECES_DIR the v1 art kit            (default ../v1/pieces next to this game folder, shipped in prod/v1/pieces)
       CT_SAVES_DIR / CT_EXPORTS_DIR (default rom/saves, rom/exports)
       CT_ART_DIR    uploaded topper / belly art for modular cabinets (default rom/custom-art)
"""
import argparse
import json
import mimetypes
import os
import sys
import threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, unquote

ROM = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROM)
from pathlib import Path  # noqa: E402
import re  # noqa: E402
from ct import data as ctdata, engine, storage, paths, kit as ctkit, walks as ctwalks  # noqa: E402

WEB = os.path.join(ROM, "web")
PIECES = paths.pieces_dir(Path(__file__).resolve().parent)   # CT_PIECES_DIR, else ../v1/pieces next to this game folder
LOCK = threading.Lock()
GAME = {"g": None}
DATA = {"d": None}
KIT = {"k": None, "w": None}
ART_NAME = re.compile(r"[0-9a-f]{20}\.(png|jpg|webp)")


def kit():
    if KIT["k"] is None:
        KIT["k"] = ctkit.load(PIECES)
    return KIT["k"]


def walks():
    if KIT["w"] is None:
        KIT["w"] = ctwalks.load(PIECES)
    return KIT["w"]


def data():
    if DATA["d"] is None:
        DATA["d"] = ctdata.load()
    return DATA["d"]


class Handler(BaseHTTPRequestHandler):
    server_version = "CasinoTycoon/1"

    def log_message(self, fmt, *args):
        if os.environ.get("CT_QUIET") != "1":
            sys.stderr.write("[ct] " + fmt % args + "\n")

    # ---------------------------------------------------------------- utils
    def send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
        raw = body if isinstance(body, bytes) else (json.dumps(body) if ctype.startswith("application/json") else body).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(raw)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        return json.loads(self.rfile.read(n).decode("utf-8") or "{}")

    def game(self):
        g = GAME["g"]
        if g is None:
            raise engine.ActionError("no casino open; start or load one")
        return g

    def static(self, root, rel):
        path = os.path.realpath(os.path.join(root, rel))
        if not path.startswith(os.path.realpath(root) + os.sep) or not os.path.isfile(path):
            return self.send(404, {"error": "not found"})
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        with open(path, "rb") as fh:
            self.send(200, fh.read(), ctype)

    # --------------------------------------------------------------- routes
    def do_GET(self):
        u = urlparse(self.path)
        p = unquote(u.path)
        q = parse_qs(u.query)
        try:
            if p in ("/", "/index.html"):
                return self.static(WEB, "index.html")
            if p.startswith("/web/"):
                return self.static(WEB, p[5:])
            if p.startswith("/pieces/"):
                return self.static(PIECES, p[8:])
            if p.startswith("/custom-art/"):
                name = p[len("/custom-art/"):]
                if not ART_NAME.fullmatch(name):
                    return self.send(404, {"error": "not found"})
                return self.static(storage.art_dir(), name)
            if p == "/api/kit":
                return self.send(200, {"kit": kit()})
            if p == "/api/guest-walks":
                return self.send(200, {"walks": walks()})
            if p == "/api/health":
                d = data()
                return self.send(200, {"ok": True, "rom": "casino-tycoon", "version": "operator-demo-v1",
                                       "math_dir": d["dir"], "catalog": len(d["catalog"]),
                                       "customers": len(d["customers"]),
                                       "open": GAME["g"].state["slug"] if GAME["g"] else None})
            if p == "/api/saves":
                return self.send(200, {"saves": storage.list_saves()})
            with LOCK:
                if p == "/api/state":
                    return self.send(200, {"state": GAME["g"].view() if GAME["g"] else None})
                if p == "/api/save-check":
                    g = self.game()
                    name = (q.get("name", [None])[0] or "").strip() or None
                    slug = engine.slugify(name) if name else g.state["slug"]
                    ex = storage.save_info(slug)
                    return self.send(200, {"exists": ex if ex and g.owns_save != slug else None,
                                           "current": {"name": name or g.state["name"], "slug": slug,
                                                       "day": g.state["day"], "bankroll": g.state["bankroll"]}})
                if p == "/api/machine-review":
                    g = self.game()
                    th = q.get("through", [None])[0]
                    return self.send(200, {"review": g.machine_review(q.get("uid", [None])[0], None if th is None else int(th))})
                if p == "/api/review":
                    g = self.game()
                    day = int(q.get("day", [g.state["day"] - 1])[0])
                    return self.send(200, {"review": g.review(day)})
                if p == "/api/rivals":
                    return self.send(200, {"standing": self.game().standing()})
                if p == "/api/path":
                    g = self.game()
                    a = [int(v) for v in q.get("from", [""])[0].split(",")]
                    b = [int(v) for v in q.get("to", [""])[0].split(",")]
                    return self.send(200, {"path": g.find_path(a, b)})
                if p == "/api/newsletter":
                    g = self.game()
                    day = int(q.get("day", [0])[0])
                    n = next((x for x in g.state["newsletters"] if x["day"] == day), None)
                    if n is None:
                        return self.send(404, {"error": f"no newsletter for Day {day}"})
                    return self.send(200, {"newsletter": n})
                if p == "/api/export.csv":
                    g = self.game()
                    day = int(q.get("day", [g.state["day"] - 1])[0])
                    base, text = storage.export_kpis(g.state, g.review(day))
                    return self.send(200, text, "text/csv; charset=utf-8",
                                     {"Content-Disposition": f'attachment; filename="{base}.csv"', "X-Export-Path": f"exports/{base}.csv"})
            return self.send(404, {"error": "not found"})
        except (engine.ActionError, ValueError, FileNotFoundError) as e:
            return self.send(400, {"error": str(e)})

    def do_POST(self):
        u = urlparse(self.path)
        p = u.path
        try:
            if p == "/api/machine-art":
                return self.upload_art(parse_qs(u.query))
            b = self.body()
            if not isinstance(b, dict):
                raise ValueError("request body must be a JSON object")
            with LOCK:
                if p == "/api/new":
                    GAME["g"] = engine.Game.new(data(), b.get("name"), b.get("seed"), b.get("ui_theme"), b.get("difficulty"))
                    return self.send(200, {"state": GAME["g"].view()})
                if p == "/api/load":
                    slug = b.get("slug")
                    g = engine.Game(data(), storage.load_state(slug))
                    g.owns_save = slug
                    g.migrate_to_banks()
                    g.force_front_facing()
                    GAME["g"] = g
                    return self.send(200, {"state": g.view()})
                g = self.game()
                if p in ("/api/buy", "/api/move", "/api/rotate"):
                    action = {"/api/buy": "buying", "/api/move": "moving", "/api/rotate": "rotating"}[p]
                    if p == "/api/rotate":
                        raise engine.ActionError("Rotating cabinets is no longer supported. Every cabinet faces the viewer.")
                    raise engine.ActionError(f"Single-cabinet {action} is no longer supported. Buy or move a bank on a bank spot.")
                elif p == "/api/buy-bank":
                    m = g.buy_bank(b.get("game"), b.get("spot_id"), b.get("shape"), b.get("trope"))
                elif p == "/api/move-bank":
                    m = g.move_bank(b.get("bank_id"), b.get("spot_id"))
                elif p == "/api/store-bank":
                    m = g.store_bank(b.get("bank_id"))
                elif p == "/api/sell-bank":
                    m = {"refund": g.sell_bank(b.get("bank_id"))}
                elif p == "/api/bank-config":
                    m = g.set_bank_config(b.get("bank_id"), b.get("rtp"), b.get("min_bet"), b.get("max_bet"), b.get("preset"), b.get("trope"))
                elif p == "/api/migrate-banks":
                    m = g.migrate_to_banks()
                elif p in ("/api/store", "/api/sell"):
                    uid = b.get("uid")
                    machine = g.machine(uid)
                    in_bank = machine.get("bank_id") or any(uid in bank.get("uids", []) for bank in g.state.get("banks", []))
                    if in_bank:
                        action = "stored" if p == "/api/store" else "sold"
                        whole = "Store" if p == "/api/store" else "Sell"
                        raise engine.ActionError(f"{uid} belongs to a bank and cannot be {action} separately. {whole} the whole bank instead.")
                    if p == "/api/store":
                        m = g.store(uid)
                    else:
                        m = {"refund": g.sell(uid)}
                elif p == "/api/machine-look":
                    m = g.set_look(b.get("uid"), {k: v for k, v in b.items() if k != "uid"})
                elif p in ("/api/machine-bet", "/api/machine-config"):
                    m = g.set_bet(b.get("uid"), b.get("min_bet"), b.get("max_bet"), b.get("preset"))
                elif p == "/api/expand-floor":
                    m = g.expand_floor(b.get("tier"))
                elif p == "/api/carpet":
                    m = g.set_carpet(b.get("carpet"))
                elif p == "/api/customize":
                    m = {}
                    if "carpet" in b:
                        m["carpet"] = g.set_carpet(b.get("carpet"))
                    if b.get("expand") is True:
                        m["floor"] = g.expand_floor(b.get("tier"))
                    if not m:
                        raise engine.ActionError("send carpet and/or expand: true")
                elif p == "/api/rtp":
                    m = g.set_rtp(b.get("uid"), b.get("rtp"))
                elif p == "/api/run-day":
                    out = g.run_day()
                    return self.send(200, {**out, "state": g.view()})
                elif p == "/api/save":
                    return self.save(g, b)
                else:
                    return self.send(404, {"error": "not found"})
                return self.send(200, {"result": m, "state": g.view()})
        except storage.SaveNotFound as e:
            return self.send(404, {"error": str(e)})
        except (engine.ActionError, ValueError, TypeError, ArithmeticError, FileNotFoundError) as e:
            return self.send(400, {"error": str(e)})

    def upload_art(self, q):
        """POST /api/machine-art?uid=M1&slot=topper|belly with the raw image bytes as the body (PNG, JPG or WebP)."""
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0:
            raise ValueError("upload a PNG, JPG or WebP image")
        if n > storage.MAX_ART_BYTES:
            self.close_connection = True
            raise ValueError("image is larger than 8 MB")
        raw = self.rfile.read(n)
        uid, slot = q.get("uid", [None])[0], q.get("slot", [None])[0]
        with LOCK:
            g = self.game()
            g.check_art_slot(uid, slot)          # bad uid / slot / not modular: refuse before anything is written
            ref = storage.save_art(raw)
            m = g.set_art(uid, slot, ref)
            return self.send(200, {"result": m, "art": ref, "url": f"/custom-art/{ref}", "state": g.view()})

    def save(self, g, b):
        st = g.state
        name = b.get("name")
        if name is not None:
            if not isinstance(name, str) or not name.strip() or len(name.strip()) > 40:
                raise ValueError("casino name must be 1 to 40 characters")
            name = name.strip()
            slug = engine.slugify(name)
        else:
            slug = st["slug"]
        existing = storage.save_info(slug)
        if existing and g.owns_save != slug and b.get("overwrite") is not True:
            return self.send(409, {"error": f"A save named '{slug}' already exists", "exists": existing,
                                   "current": {"name": name or st["name"], "slug": slug, "day": st["day"], "bankroll": st["bankroll"]}})
        if name is not None:
            st["name"], st["slug"] = name, slug
        g.force_front_facing()
        path = storage.save_state(st)
        g.owns_save, g.dirty = slug, False
        rel = os.path.relpath(path, ROM)
        import datetime
        return self.send(200, {"saved": path if rel.startswith("..") else rel, "saved_at": datetime.datetime.now().strftime("%H:%M:%S"), "state": g.view()})


def main():
    ap = argparse.ArgumentParser(description="Casino Tycoon — Operator Demo v1")
    ap.add_argument("--host", default=os.environ.get("CT_HOST", "127.0.0.1"))
    ap.add_argument("--port", type=int, default=int(os.environ.get("CT_PORT", "43420")))  # elle.cty official port
    a = ap.parse_args()
    data()  # fail fast on bad sheets
    kit()   # and on a broken modular kit
    walks()   # and on broken guest walk sheets
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    print(f"Casino Tycoon — Operator Demo v1 on http://{a.host}:{a.port}/  (math: {DATA['d']['dir']})", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
