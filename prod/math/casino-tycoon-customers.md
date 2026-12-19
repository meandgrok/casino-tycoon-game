---
sheet: cc.sht
columns:
  - name: Archetype
    type: text
    width: 120
    note: "Customer type. Shown on the floor by sprite and thought bubble."
  - name: Daily Share
    type: percent
    width: 105
    note: "Share of the day's arriving guests. The Total row should read 100%."
  - name: Preferred Theme
    type: text
    width: 140
    note: "Main theme tag this archetype looks for. Must match a Theme row in casino-tycoon-tags exactly."
  - name: Preferred Theme 2
    type: text
    width: 155
    note: "Optional second theme tag this archetype also likes, from casino-tycoon-tags. Blank = only one theme preference."
  - name: Preferred Reels
    type: text
    width: 130
    note: "Reel layout tag this archetype looks for: 3-Reel, 5-Reel, 6-Reel, or Cluster (casino-tycoon-tags)."
  - name: Preferred Vol
    type: text
    width: 115
    note: "Volatility this archetype looks for."
  - name: Avg Bet
    type: currency
    width: 90
    note: "Typical wager per spin for this archetype."
  - name: Base Spins
    type: number
    width: 100
    note: "Spins in a session when the machine is only a partial match."
  - name: Match Bonus Spins
    type: number
    width: 155
    note: "Extra spins added when the machine matches this archetype's wants well."
  - name: Bankroll
    type: currency
    width: 100
    note: "Money this guest brings to spend in one visit."
  - name: Patience
    type: number
    width: 90
    note: "Machines this guest will check before leaving the floor without playing."
  - name: Special Effect
    type: text
    width: 520
    note: "Behavior unique to this archetype."
---

Casino Tycoon Operator Demo v1: 5 Diner Dash-style customer archetypes from the game design. Starter numbers for tweaking.

Theme preferences now use the shared tags from casino-tycoon-tags:
- Grandma: Fruit (was "Classic and cozy", fits Static Hour)
- Tourist: Ocean, second Adventure (was "Novelty and ocean", fits Dolphin Reef)
- High Roller: Luxury, second Gems (was "Flashy and luxe")
- Whale: Horror, second Luxury (was "Rare and moody", fits Dust Archive's Adventure + Horror)
- Influencer: Food (was "Viral food", fits Hot Dog Jackpot)

A theme want matches a machine if it equals the machine's Theme 1 or Theme 2. Preferred Reels now uses the reel tag names (3-Reel, 5-Reel, 6-Reel) instead of plain numbers.

Match idea for the demo: each want (theme, reels, volatility) is checked against the machine. No match and low patience means the guest leaves; a partial match plays Base Spins; a strong match plays Base Spins + Match Bonus Spins. Session coin-in = spins x Avg Bet, capped by Bankroll.

Total row: Daily Share summed (should be 100%); Avg Bet, Base Spins and Match Bonus Spins averaged.
