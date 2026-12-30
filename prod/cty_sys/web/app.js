/* Casino Tycoon — Operator Demo v1. The player is the operator only: no spin button exists anywhere. */
"use strict";
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
const P = (f) => `/pieces/${f}`;
const money = (n) => (n < 0 ? "-$" : "$") + Math.abs(Math.round(n)).toLocaleString("en-US");
const money2 = (n) => "$" + Number(n).toFixed(2);
const pct = (v, d = 1) => (v * 100).toFixed(d) + "%";
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

const KPI_COLS = ["Game", "Vol", "Units", "Players", "Sessions", "Spins", "Spins/Sess", "Avg Bet", "Coin-In", "Coin-Out", "Net Win", "Hold %", "RTP", "Win/Unit/Day"];
const VERDICT_WELL = ["HIT", "STEADY"], VERDICT_UNDER = ["WATCH", "DOG"];
const THEME_ART = ["moon-pawnshop", "lost-and-found", "static-hour", "wire-garden", "night-market"];
const STYLE = {
  "Wire Garden": ["#2f8a4c", "WG"], "Moon Pawnshop": ["#5b3fa8", "MP"], "Static Hour": ["#178f88", "SH"], "Night Market": ["#c23a2e", "NM"],
  "Lost & Found": ["#8a5a2b", "LF"], "Dust Archive": ["#6a6478", "DA"], "Dolphin Reef": ["#1f78c8", "DR"], "Hot Dog Jackpot": ["#d97a1f", "HD"],
};
/* Lilah's 4-direction guest walk sheets, v2 (guest-walks/<id>_v2_walk_sheet.png, 1024x2048 = 4 frames x 4 rows of 256x512, read through
   /api/guest-walks), shown at half size like the cabinets, so a guest is ~3/4 of a cabinet tall.
   Every frame shares the foot pivot (128, 506): the lowest shoe of each row's cycle sits on y 506, and the other lane foot may lift a few
   px with the natural torso bob. x0..x1 / top = the opaque box measured over all 16 frames, so one guest box fits every heading and step;
   the pivot (feetX 128) is planted on the standing point. */
const GUEST_FOOT_ROW = 506;
const ARCH_LOOK = {
  Grandma: { file: "grandma_v2_walk_sheet.png", feetX: 128, x0: 48, x1: 207, top: 252 },
  Tourist: { file: "tourist_v2_walk_sheet.png", feetX: 128, x0: 42, x1: 213, top: 215 },
  Influencer: { file: "influencer_v2_walk_sheet.png", feetX: 128, x0: 53, x1: 202, top: 200 },
  "High Roller": { file: "high-roller_v2_walk_sheet.png", feetX: 128, x0: 54, x1: 201, top: 204 },
  Whale: { file: "whale_v2_walk_sheet.png", feetX: 128, x0: 11, x1: 244, top: 184 },
};
const GUEST_FILES = Object.values(ARCH_LOOK).map((l) => l.file);
/* Walk manifest defaults (replaced by /api/guest-walks at boot). The sheet's rows are named from the figure's side, mirrored
   against the floor compass: the "se" row is painted turned to the viewer's lower left. SCREEN_TO_ROW maps a floor heading to a row. */
const WALK = { path: "/pieces/guest-walks/", frame: [256, 512], sheet: [1024, 2048], cols: 4, rows: ["se", "sw", "nw", "ne"], cycle: [0, 1, 2, 3], frame_ms: 150, fps: 1000 / 150,
  screen_to_row: { se: "sw", sw: "se", nw: "ne", ne: "nw" } };
async function walkInit() {
  try { const r = await fetch("/api/guest-walks"); if (r.ok) Object.assign(WALK, (await r.json()).walks); } catch (e) { /* keep defaults */ }
  return WALK;
}
const guestSrc = (l) => WALK.path + l.file;
function guestBox(arch, seated = false) {
  const l = ARCH_LOOK[arch] || ARCH_LOOK.Tourist;
  const K = typeof S !== "undefined" && S && S.st ? tqScale() : 1;
  const factor = 0.40 * Math.max(K, 0.82);
  if (seated) {
    const f = 94 * K / 320;
    const anchor = window.CT_ASSETS.anchors.patron_seat;
    return { l, w: 256 * f, h: 320 * f, dx: anchor[0] * 2 * f, foot: anchor[1] * 2 * f, head: 70 * f };
  }
  return { l, w: 224 * factor, h: 272 * factor, dx: 112 * factor, foot: 256 * factor, head: 38 * factor };
}
/* Floor heading from a move in grid units: +u runs down-right on screen (se), +v down-left (sw). */
function headingOf(du, dv) {
  const sx = du - dv, sy = du + dv;
  return sy >= 0 ? (sx >= 0 ? "se" : "sw") : (sx >= 0 ? "ne" : "nw");
}
const OPPOSITE = { se: "nw", sw: "ne", nw: "se", ne: "sw" };     // a guest at a cabinet faces back toward its screen
/* Show one frame of a guest's sheet: floor heading -> sheet row, column = frame index. */
function setGuestFrame(x, heading, col, seated = false) {
  // Strict view rule: seated patrons and walkers always show their front to the camera.
  const frames = [0, 1, 2, 1];
  const frame = Math.abs(Math.round(col || 0)) % frames.length;
  const arch = x.g ? window.CT_ASSETS.patronLook(x.g) : "Tourist";
  x.el.dataset.look = arch;
  const walking = x.el.classList.contains("walking");
  const src = window.CT_ASSETS.patronSrc(arch, seated, "down", walking ? frames[frame] : 1);
  const pose = seated ? "seated" : "standing";
  if (x.pose !== pose || !x.gb || x.gbScale !== tqScale()) {
    const gb = guestBox(arch, seated);
    x.gb = gb; x.pose = pose; x.gbScale = tqScale();
    x.el.style.width = gb.w + "px"; x.el.style.height = gb.h + "px";
    x.el.dataset.dx = gb.dx; x.el.dataset.h = gb.h;
    x.hd = gb.foot - gb.head + 3;
  }
  if (x.sheetImg.getAttribute("src") !== src) x.sheetImg.setAttribute("src", src);
  x.heading = heading; x.col = col;
  x.el.dataset.dir = "front"; x.el.dataset.row = seated ? "seated" : "down"; x.el.dataset.frame = String(frame);
  x.el.dataset.pose = pose;
  x.el.dataset.file = src;
}
const TICKS = 600;
/* Floor projection, calibrated to the painted cabinet bases (256x512 art, shown at 128x256).
   Pass 7: the earlier 112x40 diamond (0.357) matched each base's bounding diamond, but the eye follows the base EDGES. Fitted to the bottom
   silhouette of all 24 sprites (the 20 bespoke ones + the Upright v1 kit), the lower base edges run at a mean 23.7 deg (median 24.8): slope
   0.44 to 0.46, steeper than 19.8 deg. Individual edges vary (about 12 to 38 deg: the painted sides are foreshortened differently), so one
   lattice can only split the difference; 112x50 (0.446, 24.1 deg) does, and it is also close to the carpet art's own 2:1 diamond.
   Pass 8: Lilah's true-iso re-render (bespoke cabinets and the Upright v1 kit) paints every base on the 112x50 lattice itself
   (edges +/-24.06 deg, measured 0.444-0.449), with the base's front V at (128, 507) on the 256x512 canvas = the tile's front vertex.
   So the anchor is exact now: the half-size sprite's bottom pixel row (253) ends on the tile's front vertex, i.e. the tile centre is
   254 - 25 = 229 px (CAB_FOOT) down the sprite. Bespoke bases fill the whole diamond (side corners on the tile's side vertices);
   the Upright v1 plinth is 0.93 of a tile wide by design, sharing the same front vertex. */
const TILE_W = 86, TILE_H = 78;                  // straight-on three-quarter top-down rectangular carpet grid (no isometric!)
const WALL_H = 120, SIDE_PAD = 30, BOT_PAD = 50;
const HW = TILE_W / 2, HH = TILE_H / 2;
let FLOOR_COLS = 9, FLOOR_ROWS = 7;              // active floor dimensions (grows across the 4 floor tiers)
let OX = SIDE_PAD, OY = WALL_H;
let STAGE_W = FLOOR_COLS * TILE_W + SIDE_PAD * 2, STAGE_H = FLOOR_ROWS * TILE_H + WALL_H + BOT_PAD;
function setGeometry(cols, rows) {
  FLOOR_COLS = cols; FLOOR_ROWS = rows;
  OX = SIDE_PAD; OY = WALL_H;
  STAGE_W = cols * TILE_W + SIDE_PAD * 2;
  STAGE_H = rows * TILE_H + WALL_H + BOT_PAD;
}

const CARPET_ART = {
  "royal-emerald": ["#0b3f2b", "#11573c", "#e0bb5e", ""],
  "midnight-sapphire": ["#0d1638", "#17275e", "#c3d0f7", ""],
  "velvet-gold-deco": ["#2a1c0c", "#3d2a12", "#f2c75a", '<path d="M128 14 L128 114 M24 64 L232 64" stroke="#f2c75a" stroke-width="3" opacity=".5"/>'],
  "neon-miami-teal": ["#08484f", "#0c6c74", "#ff5fa8", '<polygon points="128,18 220,64 128,110 36,64" fill="none" stroke="#7af7ff" stroke-width="3" opacity=".75"/>'],
};
function carpetSrc(id) {
  const c = CARPET_ART[id]; if (!c) return P("floor_tile-carpet.png");
  const [base, mid, acc, deco] = c;
  const svg = '<svg xmlns="http://www.w3.org/2000/svg" width="256" height="128" viewBox="0 0 256 128"><polygon points="128,0 256,64 128,128 0,64" fill="' + base + '"/>'
    + '<polygon points="128,8 240,64 128,120 16,64" fill="' + mid + '"/>' + deco
    + '<polygon points="128,32 184,64 128,96 72,64" fill="none" stroke="' + acc + '" stroke-width="5"/><polygon points="128,52 152,64 128,76 104,64" fill="' + acc + '"/>'
    + '<circle cx="128" cy="5" r="6" fill="' + acc + '"/><circle cx="128" cy="123" r="6" fill="' + acc + '"/><circle cx="6" cy="64" r="6" fill="' + acc + '"/><circle cx="250" cy="64" r="6" fill="' + acc + '"/></svg>';
  return "data:image/svg+xml;utf8," + encodeURIComponent(svg);
}
const CAB_W = 128, CAB_H = 256, CAB_FOOT = 229; // cabinet sprite at half size; the tile centre is CAB_FOOT px down it (front V on the tile's front vertex)
const DECOR_W = 112, DECOR_H = 224, DECOR_FOOT = 10;
const SPEED_TPS = 6; // ticks per second at 1x: a full day is 100 s at normal speed (Pass 8: eased from 8 so eyes can follow who wants what)
/* Cashier cage (Lilah's 256x512 booth art). Its painted base diamond is centred at (127, 447) and 224 x 120 px; drawn at CASH_K it is
   93 x 50, so the base sits inside its tile (front and back vertices on the tile's, sides inset) with its centre on the tile centre. */
const CASHIER_ART = { file: "floor_cashier-booth-256x512.png", w: 256, h: 512, cx: 127, cy: 447 }, CASH_K = 0.415;
/* Where guests queue at the cage: its window faces sw (+y), so they stand on the tile in front of it, spread across it. */
const CASH_SPOTS = [[0.4, 1.55], [-0.5, 0.5], [-1.5, 0.5], [0.4, 3.5], [-0.5, 3.5], [0.4, 4.5], [-2.5, 0.5], [-1.5, 3.5]];
/* Chess-style floor coordinates: column letter = x (A = 0), row number = y + 1. Same rule as engine.coord. */
const COORD_COLS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ";
const coordAt = (x, y) => (x == null || y == null || x < 0 || y < 0 || x >= COORD_COLS.length ? null : COORD_COLS[x] + (y + 1));
const coordOf = (m) => (!m || m.stored ? null : m.coord || coordAt(m.x, m.y));
const unitName = (game, m) => { const c = coordOf(m); return c ? game + " · " + c : game; };
const slug = (s) => s.toLowerCase().replace(/&/g, "and").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");

function gameStyle(game) {
  if (STYLE[game]) return { color: STYLE[game][0], mono: STYLE[game][1] };
  let h = 0; for (const c of game) h = (h * 31 + c.charCodeAt(0)) % 360;
  return { color: `hsl(${h} 55% 42%)`, mono: game.split(/\s+/).map((w) => w[0]).join("").slice(0, 2).toUpperCase() };
}

/* Cabinet art: Lilah's painted 4-angle sprites, cabinet_<art>_<facing>.png (256x512), shown at 128x256.
   The facing is the screen compass direction the cabinet's screen points at (checked on the art: se and sw show the reels face,
   nw and ne show the back door). On our iso floor +x runs down-right and +y runs down-left, so:
     se = down-right (+x)   sw = down-left (+y)   nw = up-left (-x)   ne = up-right (-y)      (se > sw > nw > ne is clockwise on screen)
   Titles that share an art (the four Brass Arch games) keep their own 2-letter badge on top. */
const FACINGS = ["se", "sw", "nw", "ne"];
const FRONT = { se: [1, 0], sw: [0, 1], nw: [-1, 0], ne: [0, -1] };   // [dx, dy] in grid steps: where guests stand
const FACE_NAME = { se: "SE", sw: "SW", nw: "NW", ne: "NE" };
const facingOf = (m) => (FRONT[m?.facing] ? m.facing : "se");
/* Dolphin Reef, Night Market, Hot Dog Jackpot and Dust Archive sit on Lilah's Upright v1 modular chassis instead: their sprite is
   composited in the browser (web/modular.js) from the kit layers plus that cabinet's own look (body / LED colour, topper / belly art). */
function cabImg(g, facing = "sw", m = null, lit = false) {
  if (window.CT_ASSETS && g) return window.CT_ASSETS.cabinetSrc(g.game, m, !!lit);
  return P(`cabinet_${slug(g.cabinet_art)}_sw.png`);
}
function thumbImg(g, m = null) {
  if (window.CT_ASSETS && g) return window.CT_ASSETS.cabinetSrc(g.game, m, false);
  return cabImg(g, "sw", m, false);
}

/* ------------------------------------------------------------------ state */
const S = { st: null, cat: {}, tool: "play", difficulty: "medium", statsOpen: false, zoom: 1, panX: 0, panY: 0, buildTab: "store", bankShape: "row4", movingBank: null, targetSpot: null, placing: null, moving: null, pFacing: "se", hover: null, selected: null, running: false,
  review: null, reviewDay: null, kpiOpen: new Set(), filter: "all", bpPeriod: "latest", unitBp: "today", sort: { key: "Net Win", dir: -1 }, lastRun: null, speed: 1 };

async function api(path, body) {
  const opt = body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  const r = await fetch(path, opt);
  const j = await r.json().catch(() => ({}));
  if (!r.ok) { const e = new Error(j.error || `HTTP ${r.status}`); e.status = r.status; e.data = j; throw e; }
  return j;
}
let toastTimer = null;
function toast(msg, err = false) {
  const t = $("#toast"); t.textContent = msg; t.className = "toast" + (err ? " err" : ""); t.hidden = false;
  clearTimeout(toastTimer); toastTimer = setTimeout(() => (t.hidden = true), 3200);
}
async function act(path, body) {
  try { const j = await api(path, body); if (j.state) setState(j.state); return j; }
  catch (e) { toast(e.message, true); return null; }
}
/* UI theme: one look, Vegas Bakelite. The body class in index.html skins every surface (web/themes.css). */
const themeBadge = () => `<span class="theme-badge" data-theme="vegas-bakelite">Vegas Bakelite</span>`;
function setState(st) {
  S.st = st; S.cat = Object.fromEntries(st.catalog.map((g) => [g.game, g]));
  if (S.selected && !st.machines.find((m) => m.uid === S.selected)) S.selected = null;
  renderAll();
}
function activeScreen() {
  for (const s of ["setup", "floor-screen", "kpi-screen"]) if (!$("#" + s).hidden) return s;
  return "setup";
}
function syncChrome() {
  const sc = activeScreen();
  const inEdit = sc === "floor-screen" && S.tool === "customize" && !S.running;
  const topbar = $("#topbar");
  if (topbar) topbar.hidden = sc !== "floor-screen" || inEdit;
  $("#btn-menu").hidden = $("#btn-save").hidden = $("#btn-casino").hidden = sc !== "floor-screen";
  $("#btn-save").disabled = S.running;
  $("#btn-menu").disabled = S.running;
  const fs = $("#floor-screen");
  if (fs) fs.classList.toggle("edit-mode", inEdit);
  const side = $("#side");
  if (side) side.hidden = !inEdit;
  const stats = $("#floor-stats");
  if (stats) stats.hidden = !S.statsOpen || inEdit || sc !== "floor-screen";
  const statsBtn = $("#btn-floor-stats");
  if (statsBtn) statsBtn.classList.toggle("on", S.statsOpen && !inEdit);
  const buyBtn = $("#btn-play-buy");
  if (buyBtn) buyBtn.disabled = S.running;
  const leftStats = $("#play-left-stats");
  if (leftStats) leftStats.hidden = inEdit || sc !== "floor-screen";
  const runBtn = $("#btn-run"), finBtn = $("#btn-finish");
  if (runBtn) runBtn.hidden = S.running;
  if (finBtn) finBtn.hidden = !S.running;
  if (!S.running && S.st) {
    $("#hud-day").textContent = "DAY " + S.st.day;
    $("#hud-time").textContent = "Ready";
  }
}
function show(id) {
  for (const s of ["setup", "floor-screen", "kpi-screen"]) $("#" + s).hidden = s !== id;
  if (id !== "floor-screen") S.statsOpen = false;
  syncChrome();
  if (id === "floor-screen") fitFloor();
}

/* ------------------------------------------------------------------ setup */
async function renderSetup() {
  const { saves } = await api("/api/saves");
  const { state } = await api("/api/state");
  const list = $("#save-list");
  let html = "";
  if (state) html += `<div class="save-row"><b>${esc(state.name)}${themeBadge()} <span class="muted">· open now · Day ${state.day}</span></b><button class="btn sec small" id="btn-resume">Resume</button></div>`;
  html += saves.map((s) => `<div class="save-row" data-slug="${esc(s.slug)}" data-theme="${esc(s.ui_theme)}"><b>${esc(s.name)}${themeBadge()} <span class="muted">· Day ${s.day} · ${money(s.bankroll)} · saves/${esc(s.slug)}.yaml</span></b><button class="btn sec small load">Load</button></div>`).join("");
  list.innerHTML = html || `<p class="muted">No saves yet.</p>`;
  $$(".save-row .load", list).forEach((b) => b.onclick = async () => {
    if (!(await discardOk("Loading another save"))) return;
    const j = await act("/api/load", { slug: b.closest(".save-row").dataset.slug, migrate_banks: true });
    if (j) { S.selected = null; S.czSel = null; S.placing = null; S.moving = null; S.tool = "play"; S.zoom = 1; S.panX = 0; S.panY = 0; show("floor-screen"); toast("Loaded saves/" + j.state.slug + ".yaml"); }
  });
  const r = $("#btn-resume"); if (r) r.onclick = () => { setState(state); show("floor-screen"); };
  syncChrome();
}

/* ------------------------------------------------------------------ floor */
/* Grid (u = x, v = y; tile x,y covers u x..x+1, v y..y+1) <-> stage pixels. Tile (x, y)'s top corner is isoToScreen(x, y). */
const isoToScreen = (u, v) => ({ x: OX + u * TILE_W, y: OY + v * TILE_H });
const screenToIso = (x, y) => ({ u: (x - OX) / TILE_W, v: (y - OY) / TILE_H });
const tileAt = (x, y) => { const { u, v } = screenToIso(x, y); return { x: Math.floor(u), y: Math.floor(v) }; };
const scr = isoToScreen;
/* Tile under a pointer event, found through the same projection the carpet is drawn with (null off the 9x7 floor). */
function pointerTile(ev) {
  const r = $("#floor").getBoundingClientRect(), k = r.width / STAGE_W;
  const t = tileAt((ev.clientX - r.left) / k, (ev.clientY - r.top) / k);
  return t.x >= 0 && t.y >= 0 && t.x < FLOOR_COLS && t.y < FLOOR_ROWS ? t : null;
}
const machineAt = (x, y) => S.st.machines.find((m) => !m.stored && m.x === x && m.y === y);
const blockedAt = (x, y) => S.st.floor.blocked.find((b) => b.x === x && b.y === y);

/* Shared floor depth: objects whose feet are lower on screen are drawn in front. */
const tqDepth = (v) => Math.max(16, Math.round((v + 1) * 100));
function tqScale() {
  const c = S && S.st && S.st.floor ? S.st.floor.cols : 9;
  return c >= 15 ? 0.76 : c >= 13 ? 0.80 : c >= 11 ? 0.88 : 1;
}
function paintCarpet(carp) {
  if (!carp) return;
  const id = carpetShown();
  carp.dataset.carpet = id;
  if (id === "classic-burgundy") {
    carp.style.backgroundImage = 'url("' + window.CT_ASSETS.floor.carpet_burgundy + '")';
    carp.style.backgroundSize = (TILE_W * 2) + "px " + (TILE_H * 2) + "px";
  } else {
    carp.style.backgroundImage = "";
    carp.style.backgroundSize = "";
  }
}
function buildFloorWalls(cols, rows) {
  const A = window.CT_ASSETS;
  const flW = cols * TILE_W, flH = rows * TILE_H;
  const wallTop = 14, wallH = WALL_H - wallTop;
  const chanCount = cols >= 13 ? 4 : cols >= 11 ? 3 : 2;
  let chans = "";
  for (let i = 0; i < chanCount; i++) {
    const cx = OX + ((i + 0.5) / chanCount) * flW;
    chans += '<img class="tq-chandelier" src="' + A.props.chandelier + '" alt="" style="left:' + cx + 'px">';
  }
  const entX = OX + (Math.floor(cols / 2) + 0.5) * TILE_W;
  const entY = OY + flH - 34;
  const barrier = (left) =>
    '<div class="tq-rope" style="left:' + left + 'px">'
    + '<div class="tq-rope-cloth"><img class="tq-rope-segment" src="' + A.props.rope_segment + '" alt=""></div>'
    + '<img class="tq-rope-post left" src="' + A.props.rope_post + '" alt="">'
    + '<img class="tq-rope-post right" src="' + A.props.rope_post + '" alt=""></div>';
  const u = (v) => "url('" + v + "')";
  return '<div class="tq-wall-back" style="left:' + OX + 'px;top:' + wallTop + 'px;width:' + flW + 'px;height:' + wallH + 'px;background-image:' + u(A.floor.wall_back) + ';background-size:' + (TILE_W * 1.5) + 'px 100%"></div>'
    + '<div class="tq-carpet" id="tq-carpet" data-carpet="' + carpetShown() + '" style="left:' + (OX - 4) + 'px;top:' + OY + 'px;width:' + (flW + 8) + 'px;height:' + (flH + 4) + 'px"></div>'
    + '<div class="tq-wall-side left" style="left:' + (OX - 22) + 'px;top:' + OY + 'px;height:' + (flH + 4) + 'px;background-image:' + u(A.floor.wall_side_left) + ';background-size:100% ' + TILE_H + 'px"></div>'
    + '<div class="tq-wall-side right" style="left:' + (OX + flW) + 'px;top:' + OY + 'px;height:' + (flH + 4) + 'px;background-image:' + u(A.floor.wall_side_right) + ';background-size:100% ' + TILE_H + 'px"></div>'
    + chans
    + '<div class="tq-entrance-stanchions" role="img" aria-label="Entrance" style="left:' + (entX - 190) + 'px;top:' + entY + 'px;width:380px;height:66px">' + barrier(0) + barrier(250) + '</div>';
}

function buildFloor() {
  const fl = S.st.floor;
  setGeometry(fl.cols, fl.rows);
  S.builtDims = fl.cols + "x" + fl.rows;
  S.carpetOn = carpetShown();
  const f = $("#floor");
  f.classList.add("tq-floor");
  f.style.width = STAGE_W + "px";
  f.style.height = STAGE_H + "px";
  f.dataset.carpet = S.carpetOn;
  f.innerHTML = `<div id="walls">${buildFloorWalls(fl.cols, fl.rows)}</div><div id="tiles"></div><div id="bank-spots"></div><div id="sprites"></div><div id="guests"></div><div id="bubbles"></div>`;
  paintCarpet($("#tq-carpet"));
  const T = $("#tiles");
  for (let y = 0; y < fl.rows; y++) {
    for (let x = 0; x < fl.cols; x++) {
      const p = scr(x, y), t = document.createElement("div");
      t.className = "tile";
      t.dataset.x = x; t.dataset.y = y; t.dataset.coord = coordAt(x, y);
      t.style.left = p.x + "px"; t.style.top = p.y + "px";
      t.style.width = TILE_W + "px"; t.style.height = TILE_H + "px";
      t.innerHTML = `<span class="coord">${coordAt(x, y)}</span>`;
      t.onclick = () => clickTile(x, y);
      T.appendChild(t);
    }
  }
}

function sprite(src, u, v, w, h, cls = "sprite", extra = "") {
  const p = scr(u, v);
  return `<div class="${cls}" ${extra} style="left:${p.x - w / 2}px;top:${p.y - h}px;z-index:${tqDepth(v)}"><img class="art" src="${src}" alt="" style="width:${w}px;height:${h}px;object-fit:contain"></div>`;
}
function morph(E, N) {
  if (E.tagName !== N.tagName) { E.replaceWith(N); return; }
  for (const a of [...E.attributes]) if (!N.hasAttribute(a.name)) E.removeAttribute(a.name);
  for (const a of N.attributes) if (E.getAttribute(a.name) !== a.value) E.setAttribute(a.name, a.value);
  if (!N.children.length && !E.children.length) { if (E.textContent !== N.textContent) E.textContent = N.textContent; return; }
  const ec = [...E.children], nc = [...N.children];
  for (let i = 0; i < Math.max(ec.length, nc.length); i++) {
    if (!nc[i]) ec[i].remove();
    else if (!ec[i]) E.appendChild(nc[i]);
    else morph(ec[i], nc[i]);
  }
}
function patchLayer(L, items) {
  const map = new Map();
  for (const el of [...L.children]) if (el.dataset.k) map.set(el.dataset.k, el); else el.remove();
  const seen = new Set();
  for (const [k, html] of items) {
    seen.add(k);
    const tpl = document.createElement("template"); tpl.innerHTML = html.trim();
    const N = tpl.content.firstElementChild; N.dataset.k = k;
    const E = map.get(k);
    if (E) morph(E, N); else L.appendChild(N);
  }
  for (const [k, el] of map) if (!seen.has(k)) el.remove();
}

function bankOfMachine(m) {
  if (!m || !m.bank_id) return null;
  return (S.st.banks || []).find((b) => b.id === m.bank_id) || null;
}

const selUid = () => (S.tool === "customize" ? S.czSel : S.selected);

async function clickBankSpot(spot) {
  if (S.running) return;
  if (spot.locked) {
    if (S.tool !== "customize") enterCustomize(null, "env");
    else { S.buildTab = "env"; renderAll(); }
    toast(`${spot.name} unlocks at Floor Tier ${spot.unlock_tier}. Expand the floor to unlock it!`);
    return;
  }
  if (S.movingBank) {
    const b = (S.st.banks || []).find((x) => x.id === S.movingBank);
    if (b && spot.shapes.includes(b.shape) && !spot.bank_id) {
      const j = await act("/api/move-bank", { bank_id: b.id, spot_id: spot.id });
      if (j) { S.movingBank = null; toast(`Moved bank to ${spot.name}`); }
    } else {
      toast(`That bank doesn't fit ${spot.name}.`, true);
    }
    return;
  }
  if (S.placing && !S.placing.uid && S.placing.game) {
    const shape = spot.shapes.includes(S.bankShape) ? S.bankShape : spot.default_shape;
    const j = await act("/api/buy-bank", { game: S.placing.game, spot_id: spot.id, shape });
    if (j) {
      const sh = S.st.floor.bank_shapes[shape];
      toast(`Placed ${sh.name} of ${S.placing.game} on ${spot.name}`);
      S.czSel = j.result.uids[0];
      S.buildTab = "machine";
      S.placing = null;
      renderAll();
    }
    return;
  }
  if (S.placing && S.placing.bank_id) {
    const j = await act("/api/move-bank", { bank_id: S.placing.bank_id, spot_id: spot.id });
    if (j) { S.placing = null; toast(`Placed stored bank on ${spot.name}`); }
    return;
  }
  // Empty unlocked spot clicked while browsing -> open Store targeting this spot!
  S.targetSpot = spot.id;
  if (!spot.shapes.includes(S.bankShape)) S.bankShape = spot.default_shape;
  if (S.tool !== "customize") enterCustomize(null, "store");
  else { S.buildTab = "store"; renderAll(); }
  toast(`Pick a game to place on ${spot.name} (${S.st.floor.bank_shapes[S.bankShape].name})`);
}

function renderFloor() {
  const fl = S.st.floor;
  if (!$("#floor .tile") || S.builtDims !== fl.cols + "x" + fl.rows) { buildFloor(); fitFloor(); }
  const L = $("#sprites"); if (!L) return;
  const wantCarpet = carpetShown();
  if (S.carpetOn !== wantCarpet) {
    S.carpetOn = wantCarpet;
    $("#floor").dataset.carpet = wantCarpet;
    const carp = $("#tq-carpet");
    if (carp) paintCarpet(carp);
  }
  $("#ghost")?.remove();

  const sel = selUid();
  const selM = sel ? S.st.machines.find((x) => x.uid === sel) : null;
  const selBankId = selM?.bank_id || null;

  // 1. Render fixed bank spots (locked padlock outlines, empty clickable spots, occupied bank frames)
  const spotLayer = $("#bank-spots");
  if (spotLayer && fl.bank_spots) {
    const spotItems = [];
    const wantShape = S.movingBank
      ? ((S.st.banks || []).find((x) => x.id === S.movingBank)?.shape || S.bankShape)
      : (S.placing?.bank_id ? ((S.st.banks || []).find((x) => x.id === S.placing.bank_id)?.shape || S.bankShape) : S.bankShape);
    const placingNow = !!(S.placing || S.movingBank);

    for (const sp of fl.bank_spots) {
      const p = scr(sp.x, sp.y);
      const sw = sp.w * TILE_W - 8, sh = sp.h * TILE_H - 8;
      if (sp.locked) {
        spotItems.push(["spot:" + sp.id,
          `<div class="bank-spot locked" data-spot="${sp.id}" title="${esc(sp.name)} · Unlocks at Floor Tier ${sp.unlock_tier}" style="left:${p.x + 4}px;top:${p.y + 4}px;width:${sw}px;height:${sh}px">`
          + "<span class=\"spot-lock-art\" style=\"border-image-slice:32;border-image-width:8px;border-image-repeat:stretch;border-image-source:url(" + window.CT_ASSETS.props.locked_spot_1 + ")\"></span><span class=\"spot-lock-ico\" role=\"img\" aria-label=\"Locked\" style=\"background-image:url(" + window.CT_ASSETS.props.padlock + ")\"></span>"
          + '<span class="spot-lock-lbl">LOCKED · TIER ' + sp.unlock_tier + '</span></div>']);
      } else if (!sp.bank_id) {
        const compat = !placingNow || sp.shapes.includes(wantShape);
        const cls = "bank-spot empty" + (placingNow ? (compat ? " ready" : " incompat") : "") + (S.targetSpot === sp.id ? " ready" : "");
        const shName = fl.bank_shapes?.[sp.default_shape]?.name || sp.default_shape;
        spotItems.push(["spot:" + sp.id,
          `<div class="${cls}" data-spot="${sp.id}" title="${esc(sp.name)} · Fits: ${sp.shapes.join(", ")}" style="left:${p.x + 4}px;top:${p.y + 4}px;width:${sw}px;height:${sh}px">`
          + `<span class="spot-tag${sp.w <= 2 ? " spot-tag-narrow" : ""}">+ ${esc(sp.name)}</span></div>`
        ]);
      } else {
        const bank = (S.st.banks || []).find((b) => b.id === sp.bank_id);
        const isSel = bank && bank.id === selBankId;
        const aisleHtml = bank && bank.shape === "double10" ? `<div class="aisle-strip" style="top:${TILE_H + 3}px"></div>` : "";
        spotItems.push(["spot:" + sp.id,
          `<div class="bank-spot occupied${isSel ? " sel" : ""}" data-spot="${sp.id}" style="left:${p.x + 4}px;top:${p.y + 4}px;width:${sw}px;height:${sh}px">${aisleHtml}</div>`
        ]);
      }
    }
    patchLayer(spotLayer, spotItems);
    $$(".bank-spot", spotLayer).forEach((el) => {
      const sp = fl.bank_spots.find((x) => x.id === el.dataset.spot);
      if (sp && (sp.locked || !sp.bank_id)) el.onclick = (ev) => { ev.stopPropagation(); clickBankSpot(sp); };
    });
  }

  // 2. Render decor (cashier cage top-right, palms at corners)
  const items = [];
  const K = tqScale();
  const palmW = 62 * Math.max(K, .8), palmH = palmW * 248 / 188;
  for (const b of fl.blocked) {
    if (b.kind === "cashier") {
      const cw = 106 * Math.max(K, 0.86), ch = cw * 426 / 388;
      const p = scr(b.x + 0.5, b.y + 1.05);
      const left = Math.min(p.x - cw / 2, OX + fl.cols * TILE_W - cw - 2);
      items.push(["decor:" + b.x + "," + b.y,
        '<div class="sprite decor cashier" data-kind="cashier" data-coord="' + coordAt(b.x, b.y) + '" style="left:' + left + 'px;top:' + (p.y - ch) + 'px;z-index:' + tqDepth(b.y + 1.05) + '">'
        + '<img class="art" src="' + window.CT_ASSETS.props.cashier + '" alt="Cashier cage" style="width:' + cw + 'px;height:' + ch + 'px;object-fit:contain"></div>']);
    } else {
      items.push(["decor:" + b.x + "," + b.y,
        sprite(window.CT_ASSETS.props.palm, b.x + 0.5, b.y + 0.92, palmW, palmH, "sprite decor", 'data-kind="' + b.kind + '"')]);
    }
  }
  items.push(["decor:br-palm", sprite(window.CT_ASSETS.props.palm, fl.cols - 0.45, fl.rows - 0.08, palmW, palmH, "sprite decor", 'data-kind="palm"')]);

  const CAB_TQ_W = 94 * K, CAB_TQ_H = CAB_TQ_W * 576 / 320;
  const STOOL_W = 39 * Math.max(K, .86), STOOL_H = STOOL_W * 146 / 136;

  // 3. Render bank marquees and shared progressive tickers, centred on the actual cabinets
  for (const bank of (S.st.banks || [])) {
    if (bank.stored || !bank.spot_id) continue;
    const sp = fl.bank_spots?.find((x) => x.id === bank.spot_id);
    if (!sp) continue;
    const ms = S.st.machines.filter((m) => !m.stored && bank.uids.includes(m.uid));
    if (!ms.length) continue;
    const minX = Math.min(...ms.map((m) => m.x)), maxX = Math.max(...ms.map((m) => m.x));
    const cx = OX + (minX + maxX + 1) / 2 * TILE_W;
    const baseY = OY + (sp.y + 0.8) * TILE_H;
    if (bank.shape === "carousel3") {
      const mw = Math.min((maxX - minX + 1) * TILE_W + 16, 350 * K), mh = mw * 558 / 756;
      items.push(["sign:" + bank.id,
        '<div class="tq-bank-sign tq-carousel-sign" data-bank="' + bank.id + '" style="left:' + (cx - mw / 2) + 'px;top:' + (baseY - mh + 8) + 'px;width:' + mw + 'px;height:' + mh + 'px;z-index:' + (tqDepth(sp.y + 0.8) - 1) + '">'
        + '<img src="' + window.CT_ASSETS.signs.carousel_marquee + '" alt="Jackpot Carousel Marquee"></div>']);
    } else if (bank.shape === "prog4") {
      const tw = (maxX - minX + 1) * TILE_W - 8, th = tw * 273 / 1004 * (K < 1 ? 0.82 : 1);
      const top = baseY - CAB_TQ_H * (500 - 88) / 576 - th + 12;
      const anyPlaying = bank.uids.some((u) => S.busy?.has(u));
      const pool = Math.round(bank.jackpot_pool || 1000);
      items.push(["sign:" + bank.id,
        '<div class="tq-bank-sign tq-prog-sign' + (anyPlaying ? ' tq-lit' : '') + '" data-bank="' + bank.id + '" style="left:' + (cx - tw / 2) + 'px;top:' + top + 'px;width:' + tw + 'px;height:' + th + 'px;z-index:' + (tqDepth(sp.y + 0.8) - 1) + '">'
        + '<img src="' + window.CT_ASSETS.signs.progressive_empty + '" alt="Progressive Jackpot Ticker"><span class="tq-ticker-val" id="ticker-' + bank.id + '">JACKPOT $' + pool.toLocaleString("en-US") + '</span></div>']);
    }
  }

  // 4. Every cabinet faces the viewer, with a velvet stool directly in front
  for (const m of S.st.machines) {
    if (m.stored) continue;
    const g = S.cat[m.game], p = scr(m.x + 0.5, m.y + 0.8);
    const isSel = sel === m.uid || (selBankId && m.bank_id === selBankId);
    const isPlaying = S.busy?.has(m.uid);
    const src = cabImg(g, "sw", m, isPlaying || isSel);
    const reach = m.reach && !m.reach.reachable;
    const zCab = tqDepth(m.y + 0.8);
    const zStool = Math.max(zCab + 1, tqDepth(m.y + 0.8 + (STOOL_H - 8 * K) / TILE_H));

    items.push(["cab:" + m.uid,
      '<div class="cab tq-cab' + (isSel ? " sel" : "") + (isPlaying ? " playing" : "") + (reach ? " blocked" : "") + '" data-uid="' + m.uid + '" data-bank="' + (m.bank_id || "") + '" data-game="' + esc(m.game) + '" data-trope="' + esc(m.trope || "") + '" data-dir="front" data-coord="' + coordAt(m.x, m.y) + '" style="left:' + (p.x - CAB_TQ_W / 2) + 'px;top:' + (p.y - CAB_TQ_H * 500 / 576) + 'px;width:' + CAB_TQ_W + 'px;height:' + CAB_TQ_H + 'px;z-index:' + zCab + '">'
      + '<img class="art" src="' + src + '" alt="' + esc(m.game) + '">'
      + (reach ? '<span class="reach-warn" title="' + esc(m.reach.why) + '">!</span>' : '')
      + '</div>']);
    items.push(["stool:" + m.uid,
      '<img class="tq-stool" data-stool="' + m.uid + '" src="' + window.CT_ASSETS.stools.default + '" alt="" style="left:' + (p.x - STOOL_W / 2) + 'px;top:' + (p.y - 8 * K) + 'px;width:' + STOOL_W + 'px;height:' + STOOL_H + 'px;z-index:' + zStool + '">']);
  }

  patchLayer(L, items);
  $$(".cab.tq-cab", L).forEach((el) => {
    el.onclick = (ev) => {
      ev.stopPropagation();
      if (S.running) return;
      const uid = el.dataset.uid;
      if (S.tool === "customize") { S.czSel = uid; S.buildTab = "machine"; S.placing = null; S.movingBank = null; renderAll(); }
      else enterCustomize(uid, "machine");
    };
  });

  const cz = S.tool === "customize";
  $$("#tiles .tile").forEach((t) => {
    const x = +t.dataset.x, y = +t.dataset.y, c = t.dataset.coord, m = machineAt(x, y);
    t.classList.toggle("sel", !!sel && !!m && (m.uid === sel || (selBankId && m.bank_id === selBankId)));
    const ti = m ? `${c} · ${m.game} (RTP ${pct(m.rtp)})` : c;
    if (t.title !== ti) t.title = ti;
  });
  $("#floor").classList.toggle("building", !!(S.placing || S.moving || S.movingBank));
  $("#floor").classList.toggle("customize", cz);
}
function placeable(x, y) {
  if (blockedAt(x, y)) return false;
  const m = machineAt(x, y); return !m || m.uid === S.moving;
}
function hoverTile(x, y, t) {
  const mode = S.placing || S.moving; if (!mode || S.running) return;
  S.hover = { x, y };
  const ok = placeable(x, y);
  t.classList.add(ok ? "hover-ok" : "hover-bad");
  $("#ghost")?.remove();
  const mm = S.moving ? S.st.machines.find((m) => m.uid === S.moving) : S.placing.uid ? S.st.machines.find((m) => m.uid === S.placing.uid) : null;
  const game = S.placing ? S.placing.game : mm.game;
  const p = scr(x + 0.5, y + 0.5);
  $("#sprites").insertAdjacentHTML("beforeend", `<div id="ghost" class="cab ghost${ok ? "" : " bad"}" style="left:${p.x - CAB_W / 2}px;top:${p.y - CAB_FOOT}px;z-index:${Math.round((x + y + 1) * 100) + 1}"><img class="art" src="${cabImg(S.cat[game], previewFacing(), mm)}" alt=""></div>`);
}
/* The angle a cabinet will get while you are placing or moving it (R turns it). */
function previewFacing() { return S.pFacing; }
function redrawGhost() { if (!S.hover) return; const t = $(`.tile[data-x="${S.hover.x}"][data-y="${S.hover.y}"]`); if (t && t.matches(":hover")) { t.classList.remove("hover-ok", "hover-bad"); hoverTile(S.hover.x, S.hover.y, t); } }
function nextFacing(f) { return FACINGS[(FACINGS.indexOf(f) + 1) % FACINGS.length]; }
function startMove(m) {
  const bank = bankOfMachine(m);
  if (bank) { S.movingBank = bank.id; S.moving = null; S.placing = null; toast("Click an open compatible spot to move this bank. Esc cancels."); renderAll(); return; }
  S.moving = m.uid; S.placing = null; S.pFacing = facingOf(m); toast("Click a free tile to move it. R turns it. Esc cancels."); renderAll(); }
async function rotateSelected(uid) {
  const bank = bankOfMachine(S.st.machines.find((x) => x.uid === uid));
  if (bank) { toast("Banks always face the viewer."); return null; }
  const j = await act("/api/rotate", { uid });
  if (j) { toast(`${S.cat[j.result.game].game} now faces ${FACE_NAME[j.result.facing]}`); }
  return j;
}
/* R: turn whatever you are placing / moving, else the selected cabinet. */
async function rotateKey() {
  if (S.running || !S.st || $("#floor-screen").hidden || !$("#modal").hidden) return;
  if (S.placing || S.moving) { S.pFacing = nextFacing(S.pFacing); toast(`Facing ${FACE_NAME[S.pFacing]}`); renderAll(); redrawGhost(); return; }
  if (S.tool === "inspect" && S.selected) await rotateSelected(S.selected);
  else if (S.tool === "customize" && S.czSel) await rotateSelected(S.czSel);
}
async function clickTile(x, y) {
  if (S.running) { const rm = machineAt(x, y); if (rm) openUnitReview(rm.uid); return; }   // mid-day: a click opens that cabinet's live KPI Review
  if (S.placing) {
    if (!placeable(x, y)) return toast("That tile is taken", true);
    const pl = S.placing;
    const j = pl.uid ? await act("/api/move", { uid: pl.uid, x, y, facing: S.pFacing }) : await act("/api/buy", { game: pl.game, x, y, facing: S.pFacing });
    if (j) {
      toast(pl.uid ? (pl.game + " back on the floor") : ("Bought " + pl.game + " for " + money(S.cat[pl.game].buy_cost)));
      if (pl.uid) { S.placing = null; S.buildTab = "cabinets"; }
      renderAll();
    }
    return;
  }
  if (S.moving) {
    if (!placeable(x, y)) return toast("That tile is taken", true);
    const uid = S.moving;
    const j = await act("/api/move", { uid, x, y, facing: S.pFacing });
    if (j) { S.moving = null; S.czSel = uid; S.tool = "customize"; S.buildTab = "machine"; toast("Moved to " + coordAt(x, y)); renderAll(); }
    return;
  }
  if (S.tool === "customize") {
    const cm = machineAt(x, y);
    if (cm) { S.czSel = cm.uid; S.buildTab = "machine"; }
    else if (!blockedAt(x, y)) { S.czSel = null; S.buildTab = "env"; }
    return renderAll();
  }
  const m = machineAt(x, y);
  if (m) { enterCustomize(m.uid); return; }
  renderAll();
}
function fitFloor() {
  const w = $("#floor-wrap"); if (!w) return;
  const W = w.clientWidth, H = w.clientHeight;
  if (!W || !H) return;
  const inEdit = S.tool === "customize" && !S.running;
  const statsEl = !inEdit && S.statsOpen && S.st ? $("#floor-stats") : null;
  let statsRight = 0;
  if (statsEl && !statsEl.hidden) {
    statsRight = Math.max(0, statsEl.getBoundingClientRect().right - w.getBoundingClientRect().left);
  }
  const leftPad = inEdit ? 24 : (statsRight ? Math.round(statsRight + 4) : 56);
  const editSide = inEdit ? $('#side') : null;
  const rightPad = inEdit ? Math.max(388, editSide ? (parseFloat(getComputedStyle(editSide).width) || 0) + 10 : 0) : 56;
  const topPad = 94;
  const botPad = inEdit ? 12 : 78;
  const availW = Math.max(200, W - leftPad - rightPad);
  const availH = Math.max(200, H - topPad - botPad);
  const baseScale = Math.min(availW / STAGE_W, availH / STAGE_H, 1.38);
  const scale = Math.floor(baseScale * (S.zoom || 1) * 1000) / 1000;
  const left = Math.round(leftPad + (availW - STAGE_W * scale) / 2 + (S.panX || 0));
  const top = Math.round(topPad + (availH - STAGE_H * scale) / 2 + (S.panY || 0));
  const fe = $("#floor"), cfs = Math.round(Math.min(19, Math.max(11, 12 / scale)) * 10) / 10 + "px";
  if (fe.style.getPropertyValue("--cfs") !== cfs) fe.style.setProperty("--cfs", cfs);
  const tf = "translate(" + left + "px, " + top + "px) scale(" + scale + ")";
  if (fe.style.transform !== tf) fe.style.transform = tf;
}
window.addEventListener("resize", fitFloor);

/* ------------------------------------------------------------- side panel */
function catMeta(g) { return `${g.reels} reels · ${g.mechanics.join(", ")} · ${g.vol}`; }
function renderSide() {
  const side = $("#side"), st = S.st;
  renderCzBanner();
  if (S.tool === "customize" && !S.running) return renderCustomize(side);
  return;
  if (S.tool === "inspect" && S.selected) return renderInspector(side);
  if (S.tool === "storage") {
    const stored = st.machines.filter((m) => m.stored);
    side.innerHTML = `<h3>STORAGE</h3><p class="hint">Stored cabinets are off the floor and cost no upkeep. Place one back or sell it for half its price.</p>` +
      (stored.length ? stored.map((m) => { const g = S.cat[m.game]; return `<div class="store-item" data-uid="${m.uid}"><img src="${cabImg(g, facingOf(m), m)}" alt=""><b>${esc(m.game)}<br><span class="muted" style="font:12px Inter">RTP ${pct(m.rtp)}</span></b>
        <button class="btn pri small place-stored">Place</button><button class="btn sec small sell-stored">Sell ${money(g.buy_cost / 2)}</button></div>`; }).join("") : `<p class="muted">Nothing in storage.</p>`) +
      (S.placing?.uid ? `<p class="hint">Click a carpet tile to put <b>${esc(S.placing.game)}</b> back. R turns it (facing ${FACE_NAME[S.pFacing]}). Esc cancels.</p>` : "");
    $$(".place-stored", side).forEach((b) => b.onclick = () => { const uid = b.closest(".store-item").dataset.uid; const sm = st.machines.find((m) => m.uid === uid); S.placing = { uid, game: sm.game }; S.pFacing = facingOf(sm); renderAll(); });
    $$(".sell-stored", side).forEach((b) => b.onclick = () => sellMachine(b.closest(".store-item").dataset.uid));
    return;
  }
  // machines catalog (PLACE MACHINE)
  const pick = S.placing && !S.placing.uid ? S.cat[S.placing.game] : null;
  let html = `<h3>PLACE MACHINE</h3>`;
  if (pick) {
    html += `<div class="place-preview"><img src="${cabImg(pick, S.pFacing)}" alt=""></div>
      <div class="oswald" style="font-size:20px">${esc(pick.game)}</div><div class="pick-chips">${gameChips(pick)}</div>
      <div class="hint">${esc(catMeta(pick))}<br>${esc(pick.provider)} · ${money(pick.buy_cost)} · ${money(pick.daily_upkeep)}/day upkeep</div>
      <p class="hint">Click a carpet tile to place. Keep clicking to buy more. Press R to turn it (facing ${FACE_NAME[S.pFacing]}). Esc to stop.</p>
      <button class="btn pri small" id="btn-cancel-place" style="width:100%">DONE PLACING</button><div style="height:10px"></div>`;
  } else {
    html += `<p class="hint">Pick a cabinet, then click a carpet tile. Click a placed cabinet to inspect it, move it, or set its RTP.</p>`;
  }
  html += `<div class="cat-list">` + st.catalog.map((g) => {
    const s = gameStyle(g.game);
    const afford = st.bankroll >= g.buy_cost;
    return `<button class="cat-item${pick && pick.game === g.game ? " on" : ""}${g.unlocked && afford ? "" : " locked"}" data-game="${esc(g.game)}" ${g.unlocked && afford ? "" : "disabled"} title="${esc(g.theme1 + (g.theme2 ? " + " + g.theme2 : ""))}">
      <img src="${cabImg(g, "se")}" alt="">
      <span><span class="nm">${esc(g.game)}</span> ${gameChips(g, "cat")}<br><span class="meta">${esc(g.theme1)}${g.theme2 ? " + " + esc(g.theme2) : ""} · ${esc(catMeta(g))}</span></span>
      <span class="price">${g.unlocked ? `<span class="${afford ? "" : "neg"}">${money(g.buy_cost)}</span><small>${money(g.daily_upkeep)}/day</small>` : `<img class="lock" src="${P("ui_icon-locked.png")}" alt=""><small>Unlocks Day ${g.unlock_day}</small>`}</span></button>`;
  }).join("") + `</div>`;
  side.innerHTML = html;
  $$(".cat-item:not(.locked)", side).forEach((b) => b.onclick = () => { S.placing = { game: b.dataset.game }; S.moving = null; S.selected = null; renderAll(); });
  const c = $("#btn-cancel-place"); if (c) c.onclick = () => { S.placing = null; renderAll(); };
}
/* Modular cabinet look (Upright v1): body colour, LED colour, topper / belly art, reset. Saved per cabinet in the YAML. */
function lookControls(g, m) {
  const L = modLook(g, m), k = MOD.kit.games[g.game];
  const sw = (kind, list, cur, def) => list.map((c, i) => `<button class="sw${c === cur ? " on" : ""}" data-kind="${kind}" data-c="${i === 0 ? "" : c}" style="--c:${c}" title="${i === 0 ? "Game default " + c : c}">${i === 0 ? "<i>D</i>" : ""}</button>`).join("");
  const uniq = (a) => a.filter((c, i) => a.indexOf(c) === i);
  const art = (slot, label) => { const custom = m[slot + "_art"];
    return `<div class="look-row art"><label>${label}</label><button class="btn sec small" id="look-${slot}-up" title="Use your own PNG, JPG or WebP for the ${label.toLowerCase()} glass">UPLOAD</button>
      <button class="btn sec small" id="look-${slot}-clear" ${custom ? "" : "disabled"} title="Back to the game's own ${label.toLowerCase()} art">GAME ART</button>
      <span class="look-file${custom ? " custom" : ""}" id="look-${slot}-state">${custom ? "Custom" : "Default"}</span>
      <input type="file" id="look-${slot}-file" accept="image/png,image/jpeg,image/webp" hidden></div>`; };
  return `<div class="look-box" id="look-box"><div class="look-head"><span>CABINET LOOK</span><small>Upright v1</small><button class="btn sec small" id="look-reset" title="Game default body, LED and art">RESET TO DEFAULT</button></div>
    <div class="look-row"><label for="look-body">Body</label><input type="color" id="look-body" value="${L.body}"><div class="sws">${sw("body", uniq([k.body, ...MOD.kit.swatches.body]), L.body)}</div></div>
    <div class="look-row"><label for="look-led">LED</label><input type="color" id="look-led" value="${L.led}"><div class="sws">${sw("led", uniq([k.led, ...MOD.kit.swatches.led, MOD.kit.default_led]), L.led)}</div></div>
    ${art("topper", "Topper")}${art("belly", "Belly")}</div>`;
}
/* Quick check in the browser before uploading (the server checks again): PNG / JPEG / WebP signature and the 8 MB cap. */
async function looksLikeImage(f) {
  if (!f.size || f.size > 8 * 1024 * 1024) return false;
  const b = new Uint8Array(await f.slice(0, 16).arrayBuffer()), str = (i, n) => String.fromCharCode(...b.slice(i, i + n));
  return (b[0] === 0x89 && str(1, 3) === "PNG") || (b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff) || (str(0, 4) === "RIFF" && str(8, 4) === "WEBP");
}
function wireLook(g, m) {
  const look = async (body, msg) => { const j = await act("/api/machine-look", { uid: m.uid, ...body }); if (j) toast(msg); return j; };
  $("#look-body").onchange = (e) => look({ body_color: e.target.value }, `${g.game} body ${e.target.value}`);
  $("#look-led").onchange = (e) => look({ led_color: e.target.value }, `${g.game} LED ${e.target.value}`);
  $$("#look-box .sw").forEach((b) => b.onclick = () => look({ [b.dataset.kind === "body" ? "body_color" : "led_color"]: b.dataset.c || null },
    `${g.game} ${b.dataset.kind === "body" ? "body" : "LED"} ${b.dataset.c || "back to default"}`));
  $("#look-reset").onclick = () => look({ reset: true }, `${g.game} back to its default look`);
  for (const slot of ["topper", "belly"]) {
    const file = $(`#look-${slot}-file`);
    $(`#look-${slot}-up`).onclick = () => file.click();
    $(`#look-${slot}-clear`).onclick = () => look({ [slot + "_art"]: null }, `${g.game} ${slot} back to the game art`);
    file.onchange = async () => {
      const f = file.files[0]; file.value = ""; if (!f) return;
      if (!(await looksLikeImage(f))) return toast("Upload a PNG, JPG or WebP image (8 MB max)", true);
      try {
        const r = await fetch(`/api/machine-art?uid=${encodeURIComponent(m.uid)}&slot=${slot}`, { method: "POST", headers: { "Content-Type": f.type || "application/octet-stream" }, body: f });
        const j = await r.json().catch(() => ({}));
        if (!r.ok) throw new Error(j.error || `HTTP ${r.status}`);
        setState(j.state); toast(`${g.game} ${slot}: ${f.name}`);
      } catch (e) { toast(e.message, true); }
    };
  }
}
function renderInspector(side) {
  const m = S.st.machines.find((x) => x.uid === S.selected), g = S.cat[m.game], s = gameStyle(m.game);
  const lastDay = S.st.history_days.at(-1);
  const volIdx = ["Low", "Med", "Med-High", "High"].indexOf(g.vol);
  side.innerHTML = `<div class="insp-head"><img src="${thumbImg(g, m)}" alt=""${isModular(g) ? ' class="mod"' : ""}><div><h2>${esc(g.game)} <span class="coord-tag" id="insp-coord" title="Floor coordinate">· ${coordOf(m)}</span></h2><div class="sub">${esc(g.provider)} · on the floor since Day ${m.placed_day} · ${m.uid}</div>${gameChips(g, "insp")}</div></div>
    ${isModular(g) ? lookControls(g, m) : ""}
    <div class="irow"><span>THEMES</span><div class="mchips"><span class="theme">${iconSvg("theme", g.theme1)}${esc(g.theme1)}</span>${g.theme2 ? `<span class="theme">${iconSvg("theme", g.theme2)}${esc(g.theme2)}</span>` : ""}</div></div>
    <div class="irow"><span>REELS</span><div class="reelbtns">${[3, 4, 5, 6].map((r) => `<span class="${r === g.reels ? "on" : ""}">${r}</span>`).join("")}</div></div>
    <div class="irow"><span>MECHANICS</span><div class="mchips">${g.mechanics.map((x) => `<span>${iconSvg("mech", x)}${esc(x)}</span>`).join("")}</div></div>
    <div class="irow"><span>VOLATILITY</span><div style="text-align:right;font-family:Oswald;letter-spacing:.04em">${esc(g.vol.toUpperCase())}</div></div>
    <div class="volbar"><img src="${P("ui_slider-knob.png")}" alt="" style="left:${12.5 + volIdx * 25}%"></div>
    <div class="rtp-box"><div class="rtp-top"><span class="oswald" style="color:var(--amber)">RTP</span><b id="rtp-val">${pct(m.rtp)}</b></div>
      <input id="rtp-range" type="range" min="${g.min_rtp}" max="${g.max_rtp}" step="0.001" value="${m.rtp}">
      <div class="rtp-lims"><span>Min ${pct(g.min_rtp)}</span><span>Theo hold <b id="rtp-hold">${pct(1 - m.rtp)}</b></span><span>Max ${pct(g.max_rtp)}</span></div>
      <div style="display:flex;gap:6px;margin-top:6px"><button class="btn sec small" id="rtp-down" style="flex:1">− 0.5%</button><button class="btn sec small" id="rtp-def" style="flex:1">Default ${pct(g.default_rtp)}</button><button class="btn sec small" id="rtp-up" style="flex:1">+ 0.5%</button></div></div>
    ${m.reach && !m.reach.reachable ? `<div class="reach-warn" id="insp-reach">⚠ <b>NO AISLE</b> · ${esc(m.reach.why)}. Guests can't play it until the tile in front of its screen (${esc(m.reach.approach_coord || "off the floor")}) is open and joined to the door.</div>` : ""}
    <table class="stats"><tr><td>Bet range</td><td id="insp-bets">${betRange(m)}${m.bet_preset ? " · " + esc(betPresetName(m)) : ""}</td></tr><tr><td>Avg Bet (sheet)</td><td>${money2(g.avg_bet)}</td></tr><tr><td>Daily Upkeep</td><td>${money(g.daily_upkeep)} / day</td></tr>
      <tr><td>Cabinet</td><td>${esc(g.cabinet)}</td></tr><tr><td>Coordinate</td><td id="insp-coord-cell">${coordOf(m)}</td></tr><tr><td>Facing</td><td id="insp-facing">${FACE_NAME[facingOf(m)]}</td></tr><tr><td>Buy cost</td><td>${money(g.buy_cost)}</td></tr>
      <tr><td>Title yesterday</td><td id="insp-last">${lastDay ? "…" : "no data yet"}</td></tr></table>
    <button class="btn pri um-open" id="btn-unit-kpi" title="Today, yesterday and lifetime numbers for this one cabinet">KPI REVIEW</button>
    <button class="btn sec rotate-btn" id="btn-rotate" title="Turn this cabinet to the next angle (R)">ROTATE (R) · <b>${FACE_NAME[facingOf(m)]}</b></button>
    <button class="btn sec rotate-btn" id="btn-insp-cz" title="Floor Setup: bets, look, move and rotate in one place">SET BETS &amp; LOOK · CUSTOMIZE</button>
    <div class="btnrow"><button class="btn sec" id="btn-move">MOVE</button><button class="btn sec" id="btn-store">STORE</button><button class="btn sec" id="btn-sell">SELL ${money(g.buy_cost / 2)}</button></div>`;
  const rng = $("#rtp-range");
  const sendRtp = async (v) => { const j = await act("/api/rtp", { uid: m.uid, rtp: v }); if (j) toast(`${g.game} RTP set to ${pct(j.result.rtp)}`); };
  rng.oninput = () => { $("#rtp-val").textContent = pct(+rng.value); $("#rtp-hold").textContent = pct(1 - rng.value); };
  rng.onchange = () => sendRtp(+rng.value);
  $("#rtp-up").onclick = () => sendRtp(Math.round((m.rtp + 0.005) * 1000) / 1000);
  $("#rtp-down").onclick = () => sendRtp(Math.round((m.rtp - 0.005) * 1000) / 1000);
  $("#rtp-def").onclick = () => sendRtp(g.default_rtp);
  if (isModular(g)) wireLook(g, m);
  $("#btn-move").onclick = () => startMove(m);
  $("#btn-rotate").onclick = () => rotateSelected(m.uid);
  $("#btn-insp-cz").onclick = () => enterCustomize(m.uid);
  $("#btn-unit-kpi").onclick = () => openUnitReview(m.uid);
  $("#btn-store").onclick = async () => { const j = await act("/api/store", { uid: m.uid }); if (j) { S.selected = null; S.tool = "storage"; renderAll(); toast(`${g.game} moved to storage`); } };
  $("#btn-sell").onclick = async () => { if (await sellMachine(m.uid)) { S.selected = null; S.tool = "machines"; renderAll(); } };
  if (lastDay) api(`/api/review?day=${lastDay}`).then(({ review }) => {
    const r = review.rows.find((x) => x.Game === g.game); const el = $("#insp-last");
    if (el) el.textContent = r ? `${money(r["Net Win"])} net · ${r["Spins/Sess"]} spins/sess` : "not on floor";
  }).catch(() => {});
}

function renderStats() {
  const st = S.st, floor = st.machines.filter((m) => !m.stored);
  $("#bankroll").textContent = money(st.bankroll);
  $("#bankroll").classList.toggle("neg", st.bankroll < 0);
  $("#daylabel").textContent = `Day ${st.day}`;
  $("#casino-name").textContent = $("#casino-name").title = st.name;
  $("#st-machines").textContent = floor.length;
  $("#st-open").textContent = st.floor.cols * st.floor.rows - st.floor.blocked.length - floor.length;
  $("#st-upkeep").textContent = money(st.upkeep);
  $("#st-size").textContent = `${st.floor.cols} × ${st.floor.rows}`;
  $("#btn-run").textContent = "Run Day " + st.day;
  syncChrome();
  renderGainsIdle();
  $("#trend-box").innerHTML = st.trends.length ? `<div class="oswald" style="color:var(--amber);font-size:14px">TRENDING TODAY</div>` + st.trends.map((t) =>
    `<div class="trend-row"><span class="chip ${t.source === "influencer" ? "post" : "big"}">${esc(t.theme)}</span>+${Math.round(t.boost * 100)}% · ${t.source === "influencer" ? "Influencer buzz" : "Newsletter"} · to Day ${t.to_day}</div>`).join("") : "";
}
function renderAll() {
  if (!S.st) return;
  renderStats(); renderFloor(); renderSide();
  if (S.lastGuests !== undefined) $("#st-guests").textContent = S.lastGuests;
}

/* -------------------------------------------------------------- run a day */
/* Where guests stand around a cabinet: front row, then two rows back, spread left/right (u, v offsets from the cabinet's tile). */
const SLOTS = [[0.5, 1.1], [0.14, 1.28], [0.86, 1.28], [0.32, 1.56], [0.68, 1.56], [0.5, 1.82], [0.14, 1.82], [0.86, 1.82]];
/* SLOTS are written for a cabinet facing se (front = +y): [sideways, out from the cabinet centre's tile]. Turn them with the cabinet,
   so guests always stand on the screen side: out along the facing's front direction, sideways across it. */
function standPoint(m, slot = 0) {
  if (S.walk) return waitingPoint(m, slot);
  if (!slot) return { u: m.x + 0.5, v: m.y + 1.3 };
  const [a, b] = SLOTS[slot % SLOTS.length];
  return { u: m.x + a, v: m.y + b };
}
const MAX_FULL = 10;            // full want bubbles shown at once; everyone else is a small pill until hovered
const LANES = [0, 16, 32];
const ABBR = { Grandma: "GM", Tourist: "TO", "High Roller": "HR", Whale: "WH", Influencer: "IN" };

/* Give every guest at a cabinet their own spot while others are there: greedy by arrival, lowest free slot. */
function assignSlots(guests, mById) {
  const visits = [];
  for (const g of guests) {
    let prev = null;
    g.steps.forEach((s, i) => {
      if (!mById[s.uid]) return;
      const start = s.type === "check" ? s.t : s.t_start - 2;
      if (prev && prev.uid === s.uid) { prev.idx.push(i); return; }
      prev = { gid: g.id, uid: s.uid, start, idx: [i], end: 0 };
      visits.push(prev);
    });
    const mine = visits.filter((v) => v.gid === g.id);
    mine.forEach((v, k) => { v.end = k + 1 < mine.length ? mine[k + 1].start : Math.max(g.t_leave, g.steps.at(-1)?.t_end ?? 0, g.steps.at(-1)?.t ?? 0) + 2; });
  }
  visits.sort((a, b) => a.start - b.start || a.gid - b.gid);
  const free = {}, out = {};
  for (const v of visits) {
    const f = (free[v.uid] ||= SLOTS.map(() => -1));
    let slot = f.findIndex((e) => e <= v.start);
    if (slot < 0) slot = f.indexOf(Math.min(...f));
    f[slot] = v.end;
    v.idx.forEach((i) => (out[`${v.gid}:${i}`] = slot));
  }
  return out;
}
/* The guest's spot at the cashier cage (null if the floor has no cage). */
function cashSpot(g) {
  const c = S.st.floor.blocked.find((b) => b.kind === "cashier"); if (!c) return null;
  if (S.walk && !S.walk.cashOk) return null;        // a cabinet walls off the cage's queue tile: guests skip the cage
  const [a, b] = CASH_SPOTS[g.cashSlot ?? g.id % CASH_SPOTS.length];
  const p = { u: c.x + a, v: c.y + b };
  return S.walk && !walkerTile(p.u, p.v) ? nearestAisle(p) : p;
}
/* Give every guest their own standing spot at the cage for each of their stops there (buying, and cashing out if they played):
   greedy by arrival, first spot (starting from the guest's own number) that nobody else occupies during those ticks, so two guests never stack. */
function allocCash(gs) {
  const busy = CASH_SPOTS.map(() => []), pad = 3, hit = (list, a, b) => list.some(([x, y]) => a < y && b > x);
  for (const g of [...gs].sort((p, q) => p.t_arrive - q.t_arrive)) {
    const tl = Math.max(g.t_leave, ...g.steps.map((x) => x.t_end || 0));
    const iv = [[g.t_arrive - CASH.arrive - pad, g.t_arrive - CASH.leave + pad]];
    if (g.outcome === "played") iv.push([tl + CASH.outArrive - pad, tl + CASH.outLeave + pad]);
    let best = g.id % CASH_SPOTS.length, bestN = Infinity;
    for (let i = 0; i < CASH_SPOTS.length; i++) {
      const k = (g.id + i) % CASH_SPOTS.length, n = iv.filter(([a, b]) => hit(busy[k], a, b)).length;
      if (n < bestN) { best = k; bestN = n; if (!n) break; }
    }
    g.cashSlot = best; iv.forEach((x) => busy[best].push(x));
  }
}
/* Keyframes for one guest. Pass 8 cashier loop: every arriving guest walks in from the door to the cashier cage, buys chips, then
   reaches their first cabinet exactly when the simulation has them start checking it (all of this happens before t_arrive, so the
   sessions, spins and the day clock are untouched). Guests who played stop at the cage again to cash out on the way to the door. */
const CASH = { door: 26, arrive: 16, leave: 10, outArrive: 11, outLeave: 16, exit: 26 };   // ticks, relative to t_arrive / t_leave
function itinerary(g, mById, slots) {
  const ent = { u: S.st.floor.entrance.x + 0.5, v: S.st.floor.entrance.y + 0.35 };
  const cs = cashSpot(g);
  const k = cs ? [{ t: g.t_arrive - CASH.door, ...ent, at: null }, { t: g.t_arrive - CASH.arrive, ...cs, at: null, cash: "buy" }, { t: g.t_arrive - CASH.leave, ...cs, at: null, cash: "buy" }]
    : [{ t: g.t_arrive - 4, ...ent, at: null }];
  g.steps.forEach((s, i) => {
    const m = mById[s.uid]; if (!m) return;
    const sp = standPoint(m, slots[`${g.id}:${i}`] ?? 0);
    const w = s.wants || 0, wk = s.walk || 0;
    if (s.type === "check") { k.push({ t: s.t + wk + 4.5, ...sp, at: s.uid, check: true, w }); k.push({ t: s.t + wk + 6, ...sp, at: s.uid, check: true, w }); }
    else {
      const prev = k[k.length - 1];                          // walk over from the last machine instead of jumping
      if (prev.at !== s.uid && prev.t >= s.t_start - 0.5) prev.t = Math.max(k[k.length - 2]?.t + 0.2 || 0, s.t_start - 2);
      k.push({ t: s.t_start, ...sp, at: s.uid, sit: s, w }); k.push({ t: s.t_end, ...sp, at: s.uid, sit: s, w });
    }
  });
  const last = k[k.length - 1], tl = Math.max(g.t_leave, last.t);
  k.push({ t: tl + 2, u: last.u, v: last.v, at: last.at, leaving: true });
  if (cs && g.outcome === "played") {                         // cash out on the way out
    k.push({ t: tl + CASH.outArrive, ...cs, at: null, cash: "out", leaving: true });
    k.push({ t: tl + CASH.outLeave, ...cs, at: null, cash: "out", leaving: true });
    k.push({ t: tl + CASH.exit, ...ent, at: null, leaving: true });
  } else k.push({ t: tl + 9, ...ent, at: null, leaving: true });
  return routeKeys(k);
}
/* ------------------------------------------------- Pass 9: aisles (solid cabinets, 4-directional tile paths) */
/* Open aisle tiles: on the floor, no cabinet, no decor (the cashier cage is solid), plus the door tile just off the front edge. */
function walkGrid() {
  const f = S.st.floor, solid = new Set(f.blocked.map((b) => b.x + "," + b.y)), ok = new Set(), seats = new Set();
  for (const m of S.st.machines) if (!m.stored) {
    solid.add(m.x + "," + m.y);
    seats.add(m.x + "," + (m.y + 1));
  }
  for (const sp of (f.bank_spots || [])) if (sp.locked) for (let dy = 0; dy < sp.h; dy++) for (let dx = 0; dx < sp.w; dx++) solid.add((sp.x + dx) + "," + (sp.y + dy));
  for (let y = 0; y < f.rows; y++) for (let x = 0; x < f.cols; x++) {
    const k = x + "," + y;
    if (!solid.has(k) && !seats.has(k)) ok.add(k);
  }
  ok.add(f.entrance.x + "," + f.entrance.y);
  const q = f.cashier_queue, door = [f.entrance.x, f.entrance.y];
  const c = f.blocked.find((b) => b.kind === "cashier");
  const candidates = q ? [[q.x, q.y], ...(c ? [[c.x - 1, c.y], [c.x - 1, c.y + 1], [c.x, c.y + 2]] : [])] : [];
  const cashOk = candidates.some((p) => ok.has(p[0] + "," + p[1]) && !!tilePath(door, p, ok));
  return { ok, seats, cashOk };
}
function tilePath(a, b, ok) {
  const ka = a[0] + "," + a[1], kb = b[0] + "," + b[1];
  if (!ok.has(ka) || !ok.has(kb)) return null;
  const prev = new Map([[ka, null]]), q = [a];
  for (let i = 0; i < q.length; i++) {
    const p = q[i], kp = p[0] + "," + p[1];
    if (kp === kb) { const out = []; for (let k = kp; k; k = prev.get(k)) out.push(k.split(",").map(Number)); return out.reverse(); }
    for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const n = [p[0] + dx, p[1] + dy], kn = n[0] + "," + n[1];
      if (ok.has(kn) && !prev.has(kn)) { prev.set(kn, kp); q.push(n); }
    }
  }
  return null;
}
function walkerTile(u, v) {
  return !S.walk || S.walk.ok.has(Math.floor(u) + "," + Math.floor(v));
}
function aisleOptions(target) {
  const W = S.walk, f = S.st.floor, out = [];
  if (!W.reachable) {
    W.reachable = new Set();
    const door = [f.entrance.x, f.entrance.y], q = [door];
    W.reachable.add(door.join(","));
    for (let i = 0; i < q.length; i++) {
      const [x, y] = q[i];
      for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        const k = (x + dx) + "," + (y + dy);
        if (W.ok.has(k) && !W.reachable.has(k)) { W.reachable.add(k); q.push([x + dx, y + dy]); }
      }
    }
  }
  for (const k of W.reachable) {
    const [x, y] = k.split(",").map(Number);
    if (y >= f.rows) continue;
    const u = x + .5, v = y + .5;
    out.push({ u, v, d: Math.hypot((u - target.u) * 1.1, v - target.v) });
  }
  return out.sort((a, b) => a.d - b.d || a.v - b.v || a.u - b.u);
}
function nearestAisle(target) {
  const options = aisleOptions(target);
  if (options.length) return { u: options[0].u, v: options[0].v };
  const e = S.st.floor.entrance;
  return { u: e.x + .5, v: e.y + .35 };
}
function waitingPoint(m, slot = 0) {
  const W = S.walk;
  W.waiting ||= new Map();
  if (!W.waiting.has(m.uid)) W.waiting.set(m.uid, aisleOptions({ u: m.x + .5, v: m.y + 1.5 }).slice(0, 4));
  const opts = W.waiting.get(m.uid);
  if (!opts.length) return nearestAisle({ u: m.x + .5, v: m.y + 1.5 });
  const p = opts[slot % opts.length];
  return { u: p.u, v: p.v };
}
/* Walking routes stay in aisles; only a seated patron is drawn on a stool. */
function routeKeys(k) {
  const W = S.walk; if (!W) return k;
  k = k.map((p) => walkerTile(p.u, p.v) ? p : { ...p, ...nearestAisle(p) });
  const out = [k[0]];
  for (let i = 1; i < k.length; i++) {
    const a = k[i - 1], b = k[i], ta = [Math.floor(a.u), Math.floor(a.v)], tb = [Math.floor(b.u), Math.floor(b.v)];
    if (ta[0] !== tb[0] || ta[1] !== tb[1]) {
      const path = tilePath(ta, tb, W.ok);
      if (path && path.length > 2) {
        const pts = [{ u: a.u, v: a.v }, ...path.slice(1, -1).map(([x, y]) => ({ u: x + .5, v: y + .5 })), { u: b.u, v: b.v }];
        const seg = pts.slice(1).map((p, j) => Math.hypot(p.u - pts[j].u, p.v - pts[j].v)), tot = seg.reduce((x, y) => x + y, 0) || 1;
        let acc = 0;
        for (let j = 1; j < pts.length - 1; j++) {
          acc += seg[j - 1];
          out.push({ t: a.t + (b.t - a.t) * (acc / tot), u: pts[j].u, v: pts[j].v, at: null, w: b.w ?? a.w, leaving: b.leaving, route: true });
        }
      }
    }
    out.push(b);
  }
  return out;
}
function guestAt(it, t) {
  if (t < it[0].t || t > it[it.length - 1].t) return null;
  for (let i = 0; i < it.length - 1; i++) {
    const a = it[i], b = it[i + 1];
    if (t >= a.t && t <= b.t) {
      const f = b.t === a.t ? 1 : (t - a.t) / (b.t - a.t);
      const moving = Math.abs(a.u - b.u) + Math.abs(a.v - b.v) > 0.01;
      return { u: a.u + (b.u - a.u) * f, v: a.v + (b.v - a.v) * f, moving, seg: b, from: a };
    }
  }
  return null;
}
/* What a guest wants, as the same icon chips the cabinets wear: theme, reel count, volatility (the three wants the simulation scores).
   Against a cabinet, each chip is marked hit (matches it) or miss. */
function wantMatch(g, m) {
  const w = g.wants, gm = S.cat[m.game];
  return { theme: [gm.theme1, gm.theme2].includes(w.theme), reels: w.reels === reelKey(gm.reels), vol: w.vol === gm.vol };
}
function wantChips(g, m, mode) {
  const w = g.wants, hit = m ? wantMatch(g, m) : null, st = (k) => (mode === "out" ? "miss" : hit ? (hit[k] ? "hit" : "miss") : "");
  return iconChip("theme", w.theme, st("theme"), "Wants theme: " + w.theme) + iconChip("reels", w.reels, st("reels"), "Wants " + w.reels.replace("-", " ")) + iconChip("vol", w.vol, st("vol"), "Wants " + w.vol + " volatility");
}
/* ------------------------------------------------- live day gains (FLOOR panel) + per-machine live rows */
/* Spreadsheet ROUND, half away from zero, the same as the engine's xround. */
const xr = (x, p = 0) => { const f = 10 ** p; return (Math.sign(x) * Math.round(Math.abs(x) * f + 1e-7)) / f; };
/* One cabinet-day as a KPI line (same formulas as engine.unit_row). */
/* Pass 9: money in whole cents / basis points, ROUND half up in integer arithmetic, exactly as the engine's decimal money_in / money_out. */
const avgC = (c, n) => (n ? Math.floor((2 * c + n) / (2 * n)) : 0);
const moneyIn = (spins, avgBet) => Math.floor((spins * Math.round(avgBet * 100) + 50) / 100);
const moneyOut = (ci, rtp) => Math.floor((ci * Math.round(rtp * 10000) + 5000) / 10000);
const nominalBet = (m) => { const g = S.cat[m.game]; return Math.min(Math.max(g.avg_bet, m.min_bet ?? g.avg_bet), m.max_bet ?? g.avg_bet); };
const betRange = (m) => (m.min_bet == null ? "" : money2(m.min_bet) + "–" + money2(m.max_bet));
function unitRow(day, players, sessions, spins, rtp, avgBet) {
  const ci = moneyIn(spins, avgBet), co = moneyOut(ci, rtp), net = ci - co;
  return { Day: day, Players: players, Sessions: sessions, Spins: spins, "Spins/Sess": sessions ? xr(spins / sessions, 1) : 0, "Avg Bet": avgBet,
    "Coin-In": ci, "Coin-Out": co, "Net Win": net, "Hold %": ci ? xr(net / ci, 4) : 0, "Target RTP": rtp, "Actual RTP": ci ? xr(co / ci, 4) : 0, "Win/Unit/Day": net };
}
/* BY PLAYER (the five guest types). Same arithmetic as the engine: sessions / spins are the real simulated ones, money shares are split with
   largest-remainder rounding so the five lines add exactly to the cabinet's (or the day's) own Coin-In and Coin-Out. */
const PLAYER_TYPES = ["Grandma", "Tourist", "Influencer", "High Roller", "Whale"];
function allocate(total, exact) {
  const parts = exact.map((x) => Math.floor(x + 1e-9)), frac = exact.map((x, i) => x - parts[i]);
  let delta = total - parts.reduce((a, b) => a + b, 0);
  let order = exact.map((_, i) => i).sort((a, b) => frac[b] - frac[a] || a - b);
  if (exact.some((x) => x > 0)) order = order.filter((i) => exact[i] > 0);   // leftover dollars only go to shares that exist (as the engine)
  for (let i = 0; delta > 0; i++, delta--) parts[order[i % order.length]]++;
  const back = [...order].reverse();
  for (let i = 0; delta < 0 && parts.some((p) => p > 0); i++) { const k = back[i % back.length]; if (parts[k] > 0) { parts[k]--; delta++; } }
  return parts;
}
function playerRow(label, guests, players, sessions, spins, ci, co, avgBet) {
  const net = ci - co;
  return { Archetype: label, Guests: guests, Players: players, Sessions: sessions, Spins: spins, "Spins/Sess": sessions ? xr(spins / sessions, 1) : 0,
    "Avg Bet": avgBet ?? (spins ? xr(ci / spins, 2) : 0), "Coin-In": ci, "Coin-Out": co, "Net Win": net, "Hold %": ci ? xr(net / ci, 4) : 0 };
}
function playerTotal(rows, avgBet) {
  const T = (k) => rows.reduce((a, r) => a + (r[k] || 0), 0);
  return playerRow("Total", rows.some((r) => r.Guests == null) ? null : T("Guests"), T("Players"), T("Sessions"), T("Spins"), T("Coin-In"), T("Coin-Out"), avgBet);
}
function playerSum(lists) {                          // several five-row lists (any may be null) -> one five-row list + Total, or null
  const ls = lists.filter(Boolean).map((l) => l.slice(0, 5)); if (!ls.length) return null;
  const out = PLAYER_TYPES.map((t, i) => { const p = ls.map((l) => l[i]), T = (k) => p.reduce((a, r) => a + r[k], 0);
    return playerRow(t, p.every((r) => r.Guests != null) ? T("Guests") : null, T("Players"), T("Sessions"), T("Spins"), T("Coin-In"), T("Coin-Out")); });
  return [...out, playerTotal(out)];
}
/* the live day's by-type lines for one cabinet, from the sessions played so far */
function livePlayerRows(by, row, avgBet, rtp) {      // Pass 9: split by each type's real wagers (cents), as the engine
  const spins = PLAYER_TYPES.map((t) => by[t]?.spins || 0), w = PLAYER_TYPES.map((t) => (by[t]?.cents || 0) / 100);
  const ci = allocate(row["Coin-In"], w), co = allocate(row["Coin-Out"], w.map((x) => x * rtp));
  const rows = PLAYER_TYPES.map((t, i) => playerRow(t, null, by[t]?.players.size || 0, by[t]?.sessions || 0, spins[i], ci[i], co[i]));
  return [...rows, playerTotal(rows)];
}
function playerCell(r, k) {                          // no row: counts and money read 0, ratios read a dash
  const z = !r;
  switch (k) {
    case "Guests": return z || r.Guests == null ? U_DASH : r.Guests.toLocaleString("en-US");
    case "Players": case "Sessions": case "Spins": return (z ? 0 : r[k]).toLocaleString("en-US");
    case "Spins/Sess": return z || !r.Sessions ? U_DASH : r["Spins/Sess"].toFixed(1);
    case "Avg Bet": return z || !r.Spins ? U_DASH : money2(r["Avg Bet"]);
    case "Coin-In": case "Coin-Out": case "Net Win": return money(z ? 0 : r[k]);
    case "Hold %": return z || !r["Coin-In"] ? U_DASH : pct(r["Hold %"], 2);
  }
  return "";
}
const PLAYER_COLS = [["Guests", "Guests"], ["Players", "Players"], ["Sessions", "Sessions"], ["Spins", "Spins"], ["Spins/Sess", "Avg Spins / Sess"], ["Avg Bet", "Avg Bet"],
  ["Coin-In", "Coin-In"], ["Coin-Out", "Coin-Out"], ["Net Win", "Net Win"], ["Hold %", "Hold %"]];
function playerTableHtml(rows, cols, id) {            // rows: five types + Total, or null (nothing recorded for that period)
  const line = (t, i) => { const r = rows ? rows[i] : null, tot = i === 5;
    return `<tr class="${tot ? "tot" : ""}" data-type="${t}"><td class="l ptype"><span class="pdot p-${t.replace(/\s+/g, "").toLowerCase()}"></span>${t}</td>${cols.map(([k]) => `<td class="${k === "Net Win" ? "net" : ""}" data-k="${k}">${playerCell(r, k)}</td>`).join("")}</tr>`; };
  return `<table class="um-table bp-table" id="${id}"><thead><tr><th class="l">Player type</th>${cols.map(([, l]) => `<th>${l}</th>`).join("")}</tr></thead>
    <tbody>${[...PLAYER_TYPES, "Total"].map(line).join("")}</tbody></table>`;
}
/* Where the day-in-progress stands at sim tick t. Every sit step of the already-simulated day is a session: its spins accrue
   linearly between t_start and t_end, so at the closing tick the totals are exactly the day's KPI rows. */
function liveStats(run, t) {
  const U = {};
  for (const m of run.machines) U[m.uid] = { spins: 0, sessions: 0, cents: 0, players: new Set(), by: {} };
  for (const s of run.sess) {
    if (t < s.t0 || !U[s.uid]) continue;
    const u = U[s.uid];
    const sp = t >= s.t1 ? s.spins : Math.floor((s.spins * (t - s.t0)) / (s.t1 - s.t0));
    const c = t >= s.t1 ? s.cents : sp * s.betC;
    u.sessions++; u.players.add(s.gid); u.spins += sp; u.cents += c;
    const b = (u.by[s.arch] ||= { players: new Set(), sessions: 0, spins: 0, cents: 0 }); b.players.add(s.gid); b.sessions++; b.spins += sp; b.cents += c;
  }
  const units = {};
  for (const m of run.machines) { const u = U[m.uid], ab = u.spins ? avgC(u.cents, u.spins) / 100 : m.nominal; units[m.uid] = unitRow(run.day, u.players.size, u.sessions, u.spins, m.rtp, ab); units[m.uid].by_player = livePlayerRows(u.by, units[m.uid], ab, m.rtp); }
  // title rows then the Total row, as kpi_report / kpi_total do
  const titles = [...new Set(run.machines.map((m) => m.game))], rows = [];
  for (const game of titles) {
    const ms = run.machines.filter((m) => m.game === game), g = S.cat[game];
    const spins = ms.reduce((a, m) => a + U[m.uid].spins, 0), sessions = ms.reduce((a, m) => a + U[m.uid].sessions, 0);
    const players = new Set(); ms.forEach((m) => U[m.uid].players.forEach((p) => players.add(p)));
    const rtp = spins ? xr(ms.reduce((a, m) => a + U[m.uid].spins * m.rtp, 0) / spins, 4) : xr(ms.reduce((a, m) => a + m.rtp, 0) / ms.length, 4);
    const cents = ms.reduce((a, m) => a + U[m.uid].cents, 0), ab = spins ? avgC(cents, spins) / 100 : g.avg_bet;
    const ci = moneyIn(spins, ab), co = moneyOut(ci, rtp);
    rows.push({ Players: players.size, Sessions: sessions, Spins: spins, "Coin-In": ci, "Coin-Out": co, "Net Win": ci - co });
  }
  const sum = (k) => rows.reduce((a, r) => a + r[k], 0), ci = sum("Coin-In"), net = sum("Net Win");
  return { units, total: { Players: sum("Players"), Sessions: sum("Sessions"), Spins: sum("Spins"), "Coin-In": ci, "Coin-Out": sum("Coin-Out"), "Net Win": net, "Hold %": ci ? xr(net / ci, 4) : 0 } };
}
function paintGains(mode, title, v) {
  $("#gains").className = "gains " + mode;
  $("#gains-title").textContent = title;
  const net = $("#lg-net"); net.textContent = money(v.net); net.classList.toggle("neg", v.net < 0);
  $("#lg-coin").textContent = money(v.coin); $("#lg-spins").textContent = v.spins.toLocaleString("en-US");
  $("#lg-hold").textContent = v.coin > 0 ? pct(v.net / v.coin, 2) : "—";
  $("#lg-active").textContent = v.active;
}
/* Between days: the latest finished day (or zeros before the first day). */
function renderGainsIdle() {
  if (S.running || !S.st) return;
  const l = S.st.last_day;
  if (!l) return paintGains("idle", "NO DAY RUN YET", { net: 0, coin: 0, spins: 0, active: 0 });
  paintGains("idle", `LATEST · DAY ${l.day}`, { net: l.net_win, coin: l.coin_in, spins: l.spins, active: 0 });
}
function updateLive(t, playing) {
  const run = S.run; if (!run) return;
  const ls = liveStats(run, t), T = ls.total;
  run.last = ls; run.t = t;
  if (t >= run.end) S.liveFinal = { day: run.day, ...T };
  paintGains("live", `TODAY · LIVE · DAY ${run.day}`, { net: T["Net Win"], coin: T["Coin-In"], spins: T.Spins, active: playing });
  if (S.unitModal && !$("#modal").hidden) refreshUnit(false);
}

/* --------------------------------------------------------- per-machine KPI Review */
const U_DASH = "—";
function unitCell(r, k) {
  const z = !r;                                     // no row yet: counts and money read 0, ratios read a dash
  switch (k) {
    case "Players": case "Sessions": case "Spins": return (z ? 0 : r[k]).toLocaleString("en-US");
    case "Spins/Sess": return z || !r.Sessions ? U_DASH : r["Spins/Sess"].toFixed(1);
    case "Avg Bet": return z ? U_DASH : money2(r["Avg Bet"]);
    case "Coin-In": case "Coin-Out": case "Win/Unit/Day": return money(z ? 0 : r[k]);
    case "Net Win": return money(z ? 0 : r[k]);
    case "Hold %": return z || !r["Coin-In"] ? U_DASH : pct(r["Hold %"], 2);
    case "RTP": return z || !r["Coin-In"] ? U_DASH : `${pct(r["Actual RTP"], 2)} <span class="dim">vs ${pct(r["Target RTP"], 1)}</span>`;
  }
  return "";
}
const UNIT_ROWS = [["Players", "Players"], ["Sessions", "Sessions"], ["Spins", "Spins"], ["Spins/Sess", "Avg Spins / Sess"], ["Avg Bet", "Avg Bet"], ["Coin-In", "Coin-In"],
  ["Coin-Out", "Coin-Out"], ["Net Win", "Net Win"], ["Hold %", "Hold %"], ["RTP", "Actual RTP vs Target RTP"], ["Win/Unit/Day", "Win / Unit / Day"]];
function sumRows(a, b, rtp, avgBet) {                // lifetime so far + the live day
  const rows = [a, b].filter(Boolean); if (!rows.length) return null;
  const S_ = (k) => rows.reduce((x, r) => x + r[k], 0), ci = S_("Coin-In"), co = S_("Coin-Out"), net = S_("Net Win"), days = rows.reduce((x, r) => x + (r.Days || 1), 0);
  return { Day: null, Days: days, Players: S_("Players"), Sessions: S_("Sessions"), Spins: S_("Spins"), "Spins/Sess": S_("Sessions") ? xr(S_("Spins") / S_("Sessions"), 1) : 0, "Avg Bet": S_("Spins") ? xr(ci / S_("Spins"), 2) : avgBet,
    "Coin-In": ci, "Coin-Out": co, "Net Win": net, "Hold %": ci ? xr(net / ci, 4) : 0, "Target RTP": rtp, "Actual RTP": ci ? xr(co / ci, 4) : 0, "Win/Unit/Day": xr(net / days) };
}
function unitColumns(U) {                            // today / yesterday / lifetime for the mode we are in
  const r = U.review, u = r.unit, run = S.run;
  if (S.running && run) {
    const live = run.last?.units[u.uid] || unitRow(run.day, 0, 0, 0, u.rtp, u.avg_bet);
    const bp = r.by_player, liveBp = live.by_player || livePlayerRows({}, live, u.avg_bet, u.rtp);
    return { live: true, today: live, yesterday: r.yesterday, lifetime: sumRows(r.lifetime, live, u.rtp, u.avg_bet),
      bp: { today: liveBp, yesterday: r.yesterday ? bp.days[r.yesterday.Day] : null, lifetime: playerSum([bp.lifetime, liveBp]) },
      todayLbl: `TODAY · LIVE`, todaySub: `Day ${run.day}`, yLbl: "YESTERDAY", ySub: r.yesterday ? `Day ${r.yesterday.Day}` : "no data",
      history: [...r.history, live] };
  }
  const bp = r.by_player;
  return { live: false, today: r.latest, yesterday: r.previous, lifetime: r.lifetime,
    bp: { today: r.latest ? bp.days[r.latest.Day] : null, yesterday: r.previous ? bp.days[r.previous.Day] : null, lifetime: bp.lifetime },
    todayLbl: "TODAY · LATEST", todaySub: r.latest ? `Day ${r.latest.Day}` : "no data yet", yLbl: "YESTERDAY", ySub: r.previous ? `Day ${r.previous.Day}` : "no data", history: r.history };
}
function unitBodyHtml(U) {
  const c = unitColumns(U), u = U.review.unit;
  const head = `<thead><tr><th class="l"></th><th class="cur" id="um-th-today">${c.todayLbl}<small>${c.todaySub}</small></th><th>${c.yLbl}<small>${c.ySub}</small></th>
    <th>LIFETIME<small>${c.lifetime ? c.lifetime.Days + " day" + (c.lifetime.Days === 1 ? "" : "s") + " on the floor" : "no days yet"}</small></th></tr></thead>`;
  const body = UNIT_ROWS.map(([k, label]) => `<tr><td class="l lbl">${label}</td><td class="${k === "Net Win" ? "net" : ""}" data-k="${k}" data-col="today">${unitCell(c.today, k)}</td>
    <td class="${c.yesterday ? "" : "dim"}" data-k="${k}" data-col="yesterday">${unitCell(c.yesterday, k)}</td><td class="${k === "Net Win" ? "net" : ""}" data-k="${k}" data-col="lifetime">${unitCell(c.lifetime, k)}</td></tr>`).join("");
  const hist = c.history.length ? [...c.history].reverse().map((r, i) => {
    const live = c.live && i === 0;
    return `<tr class="${live ? "live" : ""}" data-day="${r.Day}"><td class="l">${r.Day}${live ? " · live" : ""}</td><td>${unitCell(r, "Players")}</td><td>${unitCell(r, "Sessions")}</td><td>${unitCell(r, "Spins")}</td>
      <td>${unitCell(r, "Coin-In")}</td><td class="net">${unitCell(r, "Net Win")}</td><td>${unitCell(r, "Hold %")}</td><td>${unitCell(r, "RTP")}</td></tr>`;
  }).join("") : `<tr><td class="l dim" colspan="8">No days on the floor yet. Run a day and this fills in.</td></tr>`;
  return `<table class="um-table" id="um-table">${head}<tbody>${body}</tbody></table>
    <div class="um-sec um-sec-bp">BY PLAYER <span class="bp-tabs" id="um-bp-tabs">${[["today", c.live ? "TODAY · LIVE" : "TODAY"], ["yesterday", "YESTERDAY"], ["lifetime", "LIFETIME"]].map(([k, l]) =>
      `<button class="bp-tab${S.unitBp === k ? " on" : ""}" data-bp="${k}">${l}</button>`).join("")}</span></div>
    <div id="um-bp">${playerTableHtml(c.bp[S.unitBp], UNIT_PLAYER_COLS, "um-bp-table")}</div>
    <div class="um-note" id="um-bp-note">${c.bp[S.unitBp] ? "Which guest types played this cabinet. Money lines add up to the cabinet's own Coin-In and Coin-Out above." : "Nothing recorded for this period yet."}</div>
    <div class="um-sec">DAY BY DAY</div>
    <div class="um-hist-wrap" id="um-hist-wrap"><table class="um-hist" id="um-hist"><thead><tr><th class="l">Day</th><th>Players</th><th>Sessions</th><th>Spins</th><th>Coin-In</th><th>Net Win</th><th>Hold %</th><th>Actual RTP</th></tr></thead><tbody>${hist}</tbody></table></div>
    <div class="um-note">Lifetime Players adds each day's players (a guest who comes back counts again). Win / Unit / Day is this one cabinet's net win per day on the floor.</div>`;
}
const UNIT_PLAYER_COLS = PLAYER_COLS.filter(([k]) => !["Guests", "Spins/Sess", "Avg Bet", "Coin-Out"].includes(k));
let unitTick = 0;
function refreshUnit(force) {
  const U = S.unit; if (!U || !S.unitModal) return;
  const now = performance.now(); if (!force && now - unitTick < 220) return; unitTick = now;
  const wrap = $("#um-hist-wrap"), sc = wrap ? wrap.scrollTop : 0;
  $("#um-body").innerHTML = unitBodyHtml(U);
  const w2 = $("#um-hist-wrap"); if (w2) w2.scrollTop = sc;
  $("#um-live").classList.toggle("on", !!(S.running && S.run));
}
async function openUnitReview(uid) {
  closeCtx();
  const run = S.running ? S.run : null;
  let review;
  try { review = (await api(`/api/machine-review?uid=${encodeURIComponent(uid)}${run ? `&through=${run.day - 1}` : ""}`)).review; }
  catch (e) { return toast(e.message, true); }
  const u = review.unit, g = S.cat[u.game], um = S.st.machines.find((x) => x.uid === uid) || null;
  S.unit = { uid, review };
  modal(`<div id="unit-review"><div class="um-head"><img src="${cabImg(g, u.facing, um)}" alt="">
    <div><h1>${esc(u.game)}${u.coord ? `<span class="coord-tag" id="um-coord"> · ${esc(u.coord)}</span>` : ""} <small>· UNIT ${esc(u.uid)}</small></h1>
      <div class="um-facts"><span><b>THEME</b>${esc(u.theme1)}${u.theme2 ? " + " + esc(u.theme2) : ""}</span><span><b>UNIT</b>${esc(u.uid)}</span>
        <span><b>TILE</b>${u.stored ? "in storage" : `${esc(u.coord || "")} (${u.x}, ${u.y})`}</span><span><b>FACING</b>${FACE_NAME[u.facing]}</span><span><b>TARGET RTP</b>${pct(u.rtp, 1)}</span>
        <span>${esc(u.provider)} · ${esc(u.cabinet)}</span></div></div>
    <div class="um-live" id="um-live"><i class="live-dot" style="background:var(--green)"></i>LIVE</div></div>
    <div id="um-body"></div>
    <div class="modal-actions"><button class="btn pri" id="um-close">CLOSE</button></div></div>`);
  S.unitModal = uid; S.unitBp = "today";
  $("#um-close").onclick = closeModal;
  $("#um-body").onclick = (e) => { const b = e.target.closest(".bp-tab"); if (b) { S.unitBp = b.dataset.bp; refreshUnit(true); } };
  refreshUnit(true);
}
function startRun(out) {
  S.running = true; S.lastRun = out; S.placing = null; S.moving = null; closeCtx();
  const mById = Object.fromEntries(S.st.machines.map((m) => [m.uid, m]));
  const slots = assignSlots(out.timeline.guests, mById);
  S.run = { day: out.day, machines: S.st.machines.filter((m) => !m.stored).map((m) => ({ uid: m.uid, game: m.game, rtp: m.rtp, nominal: nominalBet(m) })), end: 0, last: null,
    sess: out.timeline.guests.flatMap((g) => g.steps.filter((s) => s.type === "sit").map((s) => ({ uid: s.uid, gid: g.id, arch: g.arch, t0: s.t_start, t1: s.t_end, spins: s.spins,
      betC: Math.round((s.bet ?? S.cat[mById[s.uid].game].avg_bet) * 100), cents: s.cents ?? s.spins * Math.round((s.bet ?? S.cat[mById[s.uid].game].avg_bet) * 100) }))) };
  S.liveFinal = null;
  S.walk = walkGrid();                               // Pass 9: aisles for this day (cabinets don't move mid-day)
  S.busy = new Set(); S.busyKey = "";
  for (const g of out.timeline.guests) g.wants0 = g.wants;
  allocCash(out.timeline.guests);
  const guests = out.timeline.guests.map((g) => ({ g, it: itinerary(g, mById, slots), el: null, bub: null, hover: false, wasFull: false }));
  const end = Math.max(TICKS, ...guests.map((x) => x.it[x.it.length - 1].t)) + 1;
  S.run.end = end;
  let tick = 0, lastTs = null, raf = null;
  S.tool = "play"; S.czSel = null; S.placing = null; S.moving = null;
  S.statsOpen = true;                                // Floor stats opens on the left while the day runs (still toggleable)
  syncChrome(); fitFloor();
  $("#hud-day").textContent = "DAY " + out.day;
  const GL = $("#guests"), BL = $("#bubbles"); GL.innerHTML = ""; BL.innerHTML = "";
  const frame = (ts) => {
    if (lastTs !== null) tick += ((ts - lastTs) / 1000) * SPEED_TPS * S.speed;
    lastTs = ts;
    if (S.finishNow) tick = end;
    drawRun(guests, Math.min(tick, end), GL, BL, mById);
    if (tick >= end) { finishRun(out); return; }
    raf = requestAnimationFrame(frame);
  };
  S.finishNow = false;
  raf = requestAnimationFrame(frame);
}
/* Thought-bubble contents: the want chips plus one status cue (… browsing, $ at the cashier, ? checking a cabinet, ▶ n/3 playing,
   ★ big win, ✗ walking out, ✓ done). cue = [class, text, title]. */
function bubbleContent(x, mode, sit, p, mById) {
  const g = x.g;
  let html, cue;
  if (mode === "out") { html = wantChips(g, null, "out"); cue = ["out", "✗", "Walking out: " + (g.reason || "no match")]; }
  else if (mode === "bye") { html = wantChips(g, null); cue = ["bye", "✓", "Played " + (g.sessions.length > 1 ? g.sessions.length + " sessions" : "a session")]; }
  else if (mode.startsWith("cash:")) { html = wantChips(g, null); cue = ["cash", "$", mode === "cash:out" ? "Cashing out" : "Buying chips"]; }
  else if (mode.startsWith("sit:")) {
    const m = mById[sit.uid], hit = wantMatch(g, m), n = [hit.theme, hit.reels, hit.vol].filter(Boolean).length;
    html = wantChips(g, m);
    cue = sit.bigwin ? ["win", "★", "Big win on " + unitName(m.game, m)] : g.post && g.arch === "Influencer" ? ["post", "♥", "Posting about " + g.post.theme] : ["play", "▶" + n, "Playing " + unitName(m.game, m) + " · " + n + "/3 match"];
  } else if (mode.startsWith("chk:")) { html = wantChips(g, mById[p.seg.at]); cue = ["chk", "?", "Checking " + unitName(mById[p.seg.at].game, mById[p.seg.at])]; }
  else { html = wantChips(g, null); cue = ["think", "…", "Looking for a machine"]; }
  return { html, cue };
}
const bubblePriority = (x) => {
  if (x.hover) return 99;
  const m = x.mode || "";
  const base = m === "walk" || m.startsWith("chk:") ? 3 : m === "out" ? 2 : m.startsWith("sit:") ? (x.hot ? 2.5 : 1) : 0.5;
  return base + (x.wasFull ? 0.4 : 0);
};
/* Keep every visible full bubble readable: top few by priority get a full bubble, lifted into free lanes so none overlap;
   everyone else (mostly seated guests) is a small pill until hovered. */
function layoutBubbles(cands) {
  const order = [...cands].sort((a, b) => bubblePriority(b.x) - bubblePriority(a.x) || b.s.y - a.s.y);
  const full = new Set(order.slice(0, MAX_FULL).map((c) => c.x));
  const placed = $$("#sprites .tq-prog-sign").map((e) => {
    const l = parseFloat(e.style.left), t = parseFloat(e.style.top);
    return { l, t, r: l + parseFloat(e.style.width), b: t + parseFloat(e.style.height) };
  });
  const R = (c, w, h, lift) => ({ l: c.s.x - w / 2, r: c.s.x + w / 2, t: c.s.y - c.x.hd - lift - h, b: c.s.y - c.x.hd - lift });
  const hit = (a, b) => !(a.r + 3 <= b.l || b.r + 3 <= a.l || a.b + 2 <= b.t || b.b + 2 <= a.t);
  const freeLane = (c, w, h) => LANES.findIndex((l) => !placed.some((r) => hit(R(c, w, h, l), r)));
  // CTY-O: place in priority order, so a demoted pill is checked against the full bubbles already placed;
  // a hovered guest takes the first free lane instead of always lane 0; pills that would overlap move up a lane too.
  for (const c of order) {
    if (full.has(c.x)) {
      const lane = freeLane(c, c.x.fw, c.x.fh);
      if (lane >= 0) { c.full = true; c.lift = LANES[lane]; placed.push(R(c, c.x.fw, c.x.fh, c.lift)); continue; }
    }
    c.full = false;
    const lane = freeLane(c, c.x.mw, c.x.mh);
    if (lane < 0) {   // CTY-O: no free lane for the pill either: keep lane 0 only if it is clear, otherwise hide the pill
      c.hidden = placed.some((r) => hit(R(c, c.x.mw, c.x.mh, 0), r));
      c.lift = 0; if (!c.hidden) placed.push(R(c, c.x.mw, c.x.mh, 0)); continue;
    }
    c.lift = LANES[lane]; placed.push(R(c, c.x.mw, c.x.mh, c.lift));
  }
}
const WALK_OFFSETS = (() => {
  const out = [];
  for (const r of [.3, .55, .8, 1.1, 1.45, 1.8, 2.2, 2.7, 3.3, 4, 5, 6.5, 8, 10, 12]) {
    const n = r < 1 ? 8 : 12;
    for (let i = 0; i < n; i++) {
      const a = i * Math.PI * 2 / n;
      out.push({ u: Math.cos(a) * r, v: Math.sin(a) * r, d: r });
    }
  }
  return out;
})();
function walkerSeparation(ax, ay, p) {
  const K = Math.max(tqScale(), .82);
  const dx = (ax - p.s.x) / (43 * K);
  const dy = (ay - (p.s.y + (p.seated ? 14 * K : 0))) / (70 * K);
  return Math.hypot(dx, dy);
}
function spaceWalkers(cands) {
  if (!S.walk) return;
  const f = S.st.floor, placed = cands.filter((c) => c.seated);
  const walkers = cands.filter((c) => !c.seated).sort((a, b) => a.x.g.t_arrive - b.x.g.t_arrive || a.x.g.id - b.x.g.id);
  const machines = S.st.machines.filter((m) => !m.stored);
  const valid = (u, v) => {
    if (!walkerTile(u, v)) return false;
    if (v >= f.rows) return Math.floor(u) === f.entrance.x && Math.floor(v) === f.entrance.y && v <= f.rows + .45;
    return u >= .3 && u <= f.cols - .3 && v >= .35 && v <= f.rows - .08;
  };
  for (const c of walkers) {
    const x = c.x, ou = +x.el.dataset.u, ov = +x.el.dataset.v;
    let best = null;
    const prev = x.spaceOffset || { u: 0, v: 0 };
    const score = (o) => {
      const u = ou + o.u, v = ov + o.v;
      if (!valid(u, v)) return null;
      const s = scr(u, v);
      let penalty = 0;
      for (const p of placed) {
        const sep = walkerSeparation(s.x, s.y, p);
        if (sep < 1) penalty += (1 - sep) * 10 + 1;
      }
      let cabinetPenalty = 0;
      for (const m of machines) {
        if (Math.abs(u - (m.x + .5)) < .48 && v < m.y + .8 && v > m.y - .55) { cabinetPenalty = .45; break; }
      }
      const change = Math.hypot(o.u - prev.u, o.v - prev.v);
      return { u, v, o, penalty, cost: penalty * 10 + o.d + cabinetPenalty + change * .35 };
    };
    best = score({ u: 0, v: 0, d: 0 });
    if (!best || best.cost > 0) {
      if (prev.u || prev.v) {
        const t = score({ u: prev.u, v: prev.v, d: Math.hypot(prev.u, prev.v) });
        if (t && (!best || t.cost < best.cost)) best = t;
      }
      if (!best || best.penalty > 0) {
        for (const o of WALK_OFFSETS) {
          if (best && best.penalty === 0 && o.d > best.cost) break;
          const t = score(o);
          if (t && (!best || t.cost < best.cost)) best = t;
        }
      }
    }
    if (!best) {
      const p = nearestAisle({ u: ou, v: ov });
      best = { u: p.u, v: p.v, o: { u: p.u - ou, v: p.v - ov } };
    }
    x.spaceOffset = { u: best.o.u, v: best.o.v };
    c.s = scr(best.u, best.v);
    x.el.style.left = Math.round(c.s.x - x.gb.dx) + "px";
    x.el.style.top = Math.round(c.s.y - x.gb.foot) + "px";
    x.el.dataset.u = best.u.toFixed(3);
    x.el.dataset.v = best.v.toFixed(3);
    x.el.style.zIndex = String(tqDepth(best.v));
    placed.push(c);
  }
}

function drawRun(guests, t, GL, BL, mById) {
  let inside = 0, playing = 0, walked = 0;
  const busy = new Set(), cands = [];
  for (const x of guests) {
    const p = guestAt(x.it, t);
    if (x.g.outcome === "walkout" && t > x.g.t_leave) walked++;
    if (!p) { if (x.el) { x.el.remove(); x.bub.remove(); x.el = x.bub = null; } continue; }
    inside++;
    const sit = p.seg.sit && !p.moving ? p.seg.sit : null;
    if (sit) { playing++; busy.add(sit.uid); }
    if (!x.el) {
      x.el = document.createElement("div"); x.el.className = "guest tq-patron"; x.el.dataset.arch = x.g.arch; x.el.dataset.gid = x.g.id;
      x.el.innerHTML = '<div class="gframe tq-gframe"><img class="tq-patron-img" src="' + window.CT_ASSETS.patronSrc(window.CT_ASSETS.patronLook(x.g), !!sit, "down", 1) + '" alt=""></div>';
      x.sheetImg = x.el.querySelector("img"); x.heading = null; x.col = null; x.pose = null;
      setGuestFrame(x, "sw", 1, !!sit);
      x.el.addEventListener("click", (e) => { const pt = pointerTile(e); if (pt) clickTile(pt.x, pt.y); });
      x.el.addEventListener("mouseenter", () => (x.hover = true));
      x.el.addEventListener("mouseleave", () => (x.hover = false));
      GL.appendChild(x.el);
      x.bub = document.createElement("div"); x.bub.className = "bub"; x.bub.dataset.gid = x.g.id; x.bub.dataset.arch = x.g.arch;
      x.bub.title = x.g.arch + (x.g.returning ? " · back again" : "");
      x.bub.innerHTML = `<div class="full-c think"><div class="chips"></div><span class="cue"></span><i class="tail t1"></i><i class="tail t2"></i></div><div class="min-c think"></div>`;
      BL.appendChild(x.bub); x.mode = null;
    }
    x.el.classList.toggle("walking", p.moving);
    const cash = !p.moving && p.seg.cash ? p.seg.cash : null;
    const seatM = sit ? mById[sit.uid] : null;
    if (p.moving) {
      const k = Math.floor((t * WALK.fps) / SPEED_TPS) % WALK.cycle.length;
      setGuestFrame(x, headingOf(p.seg.u - p.from.u, p.seg.v - p.from.v), WALK.cycle[k], false);
    } else setGuestFrame(x, "sw", 1, !!seatM);
    let s = scr(p.u, p.v);
    if (seatM) {
      // Align seated patron anchor (64, 132) with cabinet seat anchor (80, 264), at 1x.
      const cab = scr(seatM.x + 0.5, seatM.y + 0.8);
      const unit = 94 * tqScale() / 160;
      const anchor = window.CT_ASSETS.anchors.cabinet_seat;
      s = { x: cab.x + (anchor[0] - 80) * unit, y: cab.y + (anchor[1] - 250) * unit };
    }
    const gl = (seatM ? s.x - x.gb.dx : Math.round(s.x - x.gb.dx)) + "px";
    const gt = (seatM ? s.y - x.gb.foot : Math.round(s.y - x.gb.foot)) + "px";
    if (x.el.style.left !== gl) x.el.style.left = gl;
    if (x.el.style.top !== gt) x.el.style.top = gt;
    x.el.dataset.u = p.u.toFixed(3); x.el.dataset.v = p.v.toFixed(3);
    x.el.dataset.seat = seatM ? seatM.uid : "";
if (seatM) {
      const K = tqScale(), sh = 39 * Math.max(K, .86) * 146 / 136;
      const stoolZ = Math.max(tqDepth(seatM.y + .8) + 1, tqDepth(seatM.y + .8 + (sh - 8 * K) / TILE_H));
      const feetV = (s.y + (320 * 94 * K / 320) - x.gb.foot - OY) / TILE_H;
      x.el.style.zIndex = String(Math.max(stoolZ + 1, tqDepth(feetV)));
    } else x.el.style.zIndex = String(tqDepth(p.v));
    x.el.dataset.at = cash ? "cashier" : !p.moving && p.seg.at ? p.seg.at : "";
    const leaving = p.seg.leaving || p.from.leaving;
    const wi = p.seg.w ?? p.from.w ?? 0;              // Pass 9: which round of interests the guest is on (they re-roll after each machine)
    const mode = (cash ? "cash:" + cash : leaving ? (x.g.outcome === "walkout" ? "out" : "bye") : sit ? "sit:" + sit.uid : p.seg.check && !p.moving ? "chk:" + p.seg.at : "walk") + (wi ? "|" + wi : "");
    if (mode !== x.mode) {
      x.mode = mode;
      x.g.wants = (x.g.wants_log && x.g.wants_log[wi]) || x.g.wants0 || x.g.wants;
      x.hot = !!(sit && (sit.bigwin || (x.g.post && x.g.arch === "Influencer")));
      const { html, cue } = bubbleContent(x, mode, sit, p, mById);
      $(".chips", x.bub).innerHTML = html;
      const ce = $(".full-c .cue", x.bub); ce.className = "cue cue-" + cue[0]; ce.textContent = cue[1]; ce.title = cue[2];
      x.bub.dataset.mode = mode.split(/[:|]/)[0]; x.bub.dataset.cue = cue[0];
      $(".min-c", x.bub).innerHTML = iconChip("theme", x.g.wants.theme) + `<span class="cue cue-${cue[0]}">${esc(cue[1])}</span>`;
      // Three-Quarter Look: large icon mood bubble driven by live simulation state
      let mood = "happy";
      if (sit && (sit.bigwin || (x.g.post && x.g.arch === "Influencer"))) mood = "jackpot";
      else if (x.g.outcome === "walkout" || (p.seg.check && !sit) || (leaving && (x.g.leave === "no_more_fit" || x.g.leave === "tired" || x.g.leave === "broke"))) mood = "bored";
      else if ((sit && (sit.spins >= 18 || x.g.arch === "High Roller" || x.g.arch === "Whale") && (x.g.id % 2 === 0)) || cash === "buy") mood = "drink";
      else mood = "happy";
      x.bub.classList.add("tq-mood-bub");
      x.bub.dataset.mood = mood;
      let mImg = $("img.mood-ico", x.bub);
      if (!mImg) { mImg = document.createElement("img"); mImg.className = "mood-ico"; x.bub.appendChild(mImg); }
      const mSrc = window.CT_ASSETS?.bubbles?.[mood] || window.CT_ASSETS?.bubbles?.happy;
      if (mSrc && mImg.src !== mSrc) mImg.src = mSrc;
      x.fw = 32; x.fh = 36; x.mw = 32; x.mh = 36;
    }
    cands.push({ x, s, seated: !!seatM, depth: Math.round((p.v + 0.5) * 100) + 40 });
  }
  spaceWalkers(cands);
  for (const c of cands) c.hidden = false;
  layoutBubbles(cands);
  for (const c of cands) {
    const b = c.x.bub;
    const bl = Math.round(c.s.x) + "px", bt = Math.round(c.s.y - c.x.hd - 8) + "px";
    if (b.style.left !== bl) b.style.left = bl;
    if (b.style.top !== bt) b.style.top = bt;
    b.style.zIndex = c.depth + (c.full ? 5000 : 0);
    b.style.setProperty("--lift", (c.lift || 0) + "px");
    b.classList.toggle("is-full", c.full); b.classList.toggle("is-min", !c.full && !c.hidden); b.style.visibility = c.hidden ? "hidden" : "";
    c.x.wasFull = c.full;
  }
  const bk = [...busy].sort().join(",");             // Pass 9: touch the cabinets only when who is playing changes
  if (bk !== S.busyKey) {
    S.busyKey = bk; S.busy = busy;
    $$("#sprites .cab").forEach((c) => {
      const play = busy.has(c.dataset.uid);
      c.classList.toggle("playing", play);
      const m = S.st.machines.find((x) => x.uid === c.dataset.uid);
      const img = $("img.art", c);
      if (m && img && window.CT_ASSETS) img.src = window.CT_ASSETS.cabinetSrc(m.game, m, play || c.classList.contains("sel"));
    });
    for (const b of (S.st.banks || [])) {
      if (b.shape === "prog4") {
        const sign = $('.tq-prog-sign[data-bank="' + b.id + '"]');
        if (sign) sign.classList.toggle("tq-lit", b.uids.some((u) => busy.has(u)));
      }
    }
  }
  // Tick progressive jackpot counters gently during a live day
  for (const b of (S.st.banks || [])) {
    if (b.shape === "prog4") {
      const tv = $("#ticker-" + b.id);
      if (tv) {
        const liveVal = Math.round((b.jackpot_pool || 1000) + t * 1.35 + (b.uids.filter((u) => busy.has(u)).length * 4));
        tv.textContent = "JACKPOT $" + liveVal.toLocaleString("en-US");
      }
    }
  }
  const mins = Math.min(t, TICKS), h = 10 + Math.floor(mins / 60), mm = String(Math.floor(mins % 60)).padStart(2, "0");
  $("#hud-time").textContent = `${((h - 1) % 12) + 1}:${mm} ${h >= 12 ? "PM" : "AM"}`;
  $("#hud-in").textContent = inside; $("#hud-play").textContent = playing; $("#hud-walk").textContent = walked;
  updateLive(t, playing);
}
function finishRun(out) {
  S.running = false; S.run = null; S.walk = null; S.busy = null; S.busyKey = "";
  $("#guests").innerHTML = ""; $("#bubbles").innerHTML = "";
  syncChrome();
  S.lastGuests = out.report.guests.arrived;
  setState(out.state);
  showEndOfDay(out);
}
function showEndOfDay(out) {
  const r = out.report, p = r.pnl, gs = r.guests;
  const reasons = Object.entries(gs.walk_reasons).map(([k, v]) => `${esc(k)} ${v}`).join(" · ");
  const posts = r.posts.length ? `<p class="hint">Influencer posts today: ${r.posts.map((x) => `<span class="chip post">${esc(x.theme)}</span> on ${esc(x.game)}`).join(", ")} — that theme pulls harder for the next 2 days.</p>` : "";
  modal(`<div id="eod"><h1>DAY ${r.day} CLOSED</h1><p class="muted">${esc(S.st.name)} · doors shut at 8:00 PM</p>
    <div class="eod-grid">
      <div class="stile"><h4>Net win</h4><div class="big">${money(p.net_win)}</div><small>Coin-In ${money(r.total["Coin-In"])}</small></div>
      <div class="stile"><h4>Upkeep</h4><div class="big neg">-${money(p.upkeep).replace("$", "$")}</div><small>${r.total.Units} cabinets</small></div>
      <div class="stile"><h4>Day profit</h4><div class="big ${p.operating_profit < 0 ? "neg" : "pos"}">${money(p.operating_profit)}</div><small>net win − upkeep</small></div>
      <div class="stile"><h4>Bankroll</h4><div class="big">${money(p.bankroll_end)}</div><small>was ${money(p.bankroll_start)}</small></div>
    </div>
    <p>Guests: <b>${gs.arrived}</b> arrived${gs.returning ? ` (${gs.returning} regulars back)` : ""}, <b>${gs.played}</b> played, <b>${gs.walked}</b> walked out${reasons ? ` <span class="muted">(${reasons})</span>` : ""}.${gs.leave_reasons && Object.keys(gs.leave_reasons).length ? ` <span class="muted" id="eod-leave">Players left: ${leaveText(gs.leave_reasons)}.</span>` : ""}</p>
    ${posts}
    ${out.newsletter ? `<div class="trend-card" id="eod-news"><b class="oswald" style="font-size:18px">THE FLOOR REPORT · Issue #${out.newsletter.issue} is out</b><br><span class="muted">Rival standings, your hottest games and the next trend.</span></div>` : ""}
    <div class="modal-actions">${out.newsletter ? `<button class="btn pri" id="eod-read">READ NEWSLETTER</button>` : ""}<button class="btn ${out.newsletter ? "sec" : "pri"}" id="eod-kpi">KPI REVIEW</button><button class="btn sec" id="eod-floor">BACK TO FLOOR</button></div></div>`);
  $("#eod-kpi").onclick = () => { closeModal(); openKpi(r.day); };
  $("#eod-floor").onclick = closeModal;
  const rd = $("#eod-read"); if (rd) rd.onclick = () => openNewsletter(out.newsletter.day);
}
function modal(html) { S.unitModal = null; settleConfirm(false); $("#modal-card").innerHTML = html; $("#modal").hidden = false; }
function closeModal() { $("#modal").hidden = true; S.unitModal = null; settleConfirm(false); }
/* In-app confirmation (navy/amber, never window.confirm). Resolves true on the confirm button, false on cancel/Esc/backdrop. */
let confirmResolve = null;
function settleConfirm(v) { if (confirmResolve) { const r = confirmResolve; confirmResolve = null; r(v); } }
function confirmDialog({ title, body, ok = "CONFIRM", cancel = "CANCEL", id = "confirm" }) {
  return new Promise((resolve) => {
    modal(`<div id="${id}-modal" class="confirm"><h1>${esc(title)}</h1><div class="confirm-body">${body}</div>
      <div class="modal-actions"><button class="btn sec" id="confirm-cancel">${esc(cancel)}</button><button class="btn pri" id="confirm-ok">${esc(ok)}</button></div></div>`);
    confirmResolve = resolve;
    $("#confirm-ok").onclick = () => { const r = confirmResolve; confirmResolve = null; $("#modal").hidden = true; r(true); };
    $("#confirm-cancel").onclick = () => closeModal();
    $("#confirm-cancel").focus();
  });
}
const sellBank = async (id) => {
  const b = (S.st.banks || []).find((x) => x.id === id); if (!b) return null;
  const refund = S.cat[b.game].buy_cost * b.uids.length / 2;
  const yes = await confirmDialog({ title: "SELL " + b.game.toUpperCase() + "?", body: "<p>Sell the whole bank (" + b.uids.length + " seats) for <b>" + money(refund) + "</b>, half of what you paid. This can't be undone.</p>", ok: "SELL FOR " + money(refund), id: "sell" });
  if (!yes) return null;
  const j = await act("/api/sell-bank", { bank_id: b.id });
  if (j) toast("Sold bank for " + money(j.result.refund));
  return j;
};
const sellMachine = async (uid) => {
  const m = S.st.machines.find((x) => x.uid === uid); if (!m) return null;
  const refund = S.cat[m.game].buy_cost / 2;
  const yes = await confirmDialog({ title: `SELL ${m.game.toUpperCase()}?`, body: `<p>${esc(m.game)} (${m.uid}) goes back to ${esc(S.cat[m.game].provider)} for <b>${money(refund)}</b>, half of what you paid. This can't be undone.</p>`, ok: `SELL FOR ${money(refund)}`, id: "sell" });
  if (!yes) return null;
  const j = await act("/api/sell", { uid });
  if (j) toast(`Sold for ${money(j.result.refund)}`);
  return j;
};
const discardOk = async (what) => !S.st || !S.st.unsaved || confirmDialog({ title: "UNSAVED PROGRESS", body: `<p><b>${esc(S.st.name)}</b> has changes since its last save (Day ${S.st.day}, ${money(S.st.bankroll)}). ${what} will discard them.</p><p class="hint">Cancel, then press SAVE in the top bar to keep them.</p>`, ok: "DISCARD AND CONTINUE", id: "discard" });

/* Save: the server answers 409 when a different casino's save already uses this name. */
async function saveGame(body = {}) {
  try {
    // Ask first (a plain 200 reply) so a name clash never has to surface as a failed request.
    if (body.overwrite !== true) {
      const q = body.name ? `?name=${encodeURIComponent(body.name)}` : "";
      const c = await api(`/api/save-check${q}`);
      if (c.exists) return collisionDialog(body, c.exists, c.current);
    }
    const j = await api("/api/save", body); setState(j.state); toast(`Saved ✓ ${j.saved} · ${j.saved_at || ""}`);
    const stp = $("#save-stamp"); stp.textContent = "✓ " + (j.saved_at || "").slice(0, 5); stp.title = "Saved " + j.saved + " at " + j.saved_at;
    $("#btn-save").classList.add("saved"); clearTimeout(S.saveFlash); S.saveFlash = setTimeout(() => $("#btn-save").classList.remove("saved"), 1600);
    return true;
  } catch (e) {
    if (e.status === 409) return collisionDialog(body, e.data.exists, e.data.current);   // server-side backstop
    toast(e.message, true); return false;
  }
}
function collisionDialog(body, ex, cur) {
  return new Promise((resolve) => {
    modal(`<div id="save-collision" class="confirm"><h1>SAVE ALREADY EXISTS</h1>
      <div class="confirm-body"><p><b>${esc(ex.path)}</b> already holds <b>${esc(ex.name)}</b> (Day ${ex.day}, ${money(ex.bankroll)}). Saving <b>${esc(cur.name)}</b> (Day ${cur.day}, ${money(cur.bankroll)}) over it would replace that file.</p>
      <label class="collide-name">Or save under a different name<input id="collide-name" type="text" maxlength="40" value="${esc(cur.name)} 2"></label></div>
      <div class="modal-actions"><button class="btn sec" id="collide-cancel">CANCEL</button><button class="btn sec" id="collide-rename">SAVE UNDER NEW NAME</button><button class="btn pri" id="collide-overwrite">OVERWRITE</button></div></div>`);
    confirmResolve = () => resolve(false);
    const go = async (b) => { confirmResolve = null; $("#modal").hidden = true; resolve(await saveGame(b)); };
    $("#collide-cancel").onclick = () => closeModal();
    $("#collide-rename").onclick = () => go({ name: $("#collide-name").value });
    $("#collide-overwrite").onclick = () => go({ ...(body.name ? { name: body.name } : {}), overwrite: true });
  });
}

/* ------------------------------------------------------- right-click menu */
function closeCtx() { const c = $("#ctx"); if (c) c.hidden = true; }
function openCtx(ev, title, items) {
  const c = $("#ctx");
  c.innerHTML = `<div class="ctx-title">${esc(title)}</div>` + items.map((it, i) => it.sep ? `<div class="ctx-sep"></div>` :
    `<button class="ctx-item" data-i="${i}" ${it.disabled ? "disabled" : ""}><span>${esc(it.label)}</span>${it.hint ? `<small>${esc(it.hint)}</small>` : ""}</button>`).join("");
  c.hidden = false;
  const w = c.offsetWidth, h = c.offsetHeight;
  c.style.left = Math.max(4, Math.min(ev.clientX, window.innerWidth - w - 4)) + "px";
  c.style.top = Math.max(4, Math.min(ev.clientY, window.innerHeight - h - 4)) + "px";
  $$(".ctx-item", c).forEach((b) => b.onclick = () => { const it = items[+b.dataset.i]; closeCtx(); it.run(); });
}
function floorContext(ev) {
  ev.preventDefault();
  closeCtx();
  const t = ev.target.closest(".tile");
  if (!S.st) return;
  const cabinet = ev.target.closest(".cab.tq-cab");
  const cm = cabinet && S.st.machines.find((x) => x.uid === cabinet.dataset.uid);
  const decoration = ev.target.closest(".decor[data-kind]");
  const bankSpot = ev.target.closest(".bank-spot[data-spot]");
  const bp = bankSpot && (S.st.floor.bank_spots || []).find((x) => x.id === bankSpot.dataset.spot);
  const pt = cm ? { x: cm.x, y: cm.y } : decoration ? (() => {
    const d = S.st.floor.blocked.find((b) => coordAt(b.x, b.y) === decoration.dataset.coord);
    return d ? { x: d.x, y: d.y } : pointerTile(ev);
  })() : bp ? { x: bp.x, y: bp.y } : t ? { x: +t.dataset.x, y: +t.dataset.y } : pointerTile(ev);   // a guest standing over the tile still resolves to the tile
  if (!pt) return;
  const x = pt.x, y = pt.y, m = machineAt(x, y), dec = blockedAt(x, y);
  if (S.running) { if (m) openCtx(ev, `${unitName(m.game, m)} · ${m.uid}`, [{ label: "KPI Review", hint: "live", run: () => openUnitReview(m.uid) }]); return; }
  const bank = bankOfMachine(m);
  if (bank) {
    openCtx(ev, m.game + " · " + bank.uids.length + " seats", [
      { label: "Inspect", run: () => enterCustomize(m.uid, "machine") },
      { label: "KPI Review", run: () => openUnitReview(m.uid) },
      { label: "Move", run: () => { enterCustomize(m.uid, "machine"); startMove(m); } },
      { label: "Store", run: async () => { const j = await act("/api/store-bank", { bank_id: bank.id }); if (j) toast("Stored bank off the floor"); } },
      { sep: true },
      { label: "Sell", hint: money(S.cat[m.game].buy_cost * bank.uids.length / 2), run: () => sellBank(bank.id) },
    ]);
    return;
  }
  const spot = (S.st.floor.bank_spots || []).find((sp) => x >= sp.x && x < sp.x + sp.w && y >= sp.y && y < sp.y + sp.h);
  if (!m && spot) {
    if (spot.locked) openCtx(ev, spot.name, [{ label: "Locked until Floor Tier " + spot.unlock_tier, disabled: true, run() {} }]);
    else if (!spot.bank_id) openCtx(ev, "Buy & Place here", S.st.catalog.filter((g) => g.unlocked).map((g) => {
      const shape = spot.shapes.includes(S.bankShape) ? S.bankShape : spot.default_shape;
      const cost = g.buy_cost * S.st.floor.bank_shapes[shape].seats;
      return { label: g.game, hint: money(cost), disabled: S.st.bankroll < cost, run: async () => {
        const j = await act("/api/buy-bank", { game: g.game, spot_id: spot.id, shape });
        if (j) toast("Placed " + g.game + " on " + spot.name);
      } };
    }));
    if (spot.locked || !spot.bank_id) return;
  }
  if (m) {
    openCtx(ev, `${m.game} · ${m.uid}`, [
      { label: "Inspect", run: () => { S.placing = null; S.moving = null; enterCustomize(m.uid); } },
      { label: "KPI Review", run: () => { enterCustomize(m.uid); openUnitReview(m.uid); } },
      { label: "Move", run: () => { S.selected = m.uid; S.tool = "inspect"; startMove(m); } },
      { label: "Rotate", hint: `R · ${FACE_NAME[facingOf(m)]}`, run: () => rotateSelected(m.uid) },
      { label: "Store", run: async () => { const j = await act("/api/store", { uid: m.uid }); if (j) { S.selected = null; S.tool = "storage"; renderAll(); toast(`${m.game} moved to storage`); } } },
      { sep: true },
      { label: "Sell", hint: money(S.cat[m.game].buy_cost / 2), run: async () => { if (await sellMachine(m.uid)) { S.selected = null; S.tool = "machines"; renderAll(); } } },
    ]);
  } else if (dec) {
    openCtx(ev, "Decor", [{ label: "Blocked by decor", disabled: true, run() {} }]);
  } else {
    openCtx(ev, "Buy & Place here", S.st.catalog.filter((g) => g.unlocked).map((g) => ({
      label: g.game, hint: money(g.buy_cost), disabled: S.st.bankroll < g.buy_cost,
      run: async () => { const j = await act("/api/buy", { game: g.game, x, y, facing: S.pFacing }); if (j) { toast(`Bought ${g.game} for ${money(g.buy_cost)}`); renderAll(); } },
    })));
  }
}

/* CTY-P: the ROM's right-click menu on storage items, save rows and KPI rows (the floor keeps floorContext).
   Text fields are never touched, so they keep their own menu with spelling. */
const TEXT_FIELD = "input:not([type=button]):not([type=submit]):not([type=checkbox]):not([type=radio]):not([type=range]):not([type=color]):not([type=file]), textarea, [contenteditable]:not([contenteditable=false])";
function listContext(ev) {
  if (ev.target.closest(TEXT_FIELD)) return;
  if (ev.target.closest("#floor-wrap")) return;
  const store = ev.target.closest(".store-item[data-uid]");
  const save = ev.target.closest(".save-row");
  const row = ev.target.closest("#kpi-table tbody tr[data-game]");
  if (!store && !save && !row) return;
  ev.preventDefault();
  closeCtx();
  if (store) {
    const m = S.st && S.st.machines.find((x) => x.uid === store.dataset.uid && x.stored); if (!m) return;
    const g = S.cat[m.game];
    openCtx(ev, `${m.game} · ${m.uid}`, [
      { label: "Place", hint: "back on the floor", run: () => { S.placing = { uid: m.uid, game: m.game }; S.pFacing = facingOf(m); renderAll(); } },
      { label: "Sell", hint: money(g.buy_cost / 2), run: () => sellMachine(m.uid) },
    ]);
  } else if (save) {
    const load = save.querySelector(".load"), resume = save.querySelector("#btn-resume");
    const name = (save.querySelector("b") || save).childNodes[0].textContent.trim();
    if (load) openCtx(ev, name, [{ label: "Load", hint: `saves/${save.dataset.slug}.yaml`, run: () => load.click() }]);
    else if (resume) openCtx(ev, name, [{ label: "Resume", hint: "open now", run: () => resume.click() }]);
  } else {
    const game = row.dataset.game, uid = row.dataset.uid, items = [];
    if (uid && !row.classList.contains("gone")) items.push({ label: "KPI Review", hint: row.dataset.coord || "", run: () => openUnitReview(uid) });
    if (row.classList.contains("multi")) items.push({ label: S.kpiOpen.has(game) ? "Hide each cabinet" : "Show each cabinet", run: () => { S.kpiOpen.has(game) ? S.kpiOpen.delete(game) : S.kpiOpen.add(game); renderKpi(); } });
    if (!items.length) items.push({ label: "No per-machine review", disabled: true, run() {} });
    openCtx(ev, game, items);
  }
}

/* ------------------------------------------------------------- KPI review */
function sparkSVG(spark, verdict) {
  const pts = spark.filter((s) => s.net !== null);
  if (pts.length < 2) return `<img class="spark" src="${P("ui_sparkline-new.png")}" alt="new" style="width:64px;height:24px;vertical-align:middle">`;
  const vals = pts.map((p) => p.net), lo = Math.min(...vals), hi = Math.max(...vals), span = hi - lo || 1;
  const up = vals.at(-1) >= vals[0];
  const col = up ? "#2bb3a3" : "#e85454";
  const xy = vals.map((v, i) => `${(i / (vals.length - 1)) * 60 + 2},${20 - ((v - lo) / span) * 16}`);
  return `<svg class="spark" width="64" height="24" viewBox="0 0 64 24" style="vertical-align:middle"><polyline points="${xy.join(" ")}" fill="none" stroke="${col}" stroke-width="2" stroke-linejoin="round"/><circle cx="${xy.at(-1).split(",")[0]}" cy="${xy.at(-1).split(",")[1]}" r="2.6" fill="${col}"/></svg>`;
}
const fmtCell = {
  "Units": (v) => v, "Players": (v) => v.toLocaleString(), "Sessions": (v) => v.toLocaleString(), "Spins": (v) => v.toLocaleString(),
  "Spins/Sess": (v) => Number(v).toFixed(1), "Avg Bet": money2, "Coin-In": money, "Coin-Out": money, "Net Win": money,
  "Hold %": (v) => pct(v, 2), "RTP": (v) => pct(v, 2), "Win/Unit/Day": money,
};
async function openKpi(day) {
  const days = S.st.history_days;
  if (!days.length) return toast("Run a day first: the KPI review fills in from real simulated numbers.", true);
  day = day ?? days.at(-1);
  try { const { review } = await api(`/api/review?day=${day}`); S.review = review; S.reviewDay = day; }
  catch (e) { return toast(e.message, true); }
  show("kpi-screen"); renderKpi();
  $("#kpi-screen").scrollTop = 0;   // CTY-L: every report opens at the top
}
function renderPlayers() {
  const r = S.review, bp = r.by_player, per = S.bpPeriod, rows = bp[per], isLatest = r.day === S.st.history_days.at(-1);
  const labels = { latest: `${isLatest ? "TODAY · LATEST" : "THIS DAY"} · DAY ${r.day}`, previous: `YESTERDAY · DAY ${r.day - 1}`, lifetime: "LIFETIME" };
  const tabs = Object.entries(labels).map(([k, l]) => `<button class="bp-tab${per === k ? " on" : ""}" data-bp="${k}">${l}</button>`);
  const note = rows ? (per === "lifetime" ? `Lifetime adds every finished day through Day ${r.day}${bp.lifetime_days < r.day ? ` (${bp.lifetime_days} with player data)` : ""}; a guest who comes back counts again.` :
      `Guests = arrived that day · Players = distinct guests who sat at a cabinet. Sessions, Spins, Coin-In, Coin-Out and Net Win add up to the Total row above.`) :
    (per === "previous" && r.day === 1 ? "No day before Day 1." : "No player stats were recorded for this period (a day saved before the by-player breakdown, or none yet).");
  $("#kpi-players").innerHTML = `<div class="bp-head"><h3>BY PLAYER TYPE</h3><span class="bp-tabs" id="kpi-bp-tabs">${tabs.join("")}</span></div>
    ${playerTableHtml(rows, PLAYER_COLS, "kpi-bp-table")}<div class="um-note" id="kpi-bp-note">${note}</div>`;
  $$("#kpi-bp-tabs .bp-tab").forEach((b) => b.onclick = () => { S.bpPeriod = b.dataset.bp; renderPlayers(); });
}
function renderKpi() {
  const r = S.review, rows = r.rows, t = r.total;
  $("#kpi-daylabel").textContent = `Day ${r.day}`;
  $("#kpi-prev").disabled = !S.st.history_days.includes(r.day - 1);
  $("#kpi-next").disabled = !S.st.history_days.includes(r.day + 1);
  $$(".filter").forEach((b) => { const on = b.dataset.filter === S.filter; b.classList.toggle("on", on); });
  $("#btn-kpi-news").hidden = !S.st.newsletters.length;
  // stat tiles
  const byW = [...rows].sort((a, b) => b["Win/Unit/Day"] - a["Win/Unit/Day"]);
  const best = byW[0], worst = byW.at(-1);
  const delta = r.prev_net ? (t["Net Win"] - r.prev_net) / Math.abs(r.prev_net) : null;
  $("#kpi-tiles").innerHTML = `
    <div class="stile"><h4>Net win · Day ${r.day}</h4><div class="big">${money(t["Net Win"])} ${delta === null ? "" : `<img src="${P(delta >= 0 ? "ui_icon-trend-up.png" : "ui_icon-trend-down.png")}" alt="">`}</div><small>${delta === null ? "first day of data" : `${delta >= 0 ? "+" : ""}${(delta * 100).toFixed(0)}% vs Day ${r.day - 1}`}</small></div>
    <div class="stile"><h4>Best game</h4><div class="big">${esc(best.Game)} <img src="${P("ui_rank-badge-1.png")}" alt=""></div><small>${money(best["Win/Unit/Day"])} win / unit / day</small></div>
    <div class="stile"><h4>Weakest game</h4><div class="big">${esc(worst.Game)} <img src="${P("ui_icon-trend-down.png")}" alt=""></div><small>${pct(worst.occupancy, 0)} occupancy · ${money(worst["Win/Unit/Day"])} / unit</small></div>
    <div class="stile"><h4>Avg spins / session</h4><div class="big" id="tile-avg-spins">${Number(t["Spins/Sess"]).toFixed(1)}</div><small>average of titles · same as Total row</small></div>
    <div class="stile"><h4>Floor hold %</h4><div class="big">${pct(t["Hold %"], 2)}</div><small>avg RTP ${pct(t.RTP, 2)}</small></div>`;
  // table
  const rank = Object.fromEntries([...rows].sort((a, b) => b["Net Win"] - a["Net Win"]).map((x, i) => [x.Game, i + 1]));
  const k = S.sort.key, d = S.sort.dir;
  const sorted = [...rows].sort((a, b) => {
    const av = k === "#" ? rank[a.Game] : a[k], bv = k === "#" ? rank[b.Game] : b[k];
    return (typeof av === "string" ? av.localeCompare(bv) : av - bv) * d;
  });
  const vis = sorted.filter((x) => S.filter === "all" || (S.filter === "well" && VERDICT_WELL.includes(x.verdict)) || (S.filter === "under" && VERDICT_UNDER.includes(x.verdict)) || (S.filter === "new" && x.verdict === "NEW"));
  const icon = (c) => `<img src="${P(k === c ? (d > 0 ? "ui_icon-sort-asc.png" : "ui_icon-sort-desc.png") : "ui_icon-sort-none.png")}" alt="">`;
  $("#kpi-table thead").innerHTML = `<tr><th class="l${k === "#" ? " sorted" : ""}" data-col="#">#${icon("#")}</th>${KPI_COLS.map((c) => `<th class="kpi-col${c === "Game" || c === "Vol" ? " l" : ""}${k === c ? " sorted" : ""}" data-col="${c}">${c}${icon(c)}</th>`).join("")}<th class="l">Trend</th><th>Review</th></tr>`;
  const live = Object.fromEntries(S.st.machines.map((m) => [m.uid, m]));
  const uCoord = (u) => u.coord || coordOf(live[u.uid]) || "—";
  $("#kpi-table tbody").innerHTML = vis.map((x) => {
    const rk = rank[x.Game];
    const cls = x.verdict === "HIT" ? "good" : x.verdict === "DOG" ? "flag" : "";
    const units = x.units || [], multi = x.Units > 1 && units.length > 1, open = multi && S.kpiOpen.has(x.Game);
    const one = !multi && units.length === 1 ? units[0] : null;
    const gCell = `<td class="l game">${multi ? `<button class="xp" data-game="${esc(x.Game)}" aria-expanded="${open}" title="${open ? "Hide" : "Show"} each of the ${units.length} cabinets">${open ? "▾" : "▸"}</button>` : `<span class="xp-sp"></span>`}${S.cat[x.Game] ? gameChips(S.cat[x.Game], "kpi") : ""} <span class="gname" title="${esc(kpiBetTag(x))}">${esc(x.Game)}</span>${one ? `<span class="coord-tag"> · ${esc(uCoord(one))}</span>` : multi ? `<span class="units-tag">${units.map(uCoord).join(" · ")}</span>` : ""}</td>`;
    const main = `<tr class="${cls}${multi ? " multi" : one && one.on_record ? " one" : ""}${open ? " open" : ""}" data-game="${esc(x.Game)}" data-verdict="${x.verdict}"${one ? ` data-uid="${esc(one.uid)}"` : ""}><td class="l">${rk <= 6 ? `<img class="rank" src="${P(`ui_rank-badge-${rk}.png`)}" alt="${rk}">` : rk}</td>` +
      KPI_COLS.map((c) => c === "Game" ? gCell : c === "Vol" ? `<td class="l">${esc(x.Vol)}</td>` :
        `<td class="${c === "Net Win" ? "net" : ""}" data-col="${c}">${fmtCell[c](x[c])}</td>`).join("") +
      `<td class="l">${sparkSVG(x.spark, x.verdict)} <img class="tr" src="${P(`ui_icon-trend-${x.trend === "new" ? "flat" : x.trend}.png`)}" alt="${x.trend}"></td>
       <td><img class="badge" src="${P(`ui_badge-review-${x.verdict.toLowerCase()}.png`)}" alt="${x.verdict}"></td></tr>`;
    // one nested line per cabinet of a multi-unit title: its own KPIs (they add up to the title row); a click opens its KPI Review
    const sub = !open ? "" : units.map((u) => `<tr class="unit-row${u.on_record ? "" : " gone"}" data-game="${esc(x.Game)}" data-uid="${esc(u.uid)}" data-coord="${esc(uCoord(u))}" title="${u.on_record ? `Open the KPI Review for ${esc(x.Game)} · ${esc(uCoord(u))}` : "Sold since: no per-machine review"}">
      <td></td><td class="l game sub"><span class="sub-arm">↳</span><span class="coord-tag">${esc(uCoord(u))}</span> <span class="gname">${esc(x.Game)}</span> <small>${esc(u.uid)}</small></td><td class="l"></td>` +
      KPI_COLS.slice(2).map((c) => `<td class="${c === "Net Win" ? "net" : ""}" data-col="${c}">${c === "RTP" ? `${pct(u.RTP, 2)}<small class="act" title="Actual RTP (coin-out / coin-in)">act ${pct(u["Actual RTP"], 2)}</small>` : fmtCell[c](u[c])}</td>`).join("") +
      `<td class="l"></td><td>${u.on_record ? `<span class="open-unit">KPI REVIEW ›</span>` : `<span class="muted">sold</span>`}</td></tr>`).join("");
    return main + sub;
  }).join("") || `<tr><td colspan="17" class="l muted" style="padding:14px">No titles match this filter today.</td></tr>`;
  $("#kpi-table tbody").onclick = (e) => {
    const xp = e.target.closest(".xp");
    if (xp) { const g = xp.dataset.game; S.kpiOpen.has(g) ? S.kpiOpen.delete(g) : S.kpiOpen.add(g); return renderKpi(); }
    const tr = e.target.closest("tr[data-uid]");
    if (tr && !tr.classList.contains("gone") && live[tr.dataset.uid]) return openUnitReview(tr.dataset.uid);
    const mt = e.target.closest("tr.multi");
    if (mt) { const g = mt.dataset.game; S.kpiOpen.has(g) ? S.kpiOpen.delete(g) : S.kpiOpen.add(g); renderKpi(); }
  };
  $("#kpi-table tfoot").innerHTML = `<tr><td></td><td class="l">Total</td><td></td>${KPI_COLS.slice(2).map((c) => `<td data-col="${c}">${fmtCell[c](t[c])}</td>`).join("")}<td></td><td></td></tr>`;
  $$("#kpi-table th[data-col]").forEach((th) => th.onclick = () => {
    const c = th.dataset.col; S.sort = { key: c, dir: S.sort.key === c ? -S.sort.dir : (c === "Game" || c === "Vol" || c === "#" ? 1 : -1) }; renderKpi();
  });
  renderPlayers();
  // net win share
  const pos = rows.map((x) => Math.max(0, x["Net Win"])), tot = pos.reduce((a, b) => a + b, 0) || 1;
  $("#kpi-share").innerHTML = `<h3>NET WIN SHARE</h3><div class="share-grid">` + [...rows].sort((a, b) => b["Net Win"] - a["Net Win"]).map((x) => {
    const sh = Math.max(0, x["Net Win"]) / tot;
    return `<div class="share-row"><div class="lbl"><span>${esc(x.Game)}</span><b>${(sh * 100).toFixed(0)}%</b></div><div class="bar"><i style="width:${(sh * 100).toFixed(1)}%"></i></div></div>`;
  }).join("") + `</div>`;
  // P&L
  const p = r.pnl;
  $("#kpi-pnl").innerHTML = `<h3>DAY ${r.day} P&amp;L</h3><table class="pnl">
    <tr><td>Bankroll at open</td><td>${money(p.bankroll_start)}</td></tr>
    <tr><td>Net win (coin-in − coin-out)</td><td class="pos">+${money(p.net_win)}</td></tr>
    <tr><td>Daily upkeep <span class="muted">(${Object.entries(p.upkeep_by_game).map(([g, v]) => `${esc(gameStyle(g).mono)} ${money(v)}`).join(", ")})</span></td><td class="neg">-${money(p.upkeep)}</td></tr>
    <tr class="sum"><td>Day profit</td><td class="${p.operating_profit < 0 ? "neg" : ""}">${money(p.operating_profit)}</td></tr>
    <tr><td class="muted">Bought before open</td><td class="muted">${p.purchases ? "-" + money(p.purchases) : "$0"}</td></tr>
    <tr><td class="muted">Sold before open</td><td class="muted">${p.sales ? "+" + money(p.sales) : "$0"}</td></tr>
    ${p.improvements ? `<tr><td class="muted">Floor &amp; carpet upgrades</td><td class="muted">-${money(p.improvements)}</td></tr>` : ""}
    <tr class="sum"><td>Bankroll at close</td><td>${money(p.bankroll_end)}</td></tr></table>`;
  // notes
  const notes = [];
  const first = (v) => rows.find((x) => x.verdict === v);
  if (first("HIT")) notes.push(["hit", `${first("HIT").Game} earns ${money(first("HIT")["Win/Unit/Day"])} per cabinet. Add a unit?`]);
  if (first("DOG")) notes.push(["dog", `${first("DOG").Game}: ${first("DOG")["Spins/Sess"]} spins/session, ${money(first("DOG")["Win/Unit/Day"])}/unit vs ${money(S.cat[first("DOG").Game].daily_upkeep)} upkeep.`]);
  if (first("WATCH")) notes.push(["watch", `${first("WATCH").Game}: below the floor average of ${money(t["Win/Unit/Day"])}/unit.`]);
  if (first("NEW")) notes.push(["new", `${rows.filter((x) => x.verdict === "NEW").map((x) => x.Game).join(", ")}: first day of data.`]);
  if (first("STEADY") && notes.length < 3) notes.push(["steady", `${first("STEADY").Game} holds near the floor average.`]);
  const g = r.guests;
  $("#kpi-notes").innerHTML = `<h3>REVIEW NOTES</h3>` + notes.slice(0, 3).map(([b, s]) => `<div class="note"><img src="${P(`ui_badge-review-${b}.png`)}" alt="${b.toUpperCase()}"><span>${esc(s)}</span></div>`).join("") +
    `<div class="note" style="color:var(--muted)">${g.arrived} guests · ${g.played} played · ${g.walked} walked out${Object.keys(g.walk_reasons).length ? " (" + Object.entries(g.walk_reasons).map(([a, b]) => `${a} ${b}`).join(", ") + ")" : ""}</div>` +
    (g.leave_reasons && Object.keys(g.leave_reasons).length ? `<div class="note" id="kpi-leave" style="color:var(--muted)">Players left: ${leaveText(g.leave_reasons)}</div>` : "");
}
async function exportCsv() {
  const day = S.review.day;
  try {
    const r = await fetch(`/api/export.csv?day=${day}`);
    if (!r.ok) throw new Error((await r.json()).error);
    const text = await r.text(), path = r.headers.get("X-Export-Path");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type: "text/csv" }));
    a.download = path.split("/").pop(); document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
    toast(`Exported ${path} (+ cc.sht .md sidecar)`);
  } catch (e) { toast(e.message, true); }
}

/* ------------------------------------------------------------- newsletter */
async function openNewsletter(day) {
  const ns = S.st.newsletters;
  if (!ns.length) return toast(`The first newsletter arrives after Day ${S.st.next_newsletter}.`, true);
  day = day ?? ns.at(-1);
  let n; try { n = (await api(`/api/newsletter?day=${day}`)).newsletter; } catch (e) { return toast(e.message, true); }
  const tr = n.trend;
  modal(`<div id="newsletter"><div class="news-mast"><h1>THE FLOOR REPORT</h1><small>Issue #${n.issue} · after Day ${n.day} · ${ns.length > 1 ? `<a href="#" id="news-prev" style="color:var(--amber)">older issue</a>` : "your one newsletter"}</small></div>
    <div class="news-head">${esc(n.headline)}</div><p class="muted" style="margin:0 0 6px">Trends, rival standings and your hottest machines.</p>
    <div class="news-cols"><div>
      <h2>RIVAL STANDINGS</h2><div id="news-standings">${n.standings.map((s) => `<div class="stand-row${s.you ? " you" : ""}">${s.rank <= 6 ? `<img src="${P(`ui_rank-badge-${s.rank}.png`)}" alt="${s.rank}">` : s.rank}<b>${esc(s.name)}${s.you ? " (you)" : ""}</b><span>${money(s.total)}</span></div>`).join("")}</div>
      <p class="hint">Cumulative casino net win so far.</p>
      <h2>HOTTEST ON YOUR FLOOR</h2>${n.hottest.map((h, i) => `<div class="stand-row"><img src="${P(`ui_rank-badge-${i + 1}.png`)}" alt=""><b>${esc(h.game)}</b><span>${money(h.win_per_unit_day)} / unit / day</span></div>`).join("") || `<p class="muted">Nothing on the floor yet.</p>`}
    </div><div>
      <h2>UPCOMING TREND</h2>
      <div class="trend-card" id="news-trend"><div class="muted" style="font-size:12px;letter-spacing:.08em">${tr.origin === "influencer" ? "INFLUENCER-TRIGGERED" : "MARKET CHATTER"}</div>
        <div class="theme">${esc(tr.theme)}</div>
        <div>+${Math.round(tr.boost * 100)}% pull · Days ${tr.from_day}–${tr.to_day}</div>
        <div class="hint">${tr.origin === "influencer" ? `${esc(tr.by)} pushed it. ` : ""}Tourists chase it, and every guest leans toward it. Catalog games that fit: ${n.fits.length ? n.fits.map(esc).join(", ") : "none yet"}.</div></div>
      <h2>INFLUENCER POSTS</h2>${n.posts.length ? n.posts.slice(-6).map((p) => `<div class="note"><span class="chip post">${esc(p.theme)}</span><span>posted from ${esc(p.game)}</span></div>`).join("") : `<p class="muted">No influencer posts in the last three days.</p>`}
    </div></div>
    <div class="modal-actions"><button class="btn pri" id="news-close">CLOSE</button></div></div>`);
  $("#news-close").onclick = closeModal;
  const prev = $("#news-prev"); if (prev) prev.onclick = (e) => { e.preventDefault(); const i = ns.indexOf(day); openNewsletter(ns[(i - 1 + ns.length) % ns.length]); };
}

/* ------------------------------------------------ Pass 9: Customize (Floor Setup) between days */
const LEAVE_LABEL = { satisfied: "satisfied", no_more_fit: "no more machines fit", broke: "broke", tired: "tired", closing: "closing time" };
const leaveText = (o) => Object.entries(o).map(([k, v]) => `${LEAVE_LABEL[k] || k} ${v}`).join(" · ");
const betPresetName = (m) => (S.st.bet_presets.find((p) => p.id === m.bet_preset) || {}).name || "Custom";
function kpiBetTag(x) {                              // tooltip on the KPI title: its bet range(s) on the floor now
  const ms = S.st.machines.filter((m) => !m.stored && m.game === x.Game);
  const rs = [...new Set(ms.map(betRange))];
  return rs.length ? `Bet range on the floor: ${rs.join(" · ")}` : "";
}
function whoFits(m) {                                // guest types whose comfortable bet band overlaps this machine's range
  return Object.entries(S.st.wallets).filter(([, w]) => m.max_bet >= w.bet[0] && m.min_bet <= w.bet[1]).map(([t]) => t);
}
function enterCustomize(uid, tab) {
  if (S.running) return toast("Edit / Build opens between days", true);
  S.tool = "customize";
  S.statsOpen = false;
  S.moving = null;
  S.selected = null;
  if (uid) {
    S.czSel = uid;
    S.buildTab = "machine";
    S.placing = null;
  } else {
    S.czSel = null;
    S.buildTab = tab || S.buildTab || "store";
    if (S.buildTab === "machine") S.buildTab = "store";
  }
  syncChrome();
  renderAll();
  fitFloor();
}
function exitCustomize() {
  S.carpetPreview = null;                          // leaving build drops an unbought carpet preview
  S.tool = "play";
  S.czSel = null;
  S.placing = null;
  S.moving = null;
  syncChrome();
  renderAll();
  fitFloor();
}
function czHover(x, y, t, on) {
  if (S.tool !== "customize" || S.running) return;
  t.classList.toggle("cz-hover", on);
  const m = machineAt(x, y), el = m && S.spr && S.spr.get("cab:" + m.uid);
  if (el) el.el.classList.toggle("cz-hl", on);
}
function renderCzBanner() {
  const b = $("#cz-banner"); if (!b) return;
  const on = S.tool === "customize" && !S.running && activeScreen() === "floor-screen";
  b.hidden = !on;
  if (!on || !S.st) return;
  const st = S.st;
  const m = S.czSel && st.machines.find((x) => x.uid === S.czSel && !x.stored);
  const mid = m
    ? '<div class="cz-b-sel"><span class="cz-b-name">' + esc(unitName(m.game, m)) + ' · ' + betRange(m) + '</span><span class="cz-qbar" id="cz-qbar">'
      + '<button type="button" class="btn sec small" id="czq-move">MOVE</button>'
      + '<button type="button" class="btn sec small" id="czq-bets">BETS</button>'
      + '<button type="button" class="btn sec small" id="czq-look">LOOK</button></span></div>'
    : '<div class="cz-b-hint" id="cz-hint">Click a <b>bank</b>: move, bets, trope.<br>Click the <b>carpet</b>: carpet &amp; floor size.</div>';
  b.innerHTML = '<button type="button" class="casino-btn" id="cz-casino-btn" title="Casino &amp; Rivals"><small class="casino-kicker">CASINO</small><span class="casino-name">' + esc(st.name) + '</span></button>'
    + '<span class="cz-badge">EDIT / BUILD</span>' + mid
    + '<div class="cz-right">'
    + '<span class="cz-stat"><img src="/pieces/ui_icon-cash.png" alt=""><b class="num' + (st.bankroll < 0 ? " neg" : "") + '">' + money(st.bankroll) + '</b></span>'
    + '<span class="cz-stat"><img src="/pieces/ui_icon-week.png" alt=""><b>Day ' + st.day + '</b></span>'
    + '<button type="button" class="btn sec small save-btn" id="cz-save"><img src="/web/icons/save-disk.svg" alt="">SAVE</button>'
    + '<button type="button" class="btn sec small" id="cz-home">⌂ Home</button>'
    + '<button type="button" class="btn pri small" id="cz-done" title="Leave Edit / Build (Esc)">DONE</button>'
    + '</div>';
  $("#cz-casino-btn").onclick = openRivals;
  $("#cz-save").onclick = () => saveGame({});
  $("#cz-home").onclick = () => { exitCustomize(); show("setup"); renderSetup(); };
  $("#cz-done").onclick = exitCustomize;
  if (m) {
    $("#czq-move").onclick = () => startMove(m);
    $("#czq-bets").onclick = () => { S.buildTab = "machine"; renderSide(); $("#cz-bets")?.scrollIntoView({ block: "nearest" }); };
    $("#czq-look").onclick = () => { S.buildTab = "machine"; renderSide(); $("#cz-look")?.scrollIntoView({ block: "nearest" }); };
  }
}
/* Carpet preview (Dec 20): clicking a carpet only shows it on the floor; cash is spent only by Buy & Apply in the preview bar. */
const carpetPreviewing = () => S.tool === "customize" && !S.running && S.buildTab === "env" && !!S.carpetPreview && !!S.st && S.carpetPreview !== S.st.floor.carpet;
function carpetShown() {
  if (S.tool === "customize" && S.buildTab !== "env") S.carpetPreview = null;
  return carpetPreviewing() ? S.carpetPreview : S.st.floor.carpet;
}
function carpetPreviewBar() {
  if (!carpetPreviewing()) return "";
  const c = S.st.floor.carpets.find((x) => x.id === S.carpetPreview); if (!c) return "";
  const cost = c.owned ? 0 : c.cost, afford = S.st.bankroll >= cost;
  return '<div class="carpet-preview-bar" id="carpet-preview-bar" role="status">'
    + '<div class="cpb-txt"><small>PREVIEW ON THE FLOOR</small><b>' + esc(c.name) + '</b><span>' + (c.owned ? "Owned · free to lay" : "Cost " + money(cost)) + (afford ? "" : " · not enough cash") + '</span></div>'
    + '<button type="button" class="btn pri small" id="carpet-buy"' + (afford ? "" : " disabled") + '>' + (c.owned ? "APPLY" : "BUY &amp; APPLY (" + money(cost) + ")") + '</button>'
    + '<button type="button" class="btn sec small" id="carpet-cancel">CANCEL</button></div>';
}
/* Scroll memory (Dec 20): changing a setting re-renders the Build panel; keep each tab's scroll where it was.
   Switching tabs (or picking another machine) starts that view at the top, as before. */
const czScroll = { key: null, body: 0, side: 0 };
const czScrollKey = () => (S.buildTab || "store") + "|" + (S.czSel || "");
function keepCzScroll(side) {
  const body = $(".build-body", side);
  if (!body || czScroll.key !== czScrollKey()) return null;
  return { body: body.scrollTop, side: side.scrollTop };
}
function restoreCzScroll(side, keep) {
  const body = $(".build-body", side);
  if (keep && body) { body.scrollTop = keep.body; side.scrollTop = keep.side; }
  else if (czScroll.key !== null && czScroll.key !== czScrollKey() && body) { body.scrollTop = 0; side.scrollTop = 0; }
  czScroll.key = czScrollKey();
  czScroll.body = body ? body.scrollTop : 0;
}
/* On the floor (Dec 20): every placed machine with its RTP and bet tier, adjustable inline through the same
   /api/rtp and /api/machine-bet calls the machine panel uses. Bet tier names are the game's own presets
   (Penny, Standard, Mid, High Limit, VIP) or Custom; High Limit and VIP are badged HIGH ROLLER. */
const betTierClass = (m) => (!m.bet_preset ? "custom" : m.bet_preset === "high" || m.bet_preset === "vip" ? "high" : m.bet_preset === "mid" ? "mid" : "low");
const isHighRoller = (m) => m.bet_preset === "high" || m.bet_preset === "vip";
function onFloorHtml(st, floorMs) {
  const list = [...floorMs].sort((x, y) => String(coordOf(x)).localeCompare(String(coordOf(y)), "en", { numeric: true }));
  const hr = list.filter(isHighRoller).length;
  let h = '<div class="otf-sum"><span><b>' + list.length + '</b> on the floor</span><span class="otf-hr-count"><b>' + hr + '</b> high roller</span></div>';
  if (!list.length) return h + '<p class="muted" style="padding:12px 4px;font-size:12px">No machines on the floor yet. Buy one in Store or place a stored cabinet from My cabinets.</p>';
  return h + list.map((m) => {
    const g = S.cat[m.game];
    return '<div class="otf-row' + (isHighRoller(m) ? " hr" : "") + '" data-uid="' + m.uid + '">'
      + '<div class="otf-top"><img src="' + thumbImg(g, m) + '" alt=""><div class="otf-name"><b>' + esc(m.game) + '</b> <span class="coord-tag">· ' + coordOf(m) + '</span>'
      + '<small>' + esc(betRange(m)) + ' · ' + esc(betPresetName(m)) + (m.reach && !m.reach.reachable ? ' · <span class="otf-warn">NO AISLE</span>' : "") + '</small></div>'
      + '<span class="otf-badge t-' + betTierClass(m) + '" title="Bet tier: ' + esc(betPresetName(m)) + ' ' + esc(betRange(m)) + '">' + (isHighRoller(m) ? "HIGH ROLLER · " : "") + esc(betPresetName(m).toUpperCase()) + '</span>'
      + '<button type="button" class="btn sec small otf-open" title="Open this machine\'s full settings (RTP, bets, look, move)">OPEN</button></div>'
      + '<div class="otf-ctl"><span class="otf-lbl">RTP</span>'
      + '<button type="button" class="btn sec small" data-otf-rtp="-1" title="Lower RTP by 0.5%">−</button>'
      + '<input type="range" class="otf-range" min="' + g.min_rtp + '" max="' + g.max_rtp + '" step="0.001" value="' + m.rtp + '" title="RTP ' + pct(g.min_rtp) + ' to ' + pct(g.max_rtp) + '">'
      + '<button type="button" class="btn sec small" data-otf-rtp="1" title="Raise RTP by 0.5%">+</button>'
      + '<b class="otf-rtp">' + pct(m.rtp) + '</b></div>'
      + '<div class="otf-ctl otf-tiers"><span class="otf-lbl">BETS</span>'
      + st.bet_presets.map((p) => '<button type="button" class="cz-preset' + (m.bet_preset === p.id ? " on" : "") + '" data-otf-preset="' + p.id + '" title="' + esc(p.name) + ' ' + money2(p.min_bet) + '–' + money2(p.max_bet) + '"><b>' + esc(p.name) + '</b></button>').join("")
      + '</div></div>';
  }).join("");
}
function wireOnFloor(side) {
  const find = (el) => { const uid = el.closest(".otf-row").dataset.uid; return S.st.machines.find((x) => x.uid === uid); };
  $$(".otf-open", side).forEach((b) => b.onclick = () => { const m = find(b); if (m) enterCustomize(m.uid); });
  $$("[data-otf-rtp]", side).forEach((b) => b.onclick = async () => {
    const m = find(b); if (!m) return;
    const v = Math.round((m.rtp + 0.005 * +b.dataset.otfRtp) * 1000) / 1000;
    const j = await act("/api/rtp", { uid: m.uid, rtp: v }); if (j) toast(m.game + " · " + coordOf(m) + " RTP set to " + pct(j.result.rtp));
  });
  $$(".otf-range", side).forEach((r) => {
    r.oninput = () => { const out = r.closest(".otf-ctl").querySelector(".otf-rtp"); if (out) out.textContent = pct(+r.value); };
    r.onchange = async () => { const m = find(r); if (!m) return; const j = await act("/api/rtp", { uid: m.uid, rtp: +r.value }); if (j) toast(m.game + " · " + coordOf(m) + " RTP set to " + pct(j.result.rtp)); };
  });
  $$("[data-otf-preset]", side).forEach((b) => b.onclick = async () => {
    const m = find(b); if (!m || m.bet_preset === b.dataset.otfPreset) return;
    const j = await act("/api/machine-bet", { uid: m.uid, preset: b.dataset.otfPreset });
    if (j) toast(m.game + " · " + coordOf(j.result) + " bets " + betRange(j.result) + " (" + b.querySelector("b").textContent + ")");
  });
}

function renderCustomize(side) {
  const st = S.st;
  const keepScroll = keepCzScroll(side);
  const floorMs = st.machines.filter((x) => !x.stored);
  const stored = st.machines.filter((x) => x.stored);
  const banks = st.banks || [];
  const floorBanks = banks.filter((b) => !b.stored && b.spot_id);
  const storedBanks = banks.filter((b) => b.stored);
  const m = S.czSel && floorMs.find((x) => x.uid === S.czSel);
  const selBank = m ? bankOfMachine(m) : null;
  if (S.czSel && !m) { S.czSel = null; if (S.buildTab === "machine") S.buildTab = "store"; }
  const tab = S.buildTab || "store";
  const shapes = st.floor.bank_shapes || {};
  const spots = st.floor.bank_spots || [];
  const unlockedEmpty = spots.filter((s) => !s.locked && !s.bank_id);
  const curShape = shapes[S.bankShape] || shapes.row4 || { id: "row4", name: "Straight Row of 4", seats: 4 };

  let html = '<div class="build-head">'
    + '<div class="build-title-row"><h3>BUILD</h3><span>Banks on fixed spots, stored banks, carpet &amp; floor size</span></div>'
    + '<div class="build-tabs" role="tablist">'
    + '<button type="button" class="btab' + (tab === "store" ? " on" : "") + '" data-btab="store" role="tab">Store</button>'
    + '<button type="button" class="btab' + (tab === "cabinets" ? " on" : "") + '" data-btab="cabinets" role="tab">My cabinets' + (stored.length ? " · " + stored.length : "") + '</button>'
    + '<button type="button" class="btab' + (tab === "floor" ? " on" : "") + '" data-btab="floor" role="tab">On the floor' + (floorMs.length ? " · " + floorMs.length : "") + '</button>'
    + '<button type="button" class="btab' + (tab === "decor" ? " on" : "") + '" data-btab="decor" role="tab">Decor</button>'
    + '<button type="button" class="btab' + (tab === "env" ? " on" : "") + '" data-btab="env" role="tab">Carpet &amp; floor size</button>'
    + '</div></div>';

  if (tab === "store") {
    html += '<div class="build-subrow"><span>Pick a bank shape &amp; game, then click an open spot.</span><span>' + unlockedEmpty.length + ' open spot' + (unlockedEmpty.length === 1 ? '' : 's') + '</span></div>';
  } else if (tab === "machine" && m) {
    const lbl = selBank ? ((shapes[selBank.shape]?.name || selBank.shape) + ' · ' + (spots.find((s) => s.id === selBank.spot_id)?.name || coordOf(m))) : ('Selected cabinet · ' + coordOf(m));
    html += '<div class="build-subrow"><span>' + esc(lbl) + '</span><button type="button" class="btn sec small" id="btn-back-store" style="height:21px;padding:0 7px;font-size:10px">← Store</button></div>';
  }

  html += '<div class="build-body">';
  if (tab === "store") {
    // Bank shape picker (all 6 approved front-facing shapes)
    const shapeOrder = ["row4", "endcap2", "prog4", "carousel3", "row6", "double10"].filter((k) => shapes[k]);
    html += '<div class="bank-shape-bar">' + shapeOrder.map((k) => {
      const sh = shapes[k];
      const hasSpot = unlockedEmpty.some((s) => s.shapes.includes(k));
      return '<button type="button" class="bank-shape-btn' + (S.bankShape === k ? ' on' : '') + '" data-shape="' + k + '" title="' + esc(sh.desc) + (hasSpot ? '' : ' (unlock a bigger floor tier for a spot)') + '">'
        + esc(sh.name.replace("Straight ", "")) + ' (' + sh.seats + ')</button>';
    }).join("") + '</div>';

    const compatSpots = unlockedEmpty.filter((s) => s.shapes.includes(curShape.id));
    if (!compatSpots.length) {
      html += '<p class="hint">No open spot fits <b>' + esc(curShape.name) + '</b> right now. Pick another shape or expand the floor in <b>Carpet &amp; floor size</b>.</p>';
    }

    const sortedCat = [...st.catalog].sort((a, b) => a.buy_cost - b.buy_cost);
    html += sortedCat.map((g) => {
      const locked = st.day < g.unlock_day;
      const bankCost = g.buy_cost * curShape.seats;
      const bankUpkeep = g.daily_upkeep * curShape.seats;
      const poor = !locked && st.bankroll < bankCost;
      const sel = S.placing && !S.placing.uid && S.placing.game === g.game;
      const themes = [g.theme1, g.theme2].filter(Boolean).join(" · ");
      const meta = themes + " · " + g.reels + " reels · " + g.vol + " · " + curShape.seats + " seats";
      const pr = locked
        ? '<span class="lk"><img src="' + P("ui_icon-locked.png") + '" alt="">Day ' + g.unlock_day + '</span>'
        : '<b>' + money(bankCost) + '</b><small>' + money(bankUpkeep) + '/day</small>';
      return '<button type="button" class="scard' + (sel ? " sel" : "") + (locked ? " locked" : "") + (poor ? " poor" : "") + '" data-game="' + esc(g.game) + '"' + (locked || poor ? " disabled" : "") + '>'
        + '<div class="th"><img src="' + thumbImg(g) + '" alt=""></div>'
        + '<div class="tx"><b>' + esc(g.game) + '</b><span>' + esc(meta) + '</span></div>'
        + '<div class="pr">' + pr + '</div></button>';
    }).join("");
  } else if (tab === "cabinets") {
    html += '<p class="hint">Stored banks and cabinets are off the floor and cost no upkeep. Place one on an open spot or sell for half price.</p>';
    if (storedBanks.length) {
      html += storedBanks.map((b) => {
        const g = S.cat[b.game], sh = shapes[b.shape] || { name: b.shape, seats: b.uids.length };
        const sel = S.placing && S.placing.bank_id === b.id;
        return '<div class="store-item' + (sel ? " sel" : "") + '" data-bank="' + b.id + '">'
          + '<img src="' + thumbImg(g, { trope: b.trope }) + '" alt="">'
          + '<b>' + esc(b.game) + '<br><span class="muted" style="font-size:10.5px;font-weight:500">' + esc(sh.name) + ' · ' + b.uids.length + ' seats</span></b>'
          + '<button type="button" class="btn pri small place-stored-bank">Place</button>'
          + '<button type="button" class="btn sec small sell-stored-bank">Sell ' + money((g.buy_cost * b.uids.length) / 2) + '</button></div>';
      }).join("");
    }
    const looseStored = stored.filter((sm) => !storedBanks.some((b) => b.uids.includes(sm.uid)));
    if (looseStored.length) {
      html += looseStored.map((sm) => {
        const g = S.cat[sm.game];
        return '<div class="store-item" data-uid="' + sm.uid + '">'
          + '<img src="' + cabImg(g, "sw", sm) + '" alt="">'
          + '<b>' + esc(sm.game) + '<br><span class="muted" style="font-size:10.5px;font-weight:500">Legacy unit · RTP ' + pct(sm.rtp) + '</span></b>'
          + '<button type="button" class="btn sec small sell-stored">Sell ' + money(g.buy_cost / 2) + '</button></div>';
      }).join("");
    }
    if (!storedBanks.length && !looseStored.length) html += '<p class="muted">No stored banks yet.</p>';
  } else if (tab === "floor") {
    if (floorBanks.length) {
      html += floorBanks.map((b) => {
        const g = S.cat[b.game], sh = shapes[b.shape] || { name: b.shape, seats: b.uids.length };
        const sp = spots.find((s) => s.id === b.spot_id);
        const firstM = st.machines.find((x) => x.uid === b.uids[0]);
        return '<div class="store-item" data-uid="' + b.uids[0] + '">'
          + '<img src="' + thumbImg(g, firstM) + '" alt="">'
          + '<b>' + esc(b.game) + '<br><span class="muted" style="font-size:10.5px;font-weight:500">' + esc(sh.name) + ' · ' + esc(sp ? sp.name : b.spot_id) + ' · ' + money(g.daily_upkeep * b.uids.length) + '/day</span></b>'
          + '<button type="button" class="btn sec small inspect-bank">Inspect</button></div>';
      }).join("");
    } else {
      html += onFloorHtml(st, floorMs);
    }
  } else if (tab === "decor") {
    html += '<div class="decor-soon"><b>Decor &amp; lounge props</b><p>Floor plants, velvet stanchions, chandeliers and cashier cage are placed automatically as your room grows.</p></div>';
  } else if (tab === "env") {
    const nt = st.floor.next_tier;
    html += '<h4 class="cz-sec">FLOOR SIZE &amp; LOCKED SPOTS</h4>'
      + '<div class="cz-card"><div class="cz-row"><b>' + esc(st.floor.name) + '</b><span class="muted">' + st.floor.cols + ' × ' + st.floor.rows + ' (' + st.floor.tiles + ' tiles)</span></div>'
      + '<p class="hint" style="margin:6px 0">Unlocked spots: <b>' + spots.filter((s) => !s.locked).length + '</b> · Locked padlock spots shown: <b>' + spots.filter((s) => s.locked).length + '</b></p>'
      + (nt ? ('<p class="hint">Next: <b>' + esc(nt.name) + '</b> (' + nt.cols + ' × ' + nt.rows + ') · ' + money(nt.cost) + (st.day < nt.unlock_day ? ' · Unlocks Day ' + nt.unlock_day : '') + '</p>'
        + '<button type="button" id="cz-expand" class="btn pri small"' + (st.day < nt.unlock_day || st.bankroll < nt.cost ? ' disabled' : '') + '>Expand floor · ' + money(nt.cost) + '</button>')
        : '<p class="hint">Maximum Mega Floor unlocked — all 8 bank spots open!</p>')
      + '</div>';
    html += '<h4 class="cz-sec" style="margin-top:12px">CARPET</h4>' + carpetPreviewBar()
      + st.floor.carpets.map((c) => {
        const on = c.id === st.floor.carpet, prev = c.id === S.carpetPreview;
        return '<button type="button" class="carpet-opt' + (on ? ' on' : '') + (prev ? ' prev' : '') + '" data-carpet="' + c.id + '">'
          + '<b>' + esc(c.name) + '</b><span>' + (on ? 'On floor' : c.owned ? 'Owned' : money(c.cost)) + '</span></button>';
      }).join("");
  } else if (tab === "machine" && m) {
    const g = S.cat[m.game];
    const sh = selBank ? (shapes[selBank.shape] || { name: selBank.shape, seats: selBank.uids.length }) : null;
    const seatCount = selBank ? selBank.uids.length : 1;
    const curTrope = window.CT_ASSETS.tropeForGame(m.game, m);
    html += '<div class="insp-head"><img src="' + cabImg(g, "sw", m, true) + '" alt=""><div>'
      + '<b>' + esc(m.game) + '</b>'
      + '<div class="muted" style="font-size:11px">' + (sh ? esc(sh.name) + ' · ' + seatCount + ' front-facing seats' : 'Single unit · ' + coordOf(m)) + '</div>'
      + '<div class="muted" style="font-size:11px">Upkeep ' + money(g.daily_upkeep * seatCount) + '/day · ' + g.vol + ' vol</div>'
      + '</div></div>';
    // RTP controls (whole bank)
    html += '<div class="cz-card"><div class="cz-row"><b>RTP (whole bank)</b><span class="num">' + pct(m.rtp, 1) + '</span></div>'
      + '<div class="rtp-row" style="margin-top:6px;display:flex;gap:6px">'
      + '<button type="button" id="rtp-down" class="btn sec small">− 0.5%</button>'
      + '<button type="button" id="rtp-up" class="btn sec small">+ 0.5%</button>'
      + '<button type="button" id="btn-unit-kpi" class="btn sec small" style="margin-left:auto">Unit KPI</button>'
      + '</div></div>';
    // Bet presets (whole bank)
    html += '<div id="cz-bets" class="cz-card" style="margin-top:8px"><div class="cz-row"><b>Bet range</b><span class="num">' + betRange(m) + '</span></div>'
      + '<div class="preset-row" style="display:flex;flex-wrap:wrap;gap:4px;margin-top:6px">'
      + st.floor.bet_presets.map((pr) => '<button type="button" class="btn sec small preset-btn' + (m.min_bet === pr.min_bet && m.max_bet === pr.max_bet ? ' on' : '') + '" data-preset="' + pr.id + '">' + esc(pr.name) + '</button>').join("")
      + '</div><div class="muted" style="font-size:10.5px;margin-top:6px">Fits: ' + esc(whoFits(m)) + '</div></div>';
    // 6 Trope Cabinet selector (front-facing only!)
    html += '<div id="cz-look" class="cz-card" style="margin-top:8px"><b>Cabinet trope</b><div class="bank-trope-row">'
      + Object.entries(window.CT_ASSETS.cabinets).map(([tk, tv]) =>
        '<button type="button" class="bank-trope-btn' + (curTrope === tk ? ' on' : '') + '" data-trope="' + tk + '"><img src="' + tv.idle + '" alt=""><span>' + esc(tv.label) + '</span></button>'
      ).join("") + '</div></div>';
    // Bank actions (Move / Store / Sell — NO Rotate button!)
    html += '<div style="display:flex;gap:6px;margin-top:10px;flex-wrap:wrap">'
      + (selBank ? '<button type="button" id="btn-move-bank" class="btn sec small">Move bank</button>' : '')
      + '<button type="button" id="btn-store-bank" class="btn sec small">Store</button>'
      + '<button type="button" id="btn-sell-bank" class="btn sec small">Sell ' + money((g.buy_cost * seatCount) / 2) + '</button>'
      + '</div>';
  }
  html += '</div>';

  side.innerHTML = html;
  restoreCzScroll(side, keepScroll);

  // Wire tab buttons
  $$(".btab", side).forEach((b) => b.onclick = () => {
    S.buildTab = b.dataset.btab;
    if (S.buildTab !== "store") S.placing = null;
    S.movingBank = null;
    renderAll();
  });
  const backBtn = $("#btn-back-store", side);
  if (backBtn) backBtn.onclick = () => { S.buildTab = "store"; S.czSel = null; renderAll(); };

  if (tab === "store") {
    $$(".bank-shape-btn", side).forEach((b) => b.onclick = () => {
      S.bankShape = b.dataset.shape;
      renderAll();
    });
    $$(".scard", side).forEach((b) => b.onclick = async () => {
      const game = b.dataset.game;
      // If user clicked an empty spot first and it's compatible, buy immediately!
      if (S.targetSpot) {
        const sp = spots.find((x) => x.id === S.targetSpot && !x.locked && !x.bank_id);
        if (sp && sp.shapes.includes(S.bankShape)) {
          const j = await act("/api/buy-bank", { game, spot_id: sp.id, shape: S.bankShape });
          if (j) {
            S.targetSpot = null;
            S.czSel = j.result.uids[0];
            S.buildTab = "machine";
            toast(`Placed ${curShape.name} of ${game} on ${sp.name}`);
            renderAll();
            return;
          }
        }
      }
      S.placing = { game };
      S.moving = null;
      S.movingBank = null;
      toast(`Click a highlighted open spot to place ${curShape.name} of ${game}`);
      renderAll();
    });
  }
  if (tab === "cabinets") {
    $$(".place-stored-bank", side).forEach((b) => b.onclick = () => {
      const bid = b.closest(".store-item").dataset.bank;
      S.placing = { bank_id: bid };
      S.movingBank = null;
      toast("Click a highlighted open spot to place this bank");
      renderAll();
    });
    $$(".sell-stored-bank", side).forEach((b) => b.onclick = async () => {
      const bid = b.closest(".store-item").dataset.bank;
      const j = await act("/api/sell-bank", { bank_id: bid });
      if (j) toast("Sold bank for " + money(j.result.refund));
    });
    $$(".sell-stored", side).forEach((b) => b.onclick = async () => {
      const uid = b.closest(".store-item").dataset.uid;
      const j = await act("/api/sell", { uid });
      if (j) toast("Sold cabinet for " + money(j.result.refund));
    });
  }
  if (tab === "floor") {
    $$(".inspect-bank", side).forEach((b) => b.onclick = () => {
      S.czSel = b.closest(".store-item").dataset.uid;
      S.buildTab = "machine";
      renderAll();
    });
    wireOnFloor(side);
  }
  if (tab === "machine" && m) {
    const cfg = async (patch) => {
      if (selBank) await act("/api/bank-config", { bank_id: selBank.id, ...patch });
      else if (patch.rtp != null) await act("/api/rtp", { uid: m.uid, rtp: patch.rtp });
      else if (patch.preset) await act("/api/machine-bet", { uid: m.uid, preset: patch.preset });
    };
    const ru = $("#rtp-up", side), rd = $("#rtp-down", side);
    if (ru) ru.onclick = () => cfg({ rtp: Math.round((m.rtp + 0.005) * 10000) / 10000 });
    if (rd) rd.onclick = () => cfg({ rtp: Math.round((m.rtp - 0.005) * 10000) / 10000 });
    $$(".preset-btn", side).forEach((b) => b.onclick = () => cfg({ preset: b.dataset.preset }));
    $$(".bank-trope-btn", side).forEach((b) => b.onclick = () => cfg({ trope: b.dataset.trope }));
    const uk = $("#btn-unit-kpi", side);
    if (uk) uk.onclick = () => openUnitReview(m.uid);
    const mv = $("#btn-move-bank", side);
    if (mv && selBank) mv.onclick = () => { S.movingBank = selBank.id; S.placing = null; toast("Click an open compatible spot to move this bank"); renderAll(); };
    const stB = $("#btn-store-bank", side);
    if (stB) stB.onclick = async () => {
      const j = selBank ? await act("/api/store-bank", { bank_id: selBank.id }) : await act("/api/store", { uid: m.uid });
      if (j) { S.czSel = null; S.buildTab = "cabinets"; renderAll(); toast("Stored off the floor"); }
    };
    const slB = $("#btn-sell-bank", side);
    if (slB) slB.onclick = async () => {
      const j = selBank ? await sellBank(selBank.id) : await sellMachine(m.uid);
      if (j) { S.czSel = null; S.buildTab = "store"; renderAll(); }
    };
  }
  if (tab === "env") {
    $$(".carpet-opt", side).forEach((b) => b.onclick = () => {
      const c = st.floor.carpets.find((x) => x.id === b.dataset.carpet);
      S.carpetPreview = c.id === st.floor.carpet ? null : c.id;
      renderAll();
    });
    const cb = $("#carpet-buy", side);
    if (cb) cb.onclick = async () => {
      const c = st.floor.carpets.find((x) => x.id === S.carpetPreview); if (!c) return;
      const j = await act("/api/carpet", { carpet: c.id });
      if (j) { S.carpetPreview = null; renderAll(); toast(j.result.paid ? ("Bought " + c.name + " carpet for " + money(j.result.paid)) : (c.name + " carpet laid")); }
    };
    const cc = $("#carpet-cancel", side);
    if (cc) cc.onclick = () => { S.carpetPreview = null; renderAll(); };
    const ex = $("#cz-expand");
    if (ex) ex.onclick = async () => {
      const nt = st.floor.next_tier;
      const yes = await confirmDialog({ title: "EXPAND TO " + nt.cols + " × " + nt.rows + "?", body: "<p><b>" + esc(nt.name) + "</b> grows the floor from " + st.floor.cols + " × " + st.floor.rows + " to " + nt.cols + " × " + nt.rows + " (" + nt.tiles + " tiles) for <b>" + money(nt.cost) + "</b>, unlocking new bank spots.</p>", ok: "EXPAND FOR " + money(nt.cost), id: "expand" });
      if (!yes) return;
      const j = await act("/api/expand-floor", { tier: nt.tier });
      if (j) { fitFloor(); toast("Floor expanded to " + j.result.cols + " × " + j.result.rows); }
    };
  }
}

/* ------------------------------------------------ Pass 9: Casino & Rivals (top-left CASINO button) */
async function openRivals() {
  if (!S.st) return;
  let st; try { st = (await api("/api/rivals")).standing; } catch (e) { return toast(e.message, true); }
  const y = st.you, pc = (v) => (v == null ? "—" : pct(v, 0));
  const tile = (h, big, small, id) => `<div class="stile"${id ? ` id="${id}"` : ""}><h4>${h}</h4><div class="big">${big}</div><small>${small}</small></div>`;
  const rows = st.board.map((r) => `<tr class="${r.you ? "you" : ""}" data-casino="${esc(r.name)}"><td>${r.rank <= 6 ? `<img class="rank" src="${P(`ui_rank-badge-${r.rank}.png`)}" alt="${r.rank}">` : r.rank}</td>
      <td class="l"><b>${esc(r.name)}${r.you ? " (you)" : ""}</b><small>${esc(r.tagline)}</small></td><td>${money(r.total)}</td><td>${money(r.daily)}</td><td>${r.floor}</td><td>${r.machines}</td>
      <td><span class="riv-bar"><i style="width:${Math.round(r.high_limit * 100)}%"></i></span>${pct(r.high_limit, 0)}</td><td>${money(r.win_unit_day)}</td></tr>`).join("");
  modal(`<div id="rivals"><div class="riv-head"><h1>CASINO &amp; RIVALS</h1><span class="muted">${esc(y.name)} · Day ${st.day} · ${st.days_played} day${st.days_played === 1 ? "" : "s"} played</span></div>
    <div class="riv-tiles">${tile("Standing", `#${st.rank} <small>of ${st.of}</small>`, "by lifetime net win", "riv-rank")}${tile("Bankroll", money(y.bankroll), "cash in the bank")}${tile("Net win", money(y.net_win), "lifetime")}
      ${tile("Machines", y.machines, `${y.high_limit_units} high-limit ($25+ max)`)}${tile("Floor", y.floor, `Tier ${y.floor_tier} · ${esc(y.floor_name)}`)}${tile("Carpet", `Tier ${y.carpet_tier}`, esc(y.carpet))}
      ${tile("Avg win / unit / day", money(y.win_unit_day), "lifetime")}${tile("Reputation", pc(y.reputation), "guests who played, last day")}${tile("Market share", pc(y.market_share), "last day's net vs rivals")}</div>
    <table class="riv-table" id="riv-table"><thead><tr><th class="l">#</th><th class="l">Casino</th><th>Lifetime net win</th><th>Daily net win</th><th>Floor</th><th>Machines</th><th>High-limit appeal</th><th>Win / unit / day</th></tr></thead><tbody>${rows}</tbody></table>
    <p class="hint">Rival houses grow every day you play. High-limit appeal = share of machines whose max bet is $25 or more, where High Rollers and Whales can play big.</p>
    <div class="modal-actions"><button class="btn sec" id="riv-news">NEWSLETTER</button><button class="btn pri" id="riv-close">CLOSE</button></div></div>`);
  $("#riv-close").onclick = closeModal;
  $("#riv-news").onclick = () => openNewsletter();
}

/* ------------------------------------------------------------------ wiring */
function wire() {
  $$("#diff-row .diff-btn").forEach((b) => b.onclick = () => {
    S.difficulty = b.dataset.diff;
    $$("#diff-row .diff-btn").forEach((x) => x.classList.toggle("on", x === b));
    $("#setup-start-cash").textContent = money(+b.dataset.cash);
  });
  $("#btn-new").onclick = async () => {
    if (!(await discardOk("Opening a new casino"))) return;
    const j = await act("/api/new", { name: $("#in-name").value, seed: $("#in-seed").value, difficulty: S.difficulty });
    if (j) { S.selected = null; S.czSel = null; S.placing = null; S.moving = null; S.tool = "play"; S.zoom = 1; S.panX = 0; S.panY = 0; S.lastGuests = undefined; $("#st-guests").textContent = "–"; buildFloor(); renderAll(); show("floor-screen"); toast(j.state.name + " is open · " + money(j.state.bankroll) + " · seed " + j.state.seed); }
  };
  $("#btn-menu").onclick = () => { if (S.running) return; show("setup"); renderSetup(); };
  $("#btn-play-buy").onclick = () => enterCustomize(null, "store");
  $("#btn-floor-stats").onclick = () => { S.statsOpen = !S.statsOpen; syncChrome(); fitFloor(); };
  $("#btn-close-stats").onclick = () => { S.statsOpen = false; syncChrome(); fitFloor(); };
  $("#btn-zoom-in").onclick = () => { S.zoom = Math.min(2.0, Math.round((S.zoom + 0.15) * 100) / 100); fitFloor(); };
  $("#btn-zoom-out").onclick = () => { S.zoom = Math.max(0.65, Math.round((S.zoom - 0.15) * 100) / 100); fitFloor(); };
  $("#btn-zoom-reset").onclick = () => { S.zoom = 1; S.panX = 0; S.panY = 0; fitFloor(); };
  const fw = $("#floor-wrap");
  fw.addEventListener("wheel", (e) => {
    if ($("#floor-screen").hidden) return;
    e.preventDefault();
    const step = e.deltaY < 0 ? 0.1 : -0.1;
    S.zoom = Math.max(0.65, Math.min(2.0, Math.round((S.zoom + step) * 100) / 100));
    fitFloor();
  }, { passive: false });
  let drag = null;
  fw.addEventListener("pointerdown", (e) => {
    if (e.button !== 0 || e.target.closest("button, aside, nav, #cz-banner, #run-hud, #zoom-pan")) return;
    drag = { x: e.clientX, y: e.clientY, px: S.panX, py: S.panY, moved: false };
  });
  window.addEventListener("pointermove", (e) => {
    if (!drag) return;
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    if (!drag.moved && Math.hypot(dx, dy) > 6) { drag.moved = true; fw.classList.add("panning"); }
    if (drag.moved) { S.panX = drag.px + dx; S.panY = drag.py + dy; fitFloor(); }
  });
  window.addEventListener("pointerup", () => { if (drag) { drag = null; fw.classList.remove("panning"); } });
  $("#btn-casino").onclick = () => openRivals();
  $("#btn-kpi").onclick = () => openKpi();
  $("#btn-news").onclick = () => openNewsletter();
  $("#btn-kpi-news").onclick = () => openNewsletter();
  $("#btn-save").onclick = () => { if (S.running) return toast("Save when the day is over (a click on Finish day ends it now)", true); saveGame({}); };
  $("#btn-run").onclick = async () => {
    if (S.running) return;
    if (!S.st.machines.some((m) => !m.stored)) return toast("Place at least one cabinet before opening the doors.", true);
    const btn = $("#btn-run"); btn.disabled = true;
    try { const out = await api("/api/run-day", {}); startRun(out); }
    catch (e) { toast(e.message, true); }
    finally { btn.disabled = false; }
  };
  $$(".speed").forEach((b) => b.onclick = () => { S.speed = +b.dataset.speed; $$(".speed").forEach((x) => x.classList.toggle("on", x === b)); });
  $("#btn-finish").onclick = () => { S.finishNow = true; };
  $("#btn-back").onclick = () => show("floor-screen");
  $("#btn-export").onclick = exportCsv;
  $("#kpi-prev").onclick = () => openKpi(S.review.day - 1);
  $("#kpi-next").onclick = () => openKpi(S.review.day + 1);
  $$(".filter").forEach((b) => b.onclick = () => { S.filter = b.dataset.filter; renderKpi(); });
  $("#modal").addEventListener("click", (e) => { if (e.target.id === "modal") closeModal(); });
  document.addEventListener("keydown", (e) => {
    if ((e.key === "r" || e.key === "R") && !e.ctrlKey && !e.metaKey && !e.altKey) {
      const el = document.activeElement;
      if (el && (/^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName) || el.isContentEditable)) return;
      if (!$("#ctx").hidden) closeCtx();
      e.preventDefault(); return rotateKey();
    }
    if (e.key !== "Escape") return;
    if (!$("#modal").hidden) return closeModal();
    if (!$("#ctx").hidden) return closeCtx();
    if (S.placing || S.moving || S.movingBank) { S.placing = null; S.moving = null; S.movingBank = null; renderAll(); return; }
    if (S.tool === "customize") exitCustomize();
  });
  // text filter buttons need no image swap
  $("#floor-wrap").addEventListener("contextmenu", floorContext);
  document.addEventListener("contextmenu", listContext);
  document.addEventListener("pointerdown", (e) => { if (!e.target.closest("#ctx")) closeCtx(); }, true);
  window.addEventListener("blur", closeCtx);
  window.addEventListener("resize", closeCtx);
}
wire();
Promise.all([modInit(), walkInit()]).then(renderSetup).catch((e) => toast(e.message, true));
