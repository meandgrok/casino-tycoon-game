---
sheet: cc.sht
columns:
  - name: Game
    type: text
    width: 160
    note: "Slot title sold by an AI provider."
  - name: Provider
    type: text
    width: 130
    note: "AI provider studio that makes and licenses this title. Placeholder names."
  - name: Theme 1
    type: text
    width: 110
    note: "Main theme tag. Must match a Theme row in casino-tycoon-tags exactly. Guests match this against their thought bubbles."
  - name: Theme 2
    type: text
    width: 110
    note: "Optional second theme tag, from casino-tycoon-tags. A guest wanting either theme counts as a theme match. Blank = single theme."
  - name: Reels
    type: number
    width: 75
    note: "Reel count, 3 to 6. Matches the Reels tags in casino-tycoon-tags (3 = 3-Reel, 5 = 5-Reel, 6 = 6-Reel)."
  - name: Mechanics
    type: text
    width: 220
    note: "Main mechanics, comma separated. Each must match a Mechanic row in casino-tycoon-tags exactly."
  - name: Vol
    type: text
    width: 100
    note: "Volatility: Low, Med, Med-High, High."
  - name: Cabinet Art
    type: text
    width: 130
    note: "Cabinet art from the v1 kit. Titles without their own cabinet art use Brass Arch."
  - name: Cabinet
    type: text
    width: 100
    note: "Cabinet type tag: Upright, Slant-Top, Curved, or Bar-Top (casino-tycoon-tags). Starter guesses."
  - name: Default RTP
    type: percent
    width: 110
    note: "RTP the machine ships with."
  - name: Min RTP
    type: percent
    width: 90
    note: "Lowest RTP the operator can set."
  - name: Max RTP
    type: percent
    width: 90
    note: "Highest RTP the operator can set. Higher RTP = lower hold but longer, happier sessions."
  - name: Avg Bet
    type: currency
    width: 90
    note: "Typical wager per spin on this title."
  - name: Buy Cost
    type: currency
    width: 100
    note: "Price to buy one cabinet."
  - name: Daily Upkeep
    type: currency
    width: 115
    note: "Daily provider license and service fee per cabinet."
  - name: Unlock Day
    type: number
    width: 105
    note: "First game day this title can be bought."
---

Casino Tycoon Operator Demo v1: starter catalog of 8 AI provider slot machines. Starter numbers for tweaking.

The 6 v1 art kit titles plus Dolphin Reef and Hot Dog Jackpot, so the "dolphins" and "hot dogs" trends have a machine to point at. Hot Dog Jackpot unlocks on Day 3 as a small goal.

Theme tags: the quirky titles stay, and each title now carries one or two theme tags from casino-tycoon-tags (the shared 25-theme list). Theme mapping:
- Wire Garden: Fantasy (garden fantasy)
- Moon Pawnshop: Luxury + Magic (moonlit pawnshop curios)
- Static Hour: Fruit (retro TV static, classic feel)
- Night Market: Asian + Food (night market lanterns and street food)
- Lost & Found: Adventure + Luxury (lost property curios)
- Dust Archive: Adventure + Horror (dusty, moody library archive)
- Dolphin Reef: Ocean + Animals
- Hot Dog Jackpot: Food + Luxury (jackpot glitz; Circus and Neon are not in the 25-theme list)

Mechanics now use the tag names: Ways became Ways / Megaways, Cascades became Cascading. Plain "Paylines" was dropped because Paylines is the default win system, not a bonus mechanic; every title keeps its bonus mechanic. Night Market's Clusters is shown by the Cluster reel tag, not as a mechanic.

Cabinet was split: Cabinet Art keeps the v1 kit art name, and Cabinet is the cabinet type tag. Cabinet types are starter guesses.

Starting bankroll: $48,200. Example opening buy: one cabinet of each of the 6 kit titles = $38,000, leaving $10,200 cash. Daily upkeep for those 6 cabinets is $300. A cheaper 4-cabinet open (Static Hour, Night Market, Lost & Found, Moon Pawnshop) costs $21,800 and leaves $26,400.

Provider names are placeholders.
