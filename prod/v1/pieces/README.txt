CASINO TYCOON (working title) - starter UI/prop kit v1
Working filenames only. Final naming is not picked yet. No locked game name.

Groups: ui_ (widgets, panels, icons, theme art), floor_ (iso tiles, signs, decor, guests), cabinet_ (slot cabinets), promo_ (ad/promo props).
All PNG RGBA. UI is flat: no baked drop shadows or lighting. 9-slice pieces have 16px corners unless noted.
Screen scale: UI pieces are 1:1 at 1920x1080. World scale: iso tile 256x128; cabinets 256x512 bottom-center on a tile; 128x256 = half size used on the floor screen.
Code-drawn pieces have real, correctly spelled type. Generated illustrations carry no text.
Numbers on screens are mock examples, not a math model.

FILE | WHAT | SIZE | SCREENS
ui_panel-9slice.png | Main window/panel body, navy with steel border | 64x64 | ct_v1_01_develop, ct_v1_02_floor, ct_v1_03_promos, ct_v1_04_cabinet | 16px each edge
ui_panel-accent-9slice.png | Panel with amber border, for selected/feature panels | 64x64 | ct_v1_01_develop, ct_v1_03_promos, ct_v1_04_cabinet | 16px each edge
ui_panel-inset-9slice.png | Dark inset well behind lists/tables | 64x64 | ct_v1_01_develop, ct_v1_03_promos, ct_v1_04_cabinet | 16px each edge
ui_button-primary-9slice.png | Primary amber button (blank) | 64x64 | ct_v1_01_develop, ct_v1_02_floor, ct_v1_03_promos, ct_v1_04_cabinet | 16px each edge
ui_button-secondary-9slice.png | Secondary dark button (blank) | 64x64 | ct_v1_02_floor, ct_v1_04_cabinet | 16px each edge
ui_button-toggle-on-9slice.png | Toolbar/tab button, active | 64x64 | ct_v1_02_floor | 16px each edge
ui_topbar-tile.png | Top bar background, tiles horizontally, amber underline | 64x64 | ct_v1_01_develop, ct_v1_02_floor, ct_v1_03_promos, ct_v1_04_cabinet | stretch horizontally
ui_table-header-cell.png | Spreadsheet column header cell, stretch to any size | 64x64 | ct_v1_01_develop, ct_v1_03_promos | stretch
ui_table-row-cell-a.png | Spreadsheet row cell, alternate a, 1px bottom grid line | 64x64 | ct_v1_01_develop, ct_v1_03_promos, ct_v1_04_cabinet | stretch
ui_table-row-cell-b.png | Spreadsheet row cell, alternate b, 1px bottom grid line | 64x64 | ct_v1_01_develop, ct_v1_03_promos, ct_v1_04_cabinet | stretch
ui_table-row-selected.png | Spreadsheet row, selected/highlight | 64x64 | ct_v1_01_develop | stretch
ui_chip-ways-on.png | Mechanic chip "Ways", selected | 256x64 | ct_v1_01_develop
ui_chip-ways-off.png | Mechanic chip "Ways", unselected | 256x64 | ct_v1_01_develop
ui_chip-paylines-on.png | Mechanic chip "Paylines", selected | 256x64 | ct_v1_01_develop
ui_chip-paylines-off.png | Mechanic chip "Paylines", unselected | 256x64 | ct_v1_01_develop
ui_chip-cascades-on.png | Mechanic chip "Cascades", selected | 256x64 | ct_v1_01_develop
ui_chip-cascades-off.png | Mechanic chip "Cascades", unselected | 256x64 | ct_v1_01_develop
ui_chip-clusters-on.png | Mechanic chip "Clusters", selected | 256x64 | ct_v1_01_develop
ui_chip-clusters-off.png | Mechanic chip "Clusters", unselected | 256x64 | ct_v1_01_develop
ui_chip-hold-and-spin-on.png | Mechanic chip "Hold & Spin", selected | 256x64 | ct_v1_01_develop
ui_chip-hold-and-spin-off.png | Mechanic chip "Hold & Spin", unselected | 256x64 | ct_v1_01_develop
ui_chip-free-spins-on.png | Mechanic chip "Free Spins", selected | 256x64 | ct_v1_01_develop
ui_chip-free-spins-off.png | Mechanic chip "Free Spins", unselected | 256x64 | ct_v1_01_develop
ui_chip-wilds-on.png | Mechanic chip "Wilds", selected | 256x64 | ct_v1_01_develop
ui_chip-wilds-off.png | Mechanic chip "Wilds", unselected | 256x64 | ct_v1_01_develop
ui_chip-multipliers-on.png | Mechanic chip "Multipliers", selected | 256x64 | ct_v1_01_develop
ui_chip-multipliers-off.png | Mechanic chip "Multipliers", unselected | 256x64 | ct_v1_01_develop
ui_chip-pick-bonus-on.png | Mechanic chip "Pick Bonus", selected | 256x64 | ct_v1_01_develop
ui_chip-pick-bonus-off.png | Mechanic chip "Pick Bonus", unselected | 256x64 | ct_v1_01_develop
ui_chip-blank-off.png | Blank chip, unselected (add your own label) | 256x64 | spare (not on a screen yet) | 9-slice, 24px caps
ui_chip-blank-on.png | Blank chip, selected (add your own label) | 256x64 | ct_v1_04_cabinet | 9-slice, 24px caps
ui_reel-3-on.png | Reel count button 3, selected | 128x64 | ct_v1_01_develop
ui_reel-3-off.png | Reel count button 3, unselected | 128x64 | ct_v1_01_develop
ui_reel-4-on.png | Reel count button 4, selected | 128x64 | ct_v1_01_develop
ui_reel-4-off.png | Reel count button 4, unselected | 128x64 | ct_v1_01_develop
ui_reel-5-on.png | Reel count button 5, selected | 128x64 | ct_v1_01_develop
ui_reel-5-off.png | Reel count button 5, unselected | 128x64 | ct_v1_01_develop
ui_reel-6-on.png | Reel count button 6, selected | 128x64 | ct_v1_01_develop
ui_reel-6-off.png | Reel count button 6, unselected | 128x64 | ct_v1_01_develop
ui_volatility-meter.png | Volatility track, 4 bands LOW / MED / MED-HIGH / HIGH (labels separate) | 512x64 | ct_v1_01_develop, ct_v1_04_cabinet
ui_slider-knob.png | Slider/meter knob | 64x64 | ct_v1_01_develop, ct_v1_04_cabinet
ui_progress-track.png | Progress/budget bar track | 512x32 | ct_v1_03_promos, ct_v1_04_cabinet | stretch horizontally, 12px caps
ui_progress-fill-amber.png | Progress fill, amber (crop/stretch to %) | 512x32 | ct_v1_03_promos, ct_v1_04_cabinet | stretch horizontally, 12px caps
ui_progress-fill-teal.png | Progress fill, teal | 512x32 | ct_v1_04_cabinet | stretch horizontally, 12px caps
ui_switch-on.png | Toggle switch on | 128x64 | ct_v1_03_promos
ui_switch-off.png | Toggle switch off | 128x64 | ct_v1_03_promos
ui_dropdown-blank.png | Dropdown field, closed, blank label | 256x64 | spare (not on a screen yet)
ui_dropdown-night-crew.png | Dropdown sample: Dev Team = Night Crew | 256x64 | ct_v1_01_develop
ui_dropdown-brass-arch.png | Dropdown sample: Cabinet = Brass Arch | 256x64 | ct_v1_01_develop
ui_theme-card-on.png | Theme list card frame, selected (art 112x112 at 8,8; label at x 136) | 512x128 | ct_v1_01_develop
ui_theme-card-off.png | Theme list card frame, unselected (art 112x112 at 8,8; label at x 136) | 512x128 | ct_v1_01_develop
ui_icon-cash.png | Cash icon | 64x64 | ct_v1_01_develop, ct_v1_02_floor, ct_v1_03_promos, ct_v1_04_cabinet
ui_icon-guests.png | Guests icon | 64x64 | ct_v1_02_floor, ct_v1_03_promos
ui_icon-week.png | Week/calendar icon | 64x64 | ct_v1_01_develop, ct_v1_02_floor, ct_v1_03_promos, ct_v1_04_cabinet
ui_icon-build.png | Toolbar: Build | 64x64 | ct_v1_02_floor
ui_icon-machines.png | Toolbar: Machines | 64x64 | ct_v1_02_floor
ui_icon-decor.png | Toolbar: Decor | 64x64 | ct_v1_02_floor
ui_icon-staff.png | Toolbar: Staff | 64x64 | ct_v1_02_floor
ui_icon-promos.png | Toolbar: Promos | 64x64 | ct_v1_02_floor, ct_v1_03_promos
ui_icon-locked.png | Locked / research needed | 64x64 | ct_v1_03_promos
ui_wordmark-working-title.png | Small top-bar wordmark, WORKING TITLE ONLY, not a locked name | 512x64 | ct_v1_01_develop, ct_v1_02_floor, ct_v1_03_promos, ct_v1_04_cabinet
floor_tile-carpet.png | Iso floor tile 2:1, burgundy and gold casino carpet, tiles seamlessly | 256x128 | ct_v1_02_floor, ct_v1_04_cabinet
floor_tile-unbuilt.png | Iso tile, raw concrete, unbought expansion land | 256x128 | ct_v1_02_floor
floor_tile-expand-outline.png | Dashed amber outline overlay for buyable expansion tiles | 256x128 | ct_v1_02_floor
floor_tile-place-ok.png | Placement highlight overlay, valid | 256x128 | ct_v1_02_floor
floor_tile-place-blocked.png | Placement highlight overlay, blocked | 256x128 | spare (not on a screen yet)
floor_tile-grid-overlay.png | Faint build-mode grid overlay | 256x128 | ct_v1_02_floor
floor_sign-expand.png | Floating world sign over expansion land: EXPAND + / $25,000 | 256x128 | ct_v1_02_floor
floor_carpet-texture-256.png | Seamless top-down carpet texture (for 3D floors / backgrounds) | 256x256 | ct_v1_04_cabinet
cabinet_moon-pawnshop-256x512.png | Moon Pawnshop: indigo, brass crescent topper, striped awning (full size, bottom-anchored, sits on one 256x128 tile) | 256x512 | ct_v1_04_cabinet
cabinet_moon-pawnshop-128x256.png | Moon Pawnshop: indigo, brass crescent topper, striped awning (half size, for 0.5x floor view) | 128x256 | ct_v1_02_floor
cabinet_wire-garden-256x512.png | Wire Garden: green copper, wires and leaves, bulb topper (full size, bottom-anchored, sits on one 256x128 tile) | 256x512 | ct_v1_04_cabinet
cabinet_wire-garden-128x256.png | Wire Garden: green copper, wires and leaves, bulb topper (half size, for 0.5x floor view) | 128x256 | ct_v1_02_floor
cabinet_static-hour-256x512.png | Static Hour: teal radio cabinet, dial and antenna (full size, bottom-anchored, sits on one 256x128 tile) | 256x512 | ct_v1_04_cabinet
cabinet_static-hour-128x256.png | Static Hour: teal radio cabinet, dial and antenna (half size, for 0.5x floor view) | 128x256 | ct_v1_02_floor
cabinet_lost-and-found-256x512.png | Lost & Found: leather suitcase cabinet, luggage tags (full size, bottom-anchored, sits on one 256x128 tile) | 256x512 | ct_v1_04_cabinet
cabinet_lost-and-found-128x256.png | Lost & Found: leather suitcase cabinet, luggage tags (half size, for 0.5x floor view) | 128x256 | ct_v1_02_floor
cabinet_ghost-moon-pawnshop-128x256.png | Green translucent placement ghost of Moon Pawnshop (half size) | 128x256 | ct_v1_02_floor
floor_decor-palm-256x512.png | Potted palm in brass pot (full scale, matches 256x512 cabinets) | 256x512 | ct_v1_02_floor
floor_decor-palm-128x256.png | Potted palm in brass pot (half size) | 128x256 | ct_v1_02_floor
floor_decor-stool-256x256.png | Red velvet slot stool (full scale, matches 256x512 cabinets) | 256x256 | spare (not on a screen yet)
floor_decor-stool-128x128.png | Red velvet slot stool (half size) | 128x128 | spare (not on a screen yet)
floor_cashier-booth-256x512.png | Cashier booth, brass bars, lamp (full scale, matches 256x512 cabinets) | 256x512 | ct_v1_02_floor
floor_cashier-booth-128x256.png | Cashier booth, brass bars, lamp (half size) | 128x256 | ct_v1_02_floor
floor_decor-rope-256x256.png | Velvet rope stanchions (full scale, matches 256x512 cabinets) | 256x256 | ct_v1_02_floor
floor_decor-rope-128x128.png | Velvet rope stanchions (half size) | 128x128 | ct_v1_02_floor
floor_guest-coat-256x512.png | Generic guest, plum coat (invented, faceless back view) (full scale, matches 256x512 cabinets) | 256x512 | ct_v1_02_floor
floor_guest-coat-128x256.png | Generic guest, plum coat (invented, faceless back view) (half size) | 128x256 | ct_v1_02_floor
floor_guest-hat-256x512.png | Generic guest, hat and tan coat (invented) (full scale, matches 256x512 cabinets) | 256x512 | ct_v1_02_floor
floor_guest-hat-128x256.png | Generic guest, hat and tan coat (invented) (half size) | 128x256 | ct_v1_02_floor
ui_theme-art-moon-pawnshop-256.png | Theme thumbnail art: Moon Pawnshop (square, opaque) | 256x256 | ct_v1_01_develop, ct_v1_04_cabinet
ui_theme-art-lost-and-found-256.png | Theme thumbnail art: Lost And Found (square, opaque) | 256x256 | ct_v1_01_develop
ui_theme-art-static-hour-256.png | Theme thumbnail art: Static Hour (square, opaque) | 256x256 | ct_v1_01_develop
ui_theme-art-wire-garden-256.png | Theme thumbnail art: Wire Garden (square, opaque) | 256x256 | ct_v1_01_develop
ui_theme-art-night-market-256.png | Theme thumbnail art: Night Market (square, opaque) | 256x256 | ct_v1_01_develop
promo_billboard-blank-512.png | Roadside billboard, moon emblem, no copy (add your own) | 512x512 | ct_v1_03_promos
promo_radio-mic-256x512.png | Vintage radio microphone (Radio Spot campaign art) | 256x512 | ct_v1_03_promos
promo_flyer-stack-256.png | Stack of blank flyers with star doodle | 256x256 | ct_v1_03_promos
promo_poster-frame-blank-256x512.png | Gold poster frame, blank teal center | 256x512 | ct_v1_03_promos
promo_poster-new-slot-moon-pawnshop-256x512.png | Lobby poster: NEW SLOT / Moon Pawnshop | 256x512 | ct_v1_03_promos
promo_neon-open-late-512x256.png | Neon sign "OPEN LATE", pink tubes in cyan frame, glow baked into sign only | 512x256 | ct_v1_03_promos

KPI ADDITIONS (for ct_v1_05_kpis)
ui_table-header-cell-sorted.png | Spreadsheet header cell, active sort column | 64x64 | ct_v1_05_kpis | stretch
ui_icon-sort-desc.png | Column sort indicator: desc | 32x32 | ct_v1_05_kpis
ui_icon-sort-asc.png | Column sort indicator: asc | 32x32 | ct_v1_05_kpis
ui_icon-sort-none.png | Column sort indicator: none | 32x32 | ct_v1_05_kpis
ui_table-row-good.png | Spreadsheet row tint: doing well | 64x64 | ct_v1_05_kpis | stretch
ui_table-row-flag.png | Spreadsheet row tint: underperforming | 64x64 | ct_v1_05_kpis | stretch
ui_table-row-stripe-good.png | Left edge stripe for a doing-well row | 8x64 | ct_v1_05_kpis | stretch vertically
ui_table-row-stripe-flag.png | Left edge stripe for an underperforming row | 8x64 | ct_v1_05_kpis | stretch vertically
ui_rank-badge-1.png | Popularity rank badge #1 (gold/silver/bronze) | 64x64 | ct_v1_05_kpis
ui_rank-badge-2.png | Popularity rank badge #2 (gold/silver/bronze) | 64x64 | ct_v1_05_kpis
ui_rank-badge-3.png | Popularity rank badge #3 (gold/silver/bronze) | 64x64 | ct_v1_05_kpis
ui_rank-badge-4.png | Popularity rank badge #4 | 64x64 | ct_v1_05_kpis
ui_rank-badge-5.png | Popularity rank badge #5 | 64x64 | ct_v1_05_kpis
ui_rank-badge-6.png | Popularity rank badge #6 | 64x64 | ct_v1_05_kpis
ui_icon-trend-up.png | Week-over-week trend arrow: up | 32x32 | ct_v1_05_kpis
ui_icon-trend-down.png | Week-over-week trend arrow: down | 32x32 | ct_v1_05_kpis
ui_icon-trend-flat.png | Week-over-week trend arrow: flat | 32x32 | ct_v1_05_kpis
ui_sparkline-up-strong.png | 8-week sparkline shape: up-strong (shape only, not real data) | 128x48 | ct_v1_05_kpis
ui_sparkline-up.png | 8-week sparkline shape: up (shape only, not real data) | 128x48 | ct_v1_05_kpis
ui_sparkline-flat.png | 8-week sparkline shape: flat (shape only, not real data) | 128x48 | ct_v1_05_kpis
ui_sparkline-down.png | 8-week sparkline shape: down (shape only, not real data) | 128x48 | ct_v1_05_kpis
ui_sparkline-down-strong.png | 8-week sparkline shape: down-strong (shape only, not real data) | 128x48 | ct_v1_05_kpis
ui_sparkline-new.png | 8-week sparkline shape: new (shape only, not real data) | 128x48 | ct_v1_05_kpis
ui_badge-review-hit.png | Review verdict badge "HIT" | 128x40 | ct_v1_05_kpis
ui_badge-review-steady.png | Review verdict badge "STEADY" | 128x40 | ct_v1_05_kpis
ui_badge-review-watch.png | Review verdict badge "WATCH" | 128x40 | ct_v1_05_kpis
ui_badge-review-dog.png | Review verdict badge "DOG" | 128x40 | ct_v1_05_kpis
ui_badge-review-new.png | Review verdict badge "NEW" | 128x40 | ct_v1_05_kpis
ui_badge-blank.png | Blank badge, steel (add label) | 128x40 | ct_v1_05_kpis | 9-slice, 12px caps
ui_filter-all-on.png | Review filter tab "All", active | 256x56 | ct_v1_05_kpis
ui_filter-all-off.png | Review filter tab "All", inactive | 256x56 | ct_v1_05_kpis
ui_filter-doing-well-on.png | Review filter tab "Doing well", active | 256x56 | ct_v1_05_kpis
ui_filter-doing-well-off.png | Review filter tab "Doing well", inactive | 256x56 | ct_v1_05_kpis
ui_filter-underperforming-on.png | Review filter tab "Underperforming", active | 256x56 | ct_v1_05_kpis
ui_filter-underperforming-off.png | Review filter tab "Underperforming", inactive | 256x56 | ct_v1_05_kpis
ui_filter-new-on.png | Review filter tab "New", active | 256x56 | ct_v1_05_kpis
ui_filter-new-off.png | Review filter tab "New", inactive | 256x56 | ct_v1_05_kpis
ui_stat-tile-9slice.png | Summary stat tile, inset with amber top tick | 64x64 | ct_v1_05_kpis | 16px each edge
ui_tag-mock-data.png | Outlined "MOCK DATA" tag for sheets/panels | 128x32 | ct_v1_05_kpis
ui_progress-fill-magenta.png | Progress/share bar fill, magenta | 512x32 | ct_v1_05_kpis | stretch horizontally, 12px caps
Also reused on 05: ui_panel-9slice, ui_panel-accent-9slice, ui_table-header-cell, ui_table-row-cell-a/b, ui_progress-track, ui_progress-fill-amber, ui_button-primary/secondary-9slice, ui_topbar-tile, ui_wordmark-working-title, ui_icon-cash, ui_icon-week.
