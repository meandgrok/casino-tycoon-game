/* Casino Tycoon — Upright v1 modular cabinet compositor (the art kit in /pieces/modular/upright-v1/, read through /api/kit).
   Follows upright.yaml's recipe, in this order: base > body tint > LED tint > screen spill > topper insert > reel window > belly insert.
     body: shade = body_mask.r / 64; contrast 1.0 (tint luminance < 0.35) .. 0.45 (> 0.70), linear between;
           shade = 1 + (shade - 1) * contrast; tinted = clamp(tint * shade); out = lerp(base, tinted, body_mask.a)
     led:  hot = clamp((led_mask.a - 0.85) / 0.15) * 0.35; led = lerp(tint, white, hot); out = lerp(out, led, led_mask.a)
     inserts: cover-crop to the slot aspect, glass finish (inner edge shadow, rounded corners, diagonal gloss), then a 4-corner
              homography into the TL/TR/BR/BL quad at 4x4 supersampling, premultiplied, clipped to the cabinet's alpha.
   Pixels where both masks are 0 keep the painted base (brass, chrome, glass bezels). nw / ne are back views: tint only.
   Each composite is a 256x512 PNG blob, shown at 128x256 like every other cabinet sprite (same footprint, baseline y = 507).
   Pass 8: the true-iso art kit (+/-24.06 deg); its sw quads are already ordered so the sw inserts read right-way-round. */
"use strict";
const MOD = { kit: null, img: new Map(), flat: new Map(), url: new Map(), jobs: new Map(), ids: new Map(), seq: 0, queue: Promise.resolve(), done: 0 };
const MOD_SS = 4;                       // supersamples per axis when warping inserts
const MOD_FLAT = { topper: 544, belly: 448, reels: 380 };   // flat working widths (half the kit's insert art width)

async function modInit() {
  try { const r = await fetch("/api/kit"); MOD.kit = r.ok ? (await r.json()).kit : null; } catch (e) { MOD.kit = null; }
  return MOD.kit;
}
const isModular = (g) => !!(MOD.kit && g && MOD.kit.games[g.game]);
const modRgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255);
function modLook(g, m) {
  const k = MOD.kit.games[g.game];
  return {
    body: (m && m.body_color) || k.body, led: (m && m.led_color) || k.led, spill: k.spill,
    topper: m && m.topper_art ? `/custom-art/${m.topper_art}` : MOD.kit.path + k.topper,
    belly: m && m.belly_art ? `/custom-art/${m.belly_art}` : MOD.kit.path + k.belly,
    defTopper: MOD.kit.path + k.topper, defBelly: MOD.kit.path + k.belly, reels: g.reels,
  };
}
const modKey = (g, f, L) => [g.game, f, L.body, L.led, L.topper, L.belly, L.reels].join("|");
/* The <img> src for a modular cabinet: the finished composite if it is ready, else the plain chassis for this angle with a
   #id fragment, swapped for the composite as soon as it is built. */
function modSrc(g, facing, m) {
  const f = MOD.kit.files[facing] ? facing : "se", L = modLook(g, m), key = modKey(g, f, L);
  const ready = MOD.url.get(key); if (ready) return ready;
  let id = MOD.ids.get(key); if (!id) { id = "mod" + (++MOD.seq); MOD.ids.set(key, id); }
  if (!MOD.jobs.has(key)) {
    const job = MOD.queue = MOD.queue.then(() => modCompose(g, f, L)).then((url) => {
      MOD.url.set(key, url); MOD.done++;
      for (const im of document.querySelectorAll(`img[src$="#${id}"]`)) im.src = url;
      return url;
    });
    MOD.jobs.set(key, job);
  }
  return `${MOD.kit.path}${MOD.kit.files[f].base}#${id}`;
}
/* Wait until every composite asked for so far is on screen (tests, screenshots). */
async function modSettle() { let n; do { n = MOD.jobs.size; await Promise.all(MOD.jobs.values()); } while (n !== MOD.jobs.size); }

function modImg(url) {
  if (!MOD.img.has(url)) MOD.img.set(url, new Promise((res, rej) => { const i = new Image(); i.onload = () => res(i); i.onerror = () => rej(new Error("image failed: " + url)); i.src = url; }));
  return MOD.img.get(url);
}
function modCanvas(w, h) { const c = document.createElement("canvas"); c.width = w; c.height = h; return c; }
function modPixels(img, w, h) { const c = modCanvas(w, h), x = c.getContext("2d", { willReadFrequently: true }); x.drawImage(img, 0, 0, w, h); return x.getImageData(0, 0, w, h).data; }

/* ---- flats: cover-cropped insert art or the reel strip, with the glass finish, as RGBA pixels */
function modGlass(c, radius, edge, gloss) {
  const w = c.width, h = c.height, x2 = c.getContext("2d", { willReadFrequently: true }), id = x2.getImageData(0, 0, w, h), d = id.data;
  const cx = (w - 1) / 2, cy = (h - 1) / 2;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const i = (y * w + x) * 4;
    const e = Math.min(x, y, w - 1 - x, h - 1 - y);
    let k = 1 - Math.pow(Math.max(0, 1 - e / edge), 1.6) * 0.62;                       // inner edge shadow
    const r = Math.sqrt(((x - cx) / cx) ** 2 + ((y - cy) / cy) ** 2);
    k *= 1 - 0.18 * Math.min(1, Math.max(0, r - 0.5));                                    // soft vignette
    const u = x / w * 0.9 + y / h * 0.55;
    let gl = Math.exp(-(((u - 0.42) / 0.06) ** 2)) * gloss * 0.9 + Math.exp(-(((u - 0.58) / 0.025) ** 2)) * gloss * 0.7;
    gl *= Math.min(1, Math.max(0.3, 1 - (y / h) * 0.6));                                 // diagonal glass glare
    for (let ch = 0; ch < 3; ch++) { const a = d[i + ch] / 255 * k; d[i + ch] = (a + (1 - a) * gl) * 255; }
    const qx = Math.max(Math.abs(x + 0.5 - w / 2) - (w / 2 - radius), 0), qy = Math.max(Math.abs(y + 0.5 - h / 2) - (h / 2 - radius), 0);
    d[i + 3] = 255 * Math.min(1, Math.max(0, (radius - Math.hypot(qx, qy)) / 1.6 + 0.5));   // rounded corners
  }
  x2.putImageData(id, 0, 0);
  return c;
}
async function modInsertFlat(url, fallback, slot) {
  const key = slot + "|" + url;
  if (!MOD.flat.has(key)) MOD.flat.set(key, (async () => {
    let img; try { img = await modImg(url); } catch (e) { img = await modImg(fallback); }   // a missing custom file falls back to the game art
    // cover-crop to the glass's own shape on the cabinet (true-iso quads are narrower than the source art: topper ~3.84:1,
    // belly ~1.24:1, per upright.yaml quad_aspect_on_cabinet), so the warp never stretches the art
    const W = MOD_FLAT[slot], H = Math.round(W / modQuadAspect(MOD.kit.quads.se[slot === "topper" ? "topper" : "belly_glass"]));
    const c = modCanvas(W, H), x = c.getContext("2d");
    const asp = W / H, ia = img.naturalWidth / img.naturalHeight;                         // cover-crop to the slot aspect
    let sw = img.naturalWidth, sh = img.naturalHeight; if (ia > asp) sw = sh * asp; else sh = sw / asp;
    x.imageSmoothingQuality = "high";
    x.drawImage(img, (img.naturalWidth - sw) / 2, (img.naturalHeight - sh) / 2, sw, sh, 0, 0, W, H);
    modGlass(c, 10, 13, slot === "topper" ? 0.14 : 0.12);
    return c;
  })());
  return MOD.flat.get(key);
}
/* Width / height of a TL, TR, BR, BL quad, averaged over opposite edges. */
function modQuadAspect(q) {
  const d = (a, b) => Math.hypot(b[0] - a[0], b[1] - a[1]);
  return (d(q[0], q[1]) + d(q[3], q[2])) / (d(q[0], q[3]) + d(q[1], q[2]));
}
/* Reel window: N reels x 3 rows (or a cluster grid), cream strips with cylinder shading, brass dividers, payline in the LED colour. */
const MOD_SYMS = ["seven", "cherry", "bell", "bar", "diamond", "star", "lemon", "clover"];
function modSymbol(x, kind, cx, cy, s) {
  x.save(); x.translate(cx, cy); x.lineJoin = "round";
  const poly = (pts, fill, line) => { x.beginPath(); pts.forEach(([a, b], i) => (i ? x.lineTo(a * s, b * s) : x.moveTo(a * s, b * s))); x.closePath(); x.fillStyle = fill; x.fill(); if (line) { x.strokeStyle = line; x.lineWidth = s * 0.06; x.stroke(); } };
  if (kind === "seven") { x.font = `bold ${s * 1.05}px Oswald, Impact, sans-serif`; x.textAlign = "center"; x.textBaseline = "middle"; x.lineWidth = s * 0.1; x.strokeStyle = "#5a0a0a"; x.strokeText("7", 0, s * 0.04); x.fillStyle = "#d8262b"; x.fillText("7", 0, s * 0.04); }
  else if (kind === "cherry") { x.strokeStyle = "#2f7a2a"; x.lineWidth = s * 0.07; x.beginPath(); x.moveTo(-s * 0.2, s * 0.12); x.quadraticCurveTo(-s * 0.05, -s * 0.3, s * 0.15, -s * 0.38); x.moveTo(s * 0.2, s * 0.15); x.quadraticCurveTo(s * 0.18, -s * 0.15, s * 0.15, -s * 0.38); x.stroke();
    for (const [a, b] of [[-0.2, 0.22], [0.2, 0.25]]) { x.beginPath(); x.arc(a * s, b * s, s * 0.2, 0, 7); x.fillStyle = "#c8102e"; x.fill(); x.beginPath(); x.arc((a - 0.06) * s, (b - 0.07) * s, s * 0.05, 0, 7); x.fillStyle = "#ffd0d0"; x.fill(); } }
  else if (kind === "bell") { poly([[-0.34, 0.25], [-0.26, -0.05], [-0.18, -0.3], [0, -0.38], [0.18, -0.3], [0.26, -0.05], [0.34, 0.25]], "#e9b720", "#8a5a00"); x.beginPath(); x.arc(0, s * 0.3, s * 0.08, 0, 7); x.fillStyle = "#8a5a00"; x.fill(); }
  else if (kind === "bar") { x.fillStyle = "#16161c"; x.fillRect(-s * 0.42, -s * 0.18, s * 0.84, s * 0.36); x.font = `bold ${s * 0.3}px Oswald, Impact, sans-serif`; x.textAlign = "center"; x.textBaseline = "middle"; x.fillStyle = "#f2e6c8"; x.fillText("BAR", 0, s * 0.01); }
  else if (kind === "diamond") poly([[0, -0.4], [0.32, -0.08], [0, 0.4], [-0.32, -0.08]], "#28b4e6", "#0b4f78");
  else if (kind === "star") { const p = []; for (let i = 0; i < 10; i++) { const r = i % 2 ? 0.17 : 0.4, a = -Math.PI / 2 + i * Math.PI / 5; p.push([Math.cos(a) * r, Math.sin(a) * r]); } poly(p, "#f4c430", "#9a6a00"); }
  else if (kind === "lemon") { x.beginPath(); x.ellipse(0, 0, s * 0.36, s * 0.25, 0.3, 0, 7); x.fillStyle = "#f2d43a"; x.fill(); x.strokeStyle = "#9a8200"; x.lineWidth = s * 0.05; x.stroke(); }
  else { for (const [a, b] of [[0, -0.17], [0.17, 0], [0, 0.17], [-0.17, 0]]) { x.beginPath(); x.arc(a * s, b * s, s * 0.16, 0, 7); x.fillStyle = "#2f9a46"; x.fill(); } }
  x.restore();
}
function modReelCount(g) { const n = Number(g.reels); return Number.isInteger(n) && n >= 3 && n <= 6 ? n : "cluster"; }
function modReelFlat(g, led) {
  const key = "reels|" + g.game + "|" + modReelCount(g) + "|" + led;
  if (MOD.flat.has(key)) return MOD.flat.get(key);
  const q = MOD.kit.quads.se.reel_window, rw = Math.hypot(q[1][0] - q[0][0], q[1][1] - q[0][1]), rh = Math.hypot(q[3][0] - q[0][0], q[3][1] - q[0][1]);
  const W = MOD_FLAT.reels, H = Math.round(W * rh / rw), c = modCanvas(W, H), x = c.getContext("2d");
  let seed = 7; for (const ch of g.game) seed = (seed * 31 + ch.charCodeAt(0)) >>> 0;
  const rnd = () => ((seed = (seed * 1103515245 + 12345) >>> 0) / 4294967296);
  const syms = MOD_SYMS.slice().sort(() => rnd() - 0.5);
  x.fillStyle = "rgb(4,6,14)"; x.fillRect(0, 0, W, H);
  const n = modReelCount(g), pad = 5;
  if (n === "cluster") {                              // cluster-pays grid: 6 x 5 gems, no reel strips
    const cols = 6, rows = 5, cw = (W - 2 * pad) / cols, chh = (H - 2 * pad) / rows;
    x.fillStyle = "rgb(238,226,196)"; x.fillRect(pad, pad, W - 2 * pad, H - 2 * pad);
    for (let r = 0; r < rows; r++) for (let i = 0; i < cols; i++) modSymbol(x, syms[(r * 3 + i * 5) % 4 + 4], pad + (i + 0.5) * cw, pad + (r + 0.5) * chh, Math.min(cw, chh) * 0.9);
  } else {
    const gap = Math.max(3, Math.round(13 / n)), sw = (W - 2 * pad - gap * (n - 1)) / n, sh = H - 2 * pad, cell = sh / 3;
    for (let i = 0; i < n; i++) {
      const x0 = pad + i * (sw + gap);
      x.fillStyle = "rgb(238,226,196)"; x.fillRect(x0, pad, sw, sh);
      for (let r = 0; r < 3; r++) modSymbol(x, syms[(r + i * 2) % syms.length], x0 + sw / 2, pad + (r + 0.5) * cell, Math.min(sw, cell) * 0.9);
      const gr = x.createLinearGradient(0, pad, 0, pad + sh);                             // cylinder shading + highlight band
      for (let t = 0; t <= 20; t++) { const yy = t / 10 - 1, dark = 1 - Math.min(1, Math.max(0.28, 1 - 0.62 * Math.abs(yy) ** 3.2)); gr.addColorStop(t / 20, `rgba(0,0,0,${dark.toFixed(3)})`); }
      x.fillStyle = gr; x.fillRect(x0, pad, sw, sh);
      const hl = x.createLinearGradient(0, pad, 0, pad + sh); hl.addColorStop(0, "rgba(255,255,255,0)"); hl.addColorStop(0.225, "rgba(255,255,255,0.16)"); hl.addColorStop(0.45, "rgba(255,255,255,0)");
      x.fillStyle = hl; x.fillRect(x0, pad, sw, sh);
      x.fillStyle = "rgb(150,110,45)"; x.fillRect(x0 - 1, pad, 1, sh); x.fillRect(x0 + sw, pad, 1, sh);   // brass reel dividers
    }
    x.strokeStyle = led; x.lineWidth = 2; x.beginPath(); x.moveTo(3, H / 2); x.lineTo(W - 3, H / 2); x.stroke();
  }
  const out = modGlass(c, 13, 10, 0.12);
  c.dataset.reels = String(n);
  MOD.flat.set(key, out);
  return out;
}

/* ---- homography: dst quad (TL, TR, BR, BL) -> flat (0,0)-(w,h), same system as the kit's PIL PERSPECTIVE coefficients */
function modHomography(q, w, h) {
  const src = [[0, 0], [w, 0], [w, h], [0, h]], A = [], B = [];
  for (let i = 0; i < 4; i++) {
    const [x, y] = q[i], [u, v] = src[i];
    A.push([x, y, 1, 0, 0, 0, -u * x, -u * y]); B.push(u);
    A.push([0, 0, 0, x, y, 1, -v * x, -v * y]); B.push(v);
  }
  for (let c = 0; c < 8; c++) {                       // Gaussian elimination with partial pivoting
    let p = c; for (let r = c + 1; r < 8; r++) if (Math.abs(A[r][c]) > Math.abs(A[p][c])) p = r;
    [A[c], A[p]] = [A[p], A[c]]; [B[c], B[p]] = [B[p], B[c]];
    for (let r = 0; r < 8; r++) if (r !== c) { const f = A[r][c] / A[c][c]; for (let k = c; k < 8; k++) A[r][k] -= f * A[c][k]; B[r] -= f * B[c]; }
  }
  return B.map((b, i) => b / A[i][i]);
}
function modWarp(out, alpha, flat, quad) {
  const w = flat.width, h = flat.height, F = flat.getContext("2d", { willReadFrequently: true }).getImageData(0, 0, w, h).data;
  const [a, b, c, d, e, f, g, hh] = modHomography(quad, w, h);
  const xs = quad.map((p) => p[0]), ys = quad.map((p) => p[1]);
  const x0 = Math.max(0, Math.floor(Math.min(...xs))), x1 = Math.min(255, Math.ceil(Math.max(...xs))), y0 = Math.max(0, Math.floor(Math.min(...ys))), y1 = Math.min(511, Math.ceil(Math.max(...ys)));
  const S = MOD_SS, n = S * S;
  const tap = (u, v, acc) => {                       // bilinear, premultiplied
    const fx = u - 0.5, fy = v - 0.5, ix = Math.floor(fx), iy = Math.floor(fy), tx = fx - ix, ty = fy - iy;
    for (const [dx, dy, wt] of [[0, 0, (1 - tx) * (1 - ty)], [1, 0, tx * (1 - ty)], [0, 1, (1 - tx) * ty], [1, 1, tx * ty]]) {
      const px = Math.min(w - 1, Math.max(0, ix + dx)), py = Math.min(h - 1, Math.max(0, iy + dy)), k = (py * w + px) * 4, al = F[k + 3] / 255 * wt;
      acc[0] += F[k] / 255 * al; acc[1] += F[k + 1] / 255 * al; acc[2] += F[k + 2] / 255 * al; acc[3] += al;
    }
  };
  for (let py = y0; py <= y1; py++) for (let px = x0; px <= x1; px++) {
    const acc = [0, 0, 0, 0];
    for (let sy = 0; sy < S; sy++) for (let sx = 0; sx < S; sx++) {
      const X = px + (sx + 0.5) / S, Y = py + (sy + 0.5) / S, den = g * X + hh * Y + 1;
      const u = (a * X + b * Y + c) / den, v = (d * X + e * Y + f) / den;
      if (u >= 0 && u < w && v >= 0 && v < h) tap(u, v, acc);
    }
    const A = acc[3] / n; if (A <= 0) continue;
    const i = py * 256 + px, k = A * alpha[i];        // clipped to the cabinet silhouette
    for (let ch = 0; ch < 3; ch++) out[i * 3 + ch] = out[i * 3 + ch] * (1 - k) + (acc[ch] / acc[3]) * k;
  }
}
function modBlur(m, r, passes) {                     // separable box blur (3 passes ~ gaussian)
  const W = 256, H = 512, t = new Float32Array(m.length);
  for (let p = 0; p < passes; p++) {
    for (let y = 0; y < H; y++) { let s = 0; for (let x = -r; x <= r; x++) s += m[y * W + Math.min(W - 1, Math.max(0, x))];
      for (let x = 0; x < W; x++) { t[y * W + x] = s / (2 * r + 1); s += m[y * W + Math.min(W - 1, x + r + 1)] - m[y * W + Math.max(0, x - r)]; } }
    for (let x = 0; x < W; x++) { let s = 0; for (let y = -r; y <= r; y++) s += t[Math.min(H - 1, Math.max(0, y)) * W + x];
      for (let y = 0; y < H; y++) { m[y * W + x] = s / (2 * r + 1); s += t[Math.min(H - 1, y + r + 1) * W + x] - t[Math.max(0, y - r) * W + x]; } }
  }
  return m;
}
function modQuadMask(q) {
  const c = modCanvas(256, 512), x = c.getContext("2d", { willReadFrequently: true });
  x.beginPath(); q.forEach(([a, b], i) => (i ? x.lineTo(a, b) : x.moveTo(a, b))); x.closePath(); x.fillStyle = "#fff"; x.fill();
  const d = x.getImageData(0, 0, 256, 512).data, m = new Float32Array(256 * 512);
  for (let i = 0; i < m.length; i++) m[i] = d[i * 4 + 3] / 255;
  return m;
}

/* ---- one cabinet: returns a blob: URL of the 256x512 PNG */
async function modCompose(g, facing, L) {
  const kit = MOD.kit, files = kit.files[facing];
  const [base, bm, lm] = await Promise.all([files.base, files.body_mask, files.led_mask].map((f) => modImg(kit.path + f)));
  const Bp = modPixels(base, 256, 512), Mp = modPixels(bm, 256, 512), Lp = modPixels(lm, 256, 512);
  const N = 256 * 512, out = new Float32Array(N * 3), alpha = new Float32Array(N);
  const t = modRgb(L.body), lum = 0.299 * t[0] + 0.587 * t[1] + 0.114 * t[2];
  const contrast = lum < 0.35 ? 1 : lum > 0.7 ? 0.45 : 1 - (lum - 0.35) / 0.35 * 0.55;
  const lc = modRgb(L.led);
  for (let i = 0; i < N; i++) {
    const k = i * 4; alpha[i] = Bp[k + 3] / 255;
    let r = Bp[k] / 255, gg = Bp[k + 1] / 255, b = Bp[k + 2] / 255;
    const ba = Mp[k + 3] / 255;
    if (ba > 0) {
      const sh = 1 + (Mp[k] / 64 - 1) * contrast;
      r = r * (1 - ba) + Math.min(1, Math.max(0, t[0] * sh)) * ba; gg = gg * (1 - ba) + Math.min(1, Math.max(0, t[1] * sh)) * ba; b = b * (1 - ba) + Math.min(1, Math.max(0, t[2] * sh)) * ba;
    }
    const la = Lp[k + 3] / 255;
    if (la > 0) {
      const hot = Math.min(1, Math.max(0, (la - 0.85) / 0.15)) * 0.35;
      r = r * (1 - la) + (lc[0] * (1 - hot) + hot) * la; gg = gg * (1 - la) + (lc[1] * (1 - hot) + hot) * la; b = b * (1 - la) + (lc[2] * (1 - hot) + hot) * la;
    }
    out[i * 3] = r; out[i * 3 + 1] = gg; out[i * 3 + 2] = b;
  }
  const q = kit.quads[facing];
  if (q) {
    const sc = modRgb(L.spill);                       // screen spill: soft game-colour glow around each glass, clipped to the cabinet
    for (const [z, st] of [["topper", 0.4], ["reel_window", 0.5], ["belly_glass", 0.35]]) {
      const m = modQuadMask(q[z]), gl = modBlur(Float32Array.from(m), 4, 3);
      for (let i = 0; i < N; i++) { const k = gl[i] * st * (1 - m[i]) * alpha[i]; if (k > 0.002) for (let ch = 0; ch < 3; ch++) out[i * 3 + ch] = out[i * 3 + ch] * (1 - k) + sc[ch] * k; }
    }
    modWarp(out, alpha, await modInsertFlat(L.topper, L.defTopper, "topper"), q.topper);
    modWarp(out, alpha, modReelFlat(g, L.led), q.reel_window);
    modWarp(out, alpha, await modInsertFlat(L.belly, L.defBelly, "belly"), q.belly_glass);
  }
  const c = modCanvas(256, 512), x = c.getContext("2d"), id = x.createImageData(256, 512), d = id.data;
  for (let i = 0; i < N; i++) { const k = i * 4; d[k] = out[i * 3] * 255; d[k + 1] = out[i * 3 + 1] * 255; d[k + 2] = out[i * 3 + 2] * 255; d[k + 3] = Bp[k + 3]; }
  x.putImageData(id, 0, 0);
  const blob = await new Promise((res) => c.toBlob(res, "image/png"));
  return URL.createObjectURL(blob);
}
