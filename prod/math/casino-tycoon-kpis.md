---
sheet: cc.sht
columns:
  - name: Game
    type: text
    width: 170
    note: "Slot title on the floor. One row per title; Units counts its cabinets."
  - name: Vol
    type: text
    width: 100
    note: "Volatility: Low, Med, Med-High, High. High vol = fewer spins per session, bigger bets."
  - name: Units
    type: number
    width: 80
    note: "Number of cabinets of this title on the floor."
  - name: Players
    type: number
    width: 90
    note: "Distinct guests who played this title today."
  - name: Sessions
    type: number
    width: 95
    note: "Sit-downs today. One player can play more than one session."
  - name: Spins
    type: number
    width: 90
    note: "Total spins (rounds) played on this title today."
  - name: Spins/Sess
    type: number
    width: 105
    note: "Spins divided by Sessions. How long guests stay on this title."
  - name: Avg Bet
    type: currency
    width: 90
    note: "Average wager per spin, in dollars."
  - name: Coin-In
    type: currency
    width: 110
    note: "Total wagered = Spins x Avg Bet."
  - name: Coin-Out
    type: currency
    width: 110
    note: "Total paid back to players = Coin-In x RTP (theoretical, no luck swing)."
  - name: Net Win
    type: currency
    width: 110
    note: "Coin-In minus Coin-Out. What the casino keeps."
  - name: "Hold %"
    type: percent
    width: 90
    note: "Net Win divided by Coin-In. At theoretical Coin-Out this equals 1 - RTP."
  - name: RTP
    type: percent
    width: 85
    note: "Return to player set on this title. Edit this to see Hold % and Net Win move."
  - name: Win/Unit/Day
    type: currency
    width: 125
    note: "Net Win divided by Units. Daily win per cabinet, the usual floor comparison."
---

Casino Tycoon Operator Demo v1: baseline Day 1 KPI sample. Starter numbers for tweaking, not a finished math model.

Day 1 floor: 6 cabinets, one of each of the 6 v1 art kit titles, the example opening buy in casino-tycoon-catalog.

Inputs you edit (plain values): Units, Players, Sessions, Spins, Avg Bet, RTP.
Worked out by formula: Spins/Sess, Coin-In, Coin-Out, Net Win, Hold %, Win/Unit/Day, and the Total row.

Row formulas (row 2 shown):
- Spins/Sess = ROUND(Spins / Sessions, 1)
- Coin-In = ROUND(Spins x Avg Bet, 0)
- Coin-Out = ROUND(Coin-In x RTP, 0)
- Net Win = Coin-In - Coin-Out
- Hold % = ROUND(Net Win / Coin-In, 4)
- Win/Unit/Day = ROUND(Net Win / Units, 0)

Players are counted per title, so the Players total can count a guest who played several titles more than once.

Total row: SUM for Units, Players, Sessions, Spins, Coin-In, Coin-Out, Net Win. Hold % is weighted (total Net Win / total Coin-In). Spins/Sess, Avg Bet, RTP and Win/Unit/Day are the AVERAGE of the six titles. For the floor-wide Spins/Sess use Spins / Sessions; for the floor-wide Avg Bet use Coin-In / Spins.

Volatility guide used here: Low vol = long sessions, small bets, higher RTP. High vol = short sessions, bigger bets, lower RTP.

Starting bankroll for the demo: $48,200 (see casino-tycoon-catalog for machine prices).
