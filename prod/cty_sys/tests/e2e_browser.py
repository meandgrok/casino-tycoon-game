#!/usr/bin/env python3
"""Live browser E2E: headless Chromium against a real server on 127.0.0.1.

Starts its own server on a free loopback port (saves + exports in throwaway temp folders), walks
Setup -> buy/place -> move -> RTP -> Run Day (chips, 4x, finish) -> KPI review (14 cols,
sort, filters, badges, export) -> Day 3 newsletter -> save -> reload -> load.
Also covers the QA must-fix round: bubbles, right-click menu, confirm modals, save collisions, API cleanups.
Screenshots go to the system temp folder (casino-tycoon-shots/, or CT_SHOTS_DIR). Removes its own save/exports unless --keep.
"""
import csv
import glob
import io
import json
import os
import re
import shutil
import tempfile
import socket
import subprocess
import sys
import time
import urllib.request

import yaml
from playwright.sync_api import sync_playwright

ROM = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.environ.get("CT_SHOTS_DIR", os.path.join(tempfile.gettempdir(), "casino-tycoon-shots"))
KPI_COLS = ["Game", "Vol", "Units", "Players", "Sessions", "Spins", "Spins/Sess", "Avg Bet", "Coin-In", "Coin-Out",
            "Net Win", "Hold %", "RTP", "Win/Unit/Day"]
NAME, SLUG, SEED = "E2E Velvet Moon", "e2e-velvet-moon", "1983"
RESULTS = []
ART = {"dir": None}
DATA = {"saves": None, "exports": None}                      # temporary saves / exports folders for this run (set in main)


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (f"  [{detail}]" if detail and not cond else ""), flush=True)


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def money(t):
    return int(re.sub(r"[^\d-]", "", t))


def main():
    keep = "--keep" in sys.argv
    os.makedirs(SHOTS, exist_ok=True)
    port = free_port()
    env = dict(os.environ, CT_QUIET="1")
    data_tmp = tempfile.mkdtemp(prefix="ct-e2e-data-")      # saves + exports go to a throwaway folder; rom/saves and rom/exports are never touched
    DATA["saves"], DATA["exports"] = os.path.join(data_tmp, "saves"), os.path.join(data_tmp, "exports")
    os.makedirs(DATA["saves"]); os.makedirs(DATA["exports"])
    env["CT_SAVES_DIR"], env["CT_EXPORTS_DIR"] = DATA["saves"], DATA["exports"]
    art_tmp = tempfile.mkdtemp(prefix="ct-e2e-art-")        # uploaded topper / belly test images live here, removed afterwards
    env["CT_ART_DIR"] = ART["dir"] = art_tmp
    srv = subprocess.Popen([sys.executable, os.path.join(ROM, "server.py"), "--host", "127.0.0.1", "--port", str(port)],
                           env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(base + "/api/health", timeout=1); break
            except Exception:
                time.sleep(0.1)
        run(base)
    finally:
        srv.terminate()
        try:
            srv.wait(5)
        except subprocess.TimeoutExpired:
            srv.kill()
        shutil.rmtree(art_tmp, ignore_errors=True)
        if not keep:
            shutil.rmtree(data_tmp, ignore_errors=True)
        else:
            print("kept test data in", data_tmp)
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    print(f"\nE2E: {passed}/{len(RESULTS)} checks passed")
    sys.exit(0 if passed == len(RESULTS) else 1)


def run(base):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
        pg = ctx.new_page()
        console_errors, page_errors = [], []
        pg.on("console", lambda m: m.type == "error" and console_errors.append(m.text))
        pg.on("pageerror", lambda e: page_errors.append(str(e)))

        def broken_imgs():
            return pg.evaluate("""() => Array.from(document.images).filter(i => i.complete && i.offsetParent !== null && i.naturalWidth === 0).map(i => i.src.slice(0, 80))""")

        def all_imgs_loaded():
            pg.wait_for_function("() => Array.from(document.images).every(i => i.complete)", timeout=10000)

        def shot(name):
            pg.evaluate("() => { document.querySelector('#toast').hidden = true; }")
            pg.screenshot(path=f"{SHOTS}/{name}")

        def bank():
            return money(pg.text_content("#bankroll"))

        # ---------------- setup
        pg.goto(base + "/")
        pg.wait_for_selector("#setup:not([hidden])")
        all_imgs_loaded()
        check("health endpoint ok", '"ok": true' in urllib.request.urlopen(base + "/api/health").read().decode())
        check("setup shows $48,200 starting bankroll", "$48,200" in pg.text_content("#setup"))
        pg.fill("#in-name", NAME); pg.fill("#in-seed", SEED)
        shot("01-setup.png")
        pg.click("#btn-new")
        pg.wait_for_selector("#floor-screen:not([hidden])")
        all_imgs_loaded()
        check("new casino opens on floor with $48,200", bank() == 48200)
        check("casino name in top bar", pg.text_content("#casino-name") == NAME)
        check("floor is a 9x7 iso grid (63 tiles)", pg.locator(".tile").count() == 63)
        labels = pg.eval_on_selector_all("button:not(.cat-item)", "els => els.map(e => e.textContent.trim())")
        check("no spin/play button anywhere (operator only)", not [l for l in labels if re.match(r"^(spin|play)\b", l, re.I)], str(labels))
        hd = pg.locator('.cat-item[data-game="Hot Dog Jackpot"]')
        check("Hot Dog Jackpot locked until Day 3", "locked" in (hd.get_attribute("class") or "") and "Unlocks Day 3" in hd.text_content())
        icon = pg.evaluate("() => { const i = document.querySelector('#btn-save img'); return [i.getAttribute('src'), i.naturalWidth]; }")
        check("SAVE button uses a disk icon (not the cash icon)", "save-disk" in icon[0] and "cash" not in icon[0] and icon[1] > 0, str(icon))
        check("catalog lists all 8 games", pg.locator(".cat-item").count() == 8)

        # ---------------- buy & place
        opening = [("Wire Garden", 2, 1), ("Moon Pawnshop", 4, 1), ("Static Hour", 6, 1), ("Night Market", 2, 3),
                   ("Lost & Found", 4, 3), ("Dust Archive", 6, 3)]
        for game, x, y in opening:
            pg.click(f'.cat-item[data-game="{game}"]')
            pg.hover(f'.tile[data-x="{x}"][data-y="{y}"]')
            pg.click(f'.tile[data-x="{x}"][data-y="{y}"]')
            pg.wait_for_selector(f'.cab[data-game="{game}"]')
        all_imgs_loaded()
        check("6 cabinets placed", pg.locator("#sprites .cab:not(.ghost)").count() == 6)
        check("bankroll after opening buy is $10,200", bank() == 10200)
        pg.click('.cat-item[data-game="Static Hour"]')
        pg.click('.tile[data-x="8"][data-y="0"]')   # cashier booth tile
        pg.wait_for_timeout(250)
        check("blocked tile (cashier) refuses a cabinet", pg.locator("#sprites .cab:not(.ghost)").count() == 6 and bank() == 10200)
        pg.keyboard.press("Escape")
        imgs = pg.evaluate("() => Array.from(document.querySelectorAll('#sprites .cab img.art')).map(i => i.naturalWidth)")
        check("all cabinet sprites render (incl. the Upright v1 modular titles)", len(imgs) == 6 and all(w > 0 for w in imgs), str(imgs))
        chiprows = pg.evaluate("""() => Array.from(document.querySelectorAll('#sprites .mchip-row')).map(r => [r.querySelectorAll('.ic svg').length, [...r.querySelectorAll('.ic')].every(i => i.title && i.dataset.key), [...r.querySelectorAll('.ic')].map(i => i.dataset.kind).join(',')])""")
        check("each floor machine carries an icon-chip nameplate (theme + reels + mechanic SVG chips named on hover); the 2-letter badges are gone",
              len(chiprows) == 6 and all(n >= 3 and t and 'theme' in k and 'reels' in k and 'mech' in k and 'vol' not in k for n, t, k in chiprows) and pg.locator("#sprites .mono").count() == 0, str(chiprows))

        # ---------------- move
        pg.click('.tile[data-x="6"][data-y="3"]')
        pg.wait_for_selector("#btn-move")
        pg.click("#btn-move")
        pg.hover('.tile[data-x="7"][data-y="5"]')
        check("placement ghost shows while moving", pg.locator("#ghost").count() == 1)
        pg.click('.tile[data-x="7"][data-y="5"]')
        pg.wait_for_timeout(300)
        st = pg.evaluate("() => fetch('/api/state').then(r => r.json())")["state"]
        da = next(m for m in st["machines"] if m["game"] == "Dust Archive")
        check("cabinet moved to (7,5)", (da["x"], da["y"]) == (7, 5))

        # ---------------- inspect & RTP
        pg.click('.tile[data-x="2"][data-y="1"]')
        pg.wait_for_selector("#rtp-range")
        side = pg.text_content("#side")
        check("inspector shows Theme/Reels/Mechanics/Vol/Avg Bet/Upkeep",
              all(s in side for s in ("Fantasy", "Ways / Megaways", "Cascading", "HIGH", "$1.75", "$60 / day")), side[:200])
        for _ in range(20):
            pg.click("#rtp-up"); pg.wait_for_timeout(60)
        pg.wait_for_timeout(200)
        check("RTP + stops at CSV Max 96.0%", pg.text_content("#rtp-val") == "96.0%", pg.text_content("#rtp-val"))
        for _ in range(20):
            pg.click("#rtp-down"); pg.wait_for_timeout(60)
        pg.wait_for_timeout(200)
        check("RTP − stops at CSV Min 88.0%", pg.text_content("#rtp-val") == "88.0%", pg.text_content("#rtp-val"))
        pg.fill("#rtp-range", "0.93")
        pg.dispatch_event("#rtp-range", "change")
        pg.wait_for_timeout(300)
        st = pg.evaluate("() => fetch('/api/state').then(r => r.json())")["state"]
        check("RTP slider sets 93.0% on the server", next(m for m in st["machines"] if m["uid"] == "M1")["rtp"] == 0.93)
        check("RTP shows theo hold 7.0%", pg.text_content("#rtp-hold") == "7.0%")
        all_imgs_loaded()
        shot("03-cabinet-rtp.png")

        # ---------------- run day 1 (watchable)
        pg.keyboard.press("Escape")
        pg.click("#btn-run")
        pg.wait_for_selector("#run-hud:not([hidden])")
        check("run HUD shows with 1x/2x/4x/Finish", pg.locator(".speed").count() == 3 and pg.locator("#btn-finish").count() == 1)
        pg.wait_for_function("() => document.querySelectorAll('#guests .guest').length >= 6", timeout=30000)
        pg.wait_for_timeout(2500)
        chips = pg.eval_on_selector_all("#bubbles .bub.is-full .chips", "els => els.map(e => [...e.querySelectorAll('.ic svg')].length ? [...e.querySelectorAll('.ic')].map(i => i.dataset.kind + ':' + i.dataset.key).join(' ') : '')")
        archs = pg.eval_on_selector_all("#guests .guest", "els => els.map(e => e.dataset.arch)")
        want_like = [c for c in chips if "theme:" in c and re.search(r"reels:(3|4|5|6)-Reel|reels:Cluster", c) and "vol:" in c and "mech" not in c]
        check("guests show thought-bubble want chips (inline SVG icon chips: Theme + Reels + Volatility)", len(want_like) >= 1, str(chips[:6]))
        check("guests are customer archetypes", set(archs) <= {"Grandma", "Tourist", "High Roller", "Whale", "Influencer"} and archs)
        t1 = pg.text_content("#hud-time")

        # want bubbles must not pile up (QA must-fix 1): sample a busy floor
        pg.click('.speed[data-speed="2"]')
        pg.wait_for_function("() => +document.querySelector('#hud-in').textContent >= 9", timeout=60000)
        probe = """() => {
          const r = Array.from(document.querySelectorAll('.bub.is-full .full-c')).map(e => e.getBoundingClientRect());
          let overlaps = 0;
          for (let i = 0; i < r.length; i++) for (let j = i + 1; j < r.length; j++) {
            const a = r[i], b = r[j];
            if (a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1) overlaps++;
          }
          const seen = {}; let stacked = 0;
          document.querySelectorAll('.guest').forEach(g => { if (!g.dataset.at) return;
            const k = g.dataset.at + '|' + g.style.left + '|' + g.style.top; seen[k] = (seen[k] || 0) + 1; if (seen[k] === 2) stacked++; });
          return { inside: +document.querySelector('#hud-in').textContent, full: r.length, pills: document.querySelectorAll('.bub.is-min').length, overlaps, stacked,
                   emptyFull: Array.from(document.querySelectorAll('.bub.is-full .chips')).filter(e => !e.querySelector('.ic svg')).length };
        }"""
        samples = []
        for _ in range(45):
            samples.append(pg.evaluate(probe)); pg.wait_for_timeout(180)
        busiest = max(x["inside"] for x in samples)
        check("busy floor sampled (9+ guests inside at once)", busiest >= 9, f"max inside {busiest}")
        check("bubbles: zero overlapping full want bubbles in every sample", sum(x["overlaps"] for x in samples) == 0, str([x for x in samples if x["overlaps"]][:2]))
        check("bubbles: never more than 6 full bubbles at once", max(x["full"] for x in samples) <= 6, str(max(x["full"] for x in samples)))
        check("bubbles: every full bubble has readable chips", sum(x["emptyFull"] for x in samples) == 0)
        check("bubbles: extra guests collapse to small pills", max(x["pills"] for x in samples) >= 1, str(max(x["pills"] for x in samples)))
        check("guests spread out: nobody stacked on the same spot at a cabinet", sum(x["stacked"] for x in samples) == 0, str([x for x in samples if x["stacked"]][:2]))
        hov = False
        pick = """() => Array.from(document.querySelectorAll('.bub.is-min')).some(b => { const g = document.querySelector('.guest[data-gid="' + b.dataset.gid + '"]'); return g && g.dataset.at; })"""
        for _ in range(6):
            try:
                pg.wait_for_function(pick, timeout=15000)
            except Exception:
                break
            gid = pg.evaluate("""() => { const b = Array.from(document.querySelectorAll('.bub.is-min')).find(b => { const g = document.querySelector('.guest[data-gid="' + b.dataset.gid + '"]'); return g && g.dataset.at; }); return b ? b.dataset.gid : null; }""")
            if gid is None:
                pg.wait_for_timeout(400); continue
            pg.dispatch_event(f'.guest[data-gid="{gid}"]', "mouseenter")
            pg.wait_for_timeout(150)
            hov = pg.evaluate("(g) => { const b = document.querySelector('.bub[data-gid=\"' + g + '\"]'); return !!b && b.classList.contains('is-full'); }", gid)
            gone = pg.evaluate("(g) => !document.querySelector('.bub[data-gid=\"' + g + '\"]')", gid)
            if gone:
                continue
            pg.dispatch_event(f'.guest[data-gid="{gid}"]', "mouseleave")
            break
        check("hovering a seated/minimised guest expands its bubble", hov)
        all_imgs_loaded()
        pg.wait_for_function("() => +document.querySelector('#hud-in').textContent >= 9", timeout=60000)
        shot("02-floor-day.png")
        pg.click('.speed[data-speed="4"]')
        pg.wait_for_timeout(1500)
        t2 = pg.text_content("#hud-time")
        check("clock advances while the day plays", t1 != t2, f"{t1} -> {t2}")
        pg.click("#btn-finish")
        pg.wait_for_selector("#eod")
        eod = pg.text_content("#eod")
        check("end-of-day P&L modal (net win, upkeep, profit, bankroll)", all(s in eod for s in ("DAY 1 CLOSED", "Net win", "Upkeep", "Day profit", "Bankroll")))
        check("upkeep is $300 for 6 cabinets", "-$300" in eod)

        # ---------------- KPI review day 1
        pg.click("#eod-kpi")
        pg.wait_for_selector("#kpi-screen:not([hidden])")
        all_imgs_loaded()
        heads = pg.eval_on_selector_all("#kpi-table th.kpi-col", "els => els.map(e => e.dataset.col)")
        check("KPI table has the exact 14 columns", heads == KPI_COLS, str(heads))
        check("KPI table has 6 title rows + Total", pg.locator("#kpi-table tbody tr").count() == 6 and "Total" in pg.text_content("#kpi-table tfoot"))
        check("no MOCK DATA tag anywhere", "MOCK DATA" not in pg.content().upper().replace("MOCK-DATA", ""))
        badges = pg.eval_on_selector_all("#kpi-table img.badge", "els => els.map(e => e.alt)")
        check("Day 1 verdict badges are NEW", badges == ["NEW"] * 6, str(badges))
        pg.click('#kpi-table th[data-col="Spins"]')
        spins = [money(t) for t in pg.eval_on_selector_all('#kpi-table tbody td[data-col="Spins"]', "els => els.map(e => e.textContent)")]
        check("sort by Spins (desc)", spins == sorted(spins, reverse=True), str(spins))
        pg.click('#kpi-table th[data-col="Spins"]')
        spins = [money(t) for t in pg.eval_on_selector_all('#kpi-table tbody td[data-col="Spins"]', "els => els.map(e => e.textContent)")]
        check("sort by Spins (asc)", spins == sorted(spins), str(spins))
        with pg.expect_download() as dl:
            pg.click("#btn-export")
        d = dl.value
        path = d.path()
        text = open(path, encoding="utf-8").read()
        rows = list(csv.reader(io.StringIO(text)))
        check("export downloads a CSV with the exact 14-column header", rows[0] == KPI_COLS and d.suggested_filename == f"{SLUG}-day-01-kpis.csv")
        check("export numbers parse", all(len(r) == 14 and all(float(v) == float(v) for v in r[2:]) for r in rows[1:]))
        saved = os.path.join(DATA["exports"], f"{SLUG}-day-01-kpis.csv")
        check("export also saved to rom/exports/", os.path.isfile(saved) and open(saved).read() == text)

        # ---------------- days 2 and 3
        pg.click("#btn-back")
        for day in (2, 3):
            pg.click("#btn-run")
            pg.wait_for_selector("#run-hud:not([hidden])")
            pg.click("#btn-finish")
            pg.wait_for_selector("#eod")
            if day == 2:
                check("no newsletter on Day 2", pg.locator("#eod-read").count() == 0)
                pg.click("#eod-floor")
        check("Day 3 end-of-day announces the newsletter", pg.locator("#eod-read").count() == 1)
        pg.click("#eod-read")
        pg.wait_for_selector("#newsletter")
        all_imgs_loaded()
        nl = pg.text_content("#newsletter")
        check("newsletter: rival standings (4 casinos incl. you)", pg.locator("#news-standings .stand-row").count() == 4 and pg.locator("#news-standings .stand-row.you").count() == 1)
        check("newsletter: hottest games + upcoming trend", "HOTTEST ON YOUR FLOOR" in nl and "UPCOMING TREND" in nl and pg.locator("#news-trend .theme").count() == 1)
        shot("05-newsletter.png")
        pg.click("#news-close")
        pg.click('.tool[data-tool="machines"]')
        hd = pg.locator('.cat-item[data-game="Hot Dog Jackpot"]')
        check("Hot Dog Jackpot unlocked on Day 4 floor (unlock day 3)", "locked" not in (hd.get_attribute("class") or ""))
        st = pg.evaluate("() => fetch('/api/state').then(r => r.json())")["state"]
        check("newsletter trend is active on the floor", any(t["source"] == "newsletter" for t in st["trends"]) and pg.locator("#trend-box .trend-row").count() >= 1)

        seen = {}
        for t in st["trends"]:
            if t["from_day"] <= st["day"] <= t["to_day"]:
                seen[(t["theme"], t["source"])] = seen.get((t["theme"], t["source"]), 0) + 1
        check("no same-theme influencer trends stacked on the same day", all(n == 1 for n in seen.values()), str(seen))

        # ---------------- KPI review day 3 (filters, sparklines)
        pg.click("#btn-kpi")
        pg.wait_for_selector("#kpi-screen:not([hidden])")
        all_imgs_loaded()
        verdicts = pg.eval_on_selector_all("#kpi-table tbody tr", "els => els.map(e => e.dataset.verdict)")
        check("Day 3 verdicts are from HIT/STEADY/WATCH/DOG", verdicts and set(verdicts) <= {"HIT", "STEADY", "WATCH", "DOG"}, str(verdicts))
        tile = pg.text_content("#tile-avg-spins").strip()
        total_cell = pg.text_content('#kpi-table tfoot td[data-col="Spins/Sess"]').strip()
        check("Avg spins / session tile equals the Total row Spins/Sess", tile == total_cell and tile != "", f"{tile} vs {total_cell}")
        check("multi-day sparklines drawn from real data", pg.locator("#kpi-table svg.spark polyline").count() == 6)
        counts = {}
        for f, allowed in (("well", {"HIT", "STEADY"}), ("under", {"WATCH", "DOG"}), ("new", {"NEW"})):
            pg.click(f'.filter[data-filter="{f}"]')
            vs = pg.eval_on_selector_all("#kpi-table tbody tr[data-verdict]", "els => els.map(e => e.dataset.verdict)")
            counts[f] = len(vs)
            check(f"filter '{f}' shows only {sorted(allowed)}", set(vs) <= allowed, str(vs))
        check("filters partition the titles", counts["well"] + counts["under"] + counts["new"] == 6, str(counts))
        pg.click('.filter[data-filter="all"]')
        pg.click('#kpi-table th[data-col="Net Win"]')
        nets = [money(t) for t in pg.eval_on_selector_all('#kpi-table tbody td[data-col="Net Win"]', "els => els.map(e => e.textContent)")]
        check("sort by Net Win (desc)", nets == sorted(nets, reverse=True), str(nets))
        pnl = pg.text_content("#kpi-pnl")
        check("P&L panel shows upkeep and bankroll", "Daily upkeep" in pnl and "Bankroll at close" in pnl)
        shot("04-kpis.png")
        bank_now = bank()

        # ---------------- save, reload, load
        pg.click("#btn-back")
        pg.click("#btn-save")
        pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('.yaml')")
        save_path = os.path.join(DATA["saves"], SLUG + ".yaml")
        ok = os.path.isfile(save_path)
        data = yaml.safe_load(open(save_path)) if ok else {}
        check("save written as YAML (saves/<slug>.yaml)", ok and data.get("day") == 4 and data.get("name") == NAME)
        check("zero .json files in saves/ and exports/", not glob.glob(os.path.join(DATA["saves"], "*.json")) + glob.glob(os.path.join(DATA["exports"], "*.json")))
        pg.reload()
        pg.wait_for_selector(f'.save-row[data-slug="{SLUG}"]')
        pg.click(f'.save-row[data-slug="{SLUG}"] .load')
        pg.wait_for_selector("#floor-screen:not([hidden])")
        pg.wait_for_timeout(300)
        all_imgs_loaded()
        check("loaded save restores day, bankroll and floor", pg.text_content("#daylabel") == "Day 4" and bank() == bank_now and pg.locator("#sprites .cab:not(.ghost)").count() == 6)
        check("loaded save keeps the moved cabinet", pg.locator('.cab[data-game="Dust Archive"]').count() == 1 and
              pg.evaluate("() => fetch('/api/state').then(r => r.json())")["state"]["machines"][5]["x"] == 7)

        def post(path, raw):          # out-of-page request so deliberate 4xx replies don't count as page console errors
            r = ctx.request.post(base + path, data=raw, headers={"Content-Type": "application/json"})
            return [r.status, r.json()]

        # ---------------- API cleanups (QA must-fix 4)
        bad_rtp = ['{"uid":"M1","rtp":null}', '{"uid":"M1"}', '{"uid":"M1","rtp":"inf"}', '{"uid":"M1","rtp":"-inf"}', '{"uid":"M1","rtp":NaN}', '{"uid":"M1","rtp":"abc"}']
        codes = [post("/api/rtp", r)[0] for r in bad_rtp]
        check("/api/rtp: null, missing, inf, -inf, NaN, non-numeric all answer a clean 400", codes == [400] * 6, str(codes))
        c1 = post("/api/buy", '{"game":"Static Hour","x":true,"y":false}')
        c2 = post("/api/move", '{"uid":"M1","x":true,"y":true}')
        check("boolean x/y rejected with 400 on buy and move", c1[0] == 400 and c2[0] == 400, f"{c1} {c2}")
        c3 = post("/api/buy", '{"game":"Static Hour","x":8,"y":0}')
        c4 = post("/api/buy", '{"game":"Static Hour","x":2,"y":1}')
        check('decor tile says "blocked by decor"; occupied tile still says "tile is taken"', c3[1].get("error") == "blocked by decor" and c4[1].get("error") == "tile is taken", f"{c3} {c4}")
        c5 = post("/api/load", '{"slug":"no-such-save"}')
        check("missing save is a clean 404 with no Python error text", c5[0] == 404 and "Errno" not in c5[1]["error"] and "No save named" in c5[1]["error"], str(c5))

        # ---------------- SELL confirmation (must-fix 2)
        pg.click('.tile[data-x="2"][data-y="1"]')
        pg.wait_for_selector("#btn-sell")
        pg.click("#btn-sell")
        pg.wait_for_selector("#sell-modal")
        check("SELL opens an in-app confirm dialog (nothing sold yet)", pg.locator("#sell-modal #confirm-ok").count() == 1 and pg.locator("#sprites .cab:not(.ghost)").count() == 6)
        pg.click("#confirm-cancel")
        check("cancelling SELL keeps the cabinet", pg.locator("#modal").is_hidden() and pg.locator("#sprites .cab:not(.ghost)").count() == 6)
        pg.click("#btn-sell"); pg.wait_for_selector("#sell-modal"); pg.keyboard.press("Escape")
        check("Escape also cancels SELL", pg.locator("#modal").is_hidden() and pg.locator("#sprites .cab:not(.ghost)").count() == 6)
        pg.keyboard.press("Escape")

        # ---------------- right-click context menu (must-fix 3)
        def ctx_items():
            return pg.eval_on_selector_all("#ctx .ctx-item", "els => els.map(e => e.querySelector('span').textContent)")
        pg.click('.tile[data-x="4"][data-y="1"]', button="right")
        pg.wait_for_selector("#ctx:not([hidden])")
        check("right-click a cabinet: Inspect / KPI Review / Move / Rotate / Store / Sell", ctx_items() == ["Inspect", "KPI Review", "Move", "Rotate", "Store", "Sell"], str(ctx_items()))
        check("custom menu replaces the browser menu (navy/amber ctx)", "Moon Pawnshop" in pg.text_content("#ctx"))
        shot("06-context-menu.png")
        pg.mouse.click(40, 800)
        check("outside click dismisses the menu", pg.locator("#ctx").is_hidden())
        pg.click('.tile[data-x="4"][data-y="1"]', button="right")
        pg.keyboard.press("Escape")
        check("Escape dismisses the menu", pg.locator("#ctx").is_hidden())
        pg.click('.tile[data-x="4"][data-y="1"]', button="right")
        pg.click('#ctx .ctx-item:has-text("Inspect")')
        check("Inspect from the menu opens the inspector and closes the menu", pg.locator("#ctx").is_hidden() and "MOON PAWNSHOP" in pg.text_content("#side").upper() and pg.locator("#rtp-range").count() == 1)
        pg.click('.tile[data-x="6"][data-y="1"]')
        check("left-click still selects a cabinet", "STATIC HOUR" in pg.text_content("#side").upper() and pg.locator("#ctx").is_hidden())
        pg.keyboard.press("Escape")
        bank0 = bank()
        pg.click('.tile[data-x="1"][data-y="5"]', button="right")
        pg.wait_for_selector("#ctx:not([hidden])")
        check("right-click an open tile: Buy & Place here", "Buy & Place here" in pg.text_content("#ctx") and "Static Hour" in ctx_items() and "Hot Dog Jackpot" in ctx_items(), str(ctx_items()))
        shot("07-context-buy.png")
        pg.click('#ctx .ctx-item:has-text("Static Hour")')
        pg.wait_for_function("() => document.querySelectorAll('#sprites .cab:not(.ghost)').length === 7")
        check("Buy & Place here buys and places on that tile", bank() == bank0 - 4200 and pg.locator('.cab[data-game="Static Hour"]').count() == 2 and pg.locator("#ctx").is_hidden())
        pg.click('.tile[data-x="1"][data-y="5"]', button="right")
        pg.click('#ctx .ctx-item:has-text("Move")')
        pg.click('.tile[data-x="1"][data-y="4"]')
        pg.wait_for_timeout(300)
        st = pg.evaluate("() => fetch('/api/state').then(r => r.json())")["state"]
        check("Move from the menu moves the cabinet", any((m["x"], m["y"]) == (1, 4) for m in st["machines"]) and not any((m["x"], m["y"]) == (1, 5) for m in st["machines"]))
        pg.click('.tile[data-x="1"][data-y="4"]', button="right")
        pg.click('#ctx .ctx-item:has-text("Store")')
        pg.wait_for_timeout(300)
        st = pg.evaluate("() => fetch('/api/state').then(r => r.json())")["state"]
        check("Store from the menu stores the cabinet", sum(1 for m in st["machines"] if m["stored"]) == 1 and pg.locator("#sprites .cab:not(.ghost)").count() == 6)
        pg.click('.tile[data-x="0"][data-y="0"]', button="right")
        pg.wait_for_selector("#ctx:not([hidden])")
        check("right-click on decor shows a disabled 'Blocked by decor'", pg.locator("#ctx .ctx-item:disabled").count() == 1 and "Blocked by decor" in pg.text_content("#ctx"))
        pg.keyboard.press("Escape")
        bank1 = bank()
        pg.click('.tile[data-x="6"][data-y="1"]', button="right")
        pg.click('#ctx .ctx-item:has-text("Sell")')
        pg.wait_for_selector("#sell-modal")
        check("Sell from the menu asks first", pg.locator("#sprites .cab:not(.ghost)").count() == 6 and "Static Hour" in pg.text_content("#sell-modal"))
        pg.click("#confirm-ok")
        pg.wait_for_function("() => document.querySelectorAll('#sprites .cab:not(.ghost)').length === 5")
        check("confirmed Sell removes the cabinet and refunds half ($2,100)", bank() == bank1 + 2100)
        pg.click('#btn-menu')

        # ---------------- unsaved-progress guard + save collisions (must-fix 2)
        pg.wait_for_selector("#setup:not([hidden])")
        pg.fill("#in-name", NAME)
        pg.click("#btn-new")
        pg.wait_for_selector("#discard-modal")
        check("new casino with unsaved progress asks first", "UNSAVED PROGRESS" in pg.text_content("#discard-modal") and pg.locator("#setup:not([hidden])").count() == 1)
        pg.click("#confirm-cancel")
        st = pg.evaluate("() => fetch('/api/state').then(r => r.json())")["state"]
        check("cancel keeps the unsaved casino untouched", st["day"] == 4 and len(st["machines"]) == 6 and st["unsaved"] is True)
        pg.click("#btn-new")
        pg.wait_for_selector("#discard-modal")
        pg.click("#confirm-ok")
        pg.wait_for_selector("#floor-screen:not([hidden])")
        check("confirming opens the fresh casino ($48,200, Day 1)", bank() == 48200 and pg.text_content("#daylabel") == "Day 1")
        saved_before = open(os.path.join(DATA["saves"], SLUG + ".yaml")).read()
        pg.click("#btn-save")
        pg.wait_for_selector("#save-collision")
        txt = pg.text_content("#save-collision")
        check("same-name save asks instead of overwriting (shows the existing save)", "saves/e2e-velvet-moon.yaml" in txt and "Day 4" in txt and "OVERWRITE" in txt)
        check("collision dialog offers a different name", pg.input_value("#collide-name") == NAME + " 2")
        pg.click("#collide-cancel")
        check("cancel leaves the existing YAML byte-identical", open(os.path.join(DATA["saves"], SLUG + ".yaml")).read() == saved_before)
        pg.click("#btn-save")
        pg.wait_for_selector("#save-collision")
        pg.fill("#collide-name", NAME + " Two")
        pg.click("#collide-rename")
        pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('two.yaml')")
        two = os.path.join(DATA["saves"], SLUG + "-two.yaml")
        check("saving under a new name writes a second YAML", os.path.isfile(two) and yaml.safe_load(open(two))["name"] == NAME + " Two" and pg.text_content("#casino-name") == NAME + " Two")
        check("original save still untouched after the rename-save", open(os.path.join(DATA["saves"], SLUG + ".yaml")).read() == saved_before)
        pg.click("#btn-menu")
        pg.fill("#in-name", NAME)
        pg.click("#btn-new")
        pg.wait_for_selector("#floor-screen:not([hidden])")
        check("a saved casino does not trigger the unsaved guard", pg.locator("#modal").is_hidden())
        pg.click("#btn-save")
        pg.wait_for_selector("#save-collision")
        pg.click("#collide-overwrite")
        pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('e2e-velvet-moon.yaml')")
        check("OVERWRITE replaces the save only after an explicit choice", yaml.safe_load(open(os.path.join(DATA["saves"], SLUG + ".yaml")))["day"] == 1)
        pg.click("#btn-save")
        pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('e2e-velvet-moon.yaml')")
        check("re-saving the same casino never prompts", pg.locator("#modal").is_hidden())

        # ---------------- cabinet rotation: the art kit's 4-angle sprites (se / sw / nw / ne)
        def state():
            return pg.evaluate("() => fetch('/api/state').then(r => r.json())")["state"]

        def blur():
            pg.evaluate("() => document.activeElement && document.activeElement.blur()")

        def cab_src(uid):
            return pg.get_attribute(f'.cab[data-uid="{uid}"] img.art', "src")

        # every art x angle loads as a real 256x512 image
        arts = ["wire-garden", "moon-pawnshop", "static-hour", "lost-and-found", "brass-arch"]
        dims = pg.evaluate("""async (arts) => {
          const out = {};
          for (const a of arts) for (const f of ["se", "sw", "nw", "ne"]) {
            out[a + "_" + f] = await new Promise((res) => { const im = new Image(); im.onload = () => res([im.naturalWidth, im.naturalHeight]); im.onerror = () => res([0, 0]); im.src = `/pieces/cabinet_${a}_${f}.png`; });
          }
          return out;
        }""", arts)
        check("all 5 cabinet arts x 4 angles load (naturalWidth > 0, 256x512)", len(dims) == 20 and all(v == [256, 512] for v in dims.values()), str([k for k, v in dims.items() if v != [256, 512]]))

        # pre-place rotate: pick a cabinet, R turns the preview + ghost
        pg.click('.cat-item[data-game="Wire Garden"]')
        pg.wait_for_selector(".place-preview img")
        check("placing preview starts facing SE", "cabinet_wire-garden_se.png" in pg.get_attribute(".place-preview img", "src"))
        pg.hover('.tile[data-x="2"][data-y="2"]')
        pg.keyboard.press("r")
        pg.wait_for_selector('#ghost img[src$="cabinet_wire-garden_sw.png"]')
        check("R before placing turns the ghost on the tile (SE > SW)", True)
        check("R before placing turns the side preview too", "cabinet_wire-garden_sw.png" in pg.get_attribute(".place-preview img", "src"))
        pg.keyboard.press("R")
        pg.wait_for_selector('#ghost img[src$="cabinet_wire-garden_nw.png"]')
        check("R again keeps cycling clockwise (SW > NW)", True)
        pg.click('.tile[data-x="2"][data-y="2"]')
        pg.wait_for_selector('.cab[data-game="Wire Garden"]')
        m1 = state()["machines"][0]
        check("buy places the cabinet with the previewed facing (nw) and a nw sprite", m1["facing"] == "nw" and "cabinet_wire-garden_nw.png" in cab_src("M1") and pg.get_attribute('.cab[data-uid="M1"]', "data-facing") == "nw")
        pg.keyboard.press("Escape")

        # inspector Rotate button
        pg.click('.tile[data-x="2"][data-y="2"]')
        pg.wait_for_selector("#btn-rotate")
        check("inspector has a Rotate (R) button that shows the current angle", "ROTATE (R)" in pg.text_content("#btn-rotate").upper() and "NW" in pg.text_content("#btn-rotate"), pg.text_content("#btn-rotate"))
        pg.click("#btn-save")
        pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('.yaml')")
        check("saved casino is not unsaved before rotating", state()["unsaved"] is False)
        pg.click("#btn-rotate")
        pg.wait_for_function("() => document.querySelector('#btn-rotate').textContent.includes('NE')")
        check("Rotate button turns the cabinet clockwise (NW > NE), sprite follows, marked unsaved", state()["machines"][0]["facing"] == "ne" and "cabinet_wire-garden_ne.png" in cab_src("M1") and state()["unsaved"] is True)
        pg.click("#btn-rotate")
        pg.wait_for_function("() => document.querySelector('#btn-rotate').textContent.includes('SE')")
        check("NE wraps back round to SE", state()["machines"][0]["facing"] == "se" and "cabinet_wire-garden_se.png" in cab_src("M1"))

        # R hotkey with a cabinet selected; ignored while typing / dragging a field
        blur()
        pg.keyboard.press("r")
        pg.wait_for_function("() => document.querySelector('#btn-rotate').textContent.includes('SW')")
        check("R hotkey rotates the selected cabinet (SE > SW)", state()["machines"][0]["facing"] == "sw")
        pg.focus("#rtp-range")
        pg.keyboard.press("r")
        pg.wait_for_timeout(250)
        check("R is ignored while an input has focus", state()["machines"][0]["facing"] == "sw")
        pg.evaluate("""() => { const i = document.createElement('input'); i.type = 'text'; i.id = 'probe-text'; document.body.appendChild(i); i.focus(); }""")
        pg.keyboard.type("rr")
        pg.wait_for_timeout(250)
        check("R is ignored while typing in a text field", state()["machines"][0]["facing"] == "sw" and pg.input_value("#probe-text") == "rr")
        pg.evaluate("() => document.querySelector('#probe-text').remove()")
        blur()

        # context-menu Rotate
        pg.click('.tile[data-x="2"][data-y="2"]', button="right")
        pg.wait_for_selector("#ctx:not([hidden])")
        pg.click('#ctx .ctx-item:has-text("Rotate")')
        pg.wait_for_timeout(250)
        check("context-menu Rotate turns the cabinet (SW > NW) and closes the menu", state()["machines"][0]["facing"] == "nw" and pg.locator("#ctx").is_hidden())

        # move preview rotates too, and the move sends the facing
        pg.click('.tile[data-x="2"][data-y="2"]', button="right")
        pg.click('#ctx .ctx-item:has-text("Move")')
        pg.hover('.tile[data-x="3"][data-y="2"]')
        pg.wait_for_selector('#ghost img[src$="cabinet_wire-garden_nw.png"]')
        check("move preview starts at the cabinet's current angle", True)
        pg.keyboard.press("r")
        pg.wait_for_selector('#ghost img[src$="cabinet_wire-garden_ne.png"]')
        pg.click('.tile[data-x="3"][data-y="2"]')
        pg.wait_for_function("() => document.querySelector('#btn-rotate') !== null")
        m1 = state()["machines"][0]
        check("R during a move: the cabinet lands on the new tile with the new facing", (m1["x"], m1["y"], m1["facing"]) == (3, 2, "ne"))

        # persistence: save, reload page, load the YAML
        pg.click("#btn-save")
        pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('e2e-velvet-moon.yaml')")
        ydata = yaml.safe_load(open(os.path.join(DATA["saves"], SLUG + ".yaml")))
        check("YAML save stores facing per cabinet", ydata["machines"][0].get("facing") == "ne")
        pg.reload()
        pg.wait_for_selector(f'.save-row[data-slug="{SLUG}"]')
        pg.click(f'.save-row[data-slug="{SLUG}"] .load')
        pg.wait_for_selector("#floor-screen:not([hidden])")
        pg.wait_for_selector('.cab[data-uid="M1"]')
        all_imgs_loaded()
        check("reload + Load keeps the angle (ne sprite on the floor)", pg.get_attribute('.cab[data-uid="M1"]', "data-facing") == "ne" and "cabinet_wire-garden_ne.png" in cab_src("M1"))
        check("a freshly loaded save is not unsaved", state()["unsaved"] is False)

        # ---------------- calibrated floor, guest sprites, back-to-back banks (built through the API), then a live day
        def api(path, body):
            r = ctx.request.post(base + path, data=body)
            return r.status, r.json()
        def get(path):
            return ctx.request.get(base + path).json()
        api("/api/new", {"name": "Bank Test", "seed": "1983"})
        # two back-to-back banks: an nw/se pair of columns (x 1 and 2, left) and an ne/sw pair of rows (y 1 and 2, right), aisles all round
        bank_plan = [("Static Hour", 1, 3, "nw"), ("Night Market", 1, 4, "nw"), ("Lost & Found", 2, 3, "se"), ("Dolphin Reef", 2, 4, "se"),
                     ("Wire Garden", 6, 1, "ne"), ("Moon Pawnshop", 7, 1, "ne"), ("Static Hour", 6, 2, "sw"), ("Lost & Found", 7, 2, "sw")]
        codes = [api("/api/buy", {"game": g, "x": x, "y": y, "facing": f})[0] for g, x, y, f in bank_plan]
        check("bank bought through the API with per-cabinet facing (8 x 200)", codes == [200] * 8, str(codes))
        code, j = api("/api/buy", {"game": "Static Hour", "x": 1, "y": 5, "facing": "sideways"})
        check("API refuses a bad facing on buy (HTTP 400, nothing bought)", code == 400 and "facing" in j["error"] and len(state()["machines"]) == 8)
        pg.reload()
        pg.wait_for_selector("#btn-resume")
        pg.click("#btn-resume")
        pg.wait_for_selector("#floor-screen:not([hidden])")
        pg.wait_for_function("() => document.querySelectorAll('#sprites .cab:not(.ghost)').length === 8")
        pg.evaluate("modSettle()")
        all_imgs_loaded()
        facings = pg.eval_on_selector_all("#sprites .cab:not(.ghost)", """els => els.map(e => { const m = S.st.machines.find((x) => x.uid === e.dataset.uid), g = S.cat[m.game], src = e.querySelector('img').getAttribute('src');
          return [e.dataset.game, e.dataset.facing, isModular(g) ? (src === cabImg(g, m.facing, m) && src.startsWith('blob:') ? 'modular_' + m.facing + '.png' : src) : src.split('/').pop(), e.querySelector('img').naturalWidth, e.dataset.coord]; })""")
        want = sorted((g, f) for g, _, _, f in bank_plan)
        check("each bank cabinet draws the sprite for its own facing", sorted((f[0], f[1]) for f in facings) == want and all(f[2].endswith(f"_{f[1]}.png") and f[3] == 256 for f in facings), str(facings))
        brass = [f for f in facings if f[0] in ("Dust Archive", "Night Market", "Dolphin Reef")]
        check("the former Brass Arch titles here (Night Market, Dolphin Reef) draw their Upright v1 composite and keep distinct 2-letter badges",
              len(brass) == 2 and all(f[2].startswith("modular_") and f[3] == 256 for f in brass) and len({f[4] for f in brass}) == 2, str(brass))

        # --- guest walk sheets: the five 1024x2048 v2 sheets load and are wired to their archetypes
        gdims = pg.evaluate("""async () => {
          const out = {};
          for (const f of GUEST_FILES) out[f] = await new Promise((res) => { const im = new Image(); im.onload = () => res([im.naturalWidth, im.naturalHeight]); im.onerror = () => res([0, 0]); im.src = WALK.path + f; });
          return out;
        }""")
        check("all 5 guest walk sheets load cleanly (naturalWidth > 0, 1024x2048)", sorted(gdims) == sorted(f"{n}_v2_walk_sheet.png" for n in ("grandma", "tourist", "influencer", "high-roller", "whale")) and all(v == [1024, 2048] for v in gdims.values()), str(gdims))
        archmap = pg.evaluate("() => Object.fromEntries(Object.entries(ARCH_LOOK).map(([k, v]) => [k, v.file]))")
        check("each archetype maps to its own walk sheet", archmap == {"Grandma": "grandma_v2_walk_sheet.png", "Tourist": "tourist_v2_walk_sheet.png", "Influencer": "influencer_v2_walk_sheet.png",
                                                                       "High Roller": "high-roller_v2_walk_sheet.png", "Whale": "whale_v2_walk_sheet.png"}, str(archmap))
        wk = pg.evaluate("() => ({ rows: WALK.rows, cycle: WALK.cycle, fps: WALK.fps, map: WALK.screen_to_row, frame: WALK.frame, sheet: WALK.sheet, cols: WALK.cols, frame_ms: WALK.frame_ms })")
        check("the walk manifest reaches the page (rows se/sw/nw/ne, cycle 0-1-2-3, 150 ms per frame, 256x512 frames in a 4x4 1024x2048 sheet, mirrored screen-to-row map)",
              wk["rows"] == ["se", "sw", "nw", "ne"] and wk["cycle"] == [0, 1, 2, 3] and wk["frame_ms"] == 150 and abs(wk["fps"] - 1000 / 150) < 1e-6 and wk["cols"] == 4
              and wk["frame"] == [256, 512] and wk["sheet"] == [1024, 2048]
              and wk["map"] == {"se": "sw", "sw": "se", "nw": "ne", "ne": "nw"}, str(wk))

        # --- every archetype x every floor heading x every frame of the cycle, through the page's own setGuestFrame: the visible 256x512 window
        # is read back off a canvas, so this proves no clipping (inside the guest box, clear of the window edge), a planted foot pivot,
        # no empty or broken frame, and that the four frames of a heading really differ (it animates)
        fr = pg.evaluate("""async () => {
          const imgs = {}, out = [], cv = document.createElement('canvas'); cv.width = 256; cv.height = 512;
          const cx = cv.getContext('2d', { willReadFrequently: true });
          for (const [arch, l] of Object.entries(ARCH_LOOK)) imgs[arch] = await new Promise((res, rej) => { const im = new Image(); im.onload = () => res(im); im.onerror = () => rej(new Error(l.file)); im.src = guestSrc(l); });
          for (const [arch, l] of Object.entries(ARCH_LOOK)) for (const heading of ['se', 'sw', 'nw', 'ne']) {
            const x = { el: document.createElement('div'), sheetImg: document.createElement('img'), heading: null, col: null };
            const bottoms = [], sigs = [], issues = [];
            for (const col of WALK.cycle) {
              setGuestFrame(x, heading, col);
              const m = /translate\((-?[\d.]+)px, (-?[\d.]+)px\)/.exec(x.sheetImg.style.transform);
              const sx = -parseFloat(m[1]) * 2, sy = -parseFloat(m[2]) * 2;
              cx.clearRect(0, 0, 256, 512); cx.drawImage(imgs[arch], sx, sy, 256, 512, 0, 0, 256, 512);
              const d = cx.getImageData(0, 0, 256, 512).data;
              let x0 = 999, x1 = -1, y0 = 999, y1 = -1, n = 0, edge = 0, sig = 0;
              for (let yy = 0; yy < 512; yy++) for (let xx = 0; xx < 256; xx++) {
                const a = d[(yy * 256 + xx) * 4 + 3]; if (a <= 40) continue;
                n++; if (xx < x0) x0 = xx; if (xx > x1) x1 = xx; if (yy < y0) y0 = yy; if (yy > y1) y1 = yy;
                if (xx === 0 || xx === 255 || yy === 0 || yy === 511) edge++;
                sig = (sig * 31 + (xx * 7 + yy * 13 + d[(yy * 256 + xx) * 4] + 3 * d[(yy * 256 + xx) * 4 + 1] + 5 * d[(yy * 256 + xx) * 4 + 2])) >>> 0;
              }
              if (n < 5000) issues.push('f' + col + ' empty/broken (' + n + ' px)');
              if (edge) issues.push('f' + col + ' touches the frame edge');
              if (x0 < l.x0 || x1 > l.x1 || y0 < l.top) issues.push('f' + col + ' outside the guest box ' + [x0, x1, y0]);
              if (y1 > 506) issues.push('f' + col + ' sunk below the pivot ' + y1);
              if (+x.el.dataset.frame !== col || x.el.dataset.row !== WALK.screen_to_row[heading]) issues.push('f' + col + ' dataset mismatch');
              bottoms.push(y1); sigs.push(sig);
            }
            if (!(Math.max(...bottoms) >= 505 && Math.max(...bottoms) <= 506)) issues.push('cycle foot not on the pivot ' + bottoms);
            if (new Set(sigs).size !== WALK.cycle.length) issues.push('frames repeat');
            out.push({ arch, heading, frames: WALK.cycle.length, issues });
          }
          return out;
        }""")
        check("all 5 archetypes x 4 headings (incl. mirrored SW/NW) x 4 frames: 80 frames render whole (no clipping, no empty sprite, feet on the pivot, 4 distinct frames)",
              len(fr) == 20 and all(f["frames"] == 4 and not f["issues"] for f in fr), str([f for f in fr if f["issues"]][:4]))

        # --- calibrated isometric projection
        from sprite_measure import available as measure_ok, measure_all
        G = pg.evaluate("() => ({ TILE_W, TILE_H, HW, HH, OX, OY, STAGE_W, STAGE_H, CAB_W, CAB_FOOT })")
        if measure_ok():
            import statistics
            from sprite_measure import edge_slopes
            meas = measure_all(); sl, _up = edge_slopes(); ratio = G["TILE_H"] / G["TILE_W"]
            check(f"carpet tile edges {G['TILE_H']}/{G['TILE_W']}={ratio:.3f} run parallel to the painted base edges (measured mean {statistics.mean(sl):.3f}, median {statistics.median(sl):.3f})",
                  abs(ratio - statistics.mean(sl)) < 0.04 and abs(ratio - statistics.median(sl)) < 0.04, str((G, statistics.mean(sl))))
            fv = meas["front_row"] / 2 - G["TILE_H"] / 2
            check(f"CAB_FOOT {G['CAB_FOOT']} keeps every base inside its tile (front-vertex alignment {fv:.1f} .. side-corner alignment {fv + 5:.1f})",
                  fv - 1 <= G["CAB_FOOT"] <= fv + 5.5, str((G["CAB_FOOT"], fv)))
        tile_dims = pg.evaluate("() => { const t = document.querySelector('.tile'); return [t.offsetWidth, t.offsetHeight]; }")
        check("rendered carpet tiles are TILE_W x TILE_H diamonds", tile_dims == [G["TILE_W"], G["TILE_H"]], str(tile_dims))
        rt = pg.evaluate("""() => {
          let worst = 0;
          for (let y = 0; y <= FLOOR_ROWS; y++) for (let x = 0; x <= FLOOR_COLS; x++) {
            const p = isoToScreen(x, y), q = screenToIso(p.x, p.y); worst = Math.max(worst, Math.abs(q.u - x), Math.abs(q.v - y));
          }
          for (let i = 0; i < 400; i++) { const u = Math.random() * 9, v = Math.random() * 7, p = isoToScreen(u, v), q = screenToIso(p.x, p.y); worst = Math.max(worst, Math.abs(q.u - u), Math.abs(q.v - v)); }
          const c = isoToScreen(3.5, 2.5);
          return { worst, tile: tileAt(c.x, c.y), tileEdge: tileAt(isoToScreen(3.001, 2.001).x, isoToScreen(3.001, 2.001).y) };
        }""")
        check("isoToScreen / screenToIso round-trip exactly (grid corners and 400 random points)", rt["worst"] < 1e-9 and rt["tile"] == {"x": 3, "y": 2} and rt["tileEdge"] == {"x": 3, "y": 2}, str(rt))
        hits = pg.evaluate("""() => {
          const r = document.querySelector('#floor').getBoundingClientRect(), k = r.width / STAGE_W;
          const at = (u, v) => { const p = isoToScreen(u, v); const el = document.elementFromPoint(r.left + p.x * k, r.top + p.y * k); const t = el && el.closest('.tile'); return t ? [+t.dataset.x, +t.dataset.y] : null; };
          let inside = 0, insideBad = [], outside = 0, outsideBad = [];
          const offs = [[.5, .5], [.5, .12], [.5, .88], [.12, .5], [.88, .5], [.1, .1], [.9, .9], [.1, .9], [.9, .1]];
          for (let y = 0; y < FLOOR_ROWS; y++) for (let x = 0; x < FLOOR_COLS; x++) {
            for (const [a, b] of offs) { inside++; const h = at(x + a, y + b); if (!h || h[0] !== x || h[1] !== y) insideBad.push([x, y, a, b, h]); }
            // just across each edge: the neighbouring tile (or off the floor), never this one
            for (const [da, db] of [[-0.06, .5], [1.06, .5], [.5, -0.06], [.5, 1.06]]) { outside++; const h = at(x + da, y + db); const nx = x + Math.floor(da + 0.0), ny = y + Math.floor(db + 0.0);
              if (h && h[0] === x && h[1] === y) outsideBad.push([x, y, da, db, h]); }
          }
          return { inside, insideBad: insideBad.slice(0, 4), insideN: insideBad.length, outside, outsideN: outsideBad.length, outsideBad: outsideBad.slice(0, 4) };
        }""")
        check(f"hover/click hit-test: {hits['inside']} points inside the diamonds all land on the exact tile", hits["insideN"] == 0, str(hits["insideBad"]))
        check(f"hover/click hit-test: {hits['outside']} points just outside an edge never land on that tile", hits["outsideN"] == 0, str(hits["outsideBad"]))
        pg.hover('.tile[data-x="4"][data-y="3"]')
        pg.mouse.move(5, 5)
        pg.evaluate("() => { S.tool = 'machines'; S.placing = { game: 'Static Hour' }; renderAll(); }")
        pg.hover('.tile[data-x="4"][data-y="3"]', position={"x": G["TILE_W"] / 2, "y": G["TILE_H"] / 2})
        gh = pg.evaluate("() => { const g = document.querySelector('#ghost'); const t = document.querySelector('.tile.hover-ok, .tile.hover-bad'); return g && t ? [+t.dataset.x, +t.dataset.y, g.style.left, g.style.top] : null; }")
        check("hovering a tile highlights that exact tile and puts the ghost cabinet on it", gh and gh[0] == 4 and gh[1] == 3, str(gh))
        pg.evaluate("() => { S.placing = null; renderAll(); }")
        pg.mouse.move(5, 5)
        flush = pg.evaluate("""() => {
          const cabs = Array.from(document.querySelectorAll('#sprites .cab:not(.ghost)')).map((e) => ({ uid: e.dataset.uid, f: e.dataset.facing, l: parseFloat(e.style.left), t: parseFloat(e.style.top) }));
          const ms = Object.fromEntries(S.st.machines.map((m) => [m.uid, m]));
          const out = { anchorBad: [], xPairs: 0, yPairs: 0, xBad: [], yBad: [], backToBack: 0, backBad: [], aisleBad: [] };
          for (const c of cabs) { const m = ms[c.uid], p = isoToScreen(m.x + .5, m.y + .5); if (Math.abs(c.l + CAB_W / 2 - p.x) > 1e-6 || Math.abs(c.t + CAB_FOOT - p.y) > 1e-6) out.anchorBad.push(c.uid); }
          const byXY = Object.fromEntries(cabs.map((c) => [ms[c.uid].x + "," + ms[c.uid].y, c]));
          for (const c of cabs) {
            const m = ms[c.uid], nx = byXY[(m.x + 1) + "," + m.y], ny = byXY[m.x + "," + (m.y + 1)];
            if (nx) { out.xPairs++; if (nx.l - c.l !== HW || nx.t - c.t !== HH) out.xBad.push([c.uid, nx.l - c.l, nx.t - c.t]); }
            if (ny) { out.yPairs++; if (ny.l - c.l !== -HW || ny.t - c.t !== HH) out.yBad.push([c.uid, ny.l - c.l, ny.t - c.t]); }
            for (const o of [nx, ny].filter(Boolean)) {                      // neighbours: back to back means each faces away from the other
              const mo = ms[o.uid], dx = mo.x - m.x, dy = mo.y - m.y, [fx, fy] = FRONT[m.facing], [gx, gy] = FRONT[mo.facing];
              const mine = fx * dx + fy * dy, theirs = gx * -dx + gy * -dy;
              if (mine < 0 && theirs < 0) out.backToBack++; else if (m.facing === mo.facing || mine === 0) {} else out.backBad.push([c.uid, o.uid, m.facing, mo.facing]);
            }
            const [fx, fy] = FRONT[m.facing], ax = m.x + fx, ay = m.y + fy;     // the aisle tile in front of the screen is free carpet
            if (ax < 0 || ay < 0 || ax >= FLOOR_COLS || ay >= FLOOR_ROWS || byXY[ax + "," + ay] || blockedAt(ax, ay)) out.aisleBad.push([c.uid, ax, ay]);
          }
          return out;
        }""")
        check("every cabinet sits dead-centre on its tile (footprint centre on the diamond centre)", not flush["anchorBad"], str(flush["anchorBad"]))
        check(f"+x rows ({flush['xPairs']} neighbour pairs) step exactly (TILE_W/2, TILE_H/2): straight, flush, no stair-step", flush["xPairs"] >= 2 and not flush["xBad"], str(flush["xBad"]))
        check(f"+y rows ({flush['yPairs']} neighbour pairs) step exactly (-TILE_W/2, TILE_H/2): straight, flush, no stair-step", flush["yPairs"] >= 2 and not flush["yBad"], str(flush["yBad"]))
        check(f"back-to-back banks: {flush['backToBack']} neighbour pairs face away from each other (se/nw and sw/ne), none face into a neighbour", flush["backToBack"] >= 4 and not flush["backBad"], str(flush["backBad"]))
        check("every cabinet's screen faces a free aisle tile", not flush["aisleBad"], str(flush["aisleBad"]))
        fit = pg.evaluate("""() => {
          const w = document.querySelector('#floor-wrap').getBoundingClientRect(), side = document.querySelector('#side').getBoundingClientRect(), fs = document.querySelector('#floor-stats').getBoundingClientRect();
          const tiles = Array.from(document.querySelectorAll('.tile')).map((t) => t.getBoundingClientRect());
          const cabs = Array.from(document.querySelectorAll('#sprites .cab, #sprites .decor')).map((t) => t.getBoundingClientRect());
          const outside = [...tiles, ...cabs].filter((r) => r.left < w.left - 0.5 || r.right > w.right + 0.5 || r.top < w.top - 0.5 || r.bottom > w.bottom + 0.5).length;
          const hid = Array.from(document.querySelectorAll('.tile')).filter((t) => { const r = t.getBoundingClientRect(), el = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !(el && el.closest('.tile') === t); }).length;
          const hitsPanel = tiles.filter((r) => !(r.right < side.left || r.left > side.right || r.bottom < side.top || r.top > side.bottom)).length
                          + tiles.filter((r) => !(r.right < fs.left || r.left > fs.right || r.bottom < fs.top || r.top > fs.bottom)).length;
          return { outside, hid, hitsPanel, w: [Math.round(w.width), Math.round(w.height)] };
        }""")
        check("9x7 floor, cabinets and decor sit fully inside the canvas (no clipping)", fit["outside"] == 0, str(fit))
        check("no side panel covers any carpet tile (every tile centre is clickable)", fit["hid"] == 0 and fit["hitsPanel"] == 0, str(fit))
        pg.set_viewport_size({"width": 1280, "height": 720})
        pg.wait_for_timeout(250)
        fit2 = pg.evaluate("""() => { const w = document.querySelector('#floor-wrap').getBoundingClientRect();
          return Array.from(document.querySelectorAll('.tile, #sprites .cab, #sprites .decor')).filter((t) => { const r = t.getBoundingClientRect(); return r.left < w.left - 0.5 || r.right > w.right + 0.5 || r.top < w.top - 0.5 || r.bottom > w.bottom + 0.5; }).length; }""")
        check("floor refits inside a smaller 1280x720 window with nothing clipped", fit2 == 0, str(fit2))
        pg.set_viewport_size({"width": 1440, "height": 900})
        pg.wait_for_timeout(250)

        # --- day 1: live, with the FLOOR panel gains ticking
        check("idle FLOOR panel before any day: clean zeros and a dash, no NaN", pg.text_content("#gains-title") == "NO DAY RUN YET" and pg.text_content("#lg-net") == "$0" and pg.text_content("#lg-spins") == "0" and pg.text_content("#lg-hold") == "—" and pg.text_content("#lg-active") == "0")
        pg.click("#btn-run")
        pg.wait_for_selector("#run-hud:not([hidden])")
        pg.click('.speed[data-speed="4"]')
        check("FLOOR panel switches to TODAY · LIVE while the day runs", "gains live" in pg.get_attribute("#gains", "class") and "LIVE" in pg.text_content("#gains-title"))
        pg.wait_for_function("() => document.querySelectorAll('#guests .guest[data-at]:not([data-at=\"\"])').length >= 5 && +document.querySelector('#hud-in').textContent >= 10", timeout=90000)
        pg.click('.speed[data-speed="1"]')            # slow it down so the samples and the open review all land inside the day
        gains_probe = """() => ({ t: document.querySelector('#gains-title').textContent, net: document.querySelector('#lg-net').textContent, coin: document.querySelector('#lg-coin').textContent,
                                  spins: document.querySelector('#lg-spins').textContent, hold: document.querySelector('#lg-hold').textContent, active: document.querySelector('#lg-active').textContent,
                                  play: document.querySelector('#hud-play').textContent })"""
        gs = []
        probe = """() => {
          const out = [];
          for (const g of document.querySelectorAll('#guests .guest')) {
            const at = g.dataset.at; if (!at) continue;
            const m = S.st.machines.find((x) => x.uid === at); if (!m) continue;
            const sx = parseFloat(g.style.left) + parseFloat(g.dataset.dx), sy = parseFloat(g.style.top) + parseFloat(g.dataset.h) - 1;   // where the feet are planted
            const q = screenToIso(sx, sy), u = q.u, v = q.v;
            const [fx, fy] = FRONT[m.facing];
            const im = g.querySelector('img');
            out.push({ uid: at, facing: m.facing, ahead: (u - (m.x + 0.5)) * fx + (v - (m.y + 0.5)) * fy,
                       onTile: Math.floor(u) === m.x && Math.floor(v) === m.y, arch: g.dataset.arch, file: g.dataset.file, src: im.getAttribute('src'), w: im.naturalWidth,
                       dir: g.dataset.dir, row: g.dataset.row, frame: g.dataset.frame, tf: im.style.transform });
          }
          return out;
        }"""
        samples = []
        for _ in range(14):
            samples += pg.evaluate(probe)
            gs.append(pg.evaluate(gains_probe))
            pg.wait_for_timeout(330)
        num = lambda t: float(re.sub(r"[^\d.\-]", "", t)) if re.search(r"\d", t) else None
        spins_seq = [num(x["spins"]) for x in gs]; coin_seq = [num(x["coin"]) for x in gs]
        check("live gains tick up: Spins and Coin-In rise through the day and never go backwards",
              spins_seq == sorted(spins_seq) and coin_seq == sorted(coin_seq) and len(set(spins_seq)) >= 5 and spins_seq[-1] > spins_seq[0], str(spins_seq))
        check("live gains show Net Win, Coin-In, Spins, Hold % and Active Players, all clean numbers (no NaN / Infinity)",
              all(re.fullmatch(r"-?\$[\d,]+", x["net"]) and re.fullmatch(r"\$[\d,]+", x["coin"]) and re.fullmatch(r"[\d,]+", x["spins"]) and re.fullmatch(r"[\d.]+%|—", x["hold"]) and re.fullmatch(r"\d+", x["active"]) for x in gs)
              and not any(w in (x["net"] + x["coin"] + x["hold"]) for x in gs for w in ("NaN", "Infinity", "undefined")), str(gs[:2]))
        check("Active Players in the panel is the number seated and playing right now", all(x["active"] == x["play"] for x in gs[1:]) or sum(x["active"] == x["play"] for x in gs) >= len(gs) - 2, str([(x["active"], x["play"]) for x in gs]))
        check("live day: guests are standing at the bank cabinets (sampled)", len(samples) >= 8, str(len(samples)))
        check("guest feet stand on their cabinet's screen side, in the aisle (never behind or inside it)", all(x["ahead"] >= 0.55 and not x["onTile"] for x in samples),
              str([x for x in samples if x["ahead"] < 0.55 or x["onTile"]][:3]))
        check("the banks were played from several angles", len({x["facing"] for x in samples}) >= 3, str({x["facing"] for x in samples}))
        gfiles = {(x["arch"], x["file"]) for x in samples}
        check("guests render with their archetype's walk sheet (right file per archetype, loaded 1024 wide)",
              all(x["file"] == archmap[x["arch"]] and x["src"].endswith("/" + x["file"]) and x["w"] == 1024 for x in samples) and len({f for _, f in gfiles}) >= 2, str(gfiles))
        OPP = {"se": "nw", "sw": "ne", "nw": "se", "ne": "sw"}
        check("playing guests hold the neutral f1 frame facing their cabinet's screen (opposite the cabinet's facing, on the verified sheet row)",
              len(samples) >= 8 and all(x["frame"] == "1" and x["dir"] == OPP[x["facing"]] and x["row"] == wk["map"][OPP[x["facing"]]] for x in samples),
              str([x for x in samples if not (x["frame"] == "1" and x["dir"] == OPP[x["facing"]])][:3]))
        check("a guest's sheet offset matches its row and frame (frame window slides over the 512x1024 half-size sheet)",
              all(x["tf"] == f"translate({-int(x['frame']) * 128}px, {-wk['rows'].index(x['row']) * 256}px)" for x in samples), str(samples[:2]))
        # per-machine KPI Review, live: left-click a placed cabinet mid-day
        pg.click('.tile[data-x="2"][data-y="3"]', force=True)    # guests may stand over the tile; the app resolves the click to the tile under them
        pg.wait_for_selector("#unit-review")
        um = pg.text_content("#unit-review")
        check("clicking a cabinet mid-day opens its KPI Review live (header: unit, tile, facing, target RTP)", "LOST & FOUND" in um.upper() and "UNIT M3" in um.upper() and "(2, 3)" in um and "SE" in um and "TARGET RTP" in um.upper() and "93.0%" in um, um[:200])
        check("live KPI Review: TODAY · LIVE, YESTERDAY and LIFETIME columns", all(w in pg.text_content("#um-table") for w in ("TODAY · LIVE", "YESTERDAY", "LIFETIME")) and pg.locator("#um-live.on").count() == 1)
        s1 = num(pg.text_content('#um-table td[data-k="Spins"][data-col="today"]'))
        s2 = s1
        for _ in range(40):                      # the cabinet may be between players for a moment: give it up to 12 s
            pg.wait_for_timeout(300)
            s2 = num(pg.text_content('#um-table td[data-k="Spins"][data-col="today"]'))
            if s2 > s1:
                break
        check("Today (live) spins tick up in the open KPI Review", s2 > s1, f"{s1} -> {s2}")
        pg.keyboard.press("Escape")
        pg.click('.tile[data-x="2"][data-y="3"]', button="right", force=True)
        pg.wait_for_selector("#ctx:not([hidden])")
        check("right-click a cabinet mid-day offers KPI Review", [t for t in ctx_items()] == ["KPI Review"], str(ctx_items()))
        pg.keyboard.press("Escape")
        wprobe = """() => Array.from(document.querySelectorAll('#guests .guest')).filter((g) => g.classList.contains('walking')).map((g) => {
          const im = g.querySelector('img'); return { gid: g.dataset.gid, dir: g.dataset.dir, frame: +g.dataset.frame, x: parseFloat(g.style.left), y: parseFloat(g.style.top) }; })"""
        walk_s, last = [], {}
        pg.click('.speed[data-speed="2"]')
        for _ in range(36):
            for w in pg.evaluate(wprobe):
                p0 = last.get(w["gid"])
                if p0 is not None:
                    dx, dy = w["x"] - p0["x"], w["y"] - p0["y"]
                    if abs(dx) + abs(dy) > 3:
                        walk_s.append({**w, "head": ("s" if dy >= 0 else "n") + ("e" if dx >= 0 else "w")})
                last[w["gid"]] = w
            pg.wait_for_timeout(120)
        pg.click('.speed[data-speed="1"]')
        check("walking guests were sampled mid-day", len(walk_s) >= 12, str(len(walk_s)))
        check("walking guests face the way they move (screen heading from their position change = the sprite's floor direction)",
              sum(w["dir"] == w["head"] for w in walk_s) >= 0.8 * len(walk_s), str([(w["dir"], w["head"]) for w in walk_s[:8]]))
        check("walking guests turn: more than one direction is shown while walking", len({w["dir"] for w in walk_s}) >= 2, str({w["dir"] for w in walk_s}))
        per = {}
        for w in walk_s:
            per.setdefault(w["gid"], set()).add(w["frame"])
        check("walking guests animate: they step through f0, f1, f2 and f3 of the cycle", {0, 1, 2, 3} <= {f for v in per.values() for f in v} and any(len(v) >= 2 for v in per.values()), str({k: sorted(v) for k, v in list(per.items())[:5]}))
        # a moment with plenty of guests seated, for the pictures
        try:
            pg.wait_for_function("() => +document.querySelector('#hud-play').textContent >= 5", timeout=40000)
        except Exception:
            pass
        pg.mouse.move(5, 5)
        shot("08-rotations-bank.png")
        shot("09-aligned-rows-live-gains.png")
        pg.click("#btn-finish")
        pg.wait_for_selector("#eod")
        rep = pg.evaluate("() => ({ total: S.lastRun.report.total, fin: S.liveFinal, day: S.lastRun.day })")
        t, fin = rep["total"], rep["fin"]
        check("live gains reconcile with the day's final KPI totals (Net Win, Coin-In, Spins, Players, Hold %)",
              fin and all(fin[k] == t[k] for k in ("Net Win", "Coin-In", "Coin-Out", "Spins", "Players", "Sessions", "Hold %")), str((fin, t)))
        pg.click("#eod-floor")
        pg.wait_for_selector("#modal", state="hidden")
        idle = pg.evaluate(gains_probe)
        check("after the day the FLOOR panel keeps the latest day's numbers, idle: same as the day's totals",
              idle["t"] == "LATEST · DAY 1" and num(idle["net"]) == t["Net Win"] and num(idle["coin"]) == t["Coin-In"] and num(idle["spins"]) == t["Spins"]
              and idle["active"] == "0" and abs(num(idle["hold"]) / 100 - t["Hold %"]) < 0.00006 and "gains idle" in pg.get_attribute("#gains", "class"), str(idle))

        # ---------------- per-machine KPI Review: inspector button and right-click menu
        d1 = {u: get(f"/api/machine-review?uid={u}")["review"] for u in [m["uid"] for m in state()["machines"]]}
        check("every cabinet's day-1 line adds up to the day's totals (spins, sessions, net win within rounding)",
              sum(r["latest"]["Spins"] for r in d1.values()) == t["Spins"] and sum(r["latest"]["Sessions"] for r in d1.values()) == t["Sessions"]
              and abs(sum(r["latest"]["Net Win"] for r in d1.values()) - t["Net Win"]) <= len(d1) and abs(sum(r["latest"]["Coin-In"] for r in d1.values()) - t["Coin-In"]) <= len(d1),
              str((t["Spins"], [r["latest"]["Spins"] for r in d1.values()])))
        pg.click('.tile[data-x="2"][data-y="4"]')
        pg.wait_for_selector("#btn-unit-kpi")
        check("inspector has a prominent KPI REVIEW button", "KPI REVIEW" in pg.text_content("#btn-unit-kpi").upper() and "pri" in pg.get_attribute("#btn-unit-kpi", "class"))
        pg.click("#btn-unit-kpi")
        pg.wait_for_selector("#unit-review")
        um = pg.text_content("#unit-review")
        r = d1["M4"]; L = r["latest"]
        check("KPI Review header: game, unit id, theme, tile (x, y), facing, target RTP", all(w in um for w in ("Dolphin Reef", "UNIT M4", r["unit"]["theme1"], "(2, 4)", "SE", "TARGET RTP")) and f"{r['unit']['rtp'] * 100:.1f}%" in um, um[:220])
        cols = pg.evaluate("() => Array.from(document.querySelectorAll('#um-table thead th')).map((t) => t.textContent)")
        check("KPI Review shows Today (latest), Yesterday and Lifetime columns", len(cols) == 4 and "TODAY · LATEST" in cols[1] and "Day 1" in cols[1] and "YESTERDAY" in cols[2] and "no data" in cols[2] and "LIFETIME" in cols[3] and "1 day" in cols[3], str(cols))
        labels = pg.eval_on_selector_all("#um-table tbody tr td.lbl", "els => els.map(e => e.textContent)")
        check("KPI Review rows: Players, Sessions, Spins, Avg Spins/Sess, Avg Bet, Coin-In, Coin-Out, Net Win, Hold %, Actual vs Target RTP, Win/Unit/Day",
              labels == ["Players", "Sessions", "Spins", "Avg Spins / Sess", "Avg Bet", "Coin-In", "Coin-Out", "Net Win", "Hold %", "Actual RTP vs Target RTP", "Win / Unit / Day"], str(labels))
        cell = lambda k, col: pg.text_content(f'#um-table td[data-k="{k}"][data-col="{col}"]')
        check("Today column matches the server's per-machine day-1 numbers", num(cell("Spins", "today")) == L["Spins"] and num(cell("Players", "today")) == L["Players"] and num(cell("Sessions", "today")) == L["Sessions"]
              and num(cell("Coin-In", "today")) == L["Coin-In"] and num(cell("Net Win", "today")) == L["Net Win"] and num(cell("Win/Unit/Day", "today")) == L["Win/Unit/Day"], str((cell("Spins", "today"), L["Spins"])))
        check("Lifetime after one day equals that day; Yesterday is a clean 0 / dash", num(cell("Spins", "lifetime")) == L["Spins"] and num(cell("Net Win", "lifetime")) == L["Net Win"] and num(cell("Spins", "yesterday")) == 0 and cell("Hold %", "yesterday") == "—")
        check("Actual RTP shown against Target RTP", re.search(r"[\d.]+% vs " + f"{r['unit']['rtp'] * 100:.1f}%", cell("RTP", "today")) is not None or L["Spins"] == 0, cell("RTP", "today"))
        check("day-by-day history table lists Day, Players, Sessions, Spins, Coin-In, Net Win, Hold %, Actual RTP (1 row)",
              pg.eval_on_selector_all("#um-hist thead th", "els => els.map(e => e.textContent)") == ["Day", "Players", "Sessions", "Spins", "Coin-In", "Net Win", "Hold %", "Actual RTP"] and pg.locator("#um-hist tbody tr").count() == 1)
        pg.keyboard.press("Escape")
        check("Esc closes the KPI Review", pg.locator("#modal").is_hidden())
        pg.click('.tile[data-x="6"][data-y="1"]', button="right")
        pg.wait_for_selector("#ctx:not([hidden])")
        check("right-click menu has KPI Review", "KPI Review" in ctx_items(), str(ctx_items()))
        pg.click('#ctx .ctx-item:has-text("KPI Review")')
        pg.wait_for_selector("#unit-review")
        check("KPI Review from the right-click menu opens the clicked cabinet (Wire Garden, unit M5, tile 6, 1, facing NE)", all(w in pg.text_content("#unit-review") for w in ("Wire Garden", "UNIT M5", "(6, 1)", "NE")) and pg.locator("#ctx").is_hidden())
        pg.click("#um-close")
        pg.wait_for_selector("#modal", state="hidden")

        # ---------------- day 2: yesterday + lifetime fill in, then the picture of the per-machine review
        pg.click("#btn-run")
        pg.wait_for_selector("#run-hud:not([hidden])")
        pg.click('.speed[data-speed="4"]')
        pg.wait_for_function("() => +document.querySelector('#hud-play').textContent >= 3", timeout=60000)
        pg.click('.tile[data-x="2"][data-y="4"]', force=True)
        pg.wait_for_selector("#unit-review")
        live_cols = pg.evaluate("() => Array.from(document.querySelectorAll('#um-table thead th')).map((t) => t.textContent)")
        check("day 2 live KPI Review: Today is LIVE Day 2, Yesterday is Day 1", "TODAY · LIVE" in live_cols[1] and "Day 2" in live_cols[1] and "YESTERDAY" in live_cols[2] and "Day 1" in live_cols[2], str(live_cols))
        check("day 2 live: Yesterday column shows day 1's numbers", num(cell("Spins", "yesterday")) == L["Spins"] and num(cell("Net Win", "yesterday")) == L["Net Win"])
        life_a = num(cell("Spins", "lifetime")); pg.wait_for_timeout(1200)
        check("day 2 live: Lifetime = day 1 + today's live count, still rising", num(cell("Spins", "lifetime")) >= life_a and num(cell("Spins", "lifetime")) == L["Spins"] + num(cell("Spins", "today")))
        pg.keyboard.press("Escape")
        pg.click("#btn-finish")
        pg.wait_for_selector("#eod")
        rep2 = pg.evaluate("() => ({ total: S.lastRun.report.total, fin: S.liveFinal })")
        check("day 2: live gains reconcile with the final totals again", all(rep2["fin"][k] == rep2["total"][k] for k in ("Net Win", "Coin-In", "Spins", "Players", "Hold %")), str(rep2))
        pg.click("#eod-floor")
        pg.wait_for_selector("#modal", state="hidden")
        check("the FLOOR panel moves on to LATEST · DAY 2", pg.text_content("#gains-title") == "LATEST · DAY 2" and num(pg.text_content("#lg-net")) == rep2["total"]["Net Win"])
        d2 = get("/api/machine-review?uid=M4")["review"]
        pg.click('.tile[data-x="2"][data-y="4"]')
        pg.wait_for_selector("#btn-unit-kpi")
        pg.click("#btn-unit-kpi")
        pg.wait_for_selector("#unit-review")
        cols = pg.evaluate("() => Array.from(document.querySelectorAll('#um-table thead th')).map((t) => t.textContent)")
        check("two days in: Today (latest) = Day 2, Yesterday = Day 1, Lifetime = 2 days", "Day 2" in cols[1] and "Day 1" in cols[2] and "2 days" in cols[3], str(cols))
        check("Yesterday column is day 1 and Lifetime is the sum of both days", num(cell("Spins", "yesterday")) == d2["history"][0]["Spins"] and num(cell("Spins", "today")) == d2["history"][1]["Spins"]
              and num(cell("Spins", "lifetime")) == d2["history"][0]["Spins"] + d2["history"][1]["Spins"] and num(cell("Net Win", "lifetime")) == d2["lifetime"]["Net Win"], str(d2["lifetime"]))
        rows = pg.eval_on_selector_all("#um-hist tbody tr", "els => els.map(e => e.children[0].textContent)")
        check("history table has one row per day on the floor, newest first", rows == ["2", "1"], str(rows))
        pg.wait_for_timeout(300)
        pg.mouse.move(5, 5)
        shot("10-machine-kpi-review.png")
        pg.keyboard.press("Escape")

        # ---------------- YAML: per-machine history persists; older saves without it still load
        pg.click("#btn-save")
        pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('bank-test.yaml')")
        bank_yaml = os.path.join(DATA["saves"], "bank-test.yaml")
        doc = yaml.safe_load(open(bank_yaml))
        check("YAML save keeps each cabinet's daily history (day, players, sessions, spins, rtp, by_player)", all([h["day"] for h in m["history"]] == [1, 2] and set(m["history"][0]) >= {"day", "players", "sessions", "spins", "rtp", "by_player", "cents", "min_bet", "max_bet"} for m in doc["machines"]), str(doc["machines"][0].get("history")))
        pg.reload()
        pg.wait_for_selector('.save-row[data-slug="bank-test"]')
        pg.click('.save-row[data-slug="bank-test"] .load')
        pg.wait_for_selector("#floor-screen:not([hidden])")
        pg.wait_for_selector('.cab[data-uid="M4"]')
        check("reload + Load: the FLOOR panel shows the latest day again, idle", pg.text_content("#gains-title") == "LATEST · DAY 2" and pg.text_content("#lg-active") == "0")
        pg.click('.tile[data-x="2"][data-y="4"]', button="right")
        pg.click('#ctx .ctx-item:has-text("KPI Review")')
        pg.wait_for_selector("#unit-review")
        check("reloaded save: the machine's Lifetime and history are intact",
              num(cell("Spins", "lifetime")) == d2["lifetime"]["Spins"] and num(cell("Net Win", "lifetime")) == d2["lifetime"]["Net Win"] and pg.locator("#um-hist tbody tr").count() == 2)
        pg.keyboard.press("Escape")
        legacy = yaml.safe_load(open(bank_yaml))
        legacy["name"], legacy["slug"] = "Older Bank", "older-bank"
        for m in legacy["machines"]:
            m.pop("history", None); m.pop("facing", None)
        yaml.safe_dump(legacy, open(os.path.join(DATA["saves"], "older-bank.yaml"), "w"), sort_keys=False)
        pg.click("#btn-menu")
        pg.wait_for_selector('.save-row[data-slug="older-bank"]')
        pg.click('.save-row[data-slug="older-bank"] .load')
        pg.wait_for_selector("#floor-screen:not([hidden])")
        pg.wait_for_selector('.cab[data-uid="M4"]')
        pg.click('.tile[data-x="2"][data-y="4"]')
        pg.wait_for_selector("#btn-unit-kpi")
        pg.click("#btn-unit-kpi")
        pg.wait_for_selector("#unit-review")
        cols = pg.evaluate("() => Array.from(document.querySelectorAll('#um-table thead th')).map((t) => t.textContent)")
        check("an older save with no per-machine history opens a clean empty KPI Review (0 / —, no errors)",
              "no data yet" in cols[1] and "no days yet" in cols[3] and num(cell("Spins", "today")) == 0 and cell("Hold %", "today") == "—" and cell("Spins/Sess", "lifetime") == "—"
              and "No days on the floor yet" in pg.text_content("#um-hist") and not any(w in pg.text_content("#unit-review") for w in ("NaN", "Infinity", "undefined")), str(cols))
        pg.keyboard.press("Escape")
        check("an older save: FLOOR panel is clean too (the old day totals still show)", pg.text_content("#gains-title") == "LATEST · DAY 2")
        pg.click("#btn-run")
        pg.wait_for_selector("#run-hud:not([hidden])")
        pg.click("#btn-finish")
        pg.wait_for_selector("#eod")
        pg.click("#eod-floor")
        pg.wait_for_selector("#modal", state="hidden")
        check("an older save keeps working: the next day starts filling the machine's history", len(get("/api/machine-review?uid=M4")["review"]["history"]) == 1)

        # a freshly placed machine: zeros and dashes
        api("/api/new", {"name": "Fresh Unit", "seed": "5"})
        api("/api/buy", {"game": "Static Hour", "x": 4, "y": 3, "facing": "sw"})
        pg.reload()
        pg.wait_for_selector("#btn-resume")
        pg.click("#btn-resume")
        pg.wait_for_selector('.cab[data-uid="M1"]')
        check("new casino resets the FLOOR panel to zeros", pg.text_content("#gains-title") == "NO DAY RUN YET" and pg.text_content("#lg-net") == "$0" and pg.text_content("#lg-hold") == "—")
        pg.click('.tile[data-x="4"][data-y="3"]', button="right")
        pg.click('#ctx .ctx-item:has-text("KPI Review")')
        pg.wait_for_selector("#unit-review")
        ut = pg.text_content("#unit-review")
        check("freshly placed machine: Today / Yesterday / Lifetime read 0 and — with an empty history, no NaN",
              num(cell("Spins", "today")) == 0 and num(cell("Players", "lifetime")) == 0 and cell("Hold %", "today") == "—" and cell("Hold %", "lifetime") == "—" and cell("RTP", "today") == "—"
              and money(cell("Net Win", "today")) == 0 and "No days on the floor yet" in ut and "SW" in ut and not any(w in ut for w in ("NaN", "Infinity", "undefined")), ut[:300])
        pg.keyboard.press("Escape")

        # ---------------- Upright v1 modular cabinets: kit, compositor, look controls, uploads, YAML
        from imgbytes import png as make_png
        MODG = ["Dolphin Reef", "Night Market", "Hot Dog Jackpot", "Dust Archive"]
        api("/api/new", {"name": "Modular Floor", "seed": "2026"})
        for _ in range(2):
            api("/api/run-day", {})                              # Hot Dog Jackpot unlocks on Day 3
        # an SE row on the right (x 7, y 1-4, screens face x 8, with a bespoke Static Hour flush at its end) and an SW row on the left
        # (y 2, x 0-3, screens face y 3): side by side, flush, every screen on an aisle
        mod_plan = [("Dolphin Reef", 7, 1, "se"), ("Night Market", 7, 2, "se"), ("Hot Dog Jackpot", 7, 3, "se"), ("Dust Archive", 7, 4, "se"),
                    ("Dolphin Reef", 0, 2, "sw"), ("Night Market", 1, 2, "sw"), ("Hot Dog Jackpot", 2, 2, "sw")]
        codes = [api("/api/buy", {"game": g, "x": x, "y": y, "facing": f})[0] for g, x, y, f in mod_plan]
        days = 0
        while state()["bankroll"] < 8400 + 4200 + 500 and days < 80:      # earn the last Dust Archive on the floor
            api("/api/run-day", {}); days += 1
        codes.append(api("/api/buy", {"game": "Dust Archive", "x": 3, "y": 2, "facing": "sw"})[0])
        codes.append(api("/api/buy", {"game": "Static Hour", "x": 7, "y": 5, "facing": "se"})[0])
        check("all 4 modular titles bought in both SE and SW through the API (plus one bespoke Static Hour)", codes == [200] * 9, str((codes, days)))
        pg.reload()
        pg.wait_for_selector("#btn-resume")
        pg.click("#btn-resume")
        pg.wait_for_selector("#floor-screen:not([hidden])")
        pg.wait_for_function("() => document.querySelectorAll('#sprites .cab:not(.ghost)').length === 9")

        kitinfo = pg.evaluate("""async () => {
          const k = MOD.kit, files = [k.path + 'upright.yaml'];
          const out = { yaml: (await fetch(k.path + 'upright.yaml')).status, layers: {}, inserts: {}, games: Object.keys(k.games).sort() };
          const dim = (u) => new Promise((res) => { const im = new Image(); im.onload = () => res([im.naturalWidth, im.naturalHeight]); im.onerror = () => res([0, 0]); im.src = u; });
          for (const f of ['se', 'sw', 'nw', 'ne']) for (const L of ['base', 'body_mask', 'led_mask']) out.layers[k.files[f][L]] = await dim(k.path + k.files[f][L]);
          for (const g of Object.values(k.games)) for (const s of ['topper', 'belly']) out.inserts[g[s]] = await dim(k.path + g[s]);
          return out; }""")
        check("kit served from /pieces/modular/upright-v1/: upright.yaml + 12 layer PNGs (256x512)", kitinfo["yaml"] == 200 and len(kitinfo["layers"]) == 12 and all(v == [256, 512] for v in kitinfo["layers"].values()), str(kitinfo["layers"]))
        check("8 insert PNGs load at the kit sizes (topper 1088x400, belly 896x400)", len(kitinfo["inserts"]) == 8 and all(v == ([1088, 400] if k.endswith("_topper.png") else [896, 400]) for k, v in kitinfo["inserts"].items()), str(kitinfo["inserts"]))
        check("the kit's games are the 4 modular catalog titles", kitinfo["games"] == sorted(MODG), str(kitinfo["games"]))

        comp = pg.evaluate("""async () => {
          const k = MOD.kit, res = {};
          const px = async (url) => { const im = await modImg(url); return modPixels(im, 256, 512); };
          const qpts = (f) => (k.quads[f] ? Object.values(k.quads[f]).flat() : []);
          for (const name of %s) {
            const g = S.cat[name];
            for (const f of ['se', 'sw', 'nw', 'ne']) {
              const url = await modCompose(g, f, modLook(g, null)), C = await px(url);
              const B = await px(k.path + k.files[f].base), M = await px(k.path + k.files[f].body_mask), L = await px(k.path + k.files[f].led_mask);
              let opaque = 0, changed = 0, brass = 0, brassBad = 0, h = 2166136261, sr = 0, sg = 0, sb = 0;
              const qs = qpts(f), quadBox = qs.length ? [Math.min(...qs.map((p) => p[0])) - 16, Math.max(...qs.map((p) => p[0])) + 16, Math.min(...qs.map((p) => p[1])) - 16, Math.max(...qs.map((p) => p[1])) + 16] : null;
              for (let i = 0; i < 256 * 512; i++) {
                const j = i * 4; if (C[j + 3] > 0) opaque++;
                if (C[j] !== B[j] || C[j + 1] !== B[j + 1] || C[j + 2] !== B[j + 2]) changed++;
                if (C[j + 3] === 255) { sr += C[j]; sg += C[j + 1]; sb += C[j + 2]; h = Math.imul(h ^ (C[j] + C[j + 1] * 7 + C[j + 2] * 13 + (i %% 977)), 16777619) >>> 0; }
                const x = i %% 256, y = (i / 256) | 0;
                const nearGlass = quadBox && x >= quadBox[0] && x <= quadBox[1] && y >= quadBox[2] && y <= quadBox[3];
                if (B[j + 3] === 255 && M[j + 3] === 0 && L[j + 3] === 0 && !nearGlass) { brass++; if (C[j] !== B[j] || C[j + 1] !== B[j + 1] || C[j + 2] !== B[j + 2]) brassBad++; }
              }
              res[name + '|' + f] = { opaque, changed, brass, brassBad, hash: h, mean: [sr, sg, sb].map((v) => Math.round(v / Math.max(1, opaque))) };
            }
          }
          return res; }""" % json.dumps(MODG))
        check("16 composites (4 games x SE/SW/NW/NE) are non-blank 256x512 cabinets", len(comp) == 16 and all(v["opaque"] > 30000 for v in comp.values()), str({k: v["opaque"] for k, v in comp.items()}))
        check("every composite is distinct (per game and per angle)", len({v["hash"] for v in comp.values()}) == 16, str({k: v["hash"] for k, v in comp.items()}))
        check("body + LED tint really recolour the chassis (thousands of pixels differ from the plain base)", all(v["changed"] > 8000 for v in comp.values()), str({k: v["changed"] for k, v in comp.items()}))
        check("brass, chrome and bezels stay byte-identical to the painted base (body and LED masks 0)", all(v["brass"] > 1500 and v["brassBad"] == 0 for v in comp.values()), str({k: (v["brass"], v["brassBad"]) for k, v in comp.items()}))
        front_more = all(comp[f"{g}|{f}"]["changed"] > 30000 and comp[f"{g}|{f}"]["hash"] != comp[f"{g}|{b}"]["hash"] for g in MODG for f, b in (("se", "nw"), ("sw", "ne")))
        check("SE / SW fronts carry the warped inserts and reel window on top of the tint (true-iso kit: 30k+ recoloured pixels, and unlike their back views)", front_more, str({k: v["changed"] for k, v in comp.items()}))

        reels = pg.evaluate("""() => %s.map((name) => {
          const g = S.cat[name], c = modReelFlat(g, MOD.kit.games[name].led), x = c.getContext('2d'), d = x.getImageData(0, 0, c.width, c.height).data;
          let runs = 0, inRun = 0;
          for (let i = 0; i < c.width; i++) {
            let lum = 0; for (let y = Math.round(c.height * 0.2); y < Math.round(c.height * 0.8); y++) { const k = (y * c.width + i) * 4; lum += d[k] * 0.3 + d[k + 1] * 0.59 + d[k + 2] * 0.11; }
            const bright = lum / (c.height * 0.6) > 110;
            if (bright && !inRun) { inRun = 1; runs++; } else if (!bright) inRun = 0;
          }
          return [name, g.reels, modReelCount(g), runs]; })""" % json.dumps(MODG))
        check("reel window draws each game's catalog reel count (Dolphin Reef 5, Night Market 5, Hot Dog Jackpot 3, Dust Archive 6)",
              all(r[1] == r[2] == r[3] for r in reels) and [r[1] for r in reels] == [5, 5, 3, 6], str(reels))

        pg.evaluate("modSettle()")
        all_imgs_loaded()
        floor_mod = pg.evaluate("""() => Array.from(document.querySelectorAll('#sprites .cab:not(.ghost)')).map((e) => { const m = S.st.machines.find((x) => x.uid === e.dataset.uid), im = e.querySelector('img'), p = isoToScreen(m.x + .5, m.y + .5);
          return { game: m.game, f: m.facing, mod: isModular(S.cat[m.game]), blob: im.src.startsWith('blob:'), w: im.naturalWidth, cw: im.offsetWidth, ch: im.offsetHeight,
                   anchor: Math.abs(parseFloat(e.style.left) + CAB_W / 2 - p.x) < 1e-6 && Math.abs(parseFloat(e.style.top) + CAB_FOOT - p.y) < 1e-6 }; })""")
        mods = [c for c in floor_mod if c["mod"]]
        check("floor: all 4 modular titles live in both SE and SW, each drawn from its composite (blob PNG, 256 wide)",
              sorted((c["game"], c["f"]) for c in mods) == sorted((g, f) for g in MODG for f in ("se", "sw")) and all(c["blob"] and c["w"] == 256 for c in mods), str(mods))
        check("modular cabinets keep the 128x256 sprite box on the same footprint anchor (CAB_FOOT 229) as the bespoke cabinets",
              all(c["cw"] == 128 and c["ch"] == 256 and c["anchor"] for c in floor_mod), str(floor_mod))
        seen = []                                                  # SE > SW > NW > NE > SE with the inspector's ROTATE: the composite follows
        for want_f in ("sw", "nw", "ne", "se"):
            pg.click('.tile[data-x="7"][data-y="1"]', force=True)
            pg.wait_for_selector("#btn-rotate")
            pg.click("#btn-rotate")
            pg.wait_for_function("(f) => { const e = document.querySelector('.cab[data-uid=\"M1\"]'); return e && e.dataset.facing === f; }", arg=want_f)
            pg.evaluate("modSettle()")
            seen.append(pg.evaluate("() => { const e = document.querySelector('.cab[data-uid=\"M1\"]'), m = S.st.machines.find((x) => x.uid === 'M1'); return [m.facing, e.querySelector('img').src === cabImg(S.cat[m.game], m.facing, m), e.querySelector('img').naturalWidth]; }"))
        check("rotating a modular cabinet through all 4 angles swaps in that angle's composite", [x[0] for x in seen] == ["sw", "nw", "ne", "se"] and all(x[1] and x[2] == 256 for x in seen), str(seen))
        pg.keyboard.press("Escape")

        pg.click('.tool[data-tool="machines"]')
        pg.evaluate("modSettle()")
        thumbs = pg.evaluate("() => Object.fromEntries(Array.from(document.querySelectorAll('.cat-item')).map((b) => [b.dataset.game, b.querySelector('img').src]))")
        check("catalog thumbnails show each modular title's own composite (4 distinct previews)", all(thumbs[g].startswith("blob:") for g in MODG) and len({thumbs[g] for g in MODG}) == 4 and not thumbs["Wire Garden"].startswith("blob:"), str(thumbs))

        # --- inspector look controls on a modular cabinet
        pg.click('.tile[data-x="7"][data-y="2"]', force=True)
        pg.wait_for_selector("#look-box")
        pg.evaluate("modSettle()")
        ctl = pg.evaluate("""() => ({ body: !!document.querySelector('#look-body[type=color]'), led: !!document.querySelector('#look-led[type=color]'),
          bodySw: document.querySelectorAll('.sw[data-kind=body]').length, ledSw: document.querySelectorAll('.sw[data-kind=led]').length,
          reset: document.querySelector('#look-reset').textContent, up: ['topper', 'belly'].map((s) => !!document.querySelector('#look-' + s + '-up') && document.querySelector('#look-' + s + '-file').accept),
          clear: ['topper', 'belly'].map((s) => document.querySelector('#look-' + s + '-clear').disabled), bodyVal: document.querySelector('#look-body').value,
          head: document.querySelector('.insp-head img').src.startsWith('blob:') })""")
        check("modular inspector: Body colour picker + swatches, LED picker + swatches, Reset to Default, Topper / Belly upload + game-art buttons",
              ctl["body"] and ctl["led"] and ctl["bodySw"] >= 4 and ctl["ledSw"] >= 4 and "RESET TO DEFAULT" in ctl["reset"]
              and ctl["up"] == ["image/png,image/jpeg,image/webp"] * 2 and ctl["clear"] == [True, True] and ctl["bodyVal"] == "#401e54" and ctl["head"], str(ctl))
        def mstate(uid):
            return next(m for m in state()["machines"] if m["uid"] == uid)
        def nm_src():
            pg.evaluate("modSettle()")
            return pg.get_attribute('.cab[data-uid="M2"] img.art', "src")
        src0 = nm_src()
        pg.evaluate("() => { const i = document.querySelector('#look-body'); i.value = '#ece2c8'; i.dispatchEvent(new Event('change', { bubbles: true })); }")
        pg.wait_for_function("() => S.st.machines.find((m) => m.uid === 'M2').body_color === '#ece2c8'")
        src1 = nm_src()
        check("Body colour picker sets body_color on the cabinet and the live floor sprite re-composites", mstate("M2")["body_color"] == "#ece2c8" and src1 != src0 and src1.startswith("blob:"), str((src0, src1)))
        pg.click('.sw[data-kind="led"][data-c="#285aff"]')
        pg.wait_for_function("() => S.st.machines.find((m) => m.uid === 'M2').led_color === '#285aff'")
        src2 = nm_src()
        check("LED swatch sets led_color and the sprite re-composites", mstate("M2")["led_color"] == "#285aff" and src2 not in (src0, src1) and pg.locator('.sw[data-kind="led"].on').count() == 1)
        tint = pg.evaluate("""async () => { const g = S.cat['Night Market'], m = S.st.machines.find((x) => x.uid === 'M2');
          const A = modPixels(await modImg(await modCompose(g, 'se', modLook(g, null))), 256, 512), B = modPixels(await modImg(await modCompose(g, 'se', modLook(g, m))), 256, 512);
          const M = modPixels(await modImg(MOD.kit.path + MOD.kit.files.se.body_mask), 256, 512);
          let la = 0, lb = 0, n = 0; for (let i = 0; i < 256 * 512; i++) if (M[i * 4 + 3] === 255) { la += A[i * 4] + A[i * 4 + 1] + A[i * 4 + 2]; lb += B[i * 4] + B[i * 4 + 1] + B[i * 4 + 2]; n++; }
          return [la / n / 3, lb / n / 3, n]; }""")
        check("cream body tint reads light on the body panels (light-tint contrast ramp), default purple reads dark", tint[1] > 150 and tint[0] < 80 and tint[2] > 2000, str(tint))
        # topper upload: left half red, right half blue -> must read red on the left and blue on the right on both SE and SW
        pg.set_input_files("#look-topper-file", files=[{"name": "red-blue.png", "mimeType": "image/png", "buffer": make_png(272, 100, lambda x, y: (230, 20, 20) if x < 136 else (20, 40, 230))}])
        pg.wait_for_function("() => !!S.st.machines.find((m) => m.uid === 'M2').topper_art")
        ref = mstate("M2")["topper_art"]
        check("Topper upload stores the file under the ROM's art folder and saves only its name on the cabinet",
              re.fullmatch(r"[0-9a-f]{20}\.png", ref or "") is not None and os.path.isfile(os.path.join(ART["dir"], ref)) and pg.text_content("#look-topper-state") == "Custom", str(ref))
        lr = pg.evaluate("""async () => { const g = S.cat['Night Market'], m = S.st.machines.find((x) => x.uid === 'M2'), out = {};
          for (const f of ['se', 'sw']) {
            const C = modPixels(await modImg(await modCompose(g, f, modLook(g, m))), 256, 512), q = MOD.kit.quads[f].topper;
            const at = (s) => { const top = [q[0][0] + (q[1][0] - q[0][0]) * s, q[0][1] + (q[1][1] - q[0][1]) * s], bot = [q[3][0] + (q[2][0] - q[3][0]) * s, q[3][1] + (q[2][1] - q[3][1]) * s];
              const x = Math.round((top[0] + bot[0]) / 2), y = Math.round((top[1] + bot[1]) / 2), k = (y * 256 + x) * 4; return [C[k], C[k + 1], C[k + 2]]; };
            out[f] = [at(0.25), at(0.75)];
          }
          return out; }""")
        check("custom topper is perspective-warped right way round on SE and SW (red left, blue right; not mirrored)",
              all(v[0][0] > v[0][2] + 60 and v[1][2] > v[1][0] + 60 for v in lr.values()), str(lr))
        pg.click('.tile[data-x="7"][data-y="2"]', force=True)
        pg.wait_for_selector("#look-box")
        pg.set_input_files("#look-belly-file", files=[{"name": "notes.png", "mimeType": "image/png", "buffer": b"this is not really a picture, just text" * 3}])
        pg.wait_for_function("() => document.querySelector('#toast').classList.contains('err')")
        check("a non-image upload is refused with an error and changes nothing", mstate("M2")["belly_art"] is None and "PNG, JPG or WebP" in pg.text_content("#toast") and len(os.listdir(ART["dir"])) == 1)
        pg.set_input_files("#look-belly-file", files=[{"name": "green.png", "mimeType": "image/png", "buffer": make_png(224, 100, lambda x, y: (30, 200, 90))}])
        pg.wait_for_function("() => !!S.st.machines.find((m) => m.uid === 'M2').belly_art")
        check("Belly upload sets belly_art (Custom shown)", re.fullmatch(r"[0-9a-f]{20}\.png", mstate("M2")["belly_art"] or "") is not None and pg.text_content("#look-belly-state") == "Custom")
        pg.click("#look-topper-clear")
        pg.wait_for_function("() => S.st.machines.find((m) => m.uid === 'M2').topper_art === null")
        check("GAME ART clears the custom topper back to the game's own art", mstate("M2")["topper_art"] is None and mstate("M2")["belly_art"] is not None)

        # save, reload, load: the look survives in YAML
        pg.click("#btn-save")
        pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('modular-floor.yaml')")
        mod_yaml = os.path.join(DATA["saves"], "modular-floor.yaml")
        with open(mod_yaml, encoding="utf-8") as fh:
            doc = yaml.safe_load(fh)
        m2 = next(m for m in doc["machines"] if m["uid"] == "M2")
        sh = next(m for m in doc["machines"] if m["game"] == "Static Hour")
        check("YAML save keeps body_color, led_color and the custom art names (bespoke cabinets carry none)",
              (m2["body_color"], m2["led_color"], m2["topper_art"]) == ("#ece2c8", "#285aff", None) and m2["belly_art"] == mstate("M2")["belly_art"] and "body_color" not in sh, str(m2))
        pg.reload()
        pg.wait_for_selector('.save-row[data-slug="modular-floor"]')
        pg.click('.save-row[data-slug="modular-floor"] .load')
        pg.wait_for_selector("#floor-screen:not([hidden])")
        pg.wait_for_selector('.cab[data-uid="M2"]')
        pg.click('.tile[data-x="7"][data-y="2"]', force=True)
        pg.wait_for_selector("#look-box")
        check("reload + Load: the cabinet's custom body / LED / belly art come back in the inspector",
              pg.input_value("#look-body") == "#ece2c8" and pg.input_value("#look-led") == "#285aff" and pg.text_content("#look-belly-state") == "Custom" and pg.text_content("#look-topper-state") == "Default")
        # the picture: SE + SW rows of all four, the cream / cobalt Night Market selected with its look controls open
        pg.evaluate("modSettle()")
        all_imgs_loaded()
        pg.mouse.move(5, 5)
        pg.wait_for_timeout(200)
        shot("11-modular-upright-v1.png")
        pg.click("#look-reset")
        pg.wait_for_function("() => { const m = S.st.machines.find((x) => x.uid === 'M2'); return !m.body_color && !m.led_color && !m.topper_art && !m.belly_art; }")
        check("RESET TO DEFAULT puts body, LED and both inserts back to the game's own look", pg.input_value("#look-body") == "#401e54" and pg.text_content("#look-belly-state") == "Default")
        pg.click('.tile[data-x="7"][data-y="5"]', force=True)
        pg.wait_for_selector("#btn-rotate")
        check("bespoke cabinets have no modular look controls", pg.locator("#look-box").count() == 0)
        # an older save without any look fields
        old = dict(doc); old["name"], old["slug"] = "Older Modular", "older-modular"
        for m in old["machines"]:
            for k in ("body_color", "led_color", "topper_art", "belly_art"):
                m.pop(k, None)
        with open(os.path.join(DATA["saves"], "older-modular.yaml"), "w", encoding="utf-8") as fh:
            yaml.safe_dump(old, fh, sort_keys=False)
        pg.click("#btn-menu")
        pg.wait_for_selector('.save-row[data-slug="older-modular"]')
        pg.click('.save-row[data-slug="older-modular"] .load')
        pg.wait_for_selector("#confirm-ok")                      # the reset above is unsaved: discard it
        pg.click("#confirm-ok")
        pg.wait_for_function("() => S.st && S.st.slug === 'older-modular'")
        pg.wait_for_selector('.cab[data-uid="M2"]')
        pg.click('.tile[data-x="7"][data-y="2"]', force=True)
        pg.wait_for_selector("#look-box")
        pg.evaluate("modSettle()")
        check("an older YAML save without look fields loads with every modular cabinet on its game defaults",
              all(m.get(k) is None for m in state()["machines"] for k in ("body_color", "led_color", "topper_art", "belly_art")) and pg.input_value("#look-body") == "#401e54"
              and pg.get_attribute('.cab[data-uid="M2"] img.art', "src").startswith("blob:"))

        # ======================================================= UI themes: Art Deco + Vegas Bakelite
        TH = {"art-deco": ("Deco Hall", "deco-hall"), "vegas-bakelite": ("Neon Hall", "neon-hall")}
        CLIP = """() => {
          const vw = innerWidth, vh = innerHeight, bad = [];
          const sel = 'button, .top-stat, #casino-name, #title-mark, .theme-pill, .stile, .stile h4, .stile .big, .look-row label, .irow > span, .um-facts span, h1, h2, h3, .mchips span, .hud-clock b, .gains dd, .theme-opt, .save-row b';
          for (const el of document.querySelectorAll(sel)) {
            if (el.closest('#bubbles') || !el.getClientRects().length || el.closest('[hidden]')) continue;
            const cs = getComputedStyle(el); if (cs.display === 'inline' || /auto|scroll/.test(cs.overflowX)) continue;
            if (el.scrollWidth > el.clientWidth + 2) bad.push(['text', el.id || el.className || el.tagName, el.textContent.trim().slice(0, 24), el.scrollWidth, el.clientWidth]);
          }
          for (const q of ['#topbar', '#floor-stats', '#side', '#toolbar', '#run-hud', '#modal-card', '#ctx', '.setup-card', '#kpi-screen .kpi-head']) {
            const el = document.querySelector(q); if (!el || el.closest('[hidden]') || !el.getClientRects().length) continue;
            const r = el.getBoundingClientRect(); if (r.left < -0.5 || r.top < -0.5 || r.right > vw + 0.5 || r.bottom > vh + 0.5) bad.push(['outside', q, [r.left, r.top, r.right, r.bottom].map(Math.round)]);
          }
          const tb = document.querySelector('#toolbar'), run = document.querySelector('#run-hud');
          return bad;
        }"""

        def clip_ok(label, extra=0):
            """No clipped text and nothing off-screen at 1440x900 and 1280x720 (restores 1440x900)."""
            out = {}
            for w, h in ((1440, 900), (1280, 720)):
                pg.set_viewport_size({"width": w, "height": h}); pg.wait_for_timeout(260)
                out[f"{w}x{h}"] = pg.evaluate(CLIP)
            pg.set_viewport_size({"width": 1440, "height": 900}); pg.wait_for_timeout(200)
            check(f"no clipped text or off-screen panels: {label}", not any(out.values()), str({k: v[:3] for k, v in out.items() if v}))

        def shot_jpg(name, limit_kb, q=84):
            """Crisp JPG of the page as it stands (toast hidden), recompressed until it is under limit_kb. Returns the size in KB."""
            import io
            from PIL import Image
            pg.evaluate("() => { document.querySelector('#toast').hidden = true; }")
            im = Image.open(io.BytesIO(pg.screenshot())).convert("RGB")
            path = f"{SHOTS}/{name}"
            while True:
                im.save(path, "JPEG", quality=q, optimize=True, progressive=True)
                kb = os.path.getsize(path) / 1024
                if kb < limit_kb or q <= 50:
                    return kb
                q -= 4

        def both_viewports(js_fn):
            out = {}
            for w, h in ((1440, 900), (1280, 720)):
                pg.set_viewport_size({"width": w, "height": h}); pg.wait_for_timeout(260)
                out[f"{w}x{h}"] = pg.evaluate(js_fn)
            pg.set_viewport_size({"width": 1440, "height": 900}); pg.wait_for_timeout(200)
            return out

        def pad_ok(label, rules):
            """Computed inner padding of each framed panel is at least (vertical, horizontal) px, at both window sizes."""
            fn = "() => { const bad = []; for (const [q, v, h] of " + str([list(r) for r in rules]).replace("None", "null") + ") { const e = document.querySelector(q); if (!e || !e.getClientRects().length) { bad.push([q, 'missing']); continue; } " \
                 "const c = getComputedStyle(e), p = [c.paddingTop, c.paddingBottom, c.paddingLeft, c.paddingRight].map(parseFloat); if (p[0] < v || p[1] < v || p[2] < h || p[3] < h) bad.push([q, p]); } return bad; }"
            out = both_viewports(fn)
            check(f"inner padding is generous: {label}", not any(out.values()), str(out))

        CARPET = """() => { const f = document.querySelector('#floor').getBoundingClientRect(), k = f.width / STAGE_W, bad = [];
          const panels = ['#floor-stats', '#side', '#toolbar', '#run-hud', '#topbar'].map((q) => [q, document.querySelector(q)]).filter(([, e]) => e && !e.closest('[hidden]') && e.getClientRects().length).map(([q, e]) => [q, e.getBoundingClientRect()]);
          const corners = [[0, 0], [FLOOR_COLS, 0], [FLOOR_COLS, FLOOR_ROWS], [0, FLOOR_ROWS]];
          for (let i = 0; i < 4; i++) { const [a, b] = [corners[i], corners[(i + 1) % 4]];
            for (let t = 0; t <= 1.0001; t += 0.02) { const p = isoToScreen(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), x = f.left + p.x * k, y = f.top + p.y * k;
              for (const [q, r] of panels) if (x > r.left && x < r.right && y > r.top && y < r.bottom) bad.push([q, Math.round(x), Math.round(y)]);
              if (x < 0 || y < 0 || x > innerWidth || y > innerHeight) bad.push(['offscreen', Math.round(x), Math.round(y)]); } }
          return bad.slice(0, 4); }"""

        def carpet_ok(label):
            out = both_viewports(CARPET)
            check(f"carpet diamond never overlaps a side panel, the dock, the HUD or the top bar, nor leaves the window: {label}", not any(out.values()), str(out))

        STY = """() => { const g = (q, p) => { const e = document.querySelector(q); return e ? getComputedStyle(e)[p] : null; };
          return { body: g('body', 'backgroundImage'), panel: g('#floor-stats', 'backgroundImage'), clip: g('#floor-stats', 'clipPath'), title: g('#floor-stats h3', 'fontFamily'),
                   topbar: g('#topbar', 'backgroundImage'), tool: g('.tool', 'backgroundImage'), toolShape: g('.tool', 'clipPath') + '|' + g('.tool', 'borderRadius'), toolFont: g('.tool', 'fontFamily'),
                   gain: g('#lg-net', 'fontFamily') + '|' + g('#lg-net', 'textShadow'), ledger: g('#floor-stats dd', 'fontFamily') }; }"""
        styles, saved_slugs = {}, []
        for theme, (cname, cslug) in TH.items():
            pg.goto(base + "/"); pg.wait_for_selector("#setup:not([hidden])"); all_imgs_loaded()
            opts = pg.eval_on_selector_all("#theme-pick .theme-opt", "els => els.map(e => [e.dataset.theme, e.getAttribute('aria-checked')])")
            check(f"New Casino shows both look choices with art-deco preselected ({theme} run)", opts == [["art-deco", "true"], ["vegas-bakelite", "false"]], str(opts))
            pg.click(f'#theme-pick .theme-opt[data-theme="{theme}"]')
            check(f"picking {theme} on the New Casino screen previews it (body class)", f"theme-{theme}" in pg.get_attribute("body", "class") and pg.get_attribute(f'.theme-opt[data-theme="{theme}"]', "aria-checked") == "true")
            if theme == "art-deco":
                shot("01b-setup-art-deco.png")
            else:
                shot("01c-setup-vegas-bakelite.png")
            clip_ok(f"New Casino screen ({theme})")
            pg.fill("#in-name", cname); pg.fill("#in-seed", "1983")
            pg.click("#btn-new"); pg.wait_for_selector("#floor-screen:not([hidden])"); all_imgs_loaded()
            st0 = state()
            check(f"casino created from the UI with {theme}: state, body class and top-bar title", st0["ui_theme"] == theme and pg.get_attribute("body", "class") == f"theme-{theme}" and pg.text_content("#casino-name") == cname, str(st0["ui_theme"]))
            plan = [("Night Market", 7, 2, "sw"), ("Dolphin Reef", 7, 1, "se"), ("Wire Garden", 2, 1, "se"), ("Moon Pawnshop", 3, 1, "se"), ("Static Hour", 4, 1, "se"), ("Moon Pawnshop", 2, 3, "sw")]
            codes = [api("/api/buy", {"game": g, "x": x, "y": y, "facing": f})[0] for g, x, y, f in plan]
            check(f"{theme}: six cabinets bought for the picture", codes.count(200) >= 5 and codes[0] == 200 and codes[1] == 200, str(codes))
            pg.evaluate("() => fetch('/api/state').then(r => r.json()).then((j) => { setState(j.state); buildFloor(); renderAll(); })")
            pg.wait_for_selector('.cab[data-uid="M1"]'); pg.evaluate("modSettle()"); all_imgs_loaded()
            pg.click('.tile[data-x="7"][data-y="2"]', force=True); pg.wait_for_selector("#look-box")
            clip_ok(f"floor with the Machine Inspector + CABINET LOOK open ({theme})")
            styles[theme] = pg.evaluate(STY)
            # ---- Pass 8: chess coordinates, icon-chip nameplates, cashier seat, constants, button hierarchy
            k8 = pg.evaluate("() => ({ CAB_FOOT, SPEED_TPS })")
            check(f"({theme}) true-iso anchor CAB_FOOT == 229 and walking pace eased to 6 ticks/s", k8 == {"CAB_FOOT": 229, "SPEED_TPS": 6}, str(k8))
            cl = pg.evaluate("""() => ({ cols: [...document.querySelectorAll('#coords .coord.col')].map(e => e.textContent).join(''), rows: [...document.querySelectorAll('#coords .coord.row')].map(e => e.textContent).join('') })""")
            check(f"({theme}) the floor draws chess coordinates A-I along the columns and 1-7 along the rows", cl == {"cols": "ABCDEFGHI", "rows": "1234567"}, str(cl))
            LABELS = """() => { const bad = [], panels = ['#floor-stats', '#side', '#toolbar', '#run-hud', '#topbar'].map((q) => document.querySelector(q)).filter((e) => e && !e.closest('[hidden]') && e.getClientRects().length).map((e) => e.getBoundingClientRect());
              const sizes = [];
              for (const e of document.querySelectorAll('#coords .coord')) { const r = e.getBoundingClientRect(); sizes.push(parseFloat(getComputedStyle(e).fontSize) * (document.querySelector('#floor').getBoundingClientRect().width / STAGE_W));
                if (r.left < 0 || r.top < 0 || r.right > innerWidth || r.bottom > innerHeight) bad.push(['offscreen', e.textContent]);
                for (const p of panels) if (r.left < p.right - 1 && r.right > p.left + 1 && r.top < p.bottom - 1 && r.bottom > p.top + 1) bad.push(['panel', e.textContent]); }
              return { bad, min: Math.min(...sizes) }; }"""
            lab = both_viewports(LABELS)
            check(f"({theme}) coordinate labels stay clear of panels and the window edge and read at least ~11px on screen at 1440x900 and 1280x720",
                  all(not v["bad"] and v["min"] >= 10.5 for v in lab.values()), str(lab))
            mc = pg.evaluate("""() => S.st.machines.filter((m) => !m.stored).map((m) => { const e = document.querySelector('.cab[data-uid="' + m.uid + '"]'); return [m.uid, e && e.dataset.coord, coordAt(m.x, m.y), !!document.querySelector('.mchip-row[data-x="' + m.x + '"][data-y="' + m.y + '"] .ic-mech svg')]; })""")
            check(f"({theme}) every machine carries its coordinate (data-coord) and a theme+reels+mechanic chip row", len(mc) == 6 and all(a[1] == a[2] and a[1] and a[3] for a in mc), str(mc))
            check(f"({theme}) the inspector and tooltips name the unit with its coordinate (Night Market · H3)",
                  pg.text_content("#insp-coord").replace(" ", "") .endswith("H3") and pg.evaluate("() => [...document.querySelectorAll('[title]')].some((e) => e.title.includes('Night Market · H3'))"), pg.text_content("#insp-coord"))
            cs = pg.evaluate("""() => { const e = document.querySelector('.sprite.cashier'); if (!e) return null; const t = isoToScreen(8.5, 0.5), A = CASHIER_ART, im = e.querySelector('img');
              return { coord: e.dataset.coord, dx: parseFloat(e.style.left) + A.cx * CASH_K - t.x, dy: parseFloat(e.style.top) + A.cy * CASH_K - t.y, w: im.naturalWidth, shown: Math.round(A.w * CASH_K), tile: document.querySelector('.tile[data-x="8"][data-y="0"]') !== null }; }""")
            check(f"({theme}) the cashier cage sits on its tile (I1): base centre on the tile centre, art loaded", cs and cs["coord"] == "I1" and abs(cs["dx"]) < .5 and abs(cs["dy"]) < .5 and cs["w"] == 256 and cs["tile"], str(cs))
            HI = """() => { const c = (e) => { const s = getComputedStyle(e); return { bg: s.backgroundImage, w: +s.fontWeight, sh: s.boxShadow, col: s.color }; }, q = (x) => document.querySelector(x);
              const t = q('.tool:not(.on)'), off = c(t); t.classList.add('on'); const on = c(t); t.classList.remove('on');
              return { pri: c(q('#btn-run')), sec: c(q('#btn-menu')), off, on }; }"""
            hi = pg.evaluate(HI)
            check(f"({theme}) button hierarchy: the primary (RUN DAY) differs from the calm secondary buttons and unselected tools; the active tool differs from them",
                  hi["pri"]["bg"] != hi["sec"]["bg"] and hi["pri"]["bg"] != hi["off"]["bg"] and hi["pri"]["col"] != hi["sec"]["col"] and hi["on"]["bg"] != hi["off"]["bg"], str(hi))
            if theme == "vegas-bakelite":
                check("(vegas-bakelite) the primary button wears a coral neon glow; secondaries have none", "255, 80, 96" in hi["pri"]["sh"] and "255, 80, 96" not in hi["sec"]["sh"] and "255, 80, 96" not in hi["off"]["sh"], str(hi))
            else:
                two = pg.evaluate("() => getComputedStyle(document.querySelector('#btn-run')).backgroundImage.split('gradient(').length - 1")
                check("(art-deco) the primary button is a velvet panel in a bright gold frame (two crisp fills, no clipped glow)", two >= 2 and hi["pri"]["sh"] == "none", str((two, hi["pri"]["sh"])))
            if theme == "vegas-bakelite":
                pad_ok("FLOOR panel, Machine Inspector, CABINET LOOK card, dock and top-bar plaques (Vegas)", [("#floor-stats", 10, 14), ("#side", 12, 16), ("#side .look-box", 12, 14), ("#toolbar", 6, 20), ("#casino-name", 0, 24), (".top-stat", 0, 18)])
            else:
                pad_ok("FLOOR panel, Machine Inspector, CABINET LOOK card, dock and top-bar plaques (Deco)", [("#floor-stats", 8, 12), ("#side", 10, 14), ("#side .look-box", 10, 12), ("#toolbar", 6, 20), ("#casino-name", 0, 22), (".top-stat", 0, 16)])
            carpet_ok(f"idle floor, {theme}")
            pg.click("#btn-run"); pg.wait_for_selector("#run-hud:not([hidden])"); pg.click('.speed[data-speed="4"]')
            try:
                pg.wait_for_function("() => document.querySelector('#guests .guest[data-at=cashier]') && document.querySelector('.bub[data-mode=cash]')", timeout=60000, polling="raf")
                cash_seen = True
            except Exception:
                cash_seen = False
            check(f"({theme}) arriving guests visit the cashier cage first (a guest stands at the cage with a cash cue)", cash_seen)
            pg.wait_for_function("() => +document.querySelector('#hud-in').textContent >= 10 && document.querySelectorAll('#guests .guest.walking').length >= 3", timeout=90000)
            pg.click('.speed[data-speed="1"]')
            try:
                pg.wait_for_function("() => +document.querySelector('#hud-play').textContent >= 2", timeout=30000)
            except Exception:
                pass
            clip_ok(f"floor mid-day: run HUD, live gains, guests ({theme})")
            pg.evaluate("() => { document.querySelector('#side').style.opacity = 1; }")   # the inspector dims during a day; lit for the picture
            pg.mouse.move(5, 5); pg.wait_for_timeout(250)
            try:                                                   # a guest standing at the cage for the picture
                pg.wait_for_function("() => document.querySelector('#guests .guest[data-at=cashier]')", timeout=30000, polling="raf")
            except Exception:
                pass
            shot("12-theme-art-deco.png" if theme == "art-deco" else "13-theme-vegas-bakelite.png")
            nm8 = "18-pass8-vegas-floor.jpg" if theme == "vegas-bakelite" else "19-pass8-deco-floor.jpg"
            kb8 = shot_jpg(nm8, 300)
            check(f"shot {nm8} saved mid-day at 1440x900 ({kb8:.0f} KB, under 330)", 60 < kb8 < 330)
            if theme == "vegas-bakelite":
                kb15 = shot_jpg("15-vegas-padded-aligned.jpg", 380)
                check(f"shot 15-vegas-padded-aligned.jpg saved crisp and small ({kb15:.0f} KB)", 40 < kb15 < 400)
            # live per-machine BY PLAYER mid-day: open the busiest cabinet's review while the day runs and watch the table tick
            pick = pg.evaluate("() => { const c = {}; S.run.sess.forEach((s) => { if (s.t1 > S.run.t) c[s.uid] = (c[s.uid] || 0) + 1; }); return Object.entries(c).sort((a, b) => b[1] - a[1])[0]?.[0] || S.run.machines[0].uid; }")
            pg.click('.speed[data-speed="4"]')
            pg.evaluate(f"openUnitReview({pick!r})"); pg.wait_for_selector("#um-bp-table")
            live_js = "() => ({ lbl: document.querySelector('#um-bp-tabs .bp-tab.on').textContent, rows: [...document.querySelectorAll('#um-bp-table tbody tr')].map((r) => [r.dataset.type, ...[...r.querySelectorAll('td[data-k]')].map((t) => t.textContent.trim())]), live: document.querySelector('#um-live').classList.contains('on') })"
            l1 = pg.evaluate(live_js); sp1 = int(l1["rows"][5][3].replace(",", ""))
            try:
                pg.wait_for_function("(sp) => +document.querySelector('#um-bp-table tr.tot td[data-k=\"Spins\"]').textContent.replace(/,/g, '') > sp", arg=sp1, timeout=40000)
            except Exception:
                pass
            l2 = pg.evaluate(live_js); sp2 = int(l2["rows"][5][3].replace(",", ""))
            check(f"per-machine BY PLAYER ticks live mid-day ({theme}): TODAY · LIVE tab, {sp1} -> {sp2} spins, five types + Total",
                  "LIVE" in l1["lbl"] and l1["live"] and [r[0] for r in l2["rows"]] == ["Grandma", "Tourist", "Influencer", "High Roller", "Whale", "Total"] and sp2 > sp1, str((l1, l2)))
            sums = [sum(int(r[i].replace(",", "")) for r in l2["rows"][:5]) for i in (2, 3)]
            check(f"live BY PLAYER lines add up to its Total row for sessions and spins ({theme})", sums == [int(l2["rows"][5][2].replace(",", "")), sp2], str((sums, l2["rows"][5])))
            pg.evaluate("closeModal()"); pg.click('.speed[data-speed="1"]')
            live = pg.evaluate("() => ({ walking: document.querySelectorAll('#guests .guest.walking').length, guests: document.querySelectorAll('#guests .guest').length, cabs: document.querySelectorAll('.cab img.art[src^=\"blob:\"]').length, play: +document.querySelector('#hud-play').textContent, dirs: [...new Set(Array.from(document.querySelectorAll('#guests .guest')).map((g) => g.dataset.dir))] })")
            check(f"{theme} picture has live guests (walking and playing), modular cabinets and live gains", live["guests"] >= 8 and live["walking"] >= 1 and live["play"] >= 1 and live["cabs"] >= 2 and "LIVE" in pg.text_content("#gains-title"), str(live))
            bb = pg.evaluate("""() => { const f = [...document.querySelectorAll('#bubbles .bub.is-full .full-c.think')]; return { n: f.length, svg: f.filter((b) => b.querySelectorAll('.chips .ic svg').length >= 3).length,
              kinds: [...new Set(f.flatMap((b) => [...b.querySelectorAll('.chips .ic')].map((i) => i.dataset.kind)))].sort(), cues: f.filter((b) => b.querySelector('.cue')).length, tails: f.filter((b) => b.querySelector('.tail.t1') && b.querySelector('.tail.t2')).length }; }""")
            check(f"({theme}) guest thought bubbles carry inline SVG want chips (theme + reels + vol, never a mechanic), a status cue and a two-dot tail",
                  bb["n"] >= 1 and bb["svg"] == bb["n"] and bb["kinds"] == ["reels", "theme", "vol"] and bb["cues"] == bb["n"] and bb["tails"] == bb["n"], str(bb))
            pg.evaluate("() => { document.querySelector('#side').style.opacity = ''; }")
            pad_ok(f"run HUD mid-day ({theme})", [("#run-hud", 6, 22)])
            carpet_ok(f"mid-day, {theme}")
            pg.click("#btn-finish"); pg.wait_for_selector("#eod")
            clip_ok(f"end-of-day report ({theme})")
            pg.click("#eod-floor")
            for _ in range(12):                               # the first newsletter lands a few days in: run quiet days through the API
                if state()["newsletters"]:
                    break
                api("/api/run-day", {})
            pg.evaluate("() => fetch('/api/state').then(r => r.json()).then((j) => { setState(j.state); renderAll(); })")
            pg.click("#btn-news"); pg.wait_for_selector(".news-mast"); clip_ok(f"Newsletter ({theme})"); pg.evaluate("closeModal()")
            pg.click("#btn-kpi"); pg.wait_for_selector("#kpi-screen:not([hidden])"); pg.wait_for_selector("#kpi-table tbody tr")
            clip_ok(f"KPI Review ({theme})")
            import re as _re
            nm = lambda t: float(_re.sub(r"[^0-9.\-]", "", t) or 0)
            BPJS = """() => ({ title: document.querySelector('#kpi-players h3').textContent, heads: [...document.querySelectorAll('#kpi-bp-table thead th')].map((t) => t.textContent.trim()),
              rows: [...document.querySelectorAll('#kpi-bp-table tbody tr')].map((r) => [r.dataset.type, Object.fromEntries([...r.querySelectorAll('td[data-k]')].map((t) => [t.dataset.k, t.textContent.trim()]))]),
              foot: Object.fromEntries([...document.querySelectorAll('#kpi-table tfoot td[data-col]')].map((t) => [t.dataset.col, t.textContent.trim()])),
              tabs: [...document.querySelectorAll('#kpi-bp-tabs .bp-tab')].map((b) => [b.textContent.trim(), b.classList.contains('on')]) })"""
            last = state()["history_days"][-1]; rv = get(f"/api/review?day={last}")["review"]; bpj = pg.evaluate(BPJS)
            check(f"main KPI Review has a BY PLAYER TYPE table with all five types and every requested column ({theme})",
                  "BY PLAYER" in bpj["title"].upper() and [r[0] for r in bpj["rows"]] == ["Grandma", "Tourist", "Influencer", "High Roller", "Whale", "Total"] and
                  bpj["heads"] == ["Player type", "Guests", "Players", "Sessions", "Spins", "Avg Spins / Sess", "Avg Bet", "Coin-In", "Coin-Out", "Net Win", "Hold %"], str(bpj["heads"]))
            tot = dict(bpj["rows"])["Total"]
            check(f"BY PLAYER Total row reconciles with the portfolio Total row (sessions, spins, coin-in, coin-out, net win) ({theme})",
                  all(nm(tot[k]) == nm(bpj["foot"][k]) for k in ("Sessions", "Spins", "Coin-In", "Coin-Out", "Net Win")) and nm(tot["Net Win"]) == rv["total"]["Net Win"], str((tot, bpj["foot"])))
            check(f"BY PLAYER rows show the API's numbers for the day ({theme})",
                  all(int(nm(dict(bpj["rows"])[r["Archetype"]]["Spins"])) == r["Spins"] and int(nm(dict(bpj["rows"])[r["Archetype"]]["Coin-In"])) == r["Coin-In"] for r in rv["by_player"]["latest"]), str(rv["by_player"]["latest"][0]))
            check(f"BY PLAYER tabs: TODAY · LATEST (selected), YESTERDAY, LIFETIME ({theme})", [t[1] for t in bpj["tabs"]] == [True, False, False] and "LATEST" in bpj["tabs"][0][0] and "YESTERDAY" in bpj["tabs"][1][0] and "LIFETIME" in bpj["tabs"][2][0], str(bpj["tabs"]))
            pg.click('#kpi-bp-tabs .bp-tab[data-bp="previous"]'); yb = pg.evaluate(BPJS)
            pg.click('#kpi-bp-tabs .bp-tab[data-bp="lifetime"]'); lb = pg.evaluate(BPJS)
            check(f"YESTERDAY and LIFETIME tabs switch the table to the previous day and to the running total ({theme})",
                  yb["tabs"][1][1] and lb["tabs"][2][1] and nm(dict(yb["rows"])["Total"]["Sessions"]) == rv["by_player"]["previous"][5]["Sessions"] and nm(dict(lb["rows"])["Total"]["Coin-In"]) == rv["by_player"]["lifetime"][5]["Coin-In"]
                  and rv["by_player"]["lifetime"][5]["Sessions"] > rv["by_player"]["latest"][5]["Sessions"], str((yb["rows"][5], lb["rows"][5])))
            pg.click('#kpi-bp-tabs .bp-tab[data-bp="latest"]')
            pad_ok(f"KPI tiles, table panel, BY PLAYER panel and bottom panels ({theme})", [(".stile", 6, 14), (".table-panel", 8, 14), ("#kpi-players", 8, 18), (".kpi-bottom .panel", 8, 18)])
            # ---- Pass 8: expandable duplicate title rows
            xp = pg.evaluate("() => ({ chev: [...document.querySelectorAll('#kpi-table .xp')].map((e) => e.dataset.game), rows: document.querySelectorAll('#kpi-table tbody tr.multi, #kpi-table tbody tr.one').length, one: document.querySelectorAll('#kpi-table tbody tr.one .xp').length, units: document.querySelectorAll('#kpi-table tr.unit-row').length })")
            check(f"({theme}) KPI Review: only the duplicated title (Moon Pawnshop) has a chevron; single-unit titles have none and stay clickable", xp["chev"] == ["Moon Pawnshop"] and xp["one"] == 0 and xp["rows"] >= 5 and xp["units"] == 0, str(xp))
            pg.click('#kpi-table .xp[data-game="Moon Pawnshop"]'); pg.wait_for_selector("#kpi-table tr.unit-row")
            SUB = """() => { const num = (t) => parseFloat(t.replace(/[^0-9.\\-]/g, '') || 0), cell = (tr, c) => { const e = tr.querySelector('td[data-col="' + c + '"]'); return e ? num(e.firstChild ? e.firstChild.textContent : e.textContent) : null; };
              const main = document.querySelector('#kpi-table tr.multi[data-game="Moon Pawnshop"]'), subs = [...document.querySelectorAll('#kpi-table tr.unit-row')];
              const cols = ['Players', 'Sessions', 'Spins', 'Spins/Sess', 'Avg Bet', 'Coin-In', 'Coin-Out', 'Net Win', 'Hold %', 'RTP'];
              return { open: main.classList.contains('open'), coords: subs.map((r) => r.dataset.coord), have: subs.every((r) => cols.every((c) => r.querySelector('td[data-col="' + c + '"]'))),
                       sums: ['Sessions', 'Spins', 'Coin-In', 'Coin-Out', 'Net Win'].map((c) => [c, subs.reduce((a, r) => a + cell(r, c), 0), cell(main, c)]),
                       want: S.st.machines.filter((m) => m.game === 'Moon Pawnshop' && !m.stored).sort((a, b) => a.y - b.y || a.x - b.x).map((m) => coordAt(m.x, m.y)), hold: subs.map((r) => cell(r, 'Hold %')), actual: subs.every((r) => /act /.test(r.textContent)) }; }"""
            sb = pg.evaluate(SUB)
            check(f"({theme}) the chevron expands one sub-row per cabinet with its coordinate; every KPI column is there", sb["open"] and sb["coords"] == sb["want"] and len(sb["coords"]) == 2 and sb["have"] and sb["actual"], str(sb))
            check(f"({theme}) the cabinet sub-rows add up to the title row (sessions, spins, coin-in, coin-out, net win)", all(abs(a - b) < 0.51 for _, a, b in sb["sums"]), str(sb["sums"]))
            ov = both_viewports("() => { const t = document.querySelector('.table-panel'); return t.scrollWidth - t.clientWidth; }")
            check(f"({theme}) the expanded KPI table still fits its panel at 1440x900 and 1280x720 (no sideways scroll, last columns visible)", all(v <= 1 for v in ov.values()), str(ov))
            pg.evaluate("() => document.querySelector('#kpi-table').scrollIntoView({ block: 'start' })"); pg.wait_for_timeout(150)
            if theme == "vegas-bakelite":
                kb20 = shot_jpg("20-pass8-kpi-expandable.jpg", 300)
                check(f"shot 20-pass8-kpi-expandable.jpg saved with the duplicate row expanded ({kb20:.0f} KB, under 330)", 60 < kb20 < 330)
            first = pg.get_attribute("#kpi-table tr.unit-row >> nth=0", "data-uid")
            pg.click("#kpi-table tr.unit-row >> nth=0"); pg.wait_for_selector("#um-bp-table")
            um = pg.evaluate("() => ({ coord: document.querySelector('#um-coord').textContent, bp: document.querySelectorAll('#um-bp-table tbody tr').length, h1: document.querySelector('.modal-card h1').textContent })")
            check(f"({theme}) clicking a cabinet sub-row opens that cabinet's Per-Machine KPI Review (header '· {sb['want'][0]}', BY PLAYER table)", sb["want"][0] in um["coord"] and um["bp"] == 6 and "Moon Pawnshop" in um["h1"], str(um))
            pg.evaluate("closeModal()")
            pg.click('#kpi-table .xp[data-game="Moon Pawnshop"]'); pg.wait_for_function("() => !document.querySelector('#kpi-table tr.unit-row')")
            pg.evaluate("() => document.querySelector('#kpi-screen').scrollTop = 0")
            if theme == "vegas-bakelite":
                shot("14-kpi-vegas-bakelite.png")
                pg.evaluate("() => document.querySelector('#kpi-players').scrollIntoView({ block: 'center' })"); pg.wait_for_timeout(200)
                kb17 = shot_jpg("17-kpi-report-by-player.jpg", 290)
                check(f"shot 17-kpi-report-by-player.jpg saved ({kb17:.0f} KB)", 40 < kb17 < 300)
                pg.evaluate("() => document.querySelector('#kpi-screen').scrollTop = 0")
            else:
                shot("14b-kpi-art-deco.png")
            pg.click("#btn-back"); pg.wait_for_selector("#floor-screen:not([hidden])")
            pg.click('.tile[data-x="7"][data-y="2"]', force=True); pg.wait_for_selector("#look-box"); pg.click("#btn-unit-kpi"); pg.wait_for_selector("#unit-review")
            clip_ok(f"per-machine KPI Review ({theme})")
            uid_ = pg.evaluate("S.unit.uid"); mrv = get(f"/api/machine-review?uid={uid_}")["review"]; lastd = str(mrv["latest"]["Day"])
            UJS = """() => ({ on: document.querySelector('#um-bp-tabs .bp-tab.on').dataset.bp, tabs: [...document.querySelectorAll('#um-bp-tabs .bp-tab')].map((b) => b.textContent.trim()),
              heads: [...document.querySelectorAll('#um-bp-table thead th')].map((t) => t.textContent.trim()),
              rows: [...document.querySelectorAll('#um-bp-table tbody tr')].map((r) => [r.dataset.type, Object.fromEntries([...r.querySelectorAll('td[data-k]')].map((t) => [t.dataset.k, t.textContent.trim()]))]) })"""
            u1 = pg.evaluate(UJS)
            check(f"per-machine review has a BY PLAYER section: five types + Total, Players / Sessions / Spins / Coin-In / Net Win / Hold % ({theme})",
                  u1["on"] == "today" and u1["tabs"] == ["TODAY", "YESTERDAY", "LIFETIME"] and [r[0] for r in u1["rows"]] == ["Grandma", "Tourist", "Influencer", "High Roller", "Whale", "Total"]
                  and u1["heads"] == ["Player type", "Players", "Sessions", "Spins", "Coin-In", "Net Win", "Hold %"], str(u1))
            api_today = mrv["by_player"]["days"][lastd]
            check(f"per-machine BY PLAYER TODAY matches the API and adds up to the cabinet's own Coin-In / Net Win ({theme})",
                  all(nm(dict(u1["rows"])[r["Archetype"]]["Sessions"]) == r["Sessions"] and nm(dict(u1["rows"])[r["Archetype"]]["Coin-In"]) == r["Coin-In"] for r in api_today)
                  and api_today[5]["Coin-In"] == mrv["latest"]["Coin-In"] and api_today[5]["Net Win"] == mrv["latest"]["Net Win"], str(api_today[5]))
            pg.click('#um-bp-tabs .bp-tab[data-bp="yesterday"]'); u2 = pg.evaluate(UJS)
            pg.click('#um-bp-tabs .bp-tab[data-bp="lifetime"]'); u3 = pg.evaluate(UJS)
            prev = mrv["by_player"]["days"].get(str(mrv["previous"]["Day"])) if mrv["previous"] else None
            check(f"per-machine YESTERDAY / LIFETIME tabs show the previous day and the cabinet's lifetime ({theme})",
                  u2["on"] == "yesterday" and u3["on"] == "lifetime" and (prev is None or nm(dict(u2["rows"])["Total"]["Spins"]) == prev[5]["Spins"])
                  and nm(dict(u3["rows"])["Total"]["Coin-In"]) == mrv["lifetime"]["Coin-In"] and nm(dict(u3["rows"])["Total"]["Sessions"]) == mrv["lifetime"]["Sessions"], str((u2["rows"][5], u3["rows"][5])))
            pg.click('#um-bp-tabs .bp-tab[data-bp="today"]')
            pad_ok(f"modal card ({theme})", [(".modal-card", 14, 24)])
            if theme == "vegas-bakelite":
                pg.evaluate("() => document.querySelector('.um-sec-bp').scrollIntoView({ block: 'center' })"); pg.wait_for_timeout(200)
                kb16 = shot_jpg("16-kpi-per-player.jpg", 380)
                check(f"shot 16-kpi-per-player.jpg saved ({kb16:.0f} KB)", 40 < kb16 < 400)
            pg.click("#um-close")
            pg.click('.tile[data-x="5"][data-y="5"]', button="right", force=True); pg.wait_for_selector("#ctx:not([hidden])")
            clip_ok(f"context menu ({theme})"); pg.keyboard.press("Escape"); pg.evaluate("closeCtx()")
            pg.click("#btn-save"); pg.wait_for_function(f"() => document.querySelector('#toast').textContent.includes('{cslug}.yaml')")
            saved_slugs.append(cslug)
            pg.click("#btn-menu"); pg.wait_for_selector(f'.save-row[data-slug="{cslug}"]')
            clip_ok(f"Casinos screen with saved casinos ({theme})")
        # saved casinos carry their theme badge
        pg.goto(base + "/"); pg.wait_for_selector('.save-row[data-slug="neon-hall"]')
        badges = pg.evaluate("() => Object.fromEntries(Array.from(document.querySelectorAll('.save-row[data-slug]')).map((r) => [r.dataset.slug, r.querySelector('.theme-badge').dataset.theme + '|' + r.querySelector('.theme-badge').textContent]))")
        check("the save list shows each casino's theme badge", badges.get("deco-hall") == "art-deco|Art Deco" and badges.get("neon-hall") == "vegas-bakelite|Vegas Bakelite", str(badges))
        for slug_, th in (("deco-hall", "art-deco"), ("neon-hall", "vegas-bakelite")):
            with open(os.path.join(DATA["saves"], slug_ + ".yaml"), encoding="utf-8") as fh:
                check(f"YAML save of {slug_} has ui_theme: {th}", yaml.safe_load(fh)["ui_theme"] == th)
        # the two looks are genuinely different surfaces, fonts and shapes (not a recolour)
        da, vb = styles["art-deco"], styles["vegas-bakelite"]
        diff = [k for k in da if da[k] != vb[k]]
        check("computed styles differ between the looks on every probed surface (backdrop, panels, frame shape, titles, top bar, buttons, readouts, fonts)", len(diff) == len(da) and all(v and v != "none" for v in (da["panel"], vb["panel"], da["tool"], vb["tool"])), str({k: (da[k], vb[k]) for k in da if k not in diff}))
        check("Art Deco uses stepped clip-path corners, Vegas Bakelite rounded chrome", "polygon" in da["clip"] and vb["clip"] == "none" and "Limelight" in da["title"] + da["gain"] and "Yellowtail" in vb["title"] and "Orbitron" in vb["gain"], str((da["clip"], vb["clip"], da["title"], vb["title"])))
        fonts = pg.evaluate("async () => { await document.fonts.ready; return ['Limelight', 'Alegreya SC', 'Libre Baskerville', 'Josefin Sans', 'Righteous', 'Yellowtail', 'Orbitron'].map((f) => [f, document.fonts.check('16px \"' + f + '\"')]); }")
        check("all seven theme fonts are bundled and available offline", all(v for _, v in fonts), str(fonts))
        # live flip with the top-bar pill, saved with the casino; reload + Load; legacy save without a theme
        pg.click('.save-row[data-slug="deco-hall"] .load'); pg.wait_for_selector("#floor-screen:not([hidden])")
        check("loading a saved Art Deco casino applies Art Deco", pg.get_attribute("body", "class") == "theme-art-deco" and not pg.is_hidden("#theme-pill"))
        before = pg.evaluate(STY)
        pg.click("#theme-pill"); pg.wait_for_function("() => document.body.classList.contains('theme-vegas-bakelite')")
        check("the Deco/Vegas pill flips the look live and marks the casino unsaved", state()["ui_theme"] == "vegas-bakelite" and state()["unsaved"] is True and pg.evaluate(STY)["panel"] == styles["vegas-bakelite"]["panel"] != before["panel"])
        clip_ok("floor right after a live flip to Vegas")
        pg.click("#btn-save"); pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('deco-hall.yaml')")
        with open(os.path.join(DATA["saves"], "deco-hall.yaml"), encoding="utf-8") as fh:
            check("the flipped look is written to the YAML (ui_theme: vegas-bakelite)", yaml.safe_load(fh)["ui_theme"] == "vegas-bakelite")
        pg.goto(base + "/"); pg.wait_for_selector('.save-row[data-slug="deco-hall"]')
        check("the flipped casino's badge in the save list now says Vegas Bakelite", pg.get_attribute('.save-row[data-slug="deco-hall"] .theme-badge', "data-theme") == "vegas-bakelite")
        pg.click('.save-row[data-slug="deco-hall"] .load'); pg.wait_for_selector("#floor-screen:not([hidden])")
        check("reload + Load: the casino comes back in the Vegas look", pg.get_attribute("body", "class") == "theme-vegas-bakelite" and state()["ui_theme"] == "vegas-bakelite")
        pg.click("#theme-pill"); pg.wait_for_function("() => document.body.classList.contains('theme-art-deco')")
        pg.click("#btn-save"); pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('deco-hall.yaml')")
        legacy = yaml.safe_load(open(os.path.join(DATA["saves"], "deco-hall.yaml"), encoding="utf-8"))
        legacy.pop("ui_theme"); legacy["name"], legacy["slug"] = "Legacy Lodge", "legacy-lodge"
        with open(os.path.join(DATA["saves"], "legacy-lodge.yaml"), "w", encoding="utf-8") as fh:
            yaml.safe_dump(legacy, fh, sort_keys=False)
        saved_slugs.append("legacy-lodge")
        pg.goto(base + "/"); pg.wait_for_selector('.save-row[data-slug="legacy-lodge"]')
        check("a legacy save without ui_theme shows the Art Deco badge", pg.get_attribute('.save-row[data-slug="legacy-lodge"] .theme-badge', "data-theme") == "art-deco")
        pg.click('.save-row[data-slug="legacy-lodge"] .load'); pg.wait_for_selector("#floor-screen:not([hidden])")
        check("loading a legacy save defaults to Art Deco", state()["ui_theme"] == "art-deco" and pg.get_attribute("body", "class") == "theme-art-deco")
        code, bad = api("/api/theme", {"ui_theme": "chrome"})
        check("an unknown theme is refused (400) and the casino keeps its look", code == 400 and state()["ui_theme"] == "art-deco", str((code, bad)))
        code, bad = api("/api/new", {"name": "Nope", "ui_theme": "neon"})
        check("a new casino with an unknown theme is refused (400)", code == 400 and state()["name"] == "Legacy Lodge", str((code, bad)))

        b = broken_imgs()
        check("zero broken <img> elements", not b, str(b))
        check("zero console errors", not console_errors, str(console_errors[:3]))
        check("zero uncaught page errors", not page_errors, str(page_errors[:3]))
        browser.close()


if __name__ == "__main__":
    main()
