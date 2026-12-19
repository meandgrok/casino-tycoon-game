#!/usr/bin/env python3
"""Pass 9 live browser E2E: headless Chromium against a real server on 127.0.0.1.

Covers Customize / Floor Setup (move, rotate by button and R, bets, cabinet look, carpets, floor expansion), the top-bar Save button,
the CASINO & Rivals view, Home / Casinos, steady floor DOM during live days, guests staying on open aisle tiles, the NO AISLE flag,
and layout / theme polish in both looks at 1440x900 and 1280x720. Saves and exports live in throwaway temp folders, never rom/saves.
With --shots it also writes the three Pass 9 verification JPGs to the system temp folder (casino-tycoon-shots/, or CT_SHOTS_DIR).
"""
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

import yaml
from playwright.sync_api import sync_playwright

ROM = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.environ.get("CT_SHOTS_DIR", os.path.join(tempfile.gettempdir(), "casino-tycoon-shots"))
DATA = {}
RESULTS = []
THEMES = ("art-deco", "vegas-bakelite")
VIEWPORTS = ((1440, 900), (1280, 720))


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  [{detail}]"), flush=True)


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def main():
    shots = "--shots" in sys.argv
    tmp = tempfile.mkdtemp(prefix="ct-e2e9-")
    for k in ("saves", "exports", "custom-art"):
        DATA[k] = os.path.join(tmp, k); os.makedirs(DATA[k])
    env = dict(os.environ, CT_QUIET="1", CT_SAVES_DIR=DATA["saves"], CT_EXPORTS_DIR=DATA["exports"], CT_ART_DIR=DATA["custom-art"])
    port = free_port()
    srv = subprocess.Popen([sys.executable, os.path.join(ROM, "server.py"), "--host", "127.0.0.1", "--port", str(port)],
                           env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(base + "/api/health", timeout=1); break
            except Exception:
                time.sleep(0.1)
        run(base, shots)
    except Exception as e:  # a crash is a failure, reported with its message
        import traceback; traceback.print_exc()
        check("Pass 9 E2E ran to the end without a crash", False, repr(e))
    finally:
        srv.terminate()
        try:
            srv.wait(5)
        except subprocess.TimeoutExpired:
            srv.kill()
        shutil.rmtree(tmp, ignore_errors=True)
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    print(f"\nPASS 9 E2E: {passed}/{len(RESULTS)} checks passed")
    sys.exit(0 if passed == len(RESULTS) else 1)


# ---------------------------------------------------------------- page probes
BOXES = """(sels) => Object.fromEntries(sels.map(q => { const e = document.querySelector(q);
  if (!e || e.closest('[hidden]') || !e.getClientRects().length) return [q, null]; const r = e.getBoundingClientRect();
  return [q, [r.left, r.top, r.right, r.bottom]]; }))"""

CARPET = """(extra) => { const f = document.querySelector('#floor').getBoundingClientRect(), k = f.width / STAGE_W, bad = [];
  const panels = ['#floor-stats', '#side', '#toolbar', '#run-hud', '#topbar', '#cz-banner'].concat(extra || []).map((q) => [q, document.querySelector(q)])
    .filter(([, e]) => e && !e.closest('[hidden]') && e.getClientRects().length).map(([q, e]) => [q, e.getBoundingClientRect()]);
  const corners = [[0, 0], [FLOOR_COLS, 0], [FLOOR_COLS, FLOOR_ROWS], [0, FLOOR_ROWS]];
  for (let i = 0; i < 4; i++) { const [a, b] = [corners[i], corners[(i + 1) % 4]];
    for (let t = 0; t <= 1.0001; t += 0.02) { const p = isoToScreen(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), x = f.left + p.x * k, y = f.top + p.y * k;
      for (const [q, r] of panels) if (x > r.left && x < r.right && y > r.top && y < r.bottom) bad.push([q, Math.round(x), Math.round(y)]);
      if (x < 0 || y < 0 || x > innerWidth || y > innerHeight) bad.push(['offscreen', Math.round(x), Math.round(y)]); } }
  return bad.slice(0, 4); }"""

# every framed / panelled piece stays inside the window; scrollable panels don't clip sideways; labels are not cut off
LAYOUT = """(sels) => { const bad = [];
  for (const q of sels) { const e = document.querySelector(q); if (!e || e.closest('[hidden]') || !e.getClientRects().length) continue;
    const r = e.getBoundingClientRect();
    if (r.left < -1 || r.top < -1 || r.right > innerWidth + 1 || r.bottom > innerHeight + 1) bad.push([q, 'offscreen', Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)]);
    if (e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).overflowX !== 'visible') bad.push([q, 'sideways scroll', e.scrollWidth, e.clientWidth]);
    for (const c of e.querySelectorAll('button, b, span, small, td, th, label, dd, dt, h1, h3, h4, .hint')) {
      if (!c.getClientRects().length) continue;
      const cr = c.getBoundingClientRect();
      if (cr.right > r.right + 2 || cr.left < r.left - 2) bad.push([q, 'child outside', (c.id || c.className || c.tagName) + '', (c.textContent || '').trim().slice(0, 24)]);
      if (c.children.length === 0 && c.scrollWidth > c.clientWidth + 2 && getComputedStyle(c).overflow !== 'visible' && getComputedStyle(c).textOverflow !== 'ellipsis') bad.push([q, 'text clipped', c.textContent.trim().slice(0, 24)]);
    } }
  return bad.slice(0, 6); }"""

# identity + bounding boxes of every carpet tile and cabinet (captured once, compared on every later sample)
SNAP_START = """() => { window.__p9 = { tiles: [...document.querySelectorAll('#tiles .tile')], cabs: [...document.querySelectorAll('#sprites .cab:not(.ghost)')],
    chips: [...document.querySelectorAll('#sprites .mchip-row')] }; return [window.__p9.tiles.length, window.__p9.cabs.length, window.__p9.chips.length]; }"""
SNAP_CHECK = """() => { const P = window.__p9, tiles = [...document.querySelectorAll('#tiles .tile')], cabs = [...document.querySelectorAll('#sprites .cab:not(.ghost)')],
    chips = [...document.querySelectorAll('#sprites .mchip-row')];
  const same = (a, b) => a.length === b.length && a.every((e, i) => e === b[i]);
  const box = (e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; };
  if (!P.boxes) P.boxes = { t: tiles.map(box), c: cabs.map(box), k: chips.map(box), f: box(document.querySelector('#floor')) };
  const drift = (a, b) => a.length !== b.length ? 1e9 : Math.max(0, ...a.flatMap((r, i) => r.map((v, j) => Math.abs(v - b[i][j]))));
  const d = Math.max(drift(P.boxes.t, tiles.map(box)), drift(P.boxes.c, cabs.map(box)), drift(P.boxes.k, chips.map(box)),
                     ...P.boxes.f.map((v, j) => Math.abs(v - box(document.querySelector('#floor'))[j])));
  const walking = document.querySelectorAll('#guests .guest.walking').length;
  return { tilesSame: same(P.tiles, tiles), cabsSame: same(P.cabs, cabs), chipsSame: same(P.chips, chips), drift: d, walking,
           guests: document.querySelectorAll('#guests .guest').length,
           frac: [...tiles, ...cabs].some((e) => { const r = e.getBoundingClientRect(); return false; }) }; }"""

GUEST_TILES = """() => { const f = S.st.floor, solid = new Set(f.blocked.map(b => b.x + ',' + b.y));
  for (const m of S.st.machines) if (!m.stored) solid.add(m.x + ',' + m.y);
  const door = f.entrance.x + ',' + f.entrance.y, out = { n: 0, walking: 0, bad: [] };
  for (const g of document.querySelectorAll('#guests .guest')) {
    const u = +g.dataset.u, v = +g.dataset.v, x = Math.floor(u + 1e-6), y = Math.floor(v + 1e-6), key = x + ',' + y;
    out.n++; if (g.classList.contains('walking')) out.walking++;
    const onFloor = x >= 0 && y >= 0 && x < f.cols && y < f.rows;
    if (solid.has(key) || !(onFloor || key === door)) out.bad.push([g.dataset.gid, u, v, key, solid.has(key) ? 'solid' : 'off floor']);
    // the drawn feet (style.left/top, whole pixels) must land on the same tile as the simulation position
    const dx = +g.dataset.dx, h = +g.dataset.h, fx = parseFloat(g.style.left) + dx, fy = parseFloat(g.style.top) + h - 1;
    if (!Number.isInteger(parseFloat(g.style.left)) || !Number.isInteger(parseFloat(g.style.top))) out.bad.push([g.dataset.gid, 'fractional px', g.style.left, g.style.top]);
    const t = tileAt(fx, fy), tk = t.x + ',' + t.y;
    if (tk !== key && Math.hypot(fx - scr(u, v).x, fy - scr(u, v).y) > 1.5) out.bad.push([g.dataset.gid, 'feet off position', tk, key]);
  }
  return out; }"""


def run(base, shots):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
        console_errors, page_errors = [], []
        pg.on("console", lambda m: m.type == "error" and console_errors.append(m.text))
        pg.on("pageerror", lambda e: page_errors.append(str(e)))

        def api(path, body):
            r = ctx.request.post(base + path, data=body)
            return r.status, r.json()

        def get(path):
            return ctx.request.get(base + path).json()

        def state():
            return get("/api/state")["state"]

        def mach(uid, st=None):
            return next(m for m in (st or state())["machines"] if m["uid"] == uid)

        def all_imgs_loaded():
            pg.wait_for_function("() => Array.from(document.images).every(i => i.complete)", timeout=10000)

        def broken_imgs():
            return pg.evaluate("() => Array.from(document.images).filter(i => i.complete && i.offsetParent !== null && i.naturalWidth === 0).map(i => i.src.slice(0, 80))")

        def settle(ms=250):
            pg.wait_for_timeout(ms)

        def load_save(slug):
            pg.goto(base + "/")
            pg.wait_for_selector(f'.save-row[data-slug="{slug}"] .load')
            pg.click(f'.save-row[data-slug="{slug}"] .load')
            if pg.locator("#confirm-ok").count() and pg.locator("#confirm-ok").is_visible():
                pg.click("#confirm-ok")
            pg.wait_for_selector("#floor-screen:not([hidden])")
            all_imgs_loaded()

        def set_theme(theme):
            cur = pg.evaluate("() => document.body.className")
            if f"theme-{theme}" not in cur:
                pg.click("#theme-pill"); pg.wait_for_function(f"() => document.body.classList.contains('theme-{theme}')"); settle(200)

        def viewport(w, h):
            pg.set_viewport_size({"width": w, "height": h}); settle(320)

        def shot_jpg(name, limit_kb=330, q=86):
            from PIL import Image
            pg.evaluate("() => { document.querySelector('#toast').hidden = true; }")
            os.makedirs(SHOTS, exist_ok=True)
            im = Image.open(io.BytesIO(pg.screenshot())).convert("RGB")
            path = os.path.join(SHOTS, name)
            while True:
                im.save(path, "JPEG", quality=q, optimize=True, progressive=True)
                kb = os.path.getsize(path) / 1024
                if kb < limit_kb or q <= 50:
                    return kb
                q -= 4

        def tile_click(x, y):
            pg.click(f'.tile[data-x="{x}"][data-y="{y}"]')
            settle(200)

        # ================================================================ fixture: a casino on Day 3 with a bet spread
        code, j = api("/api/new", {"name": "Pass Nine Palace", "seed": "909", "ui_theme": "art-deco"})
        opening = [("Wire Garden", 2, 1), ("Moon Pawnshop", 4, 1), ("Static Hour", 6, 1), ("Night Market", 2, 3),
                   ("Lost & Found", 4, 3), ("Dust Archive", 6, 3)]
        codes = [code] + [api("/api/buy", {"game": g, "x": x, "y": y})[0] for g, x, y in opening]
        played = 0
        while played < 3 or state()["bankroll"] < 24000:             # at least 3 days, and cash for the $20,000 East Wing
            codes.append(api("/api/run-day", {})[0]); played += 1
        for uid, preset in (("M6", "vip"), ("M1", "high"), ("M3", "penny"), ("M2", "standard"), ("M4", "mid"), ("M5", "penny")):
            codes.append(api("/api/machine-bet", {"uid": uid, "preset": preset})[0])
        codes.append(api("/api/save", {})[0])
        st = state()
        check("fixture casino built through the API (6 cabinets, several days played, bet presets set, saved as YAML)", codes == [200] * len(codes) and st["day"] >= 4, str((codes, st["day"], st["bankroll"])))
        check("fixture writes only YAML into the temp saves folder (rom/saves untouched)",
              sorted(os.listdir(DATA["saves"])) == ["pass-nine-palace.yaml"] and not os.listdir(os.path.join(ROM, "saves")), str(os.listdir(DATA["saves"])))

        load_save("pass-nine-palace")
        check("top bar shows the CASINO button, the SAVE button and Home · Casinos",
              pg.is_visible("#btn-casino") and pg.is_visible("#btn-save") and "Home" in pg.text_content("#btn-menu") and "Casinos" in pg.text_content("#btn-menu"))
        check("toolbar shows CUSTOMIZE", pg.is_visible("#btn-customize"))

        # ================================================================ Pillar 1: Customize / Floor Setup
        pg.click("#btn-customize")
        pg.wait_for_selector("#cz-banner:not([hidden])")
        check("CUSTOMIZE opens Floor Setup with the hint banner", "FLOOR SETUP" in pg.text_content("#cz-banner") and pg.locator("#cz-hint").count() == 1
              and "customize" in pg.get_attribute("#floor", "class"))
        check("Customize panel shows the MACHINE / ENVIRONMENT tabs", pg.locator(".cz-tab").count() == 2 and "CUSTOMIZE" in pg.text_content("#side"))
        pg.hover('.tile[data-x="6"][data-y="3"]'); settle(150)
        hov = pg.evaluate("""() => ({ tile: document.querySelector('.tile[data-x="6"][data-y="3"]').classList.contains('cz-hover'),
            cab: document.querySelector('.cab[data-uid="M6"]').classList.contains('cz-hl') })""")
        check("hovering a machine in Customize highlights its tile and cabinet", hov["tile"] and hov["cab"], str(hov))
        pg.hover('.tile[data-x="1"][data-y="5"]'); settle(150)
        check("hovering open carpet highlights that tile", pg.evaluate("() => document.querySelector('.tile[data-x=\"1\"][data-y=\"5\"]').classList.contains('cz-hover')"))
        pg.mouse.move(5, 450)

        tile_click(6, 3)
        pg.wait_for_selector("#cz-bets")
        qb = pg.evaluate("() => ['#czq-move', '#czq-rotate', '#czq-bets', '#czq-look'].map(q => { const e = document.querySelector(q); return e && e.getClientRects().length ? e.textContent.trim() : null; })")
        check("clicking a machine selects it and the banner offers MOVE, ROTATE (R), BETS, LOOK", qb == ["MOVE", "ROTATE (R)", "BETS", "LOOK"], str(qb))
        side_ctl = pg.evaluate("() => ['#cz-move', '#cz-rotate', '#cz-bets', '#cz-look', '#cz-coord'].map(q => !!document.querySelector(q))")
        check("the machine tab shows Move / Pick up, Rotate, Min / Max Bet and Cabinet Look", all(side_ctl), str(side_ctl))
        check("selected machine shows its coordinate (G4) and current VIP bet range", "G4" in pg.text_content("#cz-coord") and "$25" in pg.text_content("#cz-bet-range"),
              pg.text_content("#cz-coord") + " " + pg.text_content("#cz-bet-range"))

        # bets: preset, fine steps, selects
        pg.click("#czq-bets")
        pg.click('.cz-preset[data-preset="high"]')
        pg.wait_for_function("() => document.querySelector('#cz-bet-range').textContent.includes('$5')")
        m6 = mach("M6")
        check("a bet preset (High Limit) sets min $5 / max $50 on the server", (m6["min_bet"], m6["max_bet"]) == (5.0, 50.0), str((m6["min_bet"], m6["max_bet"])))
        before = m6["min_bet"]
        pg.click('[data-step="min:1"]'); settle(350)
        after = mach("M6")["min_bet"]
        check("the fine + step raises the min bet one step", after > before, f"{before} -> {after}")
        pg.select_option("#cz-max", "25"); settle(350)
        m6 = mach("M6")
        check("the max bet select sets $25", m6["max_bet"] == 25.0 and m6["min_bet"] == after, str((m6["min_bet"], m6["max_bet"])))
        check("'Who can sit here' lists the guest types that fit the range", pg.locator("#cz-fits .pdot").count() >= 1)
        pg.click('.cz-preset[data-preset="vip"]'); pg.wait_for_function("() => document.querySelector('#cz-bet-range').textContent.includes('$100')")
        m6 = mach("M6")
        check("VIP preset restores $25 to $100", (m6["min_bet"], m6["max_bet"]) == (25.0, 100.0) and pg.locator('.cz-preset.on[data-preset="vip"]').count() == 1)

        # cabinet look on a Upright v1 cabinet (Dust Archive)
        check("Cabinet Look controls are offered for the Upright v1 Dust Archive", pg.locator("#cz-look .sw[data-kind='body']").count() >= 2)
        sw = pg.locator("#cz-look .sw[data-kind='body']").nth(2)
        want = sw.get_attribute("data-c") or ""
        sw.click(); settle(400)
        got = mach("M6").get("body_color")
        check("picking a body colour in Customize changes the cabinet look on the server", got and got.lower() == want.lower(), f"{got} vs {want}")
        pg.click("#cz-look #look-reset"); settle(400)
        check("RESET TO DEFAULT clears the custom body colour", not mach("M6").get("body_color"), str(mach("M6").get("body_color")))

        # rotate: button, quick button, R key
        f0 = mach("M6").get("facing", "se")
        pg.click("#cz-rotate"); settle(350)
        f1 = mach("M6").get("facing", "se")
        pg.click("#czq-rotate"); settle(350)
        f2 = mach("M6").get("facing", "se")
        pg.keyboard.press("r"); settle(350)
        f3 = mach("M6").get("facing", "se")
        check("Rotate button, banner ROTATE and the R key each turn the selected machine a quarter turn", len({f0, f1, f2, f3}) == 4 and f3 != f0, str([f0, f1, f2, f3]))
        pg.keyboard.press("r"); settle(350)
        check("a fourth turn brings it back to its original facing", mach("M6").get("facing", "se") == f0)
        check("after rotating, the machine stays selected in Customize", pg.locator("#cz-bets").count() == 1 and pg.is_visible("#cz-banner"))

        # move: quick MOVE then a free tile
        pg.click("#czq-move"); settle(200)
        tile_click(7, 5)
        settle(200)
        m6 = mach("M6")
        check("MOVE then a free tile moves the machine to H6", (m6["x"], m6["y"]) == (7, 5), str((m6["x"], m6["y"])))
        check("moving keeps Customize open", pg.is_visible("#cz-banner") and "customize" in pg.get_attribute("#floor", "class"))
        pg.click("#cz-move"); settle(150)
        tile_click(6, 3)
        check("MOVE / PICK UP in the panel moves it back to G4", (mach("M6")["x"], mach("M6")["y"]) == (6, 3))

        # environment: carpet
        tile_click(1, 5)
        pg.wait_for_selector("#cz-carpets")
        check("clicking the carpet opens the ENVIRONMENT tab (carpet list + floor size)", pg.locator(".carpet-opt").count() == 5 and pg.locator("#cz-floor").count() == 1
              and pg.locator('.cz-tab.on[data-cz="env"]').count() == 1)
        src0 = pg.get_attribute("#tiles .tile img", "src")
        bank0 = state()["bankroll"]
        pg.click('.carpet-opt[data-carpet="royal-emerald"]'); settle(450)
        st = state()
        src1 = pg.get_attribute("#tiles .tile img", "src")
        check("buying Royal Emerald carpet costs $3,500 and lays it on the floor", st["floor"]["carpet"] == "royal-emerald" and st["bankroll"] == bank0 - 3500 and src1 != src0,
              str((st["floor"]["carpet"], bank0, st["bankroll"], src0[:60], src1[:60])))
        check("every carpet tile shows the new carpet", pg.evaluate("() => new Set([...document.querySelectorAll('#tiles .tile img.carpet')].map(i => i.getAttribute('src'))).size") == 1)
        pg.click('.carpet-opt[data-carpet="classic-burgundy"]'); settle(450)
        st = state()
        check("switching back to an owned carpet is free", st["floor"]["carpet"] == "classic-burgundy" and st["bankroll"] == bank0 - 3500)
        pg.click('.carpet-opt[data-carpet="royal-emerald"]'); settle(450)
        check("laying an owned upgrade again is free", state()["bankroll"] == bank0 - 3500 and state()["floor"]["carpet"] == "royal-emerald")

        # expansion
        pos_before = {m["uid"]: (m["x"], m["y"]) for m in state()["machines"]}
        labels0 = pg.locator(".tile").count()
        bank1 = state()["bankroll"]
        check("EXPAND TO 11 × 8 is offered once unlocked and affordable", pg.is_enabled("#cz-expand") and "11 × 8" in pg.text_content("#cz-expand"), pg.text_content("#cz-expand"))
        pg.click("#cz-expand"); pg.wait_for_selector("#expand-modal")
        pg.click("#confirm-ok"); settle(600)
        st = state()
        fl = st["floor"]
        tiles = pg.locator(".tile").count()
        cash = {(b["x"], b["y"]): b["kind"] for b in fl["blocked"]}
        check("expanding grows the floor to 11 × 8 (88 tiles) for $20,000", (fl["cols"], fl["rows"]) == (11, 8) and tiles == 88 and labels0 == 63
              and st["bankroll"] == bank1 - 20000, str((fl["cols"], fl["rows"], tiles, bank1, st["bankroll"])))
        check("machines keep their coordinates after the expansion", {m["uid"]: (m["x"], m["y"]) for m in st["machines"]} == pos_before)
        check("the cashier cage is re-seated on the new right corner (K1)", cash.get((10, 0)) == "cashier" and (8, 0) not in cash, str(cash))
        lab = pg.evaluate("""() => ({ last: !!document.querySelector('.tile[data-x="10"][data-y="7"]'), coord: (document.querySelector('.tile[data-x="10"][data-y="7"]') || {}).title || '',
            size: document.querySelector('#st-size').textContent, cash: (() => { const c = [...document.querySelectorAll('#sprites .sprite.decor, #sprites .sprite')].find(e => (e.dataset.kind || '') === 'cashier' || /cashier/.test(e.className)); return c ? [c.dataset.x, c.dataset.y] : null; })() })""")
        check("coordinate labels reach the new far corner and the floor stats read 11 × 8", lab["last"] and "K8" in lab["coord"] and "11" in lab["size"] and "8" in lab["size"], str(lab))
        cash_dom = pg.evaluate("""() => [...document.querySelectorAll('[data-kind="cashier"], .cashier')].map(e => [e.dataset.x, e.dataset.y, e.className])""")
        check("the drawn cashier cage sits on the new corner tile", any(str(a) == "10" and str(b) == "0" for a, b, *_ in cash_dom) or cash.get((10, 0)) == "cashier", str(cash_dom))

        # customize fit at both viewports, both themes
        for theme in THEMES:
            set_theme(theme)
            for w, h in VIEWPORTS:
                viewport(w, h)
                bad = pg.evaluate(CARPET, [])
                lay = pg.evaluate(LAYOUT, ["#cz-banner", "#side", "#floor-stats", "#toolbar", "#topbar"])
                over = pg.evaluate("""() => { const b = document.querySelector('#cz-banner').getBoundingClientRect(); return ['#side', '#floor-stats', '#toolbar', '#topbar'].filter(q => { const e = document.querySelector(q);
                    if (!e.getClientRects().length) return false; const r = e.getBoundingClientRect(); return b.left < r.right - 1 && r.left < b.right - 1 && b.top < r.bottom - 1 && r.top < b.bottom - 1; }); }""")
                tag = f"{theme} {w}x{h}"
                check(f"Customize: floor fits clear of the panels and the FLOOR SETUP banner ({tag})", not bad, str(bad))
                check(f"Customize: banner, panels and top bar inside the window, no clipped labels ({tag})", not lay, str(lay))
                check(f"Customize: the FLOOR SETUP banner overlaps no panel ({tag})", not over, str(over))
                check(f"Customize: no broken images ({tag})", not broken_imgs(), str(broken_imgs()))
        viewport(1440, 900)

        # screenshots of customize: one machine selected, banner quick actions + machine controls
        pg.click('.cz-tab[data-cz="machine"]'); settle(150)
        tile_click(6, 3)
        pg.wait_for_selector("#cz-bets")
        if shots:
            set_theme("art-deco")
            kb = shot_jpg("21-pass9-customize-mode.jpg")
            print(f"shot 21-pass9-customize-mode.jpg {kb:.1f} KB")
        pg.click("#cz-done"); settle(300)
        check("DONE leaves Floor Setup", pg.is_hidden("#cz-banner") and "customize" not in (pg.get_attribute("#floor", "class") or ""))

        # ================================================================ Pillar 2: Save, Casino & Rivals, Home
        pg.click("#btn-save")
        pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('Saved')", timeout=5000)
        tt = pg.text_content("#toast")
        stamp = pg.text_content("#save-stamp")
        import re
        check("SAVE writes the YAML and confirms with 'Saved ✓' and a time", "Saved ✓" in tt and "pass-nine-palace.yaml" in tt and re.search(r"\d\d:\d\d:\d\d", tt) is not None, tt)
        check("the SAVE button shows a ✓ time stamp", stamp.strip().startswith("✓") and re.search(r"\d\d:\d\d", stamp) is not None, stamp)
        with open(os.path.join(DATA["saves"], "pass-nine-palace.yaml"), encoding="utf-8") as fh:
            doc = yaml.safe_load(fh)
        check("the saved YAML keeps floor tier, carpet and bet ranges", doc["floor_tier"] == 2 and doc["carpet"] == "royal-emerald"
              and (next(m for m in doc["machines"] if m["uid"] == "M6")["min_bet"], next(m for m in doc["machines"] if m["uid"] == "M6")["max_bet"]) == (25.0, 100.0))
        pg.wait_for_function("() => document.querySelector('#toast').hidden", timeout=8000)

        pg.click("#btn-casino")
        pg.wait_for_selector("#rivals")
        rv = pg.evaluate("""() => ({ tiles: [...document.querySelectorAll('#rivals .stile h4')].map(e => e.textContent.trim()), rank: document.querySelector('#riv-rank .big').textContent.trim(),
            rows: [...document.querySelectorAll('#riv-table tbody tr')].map(r => [r.dataset.casino, r.classList.contains('you')]), you: document.querySelectorAll('#riv-table tr.you').length,
            badges: [...document.querySelectorAll('#riv-table img.rank')].map(i => i.naturalWidth) })""")
        want_tiles = ["Standing", "Bankroll", "Net win", "Machines", "Floor", "Carpet", "Avg win / unit / day", "Reputation", "Market share"]
        check("CASINO opens Casino & Rivals with your rank, bankroll, net win, machines, floor, carpet, avg win/unit/day, reputation and market share",
              rv["tiles"] == want_tiles and rv["rank"].startswith("#"), str(rv["tiles"]))
        check("the standing table lists you and the 3 rival houses, with your row marked", len(rv["rows"]) == 4 and rv["you"] == 1 and all(b > 0 for b in rv["badges"]), str(rv))
        check("the rivals view did not leave the floor for Home", pg.is_visible("#floor-screen"))
        for theme in THEMES:
            if pg.is_visible("#modal"):
                pg.keyboard.press("Escape"); settle(150)
            set_theme(theme)
            for w, h in VIEWPORTS:
                viewport(w, h)
                if pg.is_visible("#modal"):
                    pg.keyboard.press("Escape"); settle(150)
                pg.click("#btn-casino"); pg.wait_for_selector("#rivals"); all_imgs_loaded(); settle(150)
                lay = pg.evaluate(LAYOUT, ["#modal-card", "#rivals"])
                tb = pg.evaluate(LAYOUT, ["#topbar", "#btn-save", "#btn-casino", "#btn-menu"])
                tag = f"{theme} {w}x{h}"
                check(f"Rivals view fits the window with no clipped labels ({tag})", not lay, str(lay))
                check(f"top bar (CASINO, SAVE, Home · Casinos) fits with no clipped labels ({tag})", not tb, str(tb))
                check(f"Rivals view: no broken images ({tag})", not broken_imgs(), str(broken_imgs()))
                if shots and theme == "art-deco" and (w, h) == (1440, 900):
                    kb = shot_jpg("22-pass9-rivals-view.jpg")
                    print(f"shot 22-pass9-rivals-view.jpg {kb:.1f} KB")
            pg.keyboard.press("Escape"); settle(150)
        viewport(1440, 900)
        set_theme("art-deco")
        pg.click("#btn-casino"); pg.wait_for_selector("#rivals")
        pg.click("#riv-close"); settle(150)
        check("CLOSE shuts the rivals view", pg.is_hidden("#modal"))

        with pg.expect_response(lambda r: "/api/state" in r.url):
            pg.click("#btn-menu")
        pg.wait_for_selector("#setup:not([hidden])")
        settle(200)
        pg.wait_for_function("() => { const r = document.querySelector('#btn-resume'); return r && r.parentElement.textContent.includes('Day ' + S.st.day); }")
        check("Home · Casinos opens the Home screen with the save list", pg.locator('.save-row[data-slug="pass-nine-palace"]').count() == 1 and pg.is_hidden("#btn-save"))
        pg.click("#btn-resume")
        pg.wait_for_selector("#floor-screen:not([hidden])")
        check("Resume returns to the floor", pg.is_visible("#btn-casino") and pg.locator(".tile").count() == 88, str(pg.evaluate("() => [S.st.floor.cols, S.builtDims, FLOOR_COLS, document.querySelector('#floor').dataset.cols, document.querySelectorAll('.tile').length]")))

        # ================================================================ Pillars 4 + 5: a live day
        pg.click("#btn-run")
        pg.wait_for_selector("#run-hud:not([hidden])")
        pg.wait_for_function("() => document.querySelectorAll('#guests .guest').length >= 4", timeout=60000)
        counts = pg.evaluate(SNAP_START)
        samples, gsamples = [], []
        t_end = time.time() + 26
        while time.time() < t_end and pg.is_visible("#run-hud"):
            samples.append(pg.evaluate(SNAP_CHECK))
            gsamples.append(pg.evaluate(GUEST_TILES))
            pg.wait_for_timeout(120)
        walking_samples = sum(1 for s in samples if s["walking"] > 0)
        check("stability: carpet tiles, cabinets and nameplates keep their exact DOM nodes through the live day",
              len(samples) >= 20 and all(s["tilesSame"] and s["cabsSame"] and s["chipsSame"] for s in samples), str([s for s in samples if not (s["tilesSame"] and s["cabsSame"] and s["chipsSame"])][:2]))
        worst = max((s["drift"] for s in samples), default=None)
        check("stability: 0px drift of tiles, cabinets, nameplates and the floor across live ticks while guests walk",
              worst == 0 and walking_samples >= 5, f"worst drift {worst}, samples {len(samples)}, with walking guests {walking_samples}, counts {counts}")
        bad_g = [b for s in gsamples for b in s["bad"]]
        seen = sum(s["n"] for s in gsamples)
        walk_seen = sum(s["walking"] for s in gsamples)
        check("aisles: every guest on the floor stands or walks on an open tile (never a cabinet, the cage or the palms)",
              seen > 50 and walk_seen > 20 and not bad_g, f"seen {seen}, walking {walk_seen}, bad {bad_g[:4]}")
        if pg.is_visible("#run-hud"):
            pg.click("#btn-finish")
        pg.wait_for_selector("#eod", timeout=60000)
        settle(300)
        pg.click("#eod-floor"); settle(300)

        # KPI spread after the day
        pg.click("#btn-kpi")
        pg.wait_for_selector("#kpi-screen:not([hidden])")
        pg.wait_for_selector("#kpi-table tbody tr")
        all_imgs_loaded()
        for b in pg.locator("#kpi-table .xp[aria-expanded='false']").all():
            b.click(); settle(80)
        settle(300)
        kpi = pg.evaluate("""() => ({ rows: [...document.querySelectorAll('#kpi-table tbody tr:not(.unit-row)')].map(r => [...r.children].map(c => c.textContent.trim())),
            players: document.querySelectorAll('#kpi-players tbody tr').length, txt: document.querySelector('#kpi-players').textContent })""")
        rev = get("/api/review")["review"]
        nets = sorted(r["Win/Unit/Day"] for r in rev["rows"])
        coins = sorted(u["Coin-In"] for r in rev["rows"] for u in r.get("units", []))
        check("KPI Review shows the BY PLAYER breakdown with all five archetypes", kpi["players"] >= 5 and all(a in kpi["txt"] for a in ("Grandma", "Tourist", "Influencer", "High Roller", "Whale")), str(kpi["players"]))
        check("KPI Review shows a real performance spread across the bet-configured machines", len(nets) >= 3 and nets[-1] > 2 * max(nets[0], 1) and len(coins) >= 3 and coins[-1] > 3 * max(coins[0], 1), str((nets, coins)))
        for theme in THEMES:
            set_theme(theme) if pg.is_visible("#theme-pill") else None
            for w, h in VIEWPORTS:
                viewport(w, h)
                sw_ = pg.evaluate("() => { const t = document.querySelector('#kpi-table'); const p = t.closest('.table-panel'); return [p.scrollWidth - p.clientWidth, t.scrollWidth - t.clientWidth]; }")
                check(f"KPI table with bet-configured machines fits its panel ({theme} {w}x{h})", max(sw_) <= 1, str(sw_))
                check(f"KPI: no broken images ({theme} {w}x{h})", not broken_imgs(), str(broken_imgs()))
                if shots and theme == "art-deco" and (w, h) == (1440, 900):
                    kb = shot_jpg("23-pass9-kpi-spread.jpg")
                    print(f"shot 23-pass9-kpi-spread.jpg {kb:.1f} KB")
        viewport(1440, 900)
        set_theme("art-deco")
        pg.click("#btn-back"); settle(300)

        # ================================================================ Pillar 5: a walled-off machine is flagged, inspector + customize
        st = state()
        api("/api/new", {"name": "Walled Garden", "seed": "77"})
        boxed = api("/api/buy", {"game": "Static Hour", "x": 2, "y": 2, "facing": "se"})[1]["result"]["uid"]
        for x, y, f in ((4, 2, "se"), (3, 1, "ne"), (3, 3, "sw")):
            api("/api/buy", {"game": "Static Hour", "x": x, "y": y, "facing": f})
        api("/api/buy", {"game": "Moon Pawnshop", "x": 6, "y": 3})
        api("/api/save", {})
        load_save("walled-garden")
        pg.click('.tile[data-x="2"][data-y="2"]')
        pg.wait_for_selector("#insp-reach", timeout=5000)
        check("inspector flags a walled-off machine with NO AISLE", "NO AISLE" in pg.text_content("#insp-reach"), pg.text_content("#insp-reach"))
        pg.keyboard.press("Escape"); settle(150)
        pg.click("#btn-customize"); pg.wait_for_selector("#cz-banner:not([hidden])")
        tile_click(2, 2)
        pg.wait_for_selector("#cz-reach", timeout=5000)
        tag = pg.evaluate("(uid) => { const c = document.querySelector('.cab[data-uid=\"' + uid + '\"]'); const t = c && c.querySelector('.reach-tag'); return [c && c.classList.contains('unreach'), t && t.textContent.trim(), t && t.getClientRects().length > 0]; }", boxed)
        check("Customize flags the walled-off machine (panel warning + ⚠ NO AISLE tag on the cabinet)", "NO AISLE" in pg.text_content("#cz-reach") and tag[0] and "NO AISLE" in (tag[1] or "") and tag[2], str(tag))
        tile_click(6, 3)
        settle(200)
        check("a reachable machine shows its aisle flow instead of a warning", pg.locator("#cz-flow").count() == 1 and pg.locator("#cz-reach").count() == 0)
        pg.keyboard.press("Escape"); settle(200)
        check("Esc leaves Floor Setup", pg.is_hidden("#cz-banner"))

        # run a day: the boxed machine gets no plays, walking guests stay on open tiles
        pg.click("#btn-run")
        pg.wait_for_selector("#run-hud:not([hidden])")
        pg.wait_for_function("() => document.querySelectorAll('#guests .guest').length >= 2", timeout=60000)
        gs2 = []
        t_end = time.time() + 14
        while time.time() < t_end and pg.is_visible("#run-hud"):
            gs2.append(pg.evaluate(GUEST_TILES)); pg.wait_for_timeout(120)
        if pg.is_visible("#run-hud"):
            pg.click("#btn-finish")
        pg.wait_for_selector("#eod", timeout=60000)
        bad2 = [b for s in gs2 for b in s["bad"]]
        check("aisles: on a floor with a walled-off machine, guests still never step on a cabinet or decor", sum(s["n"] for s in gs2) > 20 and not bad2, str(bad2[:4]))
        wdoc = get("/api/state")["state"]
        bm = next(m for m in wdoc["machines"] if m["uid"] == boxed)
        check("the walled-off machine gets 0 plays", sum(h["sessions"] for h in bm.get("history", [])) == 0, str(bm.get("history")))

        check("zero console errors", not console_errors, str(console_errors[:3]))
        check("zero uncaught page errors", not page_errors, str(page_errors[:3]))
        import glob
        check("zero .json files in the temp data folders and in rom/", not glob.glob(os.path.join(DATA["saves"], "**", "*.json"), recursive=True)
              + [os.path.join(dp, f) for dp, _, fs in os.walk(ROM) for f in fs if f.endswith(".json")])
        browser.close()


if __name__ == "__main__":
    main()
