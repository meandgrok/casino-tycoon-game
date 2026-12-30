#!/usr/bin/env python3
"""Three-quarter browser E2E: floor expansion, carpets, all six bank shapes,
cabinet tropes, Save, Casino & Rivals, newsletter, responsive HUD and live-day stability.
Uses throwaway save and export folders.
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



def run(base, shots=False):
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from browser_helpers import BrowserGame
    with sync_playwright() as p:
        browser=p.chromium.launch()
        g=BrowserGame(browser,base,check,DATA["saves"])
        pg=g.pg
        try:
            g.new_ui("Pass Nine Palace","909")
            pg.click('.bank-spot[data-spot="S2"]')
            check("clicking a locked spot opens floor size controls","FLOOR SIZE" in pg.text_content("#side"))
            check("expansion is disabled before its unlock day",pg.locator("#cz-expand").is_disabled())
            check("premature expansion is refused by the server",g.api("/api/expand-floor",{"tier":2},ok=False)==400)

            g.api("/api/buy-bank",{"game":"Static Hour","spot_id":"S1","shape":"row4"})
            g.edit_save("Pass Nine Palace",bankroll=500000)
            g.api("/api/run-day",{})
            g.resume()
            pg.click("#btn-play-buy")
            pg.locator('.tile[data-x="8"][data-y="6"]').click()
            check("clicking carpet opens carpet and floor size controls",pg.locator(".carpet-opt").count()==5 and pg.locator("#cz-expand").count()==1)
            check("expansion becomes available",pg.locator("#cz-expand").is_enabled())

            before_pos={m["uid"]:(m["x"],m["y"]) for m in g.state()["machines"]}
            cash=g.state()["bankroll"]
            pg.click("#cz-expand");pg.wait_for_selector("#expand-modal")
            pg.click("#confirm-cancel")
            check("cancelling expansion keeps the floor and cash",g.state()["floor"]["tier"]==1 and g.state()["bankroll"]==cash)
            pg.click("#cz-expand")
            g.click_api("#confirm-ok","/api/expand-floor")
            st=g.state()
            check("confirmed expansion grows the floor for $20,000",pg.locator("#tiles .tile").count()==88 and st["bankroll"]==cash-20000)
            check("expansion preserves machine positions",{m["uid"]:(m["x"],m["y"]) for m in st["machines"]}==before_pos)
            check("cashier moves to the new right corner",pg.locator('.decor[data-kind="cashier"]').get_attribute("data-coord")=="K1")

            if not pg.locator('[data-btab="env"].on').count(): pg.click('[data-btab="env"]')
            cash=g.state()["bankroll"]
            pg.click('.carpet-opt[data-carpet="royal-emerald"]')
            check("carpet preview changes appearance without charging",pg.get_attribute("#tq-carpet","data-carpet")=="royal-emerald" and g.state()["bankroll"]==cash)
            pg.click("#carpet-cancel")
            check("cancelling carpet preview restores burgundy",pg.get_attribute("#tq-carpet","data-carpet")=="classic-burgundy" and "carpet_tile" in pg.evaluate("() => getComputedStyle(document.querySelector('#tq-carpet')).backgroundImage"))
            pg.click('.carpet-opt[data-carpet="royal-emerald"]')
            g.click_api("#carpet-buy","/api/carpet")
            st=g.state()
            price=next(c["cost"] for c in st["floor"]["carpets"] if c["id"]=="royal-emerald")
            check("buying carpet charges once and applies it",st["floor"]["carpet"]=="royal-emerald" and st["bankroll"]==cash-price and pg.get_attribute("#tq-carpet","data-carpet")=="royal-emerald")
            pg.click('.carpet-opt[data-carpet="classic-burgundy"]')
            g.click_api("#carpet-buy","/api/carpet")
            check("returning to owned carpet is free",g.state()["bankroll"]==cash-price and pg.get_attribute("#tq-carpet","data-carpet")=="classic-burgundy" and "carpet_tile" in pg.evaluate("() => getComputedStyle(document.querySelector('#tq-carpet')).backgroundImage"))
            pg.click('.carpet-opt[data-carpet="royal-emerald"]')
            g.click_api("#carpet-buy","/api/carpet")

            for _ in range(5): g.api("/api/run-day",{})
            g.api("/api/expand-floor",{"tier":3});g.api("/api/expand-floor",{"tier":4})
            placements=[("Hot Dog Jackpot","S2","endcap2","wheel"),("Moon Pawnshop","S3","carousel3","progressive"),
                        ("Night Market","S5","row6","dragon"),("Dolphin Reef","S6","prog4","buffalo"),
                        ("Lost & Found","S7","double10","pharaoh")]
            for game,spot,shape,trope in placements:
                g.api("/api/buy-bank",{"game":game,"spot_id":spot,"shape":shape,"trope":trope})
            g.resume()
            st=g.state()
            check("Mega Floor renders 15x10 tiles",pg.locator("#tiles .tile").count()==150)
            check("all six bank shapes are present",set(b["shape"] for b in st["banks"])=={"row4","endcap2","carousel3","row6","prog4","double10"})
            check("all 29 seats have cabinets and stools",pg.locator(".cab").count()==29 and pg.locator(".tq-stool").count()==29)
            check("all machines face the viewer",all(m["facing"]=="sw" for m in st["machines"]) and pg.locator('.cab[data-dir="front"]').count()==29)
            check("carousel has a marquee and progressive bank has a shared ticker",pg.locator(".tq-carousel-sign").count()==1 and pg.locator(".tq-prog-sign").count()==1)
            check("ticker displays the jackpot amount",bool(re_search(pg.text_content(".tq-ticker-val"))),pg.text_content(".tq-ticker-val"))
            check("every seat on the full floor is reachable",all(m.get("reach",{}).get("reachable",True) for m in st["machines"]))
            dbl=next(b for b in st["banks"] if b["shape"]=="double10")
            rows=sorted(set(m["y"] for m in st["machines"] if m["uid"] in dbl["uids"]))
            check("twin rows both face forward with stools between them and aisles on either side",len(rows)==2 and rows[1]-rows[0]==2 and pg.evaluate("""(rows)=> {
                const w=walkGrid();const aisle=Array.from({length:5},(_,i)=>[8+i,rows[0]+1]);
                return aisle.every(([x,y])=>w.seats.has(x+','+y)&&!w.ok.has(x+','+y)
                    && !!document.querySelector('.tile[data-x="'+x+'"][data-y="'+y+'"]'))
                    && [7,13].every(x=>w.ok.has(x+','+(rows[0]+1)));
            }""",rows))

            first=st["machines"][0]["uid"]
            pg.click('.cab[data-uid="'+first+'"]')
            check("six cabinet tropes are offered",pg.locator(".bank-trope-btn").count()==6)
            for trope in ["wheel","buffalo","dragon","pharaoh","progressive","fruit"]:
                g.click_api('.bank-trope-btn[data-trope="'+trope+'"]',"/api/bank-config")
                b=g.state()["banks"][0]
                good=all(m["trope"]==trope for m in g.state()["machines"] if m["uid"] in b["uids"])
                good=good and pg.evaluate("""([uid,t])=>document.querySelector('.cab[data-uid="'+uid+'"] img.art').src.includes('cabinet_'+t+'_')""",[first,trope])
                check("trope "+trope+" applies to the whole bank",good)
            check("inspector lists guest types fitting the bet range","Fits:" in pg.text_content("#side") and len(pg.locator("#cz-bets .muted").text_content().strip())>6)
            pg.click("#czq-bets");pg.click("#czq-look")
            check("quick BETS and LOOK controls keep the inspector open",pg.locator("#cz-bets").count()==1 and pg.locator("#cz-look").is_visible())
            pg.click('[data-btab="floor"]')
            check("On the floor lists all six banks",pg.locator("#side .inspect-bank").count()==6)
            pg.click('[data-btab="decor"]')
            check("Decor tab describes the room fixtures","cashier" in pg.text_content("#side").lower())
            pg.click('.cab[data-uid="'+first+'"]')
            pg.click("#btn-move-bank")
            check("inspector starts moving the selected bank",pg.evaluate("() => !!S.movingBank"))
            pg.keyboard.press("Escape")
            check("Escape cancels moving and leaves build mode open",pg.evaluate("() => !S.movingBank && S.tool==='customize'"))

            for w,h in VIEWPORTS:
                pg.set_viewport_size({"width":w,"height":h});pg.wait_for_timeout(250)
                lay=pg.evaluate("""() => {
                  const r=q=>{const e=document.querySelector(q),b=e.getBoundingClientRect();return {l:b.left,t:b.top,r:b.right,b:b.bottom}};
                  const ov=(a,b)=>Math.min(a.r,b.r)-Math.max(a.l,b.l)>2 && Math.min(a.b,b.b)-Math.max(a.t,b.t)>2;
                  const f=r('.tq-carpet'),s=r('#side'),b=r('#cz-banner');
                  return {floorSide:ov(f,s),floorBanner:ov(f,b),sideBanner:ov(s,b),inside:s.r<=innerWidth+1&&b.l>=-1&&b.t>=-1&&s.b<=innerHeight+1};
                }""")
                check("build HUD and floor do not overlap at "+str(w)+"x"+str(h),not any([lay["floorSide"],lay["floorBanner"],lay["sideBanner"]]) and lay["inside"],str(lay))
            pg.set_viewport_size({"width":1280,"height":800});pg.wait_for_timeout(200)
            pg.keyboard.press("Escape")
            check("Escape leaves build mode",pg.locator("#cz-banner").is_hidden())
            initial=pg.get_attribute("#floor","style")
            pg.click("#btn-zoom-in")
            check("zoom in enlarges the floor",pg.evaluate("() => S.zoom>1"))
            pg.click("#btn-zoom-out");pg.click("#btn-zoom-reset")
            check("zoom reset restores the floor",pg.evaluate("() => S.zoom===1"))

            g.click_api("#btn-save","/api/save")
            pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('Saved')")
            st=g.state();path=os.path.join(DATA["saves"],st["slug"]+".yaml")
            doc=yaml.safe_load(open(path))
            check("saved YAML keeps floor tier, carpet, banks and bet ranges",doc["floor_tier"]==4 and doc["carpet"]=="royal-emerald" and len(doc["banks"])==6 and len(doc["machines"])==29)
            pg.click("#btn-casino");pg.wait_for_selector("#rivals")
            check("Casino & Rivals lists three rivals and the player",pg.locator("#riv-table tbody tr").count()==4 and pg.locator("#riv-table tbody tr[data-casino]").count()==4)
            pg.click("#riv-news");pg.wait_for_selector("#newsletter")
            check("newsletter opens from Casino & Rivals","THE FLOOR REPORT" in pg.text_content("#newsletter"))
            pg.keyboard.press("Escape")
            pg.click("#btn-menu");pg.wait_for_selector("#setup:not([hidden])")
            check("Home opens the saved casino list",pg.locator('.save-row[data-slug="'+st["slug"]+'"]').count()==1)
            pg.click("#btn-resume");pg.wait_for_selector("#floor-screen:not([hidden])")
            check("Resume returns to the floor",pg.locator("#tiles .tile").count()==150)

            pg.evaluate("""() => {window.__stable=[document.querySelector('#tiles .tile'),document.querySelector('#sprites .cab'),document.querySelector('#tq-carpet')];
              window.__pos=__stable.map(e=>{const r=e.getBoundingClientRect();return [r.left,r.top,r.width,r.height]});}""")
            pg.click('#run-hud .speed[data-speed="4"]');pg.click("#btn-run")
            pg.wait_for_function("() => document.querySelectorAll('#guests .guest[data-pose=seated]').length>=6",timeout=25000)
            pg.evaluate("() => {window.__stable=[document.querySelector('#tiles .tile'),document.querySelector('#sprites .cab'),document.querySelector('#tq-carpet')];window.__pos=__stable.map(e=>{const r=e.getBoundingClientRect();return [r.left,r.top,r.width,r.height]});}")
            samples=[]
            for _ in range(8):
                samples.append(pg.evaluate("""() => {
                  const w=S.walk;
                  const gs=[...document.querySelectorAll('#guests .guest')];
                  return {n:gs.length,stable:__stable.every(e=>e.isConnected),
                    drift:__stable.some((e,i)=>{const r=e.getBoundingClientRect();return [r.left,r.top,r.width,r.height].some((v,j)=>Math.abs(v-__pos[i][j])>1)}),
                    bad:gs.filter(e=>{
                      const key=Math.floor(+e.dataset.u)+','+Math.floor(+e.dataset.v);
                      if(e.dataset.pose==='seated') {
                        const m=S.st.machines.find(m=>m.uid===e.dataset.seat);
                        if(!m) return true;
                        const cab=document.querySelector('.cab[data-uid="'+m.uid+'"]');
                        if(!cab) return true;
                        const n=(x,k)=>parseFloat(x.style[k]);
                        return Math.abs(n(e,'left')+n(e,'width')*64/128-n(cab,'left')-n(cab,'width')*80/160)>.1
                          || Math.abs(n(e,'top')+n(e,'height')*132/160-n(cab,'top')-n(cab,'height')*264/288)>.1;
                      }
                      return !w.ok.has(key)||w.seats.has(key);
                    }).map(e=>[e.dataset.u,e.dataset.v,e.dataset.pose]),
                    away:gs.filter(e=>e.dataset.dir!=='front').length};
                }"""))
                pg.wait_for_timeout(200)
            check("live day keeps the floor's DOM nodes",all(x["stable"] for x in samples))
            check("live day does not move the floor",not any(x["drift"] for x in samples))
            check("guests walk only on open aisle tiles",any(x["n"] for x in samples) and not any(x["bad"] for x in samples),str(samples))
            check("no live patron turns away from the camera",not any(x["away"] for x in samples))
            pg.click("#btn-finish");pg.wait_for_selector("#eod")
            pg.click("#eod-kpi");pg.wait_for_selector("#kpi-screen:not([hidden])")
            check("KPI review lists the games on the grown floor",pg.locator("#kpi-table tbody tr").count()==6)
            for w,h in VIEWPORTS:
                pg.set_viewport_size({"width":w,"height":h});pg.wait_for_timeout(150)
                check("KPI screen is visible at "+str(w)+"x"+str(h),pg.locator("#kpi-table").is_visible())
            pg.set_viewport_size({"width":1280,"height":800})
            pg.click("#btn-back")

            # Legacy single machine: an enclosed machine remains flagged in the renderer.
            sys.path.insert(0, os.path.join(ROM, "tests"))
            sys.path.insert(0, ROM)
            from helpers import new_game
            legacy = new_game("5", "Walled Legacy", opening=False)
            for x, y in [(0,1),(1,1),(1,2),(0,2)]:
                legacy.buy("Static Hour", x, y, "sw")
            g.api("/api/new",{"name":"Walled Legacy","seed":"5"})
            g.resume()
            view = legacy.view()
            blocked=[m for m in view["machines"] if m.get("reach") and not m["reach"]["reachable"]]
            pg.evaluate("(view) => setState(view)", view)
            check("a legacy machine with no aisle is flagged",len(blocked)>0,str([(m["x"],m["y"],m.get("reach")) for m in view["machines"]]))
            check("blocked legacy cabinets show a warning on the new floor",pg.locator(".cab .reach-warn").count()==len(blocked))
            if blocked:
                out=legacy.run_day()
                ids={m["uid"] for m in blocked}
                played=[s for guest in out["timeline"]["guests"] for s in guest["steps"] if s.get("uid") in ids]
                check("unreachable machines get no plays",not played,str(played[:3]))
            check("only YAML saves were written",not [f for f in os.listdir(DATA["saves"]) if f.endswith(".json")])
            g.done()
        finally:
            browser.close()

def re_search(text):
    import re
    return re.search(r"JACKPOT \$[0-9,]+",text or "")

if __name__ == "__main__":
    main()
