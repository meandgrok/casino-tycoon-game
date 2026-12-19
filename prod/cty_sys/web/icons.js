/* Casino Tycoon — the unified icon chip set (Pass 8): one inline SVG glyph for every Theme, Reels and Mechanic tag in
   math/casino-tycoon-tags.csv, plus the four volatility levels guests ask for. Drawn on a 16x16 grid with whole / half-pixel
   geometry so they stay crisp at 12-16 px; colour comes from CSS (currentColor + --ic-bg knockouts), so both looks skin them.
   No external requests. Used on the floor (machine chips), in guest thought bubbles, the catalog, inspector and KPI Review. */
"use strict";
const ICON_DEFS = {
  theme: {
    "Animals": '<circle class="f" cx="4" cy="6.6" r="1.6"/><circle class="f" cx="6.8" cy="3.8" r="1.6"/><circle class="f" cx="9.2" cy="3.8" r="1.6"/><circle class="f" cx="12" cy="6.6" r="1.6"/><path class="f" d="M8 7.6c-2.4 0-4.2 2.6-4.2 4.4 0 1.6 1.4 2 2.4 1.7.8-.2 1.2-.5 1.8-.5s1 .3 1.8.5c1 .3 2.4-.1 2.4-1.7 0-1.8-1.8-4.4-4.2-4.4z"/>',
    "Fruit": '<path class="s" d="M5 10.5C6 6 8 3.5 12 2.5M11 10.5c-.4-3.5-.2-6 1-8"/><circle class="f" cx="5" cy="11.6" r="2.6"/><circle class="f" cx="11" cy="11.6" r="2.6"/>',
    "Luxury": '<path class="f" d="M2 5l3 3 3-5 3 5 3-3-1.2 7H3.2z"/><rect class="f" x="3" y="13" width="10" height="1.7" rx=".5"/>',
    "Asian": '<path class="s" d="M8 .8v1.6M8 13.6v1.6"/><rect class="f" x="5" y="2.2" width="6" height="1.5" rx=".4"/><rect class="f" x="5" y="12.3" width="6" height="1.5" rx=".4"/><ellipse class="f" cx="8" cy="8" rx="5.2" ry="4.3"/><path class="k" d="M8 3.9v8.2M5.4 4.6c-1 2-1 4.8 0 6.8M10.6 4.6c1 2 1 4.8 0 6.8"/>',
    "Egypt": '<path class="f" d="M8 2.2l6.8 11.6H1.2z"/><path class="k" d="M8 2.2L6.2 13.8M4 9.2h6.4"/>',
    "Fantasy": '<path class="f" d="M1.8 14.6V5.8h1.7v1.6h1.6V5.8h1.6v2.1h2.6V5.8h1.6v1.6h1.6V5.8h1.7v8.8H9.6v-3a1.6 1.6 0 0 0-3.2 0v3z"/><path class="s" d="M8 7.4V1.6l2.4 1-2.4 1"/>',
    "Adventure": '<circle class="s" cx="8" cy="8" r="6.2"/><path class="f" d="M11 5L9 9 5 11l2-4z"/>',
    "Mythology": '<path class="f" d="M8 1l6.5 3.4H1.5z"/><path class="f" d="M3.6 5.4h1.7v6.8H3.6zM7.15 5.4h1.7v6.8h-1.7zM10.7 5.4h1.7v6.8h-1.7zM2.2 12.8h11.6v1.2H2.2zM1.5 14.2h13v1.2h-13z"/>',
    "Gems": '<path class="f" d="M4.4 2.4h7.2L15 6.6 8 14.6 1 6.6z"/><path class="k" d="M1.2 6.6h13.6M6 2.6 5 6.6l3 7.6 3-7.6-1-4"/>',
    "Magic": '<path class="s2" d="M2.8 13.4 9.6 6.6"/><path class="f" d="M11.6 1.2l.9 2 2 .9-2 .9-.9 2-.9-2-2-.9 2-.9z"/><circle class="f" cx="4.6" cy="4" r="1"/><circle class="f" cx="13.2" cy="10.2" r="1"/>',
    "Food": '<path class="f" d="M2 7.2a6 4.6 0 0 1 12 0z"/><rect class="f" x="1.4" y="8.3" width="13.2" height="1.9" rx=".95"/><path class="f" d="M2.4 11.3h11.2v.7a2.1 2.1 0 0 1-2.1 2.1h-7A2.1 2.1 0 0 1 2.4 12z"/>',
    "Ocean": '<path class="s" d="M.9 5.6c1.5-1.6 3-1.6 4.5 0s3 1.6 4.5 0 3-1.6 4.5 0M.9 10.4c1.5-1.6 3-1.6 4.5 0s3 1.6 4.5 0 3-1.6 4.5 0"/>',
    "Crime": '<path class="f" d="M.9 5.8c2.1-1.3 4.6-1.3 7.1.4 2.5-1.7 5-1.7 7.1-.4 0 2.8-1.3 5-3.7 5-1.7 0-2.6-1.2-3.4-2.3-.8 1.1-1.7 2.3-3.4 2.3-2.4 0-3.7-2.2-3.7-5z"/><ellipse class="kf" cx="4.6" cy="7.5" rx="1.5" ry=".95"/><ellipse class="kf" cx="11.4" cy="7.5" rx="1.5" ry=".95"/>',
    "Horror": '<path class="f" d="M2.8 14.8V7a5.2 5.2 0 0 1 10.4 0v7.8l-1.75-1.4-1.75 1.4L8 13.4l-1.7 1.4-1.75-1.4z"/><circle class="kf" cx="6.2" cy="7.2" r="1.1"/><circle class="kf" cx="9.8" cy="7.2" r="1.1"/>',
    "Fishing": '<path class="f" d="M1.2 8c2.1-3.1 5.7-4.1 8.8-2.3l3.8-2.5v9.6L10 10.3C6.9 12.1 3.3 11.1 1.2 8z"/><circle class="kf" cx="4.8" cy="7.4" r=".95"/>',
    "Space": '<path class="f" d="M8 .9c2.5 1.9 3.6 4.8 3.1 8.3l1.9 2.4-1.1 2.2-2.1-1.3H6.2l-2.1 1.3L3 11.6l1.9-2.4C4.4 5.7 5.5 2.8 8 .9z"/><circle class="kf" cx="8" cy="6.1" r="1.35"/>',
    "Jungle": '<path class="f" d="M1.6 14.4C1.6 7 5.8 2.2 14.4 1.6c-.6 8.6-5.4 12.8-12.8 12.8z"/><path class="k" d="M2.2 13.8 10.2 5.8M5.4 10.6V7.4M7.8 8.2h3"/>',
    "Christmas": '<path class="f" d="M8 .8l4.2 5.1h-2l3.7 4.6h-2.5l3.1 3.6H1.5l3.1-3.6H2.1l3.7-4.6h-2z"/><rect class="f" x="7" y="14.1" width="2" height="1.6"/>',
    "Wild West": '<path class="f" d="M4.9 9.3c0-3.1.6-5.9 1.9-5.9.6 0 .8.6 1.2.6s.6-.6 1.2-.6c1.3 0 1.9 2.8 1.9 5.9z"/><path class="f" d="M.8 8.9c1 2 3.7 3.1 7.2 3.1s6.2-1.1 7.2-3.1c-1.3.5-2.5.7-3.6.7H4.4c-1.1 0-2.3-.2-3.6-.7z"/>',
    "Sports": '<circle class="s" cx="8" cy="8" r="6.3"/><path class="s" d="M1.7 8h12.6M8 1.7v12.6M3.6 3.6c2.4 2.4 2.4 6.4 0 8.8M12.4 3.6c-2.4 2.4-2.4 6.4 0 8.8"/>',
    "Pirates": '<circle class="s" cx="8" cy="3" r="1.5"/><path class="s" d="M8 4.5v10.2M4.8 7h6.4M2.4 9.8c.5 2.9 2.8 4.9 5.6 4.9s5.1-2 5.6-4.9"/>',
    "Irish": '<circle class="f" cx="8" cy="4.5" r="2.7"/><circle class="f" cx="4.8" cy="8.6" r="2.7"/><circle class="f" cx="11.2" cy="8.6" r="2.7"/><path class="s" d="M8 8.6c0 3 .8 4.9 2.3 6.2"/>',
    "Cats": '<path class="f" d="M2.4 2.2l3.1 3.1c1.6-.6 3.4-.6 5 0l3.1-3.1V9c0 3.1-2.6 5.2-5.6 5.2S2.4 12.1 2.4 9z"/><circle class="kf" cx="6" cy="8.7" r=".95"/><circle class="kf" cx="10" cy="8.7" r=".95"/><path class="k" d="M7.2 11h1.6"/>',
    "Vikings": '<path class="f" d="M3.5 10.2a4.5 4.5 0 0 1 9 0v1.1h-9z"/><rect class="f" x="2.7" y="11.3" width="10.6" height="1.9" rx=".5"/><path class="f" d="M3.6 9.4C1.5 8.6.9 6.1 1.5 3.6c.6 1.9 1.4 2.9 3.1 3.5zM12.4 9.4c2.1-.8 2.7-3.3 2.1-5.8-.6 1.9-1.4 2.9-3.1 3.5z"/>',
    "Aztec": '<path class="f" d="M6 2.2h4v2.6h1.7v2.6h1.7V10h1.7v3.8H.9V10h1.7V7.4h1.7V4.8H6z"/><path class="k" d="M8 5v8.8"/>',
  },
  mech: {
    "Free Spins": '<path class="s2" d="M13.2 8.2A5.2 5.2 0 1 1 11.6 4.4"/><path class="f" d="M14.4 1.4v5.2H9.2z"/>',
    "Hold & Spin": '<rect class="f" x="2.8" y="7" width="10.4" height="7.8" rx="1.6"/><path class="s2" d="M5.2 7V5.1a2.8 2.8 0 0 1 5.6 0V7"/><circle class="kf" cx="8" cy="10.8" r="1.2"/>',
    "Three-Pot": '<path class="f" d="M.9 8.6h4.4l-.5 5.6H1.4zM5.8 6.2h4.4l-.5 8H6.3zM10.7 8.6h4.4l-.5 5.6h-3.4z"/><circle class="f" cx="3.1" cy="6.9" r="1.1"/><circle class="f" cx="8" cy="4.5" r="1.1"/><circle class="f" cx="12.9" cy="6.9" r="1.1"/>',
    "Cascading": '<rect class="f" x="1.6" y="1.4" width="4.4" height="4.4" rx=".9"/><rect class="f" x="1.6" y="10.2" width="4.4" height="4.4" rx=".9"/><rect class="f" x="9.6" y="4.4" width="4.4" height="4.4" rx=".9"/><path class="s" d="M11.8 10.4v4.4M10.2 13.2l1.6 1.6 1.6-1.6"/>',
    "Expanding Wilds": '<rect class="f" x="5.6" y="4.4" width="4.8" height="7.2" rx="1"/><path class="s" d="M8 3.4V.9M6.4 2.4 8 .9l1.6 1.5M8 12.6v2.5M6.4 13.6 8 15.1l1.6-1.5"/>',
    "Multipliers": '<path class="s3" d="M3.6 3.6l8.8 8.8M12.4 3.6l-8.8 8.8"/>',
    "Sticky Wilds": '<path class="f" d="M5.4 1.2h5.2l-.8 4.4 2.4 2.9H3.8l2.4-2.9z"/><path class="s" d="M8 8.6v6.4"/>',
    "Pick Bonus": '<rect class="f" x="1.8" y="6.2" width="12.4" height="3.2" rx=".6"/><rect class="f" x="2.8" y="9.6" width="10.4" height="5.2" rx=".6"/><path class="k" d="M8 6.2v8.6"/><path class="s" d="M8 6.2C6.5 2.7 3.4 3.2 4.4 5.1 5.1 6.2 8 6.2 8 6.2zm0 0c1.5-3.5 4.6-3 3.6-1.1C10.9 6.2 8 6.2 8 6.2z"/>',
    "Ways / Megaways": '<path class="s" d="M1.4 8h4.2l3.2-4.6h4.4M5.6 8l3.2 4.6h4.4M5.6 8h7.6"/><path class="f" d="M15.2 3.4l-2.4 1.6V1.8zM15.2 8l-2.4 1.6V6.4zM15.2 12.6l-2.4 1.6V11z"/>',
    "Progressive": '<rect class="f" x="1.4" y="10.2" width="3.2" height="4.6" rx=".5"/><rect class="f" x="6.4" y="7" width="3.2" height="7.8" rx=".5"/><rect class="f" x="11.4" y="3.6" width="3.2" height="11.2" rx=".5"/><path class="s" d="M1.6 6.6 5.8 2.8l2.2 1.4 3.4-3"/>',
    "Wilds": '<path class="f" d="M8 .9l2.15 4.4 4.85.7-3.5 3.4.85 4.8L8 11.9 3.65 14.2l.85-4.8L1 6l4.85-.7z"/>',
  },
  reels: {
    "3-Reel": 3, "4-Reel": 4, "5-Reel": 5, "6-Reel": 6,
    "Cluster": '<rect class="s" x="1.2" y="1.2" width="13.6" height="13.6" rx="2.6"/><circle class="f" cx="5" cy="5" r="1.3"/><circle class="f" cx="8" cy="5" r="1.3"/><circle class="f" cx="11" cy="5" r="1.3"/><circle class="f" cx="5" cy="8" r="1.3"/><circle class="f" cx="8" cy="8" r="1.3"/><circle class="f" cx="11" cy="8" r="1.3"/><circle class="f" cx="5" cy="11" r="1.3"/><circle class="f" cx="8" cy="11" r="1.3"/><circle class="f" cx="11" cy="11" r="1.3"/>',
  },
  vol: { "Low": 1, "Med": 2, "Med-High": 3, "High": 4 },
};
const ICON_KIND_NAME = { theme: "Theme", reels: "Reels", mech: "Mechanic", vol: "Volatility" };
/* Reel counts: a reel-window frame with the count stamped in it. Volatility: a four-bar meter with that many bars lit. */
function iconBody(kind, key) {
  const d = ICON_DEFS[kind] && ICON_DEFS[kind][key];
  if (d === undefined) return null;
  if (kind === "reels" && typeof d === "number") {
    let bars = "";
    for (let i = 1; i < d; i++) { const x = 1.2 + (13.6 * i) / d; bars += '<path class="k" d="M' + x.toFixed(2) + ' 2.3v2.1M' + x.toFixed(2) + ' 11.6v2.1"/>'; }
    return '<rect class="f" x="1.2" y="1.2" width="13.6" height="13.6" rx="2.6"/>' + bars + '<text class="t" x="8" y="11.9" text-anchor="middle">' + d + '</text>';
  }
  if (kind === "vol") {
    let s = "";
    for (let i = 0; i < 4; i++) { const h = 3.4 + i * 3.4; s += '<rect class="' + (i < d ? "f" : "o") + '" x="' + (1 + i * 3.6).toFixed(1) + '" y="' + (14.8 - h).toFixed(1) + '" width="2.8" height="' + h.toFixed(1) + '" rx=".6"/>'; }
    return s;
  }
  return d;
}
function iconSvg(kind, key) {
  const b = iconBody(kind, key);
  return b === null ? "" : '<svg class="ico" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" focusable="false">' + b + "</svg>";
}
const iconEsc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
/* One chip: <span class="ic ic-theme" data-kind data-key title="Theme: Fantasy">svg</span>. state: "", "hit", "miss". */
function iconChip(kind, key, state = "", title = "") {
  if (iconBody(kind, key) === null) return "";
  const t = title || ICON_KIND_NAME[kind] + ": " + key;
  return '<span class="ic ic-' + kind + (state ? " " + state : "") + '" data-kind="' + kind + '" data-key="' + iconEsc(key) + '" title="' + iconEsc(t) + '">' + iconSvg(kind, key) + "</span>";
}
const reelKey = (n) => (Number.isInteger(Number(n)) && Number(n) >= 3 && Number(n) <= 6 ? Number(n) + "-Reel" : "Cluster");
/* A cabinet's identity as chips: theme(s), reel count, mechanic(s). */
function gameChips(g, cls = "") {
  const parts = [iconChip("theme", g.theme1)];
  if (g.theme2) parts.push(iconChip("theme", g.theme2));
  parts.push(iconChip("reels", reelKey(g.reels)));
  for (const m of g.mechanics || []) parts.push(iconChip("mech", m));
  return '<span class="icset' + (cls ? " " + cls : "") + '">' + parts.join("") + "</span>";
}
function gameChipTitle(g) {
  return [g.theme1, g.theme2].filter(Boolean).join(" + ") + " · " + reelKey(g.reels).replace("-", " ") + " · " + (g.mechanics || []).join(", ");
}
if (typeof module !== "undefined") module.exports = { ICON_DEFS, iconBody, iconSvg, iconChip, gameChips, reelKey };
