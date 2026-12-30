#!/usr/bin/env python3
"""Additional browser regression coverage for the three-quarter casino floor.
Uses throwaway save and export folders.
"""
import csv
import glob
import io
import math
import re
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
        run(base)
    except Exception as e:  # a crash is a failure, reported with its message
        import traceback; traceback.print_exc()
        check("Restored E2E ran to the end without a crash", False, repr(e))
    finally:
        srv.terminate()
        try:
            srv.wait(5)
        except subprocess.TimeoutExpired:
            srv.kill()
        shutil.rmtree(tmp, ignore_errors=True)
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    print(f"\nRESTORED E2E: {passed}/{len(RESULTS)} checks passed")
    sys.exit(0 if passed == len(RESULTS) else 1)


KPI_COLS = ['Game', 'Vol', 'Units', 'Players', 'Sessions', 'Spins', 'Spins/Sess', 'Avg Bet', 'Coin-In', 'Coin-Out', 'Net Win', 'Hold %', 'RTP', 'Win/Unit/Day']


def run(base):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from browser_helpers import BrowserGame
    with sync_playwright() as p:
        browser=p.chromium.launch()
        try:
            g = BrowserGame(browser, base, check, DATA["saves"])
            pg = g.pg

            def sync():
                pg.goto(base + "/", wait_until="domcontentloaded")
                pg.wait_for_selector("#setup:not([hidden])")
                if pg.locator("#btn-resume").count() and pg.locator("#btn-resume").is_visible():
                    pg.click("#btn-resume")
                else:
                    pg.evaluate("""() => fetch('/api/state').then(r=>r.json()).then(j=>{setState(j.state);show('floor-screen');buildFloor();renderAll();})""")
                pg.wait_for_selector("#floor.tq-floor .tile")

            def number(t):
                t = t.replace(",", "").replace("$", "").replace("%", "").strip()
                return float(t) if re.fullmatch(r"-?\d+(\.\d+)?", t) else 0.0

            def cell(k, col):
                return pg.text_content('#um-table td[data-k="' + k + '"][data-col="' + col + '"]').strip()

            def open_unit(uid):
                pg.locator('.cab[data-uid="' + uid + '"]').dispatch_event(
                    "contextmenu", {"bubbles": True, "clientX": 0, "clientY": 0})
                if pg.locator("#ctx .ctx-item").filter(has_text="KPI Review").count() == 0:
                    pg.keyboard.press("Escape")
                    pg.evaluate("(uid)=>openUnitReview(uid)", uid)
                else:
                    pg.locator("#ctx .ctx-item").filter(has_text="KPI Review").click()
                pg.wait_for_selector("#unit-review")

            pg.goto(base + "/", wait_until="domcontentloaded")
            pg.wait_for_selector("#setup:not([hidden])")
            check("setup shows the default starting bankroll", "$48,200" in pg.text_content("#setup"))
            g.new_ui("Restored Coverage", "42")
            g.api("/api/buy-bank", {"game": "Static Hour", "spot_id": "S1", "shape": "row4"})
            sync()
            st = g.state()
            uid = st["machines"][0]["uid"]
            bank_id = st["banks"][0]["id"]

            # Projection, sprites and fresh-machine reporting.
            proj = pg.evaluate("""() => {
              const out=[];
              for(const [x,y] of [[0,0],[2.5,1.5],[8,6]]) {
                const p=isoToScreen(x,y), q=screenToIso(p.x,p.y);
                out.push(Math.abs(q.u-x)<1e-8 && Math.abs(q.v-y)<1e-8);
              }
              return out.every(Boolean);
            }""")
            check("floor projection converts screen coordinates back to the same tiles", proj)
            art = pg.evaluate("""async () => {
              const out=[];
              for(const [name,p] of Object.entries(window.CT_ASSETS.patrons)) {
                const guest={arch:name,id:0};
                for(const seated of [false,true]) {
                  const src=window.CT_ASSETS.patronSrc(window.CT_ASSETS.patronLook(guest),seated,'down',1);
                  const im=new Image(); im.src=src;
                  try {await im.decode();} catch(e) {}
                  out.push({name,seated,ok:im.naturalWidth>0,src});
                }
              }
              return out;
            }""")
            check("all six patron looks load walking and seated artwork",
                  len(art) == 12 and all(x["ok"] for x in art)
                  and {x["name"] for x in art} == {"Grandma","Tourist","High Roller","Whale","Influencer","Regular"}, str(art))
            frames = pg.evaluate("""() => {
              const el=document.createElement('div'), im=document.createElement('img');
              el.className='guest tq-patron walking'; el.appendChild(im);
              const x={g:{arch:'Regular',id:1},el,sheetImg:im};
              const out=[];
              for(const h of ['sw','se','nw','ne']) for(const c of [0,1,2,3]) {
                setGuestFrame(x,h,c,false);out.push([el.dataset.dir,im.getAttribute('src')]);
              }
              setGuestFrame(x,'sw',1,true);
              return {walk:out,seated:im.getAttribute('src'),look:el.dataset.look};
            }""")
            check("regular patron animates three front-facing walking frames in every heading",
                  all(d == "front" and "patron_regular_walk_down_" in s for d,s in frames["walk"])
                  and len({s for _,s in frames["walk"]}) == 3, str(frames))
            check("regular patron has a front-facing seated sprite",
                  "patron_regular_seated_front" in frames["seated"] and frames["look"] == "Regular", str(frames))

            pg.click('.cab[data-uid="' + uid + '"]')
            pg.click("#btn-unit-kpi")
            pg.wait_for_selector("#unit-review")
            txt = pg.text_content("#unit-review")
            check("fresh cabinet review shows empty values without invalid numbers",
                  number(cell("Spins","today")) == 0 and cell("Hold %","today") == "—"
                  and "No days on the floor yet" in txt and not any(w in txt for w in ["NaN","Infinity","undefined"]), txt[:300])
            pg.click("#um-close")

            game = pg.evaluate("() => S.cat['Static Hour']")
            for direction, limit in [("up","max_rtp"),("down","min_rtp")]:
                g.api("/api/bank-config", {"bank_id":bank_id,"rtp":game[limit]})
                pg.evaluate("() => fetch('/api/state').then(r=>r.json()).then(j=>{setState(j.state);renderAll();})")
                g.click_api("#rtp-" + direction, "/api/bank-config")
                vals = [m["rtp"] for m in g.state()["machines"]]
                check("bank RTP stops at its " + ("maximum" if direction == "up" else "minimum"),
                      all(abs(v-game[limit]) < .00001 for v in vals), str(vals))
            g.api("/api/bank-config", {"bank_id":bank_id,"rtp":game["default_rtp"]})
            sync()

            # HUD artwork and interaction states.
            pg.click('.cab[data-uid="' + uid + '"]')
            pg.wait_for_selector("#cz-banner:not([hidden])")
            panels = pg.evaluate("""() => ['#side','#floor-stats'].map(q=>{
              const c=getComputedStyle(document.querySelector(q));
              return [c.borderImageSource,c.borderImageSlice,c.borderImageWidth];
            })""")
            check("HUD panels use Lilah's frame with 32 px nine-slice insets",
                  all("hud_panel_frame_1x" in p[0] and p[1].startswith("32") and "fill" in p[1] and p[2].startswith("32") for p in panels), str(panels))
            check("casino name uses the HUD pill",
                  "hud_pill" in pg.locator("#cz-banner .casino-btn").evaluate("e=>getComputedStyle(e).backgroundImage"))
            check("build-mode statistics use HUD stat chips",
                  pg.locator("#cz-banner .cz-stat").first.evaluate("e=>getComputedStyle(e,'::before').backgroundImage.includes('hud_stat_chip')"))
            controls = pg.locator("#cz-save, #cz-home")
            for i in range(controls.count()):
                b = controls.nth(i)
                pg.mouse.move(2,2)
                normal = b.evaluate("e=>getComputedStyle(e).backgroundImage")
                b.hover()
                pg.wait_for_timeout(200)
                hover = b.evaluate("e=>getComputedStyle(e).backgroundImage")
                pg.mouse.down()
                pg.wait_for_timeout(100)
                pressed = b.evaluate("e=>getComputedStyle(e).backgroundImage")
                pg.mouse.move(2,2)
                pg.mouse.up()
                check("build control " + str(b.get_attribute("id")) + " shows normal, hover and pressed burgundy artwork",
                      "hud_button_normal" in normal and "hud_button_hover" in hover and "hud_button_pressed" in pressed,
                      str([normal,hover,pressed]))
            pg.click("#cz-done")

            # Render a complete live day deterministically through the game's own renderer.
            pg.evaluate("""async () => {
              const original=window.drawRun;
              const raf=window.requestAnimationFrame.bind(window);
              window.__restore=()=>{window.drawRun=original;window.requestAnimationFrame=raf;};
              window.drawRun=function(...args){window.__liveArgs=args;return original(...args);};
              const out=await (await fetch('/api/run-day',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'})).json();
              window.__dayOut=out;
              startRun(out);
              let frozen=true;
              window.requestAnimationFrame=(cb)=>frozen ? 0 : raf(cb);
              window.__unfreeze=()=>{frozen=false;window.requestAnimationFrame=raf;};
            }""")
            pg.wait_for_function("() => !!window.__liveArgs")
            probe = pg.evaluate("""() => {
              const [guests,,GL,BL,mById]=window.__liveArgs;
              const machines=S.st.machines.filter(m=>!m.stored);
              const seatKeys=new Set(machines.map(m=>m.x+','+(m.y+1)));
              const bad=[],anchors=[],orders=[],looks=new Set(),walkFrames=new Set();
              let seated=0,walkers=0,depths=0,stacked=0,pairs=0;
              let best=null;
              for(let t=0;t<=600;t+=3) {
                drawRun(guests,t,GL,BL,mById);
                const els=[...GL.querySelectorAll('.guest')];
                for(const e of els) {
                  looks.add(e.dataset.look);
                  if(e.dataset.pose==='seated') {
                    seated++;
                    const cab=document.querySelector('.cab[data-uid="'+e.dataset.seat+'"]');
                    const stool=document.querySelector('.tq-stool[data-stool="'+e.dataset.seat+'"]');
                    const n=(x,k)=>parseFloat(x.style[k]);
                    const ax=n(e,'left')+n(e,'width')*64/128;
                    const ay=n(e,'top')+n(e,'height')*132/160;
                    const bx=n(cab,'left')+n(cab,'width')*80/160;
                    const by=n(cab,'top')+n(cab,'height')*264/288;
                    if(Math.abs(ax-bx)>.1 || Math.abs(ay-by)>.1) anchors.push([e.dataset.gid,ax,ay,bx,by]);
                    if(!(+cab.style.zIndex < +stool.style.zIndex && +stool.style.zIndex < +e.style.zIndex)) orders.push(e.dataset.gid);
                  } else {
                    walkers++;
                    const key=Math.floor(+e.dataset.u)+','+Math.floor(+e.dataset.v);
                    if(seatKeys.has(key)||!S.walk.ok.has(key)) bad.push([t,e.dataset.gid,key]);
                    if(e.classList.contains('walking')) walkFrames.add(e.dataset.frame);
                    if(+e.style.zIndex!==tqDepth(+e.dataset.v) && Math.abs(+e.style.zIndex-tqDepth(+e.dataset.v))>1) depths++;
                  }
                }
                const ws=els.filter(e=>e.dataset.pose!=='seated').sort((a,b)=>+a.dataset.v-+b.dataset.v);
                for(let i=1;i<ws.length;i++) if(+ws[i].style.zIndex < +ws[i-1].style.zIndex) depths++;
                for(let i=0;i<ws.length;i++) for(let j=i+1;j<ws.length;j++) {
                  pairs++;
                  if(Math.hypot(parseFloat(ws[i].style.left)-parseFloat(ws[j].style.left),parseFloat(ws[i].style.top)-parseFloat(ws[j].style.top))<2) stacked++;
                }
                const ns=els.filter(e=>e.dataset.pose==='seated').length;
                if(!best && ns>0 && els.length>ns && t>60) best=t;
              }
              if(best!==null) drawRun(guests,best,GL,BL,mById);
              window.__frozenDay={guests:[guests,best,GL,BL,mById]};
              return {bad:bad.slice(0,8),anchors:anchors.slice(0,8),orders:orders.slice(0,8),seated,walkers,depths,stacked,pairs,looks:[...looks],walkFrames:[...walkFrames],best};
            }""")
            check("walkers stay out of every seat tile throughout the day", probe["walkers"] > 0 and not probe["bad"], str(probe["bad"]))
            check("seated patron anchor (64,132) matches cabinet seat anchor (80,264)", probe["seated"] > 0 and not probe["anchors"], str(probe["anchors"]))
            check("cabinet, stool and seated patron are drawn in that order", probe["seated"] > 0 and not probe["orders"], str(probe["orders"]))
            check("walking patrons are depth-sorted by their feet", probe["depths"] == 0, str(probe["depths"]))
            check("walking patrons do not stack on the same spot", probe["stacked"] == 0, str(probe["stacked"]))
            check("regular patrons appear during a live day", "Regular" in probe["looks"], str(probe["looks"]))
            chips = pg.evaluate("""() => [...document.querySelectorAll('#bubbles .bub')].map(b=>b.querySelectorAll('.chips svg, .chips .chip, .chips [class*=chip]').length)""")
            check("live patrons retain their theme, reel and volatility want details",
                  len(chips)>0 and all(n>=1 for n in chips), str(chips))
            pg.evaluate("""() => {
              document.querySelector('#floor-stats').hidden=false;
            }""")
            hover_gid = pg.evaluate("""() => {
              const e=document.querySelector('#guests .guest[data-pose=seated]');
              if(e) e.dispatchEvent(new MouseEvent('mouseenter'));
              const [guests,t,GL,BL,mById]=window.__frozenDay.guests;
              drawRun(guests,t,GL,BL,mById);
              return e?e.dataset.gid:null;
            }""")
            check("hovering a seated patron expands its detail bubble",
                  hover_gid is not None and pg.locator('#bubbles .bub[data-gid="' + str(hover_gid) + '"].is-full').count()==1)
            check("live floor statistics update during the day",
                  "DAY 1" in pg.text_content("#gains-title") and number(pg.text_content("#lg-spins")) > 0,
                  pg.text_content("#gains"))

            pg.evaluate("""() => { finishRun(window.__dayOut); window.__restore(); }""")
            pg.wait_for_selector("#eod")
            check("no newsletter on Day 1", pg.locator("#eod-read").count() == 0)
            pg.click("#eod-kpi")
            pg.wait_for_selector("#kpi-screen:not([hidden])")
            check("KPI table includes a Total row", "Total" in pg.text_content("#kpi-table tfoot") and pg.locator("#kpi-table tbody tr").count() == 1)
            check("Day 1 KPI verdict is NEW", pg.locator("#kpi-table tbody tr").first.get_attribute("data-verdict") == "NEW")
            with pg.expect_download() as dl:
                pg.click("#btn-export")
            text = open(dl.value.path(), encoding="utf-8-sig").read()
            rows = list(csv.reader(io.StringIO(text)))
            check("KPI export has the exact columns and numeric values",
                  rows[0] == KPI_COLS and len(rows) > 1 and all(len(r) == 14 and all(math.isfinite(float(v)) for v in r[2:]) for r in rows[1:]), str(rows[:3]))
            saved_exports = glob.glob(os.path.join(DATA["exports"], "*.csv"))
            check("KPI export is also saved in the export folder",
                  any(open(p, encoding="utf-8-sig").read() == text for p in saved_exports), str(saved_exports))
            check("KPI review breaks down all five economic player types",
                  all(name in pg.text_content("#kpi-players") for name in ["Grandma","Tourist","Influencer","High Roller","Whale"]),
                  pg.text_content("#kpi-players"))

            pg.click("#btn-back")
            review = lambda u: g.api("/api/machine-review?uid=" + u)["review"]
            total = g.api("/api/review?day=1")["review"]["total"]
            reviews = [review(m["uid"]) for m in g.state()["machines"]]
            check("individual cabinet reviews add up to the day's totals",
                  sum(r["latest"]["Spins"] for r in reviews) == total["Spins"]
                  and sum(r["latest"]["Sessions"] for r in reviews) == total["Sessions"]
                  and abs(sum(r["latest"]["Net Win"] for r in reviews)-total["Net Win"]) <= len(reviews))

            # Subsequent days: newsletter, unlocks and multi-day reports.
            for day in (2,3):
                pg.click("#btn-run")
                pg.wait_for_function("() => S.running")
                pg.click("#btn-finish")
                pg.wait_for_selector("#eod")
                if day == 2:
                    check("no newsletter on Day 2", pg.locator("#eod-read").count() == 0)
                    pg.click("#eod-floor")
            check("Day 3 announces the newsletter", pg.locator("#eod-read").count() == 1)
            pg.click("#eod-read")
            pg.wait_for_selector("#newsletter")
            nl = pg.text_content("#newsletter")
            check("newsletter lists four casinos including the player",
                  pg.locator("#news-standings .stand-row").count() == 4 and pg.locator("#news-standings .stand-row.you").count() == 1)
            check("newsletter shows hottest games and the upcoming trend",
                  "HOTTEST ON YOUR FLOOR" in nl and "UPCOMING TREND" in nl and pg.locator("#news-trend .theme").count() == 1)
            pg.click("#news-close")
            pg.click("#btn-play-buy")
            hd = pg.locator('.scard[data-game="Hot Dog Jackpot"]')
            check("Hot Dog Jackpot is unlocked on Day 4", not hd.is_disabled() and "locked" not in (hd.get_attribute("class") or "").split())
            pg.click("#cz-done")
            st = g.state()
            pg.evaluate("() => {document.querySelector('#floor-stats').hidden=false;}")
            check("newsletter trend remains active on the floor",
                  any(t["source"] == "newsletter" for t in st["trends"]) and pg.locator("#trend-box .trend-row").count() >= 1)
            seen = {}
            for t in st["trends"]:
                if t["from_day"] <= st["day"] <= t["to_day"]:
                    key=(t["theme"],t["source"]); seen[key]=seen.get(key,0)+1
            check("trends of the same theme and source do not stack", all(n == 1 for n in seen.values()), str(seen))

            # Grow the floor and add more titles to exercise report comparisons.
            g.edit_save("Restored Coverage", bankroll=500000)
            for tier in (2,3,4):
                if g.state()["day"] < {2:2,3:4,4:7}[tier]:
                    while g.state()["day"] < {2:2,3:4,4:7}[tier]:
                        g.api("/api/run-day", {})
                g.api("/api/expand-floor", {"tier":tier})
            g.api("/api/buy-bank", {"game":"Night Market","spot_id":"S5","shape":"row6"})
            g.api("/api/buy-bank", {"game":"Dolphin Reef","spot_id":"S6","shape":"prog4"})
            g.api("/api/buy-bank", {"game":"Lost & Found","spot_id":"S7","shape":"double10"})
            for _ in range(3):
                g.api("/api/run-day", {})
            sync()

            pg.click("#btn-kpi")
            pg.wait_for_selector("#kpi-screen:not([hidden])")
            verdicts=pg.eval_on_selector_all("#kpi-table tbody tr","els=>els.map(e=>e.dataset.verdict)")
            check("multi-day verdicts are valid", bool(verdicts) and set(verdicts) <= {"HIT","STEADY","WATCH","DOG","NEW"}, str(verdicts))
            tile=pg.text_content("#tile-avg-spins").strip()
            total_cell=pg.text_content('#kpi-table tfoot td[data-col="Spins/Sess"]').strip()
            check("average spins tile matches the KPI total", tile == total_cell and tile != "", str([tile,total_cell]))
            check("multi-day sparklines are drawn for every title", pg.locator("#kpi-table svg.spark polyline").count() == len(verdicts))
            counts={}
            for f,allowed in (("well",{"HIT","STEADY"}),("under",{"WATCH","DOG"}),("new",{"NEW"})):
                pg.click(f'.filter[data-filter="{f}"]')
                vs=pg.eval_on_selector_all("#kpi-table tbody tr[data-verdict]","els=>els.map(e=>e.dataset.verdict)")
                counts[f]=len(vs)
                check(f"KPI filter {f} shows only matching verdicts",set(vs)<=allowed,str(vs))
            check("KPI filters partition all titles",sum(counts.values())==len(verdicts),str(counts))
            pg.click('.filter[data-filter="all"]')
            for col in ("Spins","Net Win"):
                pg.click(f'#kpi-table th[data-col="{col}"]')
                vals=[number(t) for t in pg.eval_on_selector_all(f'#kpi-table tbody td[data-col="{col}"]',"els=>els.map(e=>e.textContent)")]
                check(f"KPI sorts by {col} descending",vals==sorted(vals,reverse=True),str(vals))
                if col=="Spins":
                    pg.click(f'#kpi-table th[data-col="{col}"]')
                    vals=[number(t) for t in pg.eval_on_selector_all(f'#kpi-table tbody td[data-col="{col}"]',"els=>els.map(e=>e.textContent)")]
                    check("KPI sorts by Spins ascending",vals==sorted(vals),str(vals))
            pnl=pg.text_content("#kpi-pnl")
            check("KPI profit panel shows upkeep and closing bankroll","Daily upkeep" in pnl and "Bankroll at close" in pnl)
            latest=pg.text_content("#kpi-daylabel")
            pg.click("#kpi-prev")
            pg.wait_for_function("(old)=>document.querySelector('#kpi-daylabel').textContent!==old",arg=latest)
            check("KPI day navigation opens the previous day",pg.text_content("#kpi-daylabel")!=latest)
            pg.click("#kpi-next")
            pg.wait_for_function("(old)=>document.querySelector('#kpi-daylabel').textContent===old",arg=latest)
            check("KPI day navigation returns to the latest day",pg.text_content("#kpi-daylabel")==latest)
            pg.click("#btn-back")

            # Grown-floor spacing and labels.
            labels=pg.evaluate("""() => [...document.querySelectorAll('.bank-spot.empty')].map(e=>{
              const a=e.getBoundingClientRect(),b=e.querySelector('.spot-tag').getBoundingClientRect();
              return {text:e.textContent.trim(),inside:b.left>=a.left+1&&b.right<=a.right-1&&b.top>=a.top+1&&b.bottom<=a.bottom-1};
            })""")
            check("every empty-spot label fits inside its dashed outline",len(labels)>0 and all(x["inside"] for x in labels),str(labels))

            pg.evaluate("""async () => {
              const original=window.drawRun;
              window.__restore=()=>{window.drawRun=original;};
              window.drawRun=function(...args){window.__liveArgs=args;return original(...args);};
              const out=await (await fetch('/api/run-day',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'})).json();
              window.__dayOut=out;
              window.__liveArgs=null;
              startRun(out);
              const raf=window.requestAnimationFrame.bind(window);
              window.__raf=raf;
              window.requestAnimationFrame=()=>0;
            }""")
            pg.wait_for_function("() => !!window.__liveArgs")
            grown=pg.evaluate("""() => {
              const [guests,,GL,BL,mById]=window.__liveArgs;
              const seats=new Set(S.st.machines.filter(m=>!m.stored).map(m=>m.x+','+(m.y+1)));
              let bad=[],maxWalkers=0,overlaps=0,pairs=0;
              for(let t=0;t<=600;t+=5) {
                drawRun(guests,t,GL,BL,mById);
                const ws=[...GL.querySelectorAll('.guest')].filter(e=>e.dataset.pose!=='seated');
                maxWalkers=Math.max(maxWalkers,ws.length);
                for(const e of ws) {
                  const k=Math.floor(+e.dataset.u)+','+Math.floor(+e.dataset.v);
                  if(seats.has(k)||!S.walk.ok.has(k)) bad.push([t,k]);
                }
                for(let i=0;i<ws.length;i++) for(let j=i+1;j<ws.length;j++) {
                  pairs++;
                  const a=ws[i],b=ws[j];
                  if(Math.abs(+a.dataset.u-+b.dataset.u)<.15 && Math.abs(+a.dataset.v-+b.dataset.v)<.15) overlaps++;
                }
              }
              finishRun(window.__dayOut);
              window.requestAnimationFrame=window.__raf;
              window.__restore();
              return {bad:bad.slice(0,8),maxWalkers,overlaps,pairs};
            }""")
            check("grown floor walkers avoid all cabinet and seat tiles",grown["maxWalkers"]>5 and not grown["bad"],str(grown))
            check("grown floor keeps walking patrons separated",grown["pairs"]>0 and grown["overlaps"]==0,str(grown))
            pg.click("#eod-floor")

            open_unit(uid)
            r=review(uid)
            header=pg.text_content("#unit-review")
            check("unit review identifies the correct cabinet and location",
                  all(w in header for w in ["Static Hour","UNIT "+uid,r["unit"]["theme1"],"TARGET RTP"]) ,header[:300])
            check("unit review shows today, yesterday and lifetime history",
                  pg.locator("#um-table thead th").count()==4
                  and number(cell("Spins","today"))==r["latest"]["Spins"]
                  and number(cell("Spins","lifetime"))==r["lifetime"]["Spins"]
                  and pg.locator("#um-hist tbody tr").count()==len(r["history"]),header[:400])
            pg.click('#um-bp-tabs [data-bp="lifetime"]') if pg.locator('#um-bp-tabs [data-bp="lifetime"]').count() else pg.locator("#um-bp-tabs .bp-tab").filter(has_text="LIFETIME").click()
            check("unit review switches to lifetime player breakdown",pg.evaluate("() => S.unitBp==='lifetime'"))
            pg.click("#um-close")

            path=os.path.join(DATA["saves"],g.state()["slug"]+".yaml") if g.state().get("slug") else ""
            g.click_api("#btn-save","/api/save")
            slug=g.state()["slug"];path=os.path.join(DATA["saves"],slug+".yaml")
            doc=yaml.safe_load(open(path))
            check("saved YAML keeps each cabinet's daily history",
                  all(m.get("history") and set(m["history"][0]) >= {"day","players","sessions","spins","rtp","by_player","cents","min_bet","max_bet"} for m in doc["machines"]))
            g.load_ui(slug)
            open_unit(uid)
            check("reloaded save retains lifetime cabinet statistics",
                  number(cell("Spins","lifetime"))==r["lifetime"]["Spins"] and pg.locator("#um-hist tbody tr").count()==len(r["history"]))
            pg.click("#um-close")

            older=yaml.safe_load(open(path))
            older["name"],older["slug"]="Older History","older-history"
            for m in older["machines"]:
                m.pop("history",None)
            with open(os.path.join(DATA["saves"],"older-history.yaml"),"w") as f:
                yaml.safe_dump(older,f)
            g.load_ui("older-history")
            open_unit(uid)
            older_text=pg.text_content("#unit-review")
            check("older save without cabinet history opens a clean review",
                  "No days on the floor yet" in older_text and not any(w in older_text for w in ["NaN","Infinity","undefined"]),older_text[:300])
            pg.click("#um-close")
            g.api("/api/run-day",{})
            check("older save records history on its next day",len(review(uid)["history"])==1)

            # Fonts and persisted appearance settings.
            fonts=pg.evaluate("""async () => {
              await document.fonts.ready;
              const names=[...new Set([...document.fonts].map(f=>f.family.replace(/["']/g,'')))];
              const out=[];
              for(const n of names) out.push([n,(await document.fonts.load('16px "'+n+'"')).length>0]);
              return out;
            }""")
            check("bundled fonts load offline",len(fonts)>0 and all(ok for _,ok in fonts),str(fonts))
            g.api("/api/new",{"name":"Theme vegas-bakelite","seed":"7","ui_theme":"vegas-bakelite"})
            check("new casino retains the supported appearance",g.state()["ui_theme"]=="vegas-bakelite")
            check("unknown appearance is refused for a new casino",
                  g.api("/api/new",{"name":"Bad Theme","seed":"7","ui_theme":"unknown"},ok=False)==400)
            g.done()
        finally:
            browser.close()


if __name__ == "__main__":
    main()
