/* casinoTYCOON — Single Asset Mapping File (Three-Quarter Look)
 * Swap any placeholder entry here to a production PNG path from Lilah's asset pack
 * without touching app.js or CSS.
 */
(function () {
  const TQ = "/web/assets/three-quarter";

  function svgDataUrl(svg) {
    return "data:image/svg+xml;utf8," + encodeURIComponent(svg.trim());
  }

  // Crisp vector mood bubbles matching Lilah's v1 look sheet (Panel 4)
  const BUBBLE_WRAP = (inner) => svgDataUrl(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 72">' +
    '<defs><linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#FFF9EC"/><stop offset="100%" stop-color="#F7E5C0"/></linearGradient></defs>' +
    '<path d="M32 68 L23 55 H16 C8 55 4 49 4 42 V18 C4 9 10 4 18 4 H46 C54 4 60 9 60 18 V42 C60 49 56 55 48 55 H41 Z" fill="url(#bg)" stroke="#6B3A14" stroke-width="4" stroke-linejoin="round"/>' +
    '<path d="M18 8 H46 C52 8 56 12 56 18 V41 C56 47 52 51 46 51 H39 L32 61 L25 51 H18 C12 51 8 47 8 41 V18 C8 12 12 8 18 8 Z" fill="none" stroke="#F6C85A" stroke-width="2"/>' +
    inner + '</svg>'
  );

  const BUBBLES = {
    happy: BUBBLE_WRAP(
      '<path d="M32 43 C32 43 16 33 16 23 C16 17.5 20.5 14 25 14 C28.2 14 30.8 15.8 32 18.2 C33.2 15.8 35.8 14 39 14 C43.5 14 48 17.5 48 23 C48 33 32 43 32 43 Z" fill="#FF4F87" stroke="#8C1842" stroke-width="2.5" stroke-linejoin="round"/>' +
      '<ellipse cx="23.5" cy="21" rx="3.2" ry="2" transform="rotate(-25 23.5 21)" fill="#FFD1E1" opacity="0.8"/>'
    ),
    bored: BUBBLE_WRAP(
      '<circle cx="32" cy="29.5" r="15" fill="#F6C85A" stroke="#7A4912" stroke-width="2.5"/>' +
      '<line x1="22" y1="26" x2="29" y2="26" stroke="#532B0A" stroke-width="3" stroke-linecap="round"/>' +
      '<line x1="35" y1="26" x2="42" y2="26" stroke="#532B0A" stroke-width="3" stroke-linecap="round"/>' +
      '<line x1="25" y1="36" x2="39" y2="36" stroke="#532B0A" stroke-width="3" stroke-linecap="round"/>'
    ),
    jackpot: BUBBLE_WRAP(
      '<polygon points="32,12 35.4,20.5 44.5,21.2 37.5,27 39.7,36 32,31.2 24.3,36 26.5,27 19.5,21.2 28.6,20.5" fill="#F6C85A" stroke="#8B4D0E" stroke-width="2.2" stroke-linejoin="round"/>' +
      '<polygon points="17,28 18.8,32.5 23.5,33 19.8,36 21,40.8 17,38.2 13,40.8 14.2,36 10.5,33 15.2,32.5" fill="#FFD966" stroke="#8B4D0E" stroke-width="1.6" stroke-linejoin="round"/>' +
      '<polygon points="47,28 48.8,32.5 53.5,33 49.8,36 51,40.8 47,38.2 43,40.8 44.2,36 40.5,33 45.2,32.5" fill="#FFD966" stroke="#8B4D0E" stroke-width="1.6" stroke-linejoin="round"/>'
    ),
    drink: BUBBLE_WRAP(
      '<path d="M18 16 H46 L34 31 V42 H41 V45 H23 V42 H30 V31 Z" fill="#FF4F87" stroke="#6E1938" stroke-width="2.4" stroke-linejoin="round"/>' +
      '<path d="M22 18 H42 L32 29 Z" fill="#FF8DB1" opacity="0.7"/>' +
      '<circle cx="38" cy="18" r="3.5" fill="#38D1B8" stroke="#165C52" stroke-width="1.6"/>' +
      '<line x1="36" y1="22" x2="43" y2="11" stroke="#F6C85A" stroke-width="2.2" stroke-linecap="round"/>'
    ),
  };

  const PROPS = {
    padlock: svgDataUrl(
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48">' +
      '<path d="M15 21 V15 C15 9.5 19 6 24 6 C29 6 33 9.5 33 15 V21" fill="none" stroke="#F6C85A" stroke-width="4.5" stroke-linecap="round"/>' +
      '<rect x="10" y="20" width="28" height="22" rx="5" fill="#F6C85A" stroke="#5E360A" stroke-width="2.8"/>' +
      '<circle cx="24" cy="29" r="3.2" fill="#2E153F"/>' +
      '<path d="M22.5 31 L25.5 31 L26.2 37 H21.8 Z" fill="#2E153F"/>' +
      '</svg>'
    ),
    chandelier: svgDataUrl(
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 76">' +
      '<line x1="60" y1="0" x2="60" y2="18" stroke="#F6C85A" stroke-width="4"/>' +
      '<path d="M20 34 Q60 12 100 34 Q60 56 20 34 Z" fill="#FF4F87" fill-opacity="0.22"/>' +
      '<path d="M24 30 Q60 44 96 30" fill="none" stroke="#F6C85A" stroke-width="3.5"/>' +
      '<path d="M36 22 Q60 32 84 22" fill="none" stroke="#C89B4C" stroke-width="2.5"/>' +
      '<circle cx="26" cy="27" r="5" fill="#FFF3DE" stroke="#F6C85A" stroke-width="2"/>' +
      '<circle cx="43" cy="33" r="5" fill="#FFF3DE" stroke="#F6C85A" stroke-width="2"/>' +
      '<circle cx="60" cy="36" r="6" fill="#FFF3DE" stroke="#F6C85A" stroke-width="2"/>' +
      '<circle cx="77" cy="33" r="5" fill="#FFF3DE" stroke="#F6C85A" stroke-width="2"/>' +
      '<circle cx="94" cy="27" r="5" fill="#FFF3DE" stroke="#F6C85A" stroke-width="2"/>' +
      '<path d="M34 36 L34 48 M48 40 L48 54 M60 42 L60 58 M72 40 L72 54 M86 36 L86 48" stroke="#FF8DB1" stroke-width="2.2" stroke-linecap="round"/>' +
      '<circle cx="34" cy="50" r="2.6" fill="#FFF3DE"/><circle cx="48" cy="56" r="2.6" fill="#FFF3DE"/><circle cx="60" cy="60" r="3" fill="#FFF3DE"/><circle cx="72" cy="56" r="2.6" fill="#FFF3DE"/><circle cx="86" cy="50" r="2.6" fill="#FFF3DE"/>' +
      '</svg>'
    ),
    stanchion: svgDataUrl(
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 180 56">' +
      '<ellipse cx="22" cy="48" rx="14" ry="5" fill="#1A0A28" opacity="0.5"/>' +
      '<ellipse cx="158" cy="48" rx="14" ry="5" fill="#1A0A28" opacity="0.5"/>' +
      '<path d="M24 18 Q90 44 156 18" fill="none" stroke="#9E1A3E" stroke-width="7" stroke-linecap="round"/>' +
      '<path d="M24 18 Q90 44 156 18" fill="none" stroke="#E63B3B" stroke-width="3.2" stroke-linecap="round"/>' +
      '<rect x="18" y="14" width="8" height="33" rx="3" fill="#F6C85A" stroke="#7A4912" stroke-width="2"/>' +
      '<circle cx="22" cy="11" r="6" fill="#F6C85A" stroke="#7A4912" stroke-width="2"/>' +
      '<rect x="154" y="14" width="8" height="33" rx="3" fill="#F6C85A" stroke="#7A4912" stroke-width="2"/>' +
      '<circle cx="158" cy="11" r="6" fill="#F6C85A" stroke="#7A4912" stroke-width="2"/>' +
      '</svg>'
    ),
    cashier: "/pieces/floor_cashier-booth-256x512.png",
    palm: "/pieces/floor_palm-256x512.png",
  };

  window.CT_ASSETS = {
    source: {
      cabinets: "lilah-production-png",
      stools: "lilah-production-png",
      signs: "lilah-production-png",
      bubbles: "lilah-production-png",
      props: "lilah-production-png",
      patrons: "lilah-walking-png; front-facing-seated-regenerated",
      floor: "lilah-production-png",
    },
    cabinets: {
      fruit: {
        label: "Classic Fruit",
        idle: TQ + "/cabinets/cabinet_fruit_idle_2x.png",
        lit: TQ + "/cabinets/cabinet_fruit_lit_2x.png",
      },
      wheel: {
        label: "Wheel-Topper",
        idle: TQ + "/cabinets/cabinet_wheel_idle_2x.png",
        lit: TQ + "/cabinets/cabinet_wheel_lit_2x.png",
      },
      buffalo: {
        label: "Buffalo Video",
        idle: TQ + "/cabinets/cabinet_buffalo_idle_2x.png",
        lit: TQ + "/cabinets/cabinet_buffalo_lit_2x.png",
      },
      dragon: {
        label: "Dragon & Gold",
        idle: TQ + "/cabinets/cabinet_dragon_idle_2x.png",
        lit: TQ + "/cabinets/cabinet_dragon_lit_2x.png",
      },
      pharaoh: {
        label: "Pharaoh",
        idle: TQ + "/cabinets/cabinet_pharaoh_idle_2x.png",
        lit: TQ + "/cabinets/cabinet_pharaoh_lit_2x.png",
      },
      progressive: {
        label: "Progressive",
        idle: TQ + "/cabinets/cabinet_progressive_idle_2x.png",
        lit: TQ + "/cabinets/cabinet_progressive_lit_2x.png",
      },
    },
    stools: {
      default: TQ + "/stools/stool_2x.png",
    },
    signs: {
      progressive_empty: TQ + "/signs/sign_progressive_ticker_empty_2x.png",
      progressive_lights: TQ + "/signs/sign_progressive_ticker_lights_2x.png",
      carousel_marquee: TQ + "/signs/sign_carousel_marquee_2x.png",
    },
    bubbles: {
      happy: BUBBLES.happy,
      bored: BUBBLES.bored,
      jackpot: TQ + "/bubbles/bubble_jackpot_2x.png",
      drink: TQ + "/bubbles/bubble_drink_2x.png",
    },
    props: {
      padlock: PROPS.padlock,
      chandelier: TQ + "/floor/chandelier_2x.png",
      stanchion: PROPS.stanchion,
      cashier: TQ + "/floor/cashier_cage_2x.png",
      palm: TQ + "/floor/plant_palm_2x.png",
      flowers: TQ + "/floor/plant_flowers_2x.png",
      rope_post: TQ + "/floor/rope_post_2x.png",
      rope_segment: TQ + "/floor/rope_segment_2x.png",
      locked_spot_4: TQ + "/floor/locked_spot_4cell_2x.png",
      locked_spot_1: TQ + "/floor/locked_spot_1cell_2x.png",
    },
    floor: {
      carpet_burgundy: TQ + "/floor/carpet_tile_2x2cells_2x.png",
      wall_back: TQ + "/floor/wall_back_straight_2x.png",
      wall_corner_left: TQ + "/floor/wall_corner_back_left_2x.png",
      wall_corner_right: TQ + "/floor/wall_corner_back_right_2x.png",
      wall_side_left: TQ + "/floor/wall_side_left_2x.png",
      wall_side_right: TQ + "/floor/wall_side_right_2x.png",
    },
    patrons: {
      "Grandma": {
        seated: TQ + "/patrons/patron_granny_seated_front_2x.png",
        down: [TQ + "/patrons/patron_granny_walk_down_00_2x.png", TQ + "/patrons/patron_granny_walk_down_01_2x.png", TQ + "/patrons/patron_granny_walk_down_02_2x.png"],
        up: [TQ + "/patrons/patron_granny_walk_up_00_2x.png", TQ + "/patrons/patron_granny_walk_up_01_2x.png", TQ + "/patrons/patron_granny_walk_up_02_2x.png"],
      },
      "Tourist": {
        seated: TQ + "/patrons/patron_tourist_seated_front_2x.png",
        down: [TQ + "/patrons/patron_tourist_walk_down_00_2x.png", TQ + "/patrons/patron_tourist_walk_down_01_2x.png", TQ + "/patrons/patron_tourist_walk_down_02_2x.png"],
        up: [TQ + "/patrons/patron_tourist_walk_up_00_2x.png", TQ + "/patrons/patron_tourist_walk_up_01_2x.png", TQ + "/patrons/patron_tourist_walk_up_02_2x.png"],
      },
      "High Roller": {
        seated: TQ + "/patrons/patron_highroller_seated_front_2x.png",
        down: [TQ + "/patrons/patron_highroller_walk_down_00_2x.png", TQ + "/patrons/patron_highroller_walk_down_01_2x.png", TQ + "/patrons/patron_highroller_walk_down_02_2x.png"],
        up: [TQ + "/patrons/patron_highroller_walk_up_00_2x.png", TQ + "/patrons/patron_highroller_walk_up_01_2x.png", TQ + "/patrons/patron_highroller_walk_up_02_2x.png"],
      },
      "Whale": {
        seated: TQ + "/patrons/patron_whale_seated_front_2x.png",
        down: [TQ + "/patrons/patron_whale_walk_down_00_2x.png", TQ + "/patrons/patron_whale_walk_down_01_2x.png", TQ + "/patrons/patron_whale_walk_down_02_2x.png"],
        up: [TQ + "/patrons/patron_whale_walk_up_00_2x.png", TQ + "/patrons/patron_whale_walk_up_01_2x.png", TQ + "/patrons/patron_whale_walk_up_02_2x.png"],
      },
      "Influencer": {
        seated: TQ + "/patrons/patron_influencer_seated_front_2x.png",
        down: [TQ + "/patrons/patron_influencer_walk_down_00_2x.png", TQ + "/patrons/patron_influencer_walk_down_01_2x.png", TQ + "/patrons/patron_influencer_walk_down_02_2x.png"],
        up: [TQ + "/patrons/patron_influencer_walk_up_00_2x.png", TQ + "/patrons/patron_influencer_walk_up_01_2x.png", TQ + "/patrons/patron_influencer_walk_up_02_2x.png"],
      },
      "Regular": {
        seated: TQ + "/patrons/patron_regular_seated_front_2x.png",
        down: [TQ + "/patrons/patron_regular_walk_down_00_2x.png", TQ + "/patrons/patron_regular_walk_down_01_2x.png", TQ + "/patrons/patron_regular_walk_down_02_2x.png"],
        up: [TQ + "/patrons/patron_regular_walk_up_00_2x.png", TQ + "/patrons/patron_regular_walk_up_01_2x.png", TQ + "/patrons/patron_regular_walk_up_02_2x.png"],
      },
    },
    hud: {
      panel: TQ + "/hud/hud_panel_frame_1x.png",
      button_normal: TQ + "/hud/hud_button_normal_2x.png",
      button_hover: TQ + "/hud/hud_button_hover_2x.png",
      button_pressed: TQ + "/hud/hud_button_pressed_2x.png",
      pill: TQ + "/hud/hud_pill_2x.png",
      stat_chip: TQ + "/hud/hud_stat_chip_2x.png",
    },
    anchors: {
      cabinet_seat: [80, 264],
      patron_seat: [64, 132],
    },
    patronLook(g) {
      if (!g) return "Tourist";
      if (g.arch === "Regular" || g.arch === "regular") return "Regular";
      // Cosmetic variation only: keep each guest's existing economic archetype.
      if (g.arch === "Tourist" && Number.isInteger(g.id) && g.id % 3 === 1) return "Regular";
      if (g.returning && Number.isInteger(g.id) && g.id % 2 === 0) return "Regular";
      return g.arch;
    },
    patronSrc(arch, seated, dir, frame) {
      const p = this.patrons[arch] || this.patrons["Tourist"];
      if (seated) return p.seated;
      const arr = dir === "up" ? p.up : p.down;
      return arr[Math.abs(frame || 0) % arr.length];
    },
    tropeForGame(game, m) {
      const t = m && m.trope;
      if (t && this.cabinets[t]) return t;
      const map = {
        "Static Hour": "fruit",
        "Hot Dog Jackpot": "wheel",
        "Dolphin Reef": "buffalo",
        "Wire Garden": "buffalo",
        "Night Market": "dragon",
        "Lost & Found": "pharaoh",
        "Dust Archive": "pharaoh",
        "Moon Pawnshop": "progressive",
      };
      return map[game] || "fruit";
    },
    cabinetSrc(game, m, lit) {
      const t = this.tropeForGame(game, m);
      const entry = this.cabinets[t] || this.cabinets.fruit;
      return lit ? entry.lit : entry.idle;
    },
  };
  for (const [name, src] of Object.entries(window.CT_ASSETS.hud)) {
    document.documentElement.style.setProperty("--ct-hud-" + name.replace(/_/g, "-"), 'url("' + src + '")');
  }
})();
