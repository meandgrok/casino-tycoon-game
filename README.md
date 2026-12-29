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
