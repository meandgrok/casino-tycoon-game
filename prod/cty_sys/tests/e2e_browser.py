#!/usr/bin/env python3
"""Live browser E2E for the three-quarter casino floor.
Covers buying, storing, moving and selling banks, RTP and bets, context menus,
a live day, KPI export, saving and loading, API validation and legacy migration.
Uses throwaway save and export folders.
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
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from browser_helpers import BrowserGame
    with sync_playwright() as p:
        browser = p.chromium.launch()
        g = BrowserGame(browser, base, check, DATA["saves"])
        pg = g.pg
        try:
            pg.goto(base + "/", wait_until="domcontentloaded")
            pg.wait_for_selector("#setup:not([hidden])")
            check("health endpoint ok", g.api("/api/health")["ok"])
            g.new_ui()
            st = g.state()
            check("new casino opens on floor with $48,200", st["bankroll"] == 48200 and pg.text_content("#bankroll") == "$48,200")
            check("casino name in top bar", pg.text_content("#casino-name") == NAME)
            grid = pg.evaluate("""() => {
                const ts=[...document.querySelectorAll('#tiles .tile')].map(t=>t.getBoundingClientRect());
                return {n:ts.length,row:ts.slice(0,9).every(t=>Math.abs(t.top-ts[0].top)<1),
                        col:Math.abs(ts[9].left-ts[0].left)<1 && ts[9].top>ts[0].top};
            }""")
            check("floor is a straight-on 9x7 rectangular grid (63 tiles)", grid == {"n":63,"row":True,"col":True}, str(grid))
            check("lilah wall, rope and locked-spot artwork render", pg.evaluate("""() =>
                getComputedStyle(document.querySelector('.tq-wall-back')).backgroundImage.includes('wall_back_straight') &&
                document.querySelectorAll('.tq-wall-side').length===2 &&
                document.querySelectorAll('.tq-rope-segment').length===2 &&
                getComputedStyle(document.querySelector('.bank-spot.locked .spot-lock-art')).borderImageSource.includes('locked_spot_1cell')"""))
            check("two locked starter spots explain their unlock tier", pg.locator(".bank-spot.locked").count()==2 and
                  all("LOCKED" in x and "TIER 2" in x for x in pg.locator(".bank-spot.locked").all_text_contents()))
            icon=pg.evaluate("() => {const i=document.querySelector('#btn-save img');return [i.getAttribute('src'),i.naturalWidth]}")
            check("SAVE button uses a disk icon", "save-disk" in icon[0] and "cash" not in icon[0] and icon[1]>0,str(icon))

            pg.click("#btn-play-buy")
            pg.wait_for_selector("#side .bank-shape-bar")
            check("catalog lists all 8 games",pg.locator("#side .scard").count()==8)
            check("store offers all six bank shapes",pg.locator("#side .bank-shape-btn").count()==6)
            hd=pg.locator('.scard[data-game="Hot Dog Jackpot"]')
            check("Hot Dog Jackpot locked until Day 3",hd.is_disabled() and "locked" in (hd.get_attribute("class") or "") and "Day 3" in hd.text_content())
            labels=pg.eval_on_selector_all("button:not(.scard)","els=>els.map(e=>e.textContent.trim())")
            check("no spin/play button anywhere (operator only)",not [l for l in labels if re.match(r"^(spin|play)\b",l,re.I)],str(labels))
            check("bank price is four times the single-seat price", "$16,800" in pg.text_content('.scard[data-game="Static Hour"]'))

            cash=g.state()["bankroll"]
            check("locked bank spot cannot be purchased",g.api("/api/buy-bank",{"game":"Static Hour","spot_id":"S2","shape":"endcap2"},ok=False)==400)
            check("incompatible bank shape is refused",g.api("/api/buy-bank",{"game":"Static Hour","spot_id":"S1","shape":"double10"},ok=False)==400)
            check("refused purchases leave bankroll unchanged",g.state()["bankroll"]==cash)

            pg.click('.scard[data-game="Static Hour"]')
            g.click_api('.bank-spot[data-spot="S1"]',"/api/buy-bank")
            st=g.state(); b=st["banks"][0]; uid=b["uids"][0]
            check("UI buys and places a four-seat bank",pg.locator("#sprites .cab").count()==4 and len(st["machines"])==4)
            check("purchase deducts the whole bank cost",st["bankroll"]==cash-16800)
            check("every cabinet faces the viewer and has its own stool",
                  all(m["facing"]=="sw" for m in st["machines"]) and pg.locator("#sprites .cab[data-dir=front]").count()==4 and pg.locator("#sprites .tq-stool").count()==4)
            check("every cabinet is labelled with its name and coordinates",all("Static Hour" in (pg.locator('.tile[data-x="%d"][data-y="1"]'%x).get_attribute("title") or "") for x in range(2,6)))
            check("occupied spot refuses another bank",g.api("/api/buy-bank",{"game":"Night Market","spot_id":"S1","shape":"row4"},ok=False)==400)

            check("inspector shows bank, seats and upkeep",all(t in pg.text_content("#side") for t in ["Straight Row of 4","4 front-facing seats","Upkeep","RTP (whole bank)","Bet range"]),pg.text_content("#side"))
            before=g.state()["machines"][0]["rtp"]
            g.click_api("#rtp-up","/api/bank-config")
            check("RTP increase applies to the whole bank",all(abs(m["rtp"]-(before+.005))<.00001 for m in g.state()["machines"]))
            g.click_api("#rtp-down","/api/bank-config")
            check("RTP decrease restores every seat",all(abs(m["rtp"]-before)<.00001 for m in g.state()["machines"]))
            g.click_api('.preset-btn[data-preset="penny"]',"/api/bank-config")
            pre=next(x for x in g.state()["floor"]["bet_presets"] if x["id"]=="penny")
            check("bet preset applies to the whole bank",all(m["min_bet"]==pre["min_bet"] and m["max_bet"]==pre["max_bet"] for m in g.state()["machines"]))
            g.click_api('.preset-btn[data-preset="mid"]',"/api/bank-config") if pg.locator('.preset-btn[data-preset="mid"]').count() else None
            check("banner offers MOVE, BETS and LOOK without rotation",all(pg.locator(q).is_visible() for q in ["#czq-move","#czq-bets","#czq-look"]) and pg.locator("#czq-rotate").count()==0)
            pg.keyboard.press("r"); pg.wait_for_timeout(150)
            check("R keeps the bank facing the viewer",all(m["facing"]=="sw" for m in g.state()["machines"]))

            # Store and restore through the inspector.
            g.click_api("#btn-store-bank","/api/store-bank")
            check("Store removes the whole bank from the floor",pg.locator("#sprites .cab").count()==0 and all(m["stored"] for m in g.state()["machines"]))
            pg.click(".place-stored-bank")
            g.click_api('.bank-spot[data-spot="S1"]',"/api/move-bank")
            check("stored bank returns to its spot unchanged",pg.locator("#sprites .cab").count()==4 and [m["uid"] for m in g.state()["machines"]]==b["uids"])

            if pg.locator("#cz-done").count(): pg.click("#cz-done")
            cab=pg.locator('.cab[data-uid="'+uid+'"]')
            cab.click(button="right",position={"x":45,"y":65})
            items=pg.locator("#ctx .ctx-item").all_text_contents()
            check("right-click offers bank Inspect / KPI / Move / Store / Sell",len(items)==5 and all(any(x.startswith(y) for x in items) for y in ["Inspect","KPI Review","Move","Store","Sell"]),str(items))
            pg.keyboard.press("Escape")
            check("Escape dismisses the context menu",pg.locator("#ctx").is_hidden())
            cab.click(button="right",position={"x":45,"y":65})
            pg.mouse.click(5,5)
            pg.dispatch_event("body","pointerdown")
            check("outside click dismisses the context menu",pg.locator("#ctx").is_hidden())
            pg.locator('.tile[data-x="8"][data-y="0"]').click(button="right")
            check("right-click on decor cannot buy the cashier tile","Blocked by decor" in pg.text_content("#ctx") and pg.locator("#ctx .ctx-item:disabled").count()==1,pg.locator("#ctx").inner_text())
            pg.keyboard.press("Escape")

            # Live day.
            pg.click('#run-hud .speed[data-speed="4"]')
            pg.click("#btn-run")
            pg.wait_for_selector("#guests .guest[data-pose=seated]",timeout=25000)
            check("run HUD shows speeds and Finish",pg.locator("#run-hud .speed").count()==3 and pg.locator("#btn-finish").is_visible())
            live=pg.evaluate("""() => {
              const gs=[...document.querySelectorAll('#guests .guest')];
              const seats=gs.filter(x=>x.dataset.pose==='seated');
              const w=S.walk;
              return {n:gs.length,arch:gs.map(x=>x.dataset.arch),front:gs.every(x=>x.dataset.dir==='front'&&!x.querySelector('img').src.includes('_walk_up_')),
                seatedFront:seats.every(x=>x.querySelector('img').src.includes('_seated_front_')),
                aligned:seats.every(x=>{const s=document.querySelector('.tq-stool[data-stool="'+x.dataset.seat+'"]');return s&&Math.abs(parseFloat(x.style.left)+parseFloat(x.style.width)/2-parseFloat(s.style.left)-parseFloat(s.style.width)/2)<2;}),
                unique:new Set(seats.map(x=>x.dataset.seat)).size===seats.length,
                bubbles:[...document.querySelectorAll('#bubbles .bub')].every(x=>['happy','bored','jackpot','drink'].includes(x.dataset.mood)&&x.querySelector('img.mood-ico')&&x.querySelectorAll('.chips').length===1),
                locked:[...document.querySelectorAll('.bank-spot.locked')].every(x=>{const s=S.st.floor.bank_spots.find(p=>p.id===x.dataset.spot);return !w.ok.has(s.x+','+s.y);}),
                inside:[...document.querySelectorAll('#guests .guest')].every(x=>!S.st.floor.bank_spots.some(s=>s.locked&&Math.floor(+x.dataset.u)>=s.x&&Math.floor(+x.dataset.u)<s.x+s.w&&Math.floor(+x.dataset.v)>=s.y&&Math.floor(+x.dataset.v)<s.y+s.h))};
            }""")
            check("guests are customer archetypes",live["n"]>0 and set(live["arch"])<={"Grandma","Tourist","High Roller","Whale","Influencer"},str(live))
            check("walking and seated patrons all face the viewer",live["front"] and live["seatedFront"],str(live))
            check("seated patrons are centred on separate stools",live["aligned"] and live["unique"],str(live))
            check("guests have mood bubbles and retain want details",live["bubbles"],str(live))
            check("locked spots stay closed to walking patrons",live["locked"] and live["inside"],str(live))
            check("occupied cabinets switch to lit artwork",pg.evaluate("""() => [...document.querySelectorAll('#guests .guest[data-pose=seated]')].every(x=>document.querySelector('.cab[data-uid="'+x.dataset.seat+'"] img.art').src.includes('_lit_'))"""))
            t1=pg.text_content("#hud-time");pg.wait_for_timeout(400)
            check("clock advances while the day plays",t1!=pg.text_content("#hud-time"))
            pg.click("#btn-finish");pg.wait_for_selector("#eod")
            check("end-of-day P&L modal",all(t in pg.text_content("#eod") for t in ["DAY 1 CLOSED","Net win","Upkeep","Day profit","Bankroll"]))
            check("end-of-day upkeep covers every seat","4 cabinets" in pg.text_content("#eod"))
            pg.click("#eod-kpi");pg.wait_for_selector("#kpi-screen:not([hidden])")
            heads=pg.eval_on_selector_all("#kpi-table th.kpi-col","els=>els.map(e=>e.dataset.col)")
            check("KPI table has the exact 14 columns",heads==KPI_COLS,str(heads))
            check("KPI table counts all four seats",g.api("/api/review?day=1")["review"]["total"]["Units"]==4)
            check("no MOCK DATA tag anywhere","MOCK DATA" not in pg.content().upper())
            with pg.expect_download() as dl: pg.click("#btn-export")
            content=open(dl.value.path(),encoding="utf-8-sig").read()
            check("KPI CSV export contains the game data","Static Hour" in content and "RTP" in content,content[:200])
            pg.click("#btn-back")

            pg.click('.cab[data-uid="'+uid+'"]')
            pg.click("#btn-unit-kpi");pg.wait_for_selector("#unit-review")
            check("inspector opens per-machine KPI review","Static Hour" in pg.text_content("#unit-review"))
            pg.click("#um-close");pg.click("#cz-done")

            # Save, collision and reload.
            g.click_api("#btn-save","/api/save")
            slug=g.state()["slug"]; path=os.path.join(DATA["saves"],slug+".yaml")
            saved=g.state()
            doc=yaml.safe_load(open(path))
            check("save written as YAML",doc["day"]==2 and len(doc["banks"])==1 and len(doc["machines"])==4)
            check("zero .json files in saves and exports",not glob.glob(os.path.join(DATA["saves"],"*.json")) and not glob.glob(os.path.join(DATA["exports"],"*.json")))
            # Repeating Save on the owned casino updates that same file.
            g.click_api("#btn-save","/api/save")
            check("saving the owned casino again updates its file",yaml.safe_load(open(path))["machines"]==doc["machines"])
            g.api("/api/new",{"name":NAME,"seed":"7"});g.resume()
            pg.click("#btn-save");pg.wait_for_selector("#save-collision")
            check("another casino with the same name asks before overwriting",pg.locator("#save-collision").is_visible())
            pg.click("#collide-cancel")
            check("cancelling overwrite keeps the save",yaml.safe_load(open(path))["machines"]==doc["machines"])
            g.load_ui(slug)
            st=g.state()
            check("loaded save restores day, bankroll, banks and history",st["day"]==saved["day"] and st["bankroll"]==saved["bankroll"] and st["banks"]==saved["banks"] and all(m.get("history") for m in st["machines"]))

            # API validation.
            bad=[None,"inf","-inf",float("nan"),"abc"]
            codes=[g.raw("/api/rtp",json.dumps({"uid":uid,"rtp":v}))[0] for v in bad]
            codes.append(g.raw("/api/rtp",json.dumps({"uid":uid}))[0])
            check("invalid RTP values answer a clean 400",codes==[400]*6,str(codes))
            check("boolean coordinates rejected",g.api("/api/buy",{"game":"Static Hour","x":True,"y":False},ok=False)==400 and g.api("/api/move",{"uid":uid,"x":True,"y":True},ok=False)==400)
            for key,val in [("rtp",None),("rtp",2),("trope","unknown")]:
                code=g.api("/api/bank-config",{"bank_id":b["id"],key:val},ok=False)
                check("invalid bank "+key+" "+str(val)+" is refused or bounded",code==400 or (key=="rtp" and all(.0<m["rtp"]<=1 for m in g.state()["machines"])),str(code))
            code,data=g.raw("/api/load",json.dumps({"slug":"no-such-save"}))
            check("missing save is a clean 404",code==404 and "Traceback" not in json.dumps(data))

            # Expand and move the whole bank.
            g.api("/api/expand-floor",{"tier":2});g.resume()
            check("East Wing renders an 11x8 floor",pg.locator("#tiles .tile").count()==88)
            pg.click('.cab[data-uid="'+uid+'"]')
            # A four-seat row moves to no other tier-2 spot; store it and buy a movable pair.
            g.click_api("#btn-store-bank","/api/store-bank")
            pg.click('[data-btab="store"]')
            pg.click('.bank-shape-btn[data-shape="endcap2"]')
            pg.click('.scard[data-game="Night Market"]')
            g.click_api('.bank-spot[data-spot="S2"]',"/api/buy-bank")
            pair=next(x for x in g.state()["banks"] if x["shape"]=="endcap2")
            pg.click("#czq-move")
            check("moving a bank highlights compatible fixed spots",pg.locator('.bank-spot[data-spot="S4"].ready').count()==1 and pg.locator('.bank-spot[data-spot="S4"]').count()==1)
            g.click_api('.bank-spot[data-spot="S4"]',"/api/move-bank")
            moved=[m for m in g.state()["machines"] if m["uid"] in pair["uids"]]
            check("Move relocates every seat of the bank",[(m["x"],m["y"]) for m in moved]==[(7,1),(8,1)] and all(m["facing"]=="sw" for m in moved))

            pg.click('.cab[data-uid="'+pair["uids"][0]+'"]')
            cash=g.state()["bankroll"];cost=g.state()
            game=next(x for x in cost["catalog"] if x["game"]=="Night Market")
            pg.click("#btn-sell-bank");pg.wait_for_selector("#side #sell-confirm")
            check("Sell asks before removing a bank",len(g.state()["banks"])==2)
            pg.click("#sell-cancel")
            check("cancelling Sell keeps the bank",len(g.state()["banks"])==2 and g.state()["bankroll"]==cash)
            pg.click("#btn-sell-bank");pg.keyboard.press("Escape")
            check("Escape cancels Sell",len(g.state()["banks"])==2)
            pg.click("#btn-sell-bank")
            g.click_api("#sell-confirm-ok","/api/sell-bank")
            check("confirmed Sell refunds half the bank cost",g.state()["bankroll"]==cash+game["buy_cost"] and len(g.state()["banks"])==1)

            # Unsaved-progress guard.
            pg.click("#cz-home") if pg.locator("#cz-home").count() and pg.locator("#cz-home").is_visible() else pg.click("#btn-menu")
            pg.wait_for_selector("#setup:not([hidden])")
            pg.fill("#in-name","Second Casino");pg.click("#btn-new")
            pg.wait_for_timeout(200)
            check("new casino with unsaved progress asks first",pg.locator("#modal").is_visible() and "UNSAVED PROGRESS" in pg.text_content("#modal"))
            pg.keyboard.press("Escape")
            check("cancel keeps the unsaved casino",g.state()["name"]==NAME)

            # Legacy save migration through the actual Load button.
            sys.path.insert(0, os.path.join(ROM, "tests"))
            sys.path.insert(0, ROM)
            from helpers import write_legacy_save
            from ct import data as ctdata, engine as ctengine, storage as ctstorage
            old_dir = os.environ.get("CT_SAVES_DIR")
            os.environ["CT_SAVES_DIR"] = g.saves
            try:
                write_legacy_save("Legacy Browser Save", ["Static Hour"] * 3, seed="99")
                legacy = ctengine.Game(ctdata.load(), ctstorage.load_state("legacy-browser-save"))
                legacy.run_day()
                with open(os.path.join(g.saves, "legacy-browser-save.yaml"), "w") as fh:
                    yaml.safe_dump(legacy.state, fh)
                write_legacy_save("Legacy Overflow Browser", ["Static Hour", "Wire Garden", "Moon Pawnshop", "Night Market", "Lost & Found"])
            finally:
                if old_dir is None: os.environ.pop("CT_SAVES_DIR", None)
                else: os.environ["CT_SAVES_DIR"] = old_dir
            g.load_ui("legacy-browser-save")
            st=g.state()
            check("loading a legacy save migrates its machines into a front-facing bank",len(st["banks"])==1 and len(st["machines"])==3 and all(m["facing"]=="sw" and m["history"] for m in st["machines"]))
            check("migrated legacy machines render on stools",pg.locator("#sprites .cab").count()==3 and pg.locator("#sprites .tq-stool").count()==3)

            g.load_ui("legacy-overflow-browser")
            st=g.state()
            stored=[b for b in st["banks"] if b["stored"]]
            check("legacy overflow is a stored bank",len(stored)==1 and len(stored[0]["uids"])==1 and all(m.get("bank_id") for m in st["machines"]))
            def menu_on_tile(x,y):
                pg.locator(f'#tiles .tile[data-x="{x}"][data-y="{y}"]').dispatch_event("contextmenu",{"clientX":300,"clientY":300,"bubbles":True,"cancelable":True})
                pg.wait_for_timeout(100)
                return pg.locator("#ctx").inner_text() if pg.locator("#ctx").is_visible() else ""
            pg.locator('.cab[data-uid="'+st["banks"][0]["uids"][0]+'"]').dispatch_event("contextmenu",{"clientX":300,"clientY":300,"bubbles":True,"cancelable":True})
            bank_menu=pg.locator("#ctx").inner_text()
            check("mixed bank menu is honest and has no Rotate","mixed bank" in bank_menu.lower() and "Rotate" not in bank_menu,bank_menu)
            carpet=menu_on_tile(4,6)
            check("empty carpet with no open spots offers no single-machine purchase","Buy & Place here" not in carpet and pg.locator("#ctx:not([hidden]) .ctx-item").count()==0,carpet)
            g.api("/api/store-bank",{"bank_id":st["banks"][0]["id"]});g.resume()
            carpet=menu_on_tile(4,6)
            pg.wait_for_timeout(50)
            check("empty carpet offers bank purchases on an open spot","buy a bank · main row" in carpet.lower() and "seats" in carpet.lower() and "$16,800" in carpet,carpet)
            pg.keyboard.press("Escape")
            locked=menu_on_tile(1,4)
            check("locked spot offers no purchase","Locked until" in locked and "$" not in locked,locked)
            pg.keyboard.press("Escape")

            pg.click("#btn-play-buy");pg.click('[data-btab="cabinets"]')
            row=pg.locator('.store-item[data-bank="'+stored[0]["id"]+'"]')
            check("My cabinets shows only stored banks",pg.locator("#side .store-item[data-uid]").count()==0 and row.count()==1)
            row.locator(".sell-stored-bank").click()
            cash=g.state()["bankroll"]
            check("selling a stored bank asks inline","Sell for" in row.locator("#sell-confirm").inner_text() and not pg.locator("#modal").is_visible())
            pg.click("#sell-cancel")
            check("cancelling the inline sale keeps credits and bank",g.state()["bankroll"]==cash and len(g.state()["banks"])==2)
            row.locator(".place-stored-bank").click()
            g.click_api('.bank-spot[data-spot="S1"]',"/api/move-bank")
            st=g.state()
            placed=next(b for b in st["banks"] if b["id"]==stored[0]["id"])
            check("migrated stored bank can be placed on a spot",placed["spot_id"]=="S1" and not placed["stored"])
            partial=menu_on_tile(3,1)
            check("unused seat of a partial bank never offers a single machine","Buy" not in partial and "Rotate" not in partial,partial)
            pg.keyboard.press("Escape")
            pg.keyboard.press("r");pg.wait_for_timeout(100)
            check("R leaves every cabinet facing front",all(m["facing"]=="sw" for m in g.state()["machines"]))
            g.done()
            for w, h in ((800, 600), (640, 480)):
                pg.set_viewport_size({"width": w, "height": h})
                pg.wait_for_timeout(250)
                layout = pg.evaluate("""() => {
                  const rect = s => document.querySelector(s).getBoundingClientRect();
                  const tiles = [...document.querySelectorAll('#tiles .tile')].map(e => e.getBoundingClientRect());
                  const hits = (a,b) => a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;
                  const covered = ['#run-hud','#btn-play-buy','#zoom-pan'].filter(s => tiles.some(t => hits(t, rect(s))));
                  const top = [...document.querySelectorAll('#topbar .pill-stat, #topbar button')].filter(e => !e.hidden && e.getBoundingClientRect().width).map(e => e.getBoundingClientRect()).sort((a,b)=>a.left-b.left);
                  const topOverlap = top.some((r,i) => r.left < 0 || r.right > innerWidth || (i > 0 && top[i-1].right > r.left + .5));
                  return {covered, topOverlap, tiles: tiles.length};
                }""")
                check(f"{w}x{h} keeps the floor and top bar clear", layout["tiles"] > 0 and not layout["covered"] and not layout["topOverlap"], layout)
            pg.set_viewport_size({"width": 1280, "height": 800})
            pg.wait_for_timeout(150)
        finally:
            browser.close()

if __name__ == "__main__":
    main()
