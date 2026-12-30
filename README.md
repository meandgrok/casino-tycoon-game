<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/banner/casinotycoon-banner-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="docs/banner/casinotycoon-banner-light.png">
  <img alt="casinoTYCOON: Run your own casino floor, from placing cabinets to reading the day." src="docs/banner/casinotycoon-banner-light.png" width="100%">
</picture>

# Casino Tycoon · elle.cty

**Early-stage production — playable.**

An isometric casino floor sim by Dani and Grok · ALICE_BOX ([alicebox.io](https://alicebox.io), [dani@alicebox.io](mailto:dani@alicebox.io)), shared as part of [me & grok](https://github.com/meandgrok).

You run a casino floor as the operator: buy, place and rotate slot cabinets on the
isometric floor, set each machine's RTP and bets, run the day while guests from five
archetypes walk in and choose machines, and read the KPIs per machine and per day.
Modular cabinets can be recoloured and given your own topper and belly art.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/casinotycoon-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="docs/screenshots/casinotycoon-light.png">
  <img alt="casinoTYCOON showing guests gathered around slot machines on the floor of The Velvet Moon casino." src="docs/screenshots/casinotycoon-light.png" width="100%">
</picture>

Port: **43420** (loopback only, `127.0.0.1`).

## Quick start

Python 3.9 or newer. PyYAML is bundled in `prod/cty_sys/vendor/`, so nothing needs to be
installed with pip.

From the repository root:

```
python run-standalone.py
```

This starts the server and opens [http://127.0.0.1:43420/](http://127.0.0.1:43420/)
in your browser. Use `python run-standalone.py --no-open` to start it without
opening a browser, and press Ctrl+C to stop it. On Windows, `run.bat` does the
same thing.

You can also start the server directly:

```
python prod/cty_sys/server.py
```

then open [http://127.0.0.1:43420/](http://127.0.0.1:43420/) yourself.

Set `CT_PORT` to use a port other than 43420. The math sheets (`prod/math/`) and the
art kit (`prod/v1/pieces/`) sit next to the game folder and are found automatically;
`CT_MATH_DIR` and `CT_PIECES_DIR` can point somewhere else if needed.

### Tests

From the repository root:

```
python3 -m unittest discover -s prod/cty_sys/tests -p 'test_*.py' -v
```

`prod/cty_sys/run-tests.sh` runs the same unit and API tests, then the headless
Chromium browser E2E tests (`tests/e2e_browser.py`, `tests/e2e_pass9.py`), which need
Playwright and Chromium.

## Design sheets

`prod/math/` holds the game's balance and theme design sheets: the cabinet catalog,
customer archetypes, KPI definitions, and the slot theme and tag research used to
design the machines.

## Running inside a ROM desk

`prod/run-in-deck-host.py` opens Casino Tycoon in the ROM desk window host. The desk
host is part of the ROM collection and is not included here; running standalone in
the browser does not need it.

## Layout

| Path | What it is |
|---|---|
| `run-standalone.py` | starts the server and opens it in the browser |
| `run.bat` | Windows launcher that calls `run-standalone.py` |
| `rom.manifest` | window and port description for the ROM desk host |
| `prod/cty_sys/` | the game: server, engine, web UI and tests (full notes in `prod/cty_sys/README.md`) |
| `prod/cty_sys/vendor/` | bundled PyYAML |
| `prod/math/` | balance and theme design sheets |
| `prod/v1/pieces/` | the v1 art kit: cabinets, floor, UI and the Upright v1 modular chassis |
| `prod/run-in-deck-host.py` | launcher for the ROM desk window host (not included here) |

## Data

Your casinos, KPI exports and uploaded cabinet art are saved in `prod/cty_sys/saves/`,
`prod/cty_sys/exports/` and `prod/cty_sys/custom-art/`. These stay on your computer.

## Three-quarter floor

The floor is a straight-on, three-quarter top-down room. Every cabinet faces the viewer, with a stool in front of each seat. The single artwork mapping is `prod/cty_sys/web/assets-map.js`.

| Spot | Bank layout | Unlocks |
|---|---|---|
| S1 Main Row | Row of 4 (also progressive, carousel or end-cap) | Tier 1 |
| S2 West End-Cap | End-cap pair | Tier 2 |
| S3 Center Carousel | Three-seat jackpot carousel with marquee, or end-cap pair | Tier 2 |
| S4 East End-Cap | End-cap pair | Tier 2 |
| S5 Grand Row | Row of 6 or a smaller single-row bank | Tier 3 |
| S6 East Progressive | Four-seat progressive bank under one jackpot ticker, or another suitable single-row bank | Tier 3 |
| S7 Twin Rows Hall | Two forward-facing rows of 5 separated by a walking aisle, or a smaller single-row bank | Tier 4 |
| S8 VIP Row | Progressive bank or another suitable single-row bank | Tier 4 |

Each seat remains an individual machine. Buying a bank costs the game's normal machine price multiplied by the number of seats; daily upkeep is likewise charged per seat. Selling a bank refunds half its purchase price. RTP, bet range and cabinet trope apply to every seat in the bank. Stored banks cost no upkeep.

Loading a v0.1.1 save through the game UI migrates its machines into these banks, preserving history. Machines that do not fit go into storage. The API only migrates a save when `/api/load` receives `"migrate_banks": true`.
