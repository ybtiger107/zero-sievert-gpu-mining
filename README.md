# GPU Mining System

## Concept

Add a long-term, risk-based cryptocurrency economy built around finding a rare mining rig, upgrading it with GPUs, waiting through active play, and choosing when to sell or lock in Bitcoin value.

## Sales Points

- Adds a passive progression loop alongside raids and ordinary bunker activity.
- Turns rare electronics into a ten-level upgrade path.
- Lets the player choose when to take BTC out at a changing price.
- Provides visible rig states and a bunker collection point.

## Intended Player Experience

The player searches for scarce hardware, commits money and materials to upgrades, lets the rig progress during normal play, and periodically collects BTC. The reward is intentionally slow and uncertain: higher rig levels increase output, while the changing price creates a light risk decision.

## Gameplay / Functional Loop

1. Find a mining rig. While the player has none, one is in a random room of the apartment block in Zakov, on either floor. Electronics boxes can also hold one (1%).
2. Hand it in to the mining technician in the bunker, once.
3. Find, buy, or craft GPUs and hand them in: one card is one level, up to 10.
4. Mine during raids: a BTC takes 45 minutes of raid time with one card and 15 with ten.
5. Take the BTC out of the rig in the player's room, all at once or one by one. The rig stops when it is full.
6. Taking BTC out fixes its value at the current price. Sell it any time after that.

## Core Features

- A mining technician in the bunker who takes the rig and graphics cards.
- A guaranteed mining rig in the Zakov apartments while the player has none. Later visits find an old rig there that may hold a graphics card (3%) or BTC (20%).
- GPU, BTC, and BTC USB items, recipes, loot, values, and sprites.
- Persistent mining time, rig level, ready output, and BTC price.
- BTC in the rig follows a price between 80,000₽ and 200,000₽ that changes while the player raids; taking it out fixes its value.
- BTC found elsewhere is worth 140,000₽.
- The bunker rig shows its cards, holds 2 to 5 BTC and is emptied by the player.

## Core Invariants

- The mining rig is found as an item and stands in the bunker once handed in. It is not a hideout module.
- Progress requires an installed rig with at least one GPU and time in raids; the bunker does not count and offline real time is not promised.
- More cards mine faster and let the rig hold more BTC.
- The price only matters for the 2 to 5 BTC in the rig, so it cannot be beaten by hoarding, and taking everything at once is never far from the best choice.
- Hardware and direct BTC drops remain rare enough to support a long-term progression loop.
- Level, progress, uncollected BTC and price of earlier versions carry over.

## Balance and Progression

The published implementation uses ten GPU upgrades, 15 to 45 minutes per BTC, rare loot chances, a 400,000₽ GPU value, variable BTC, and 140,000₽ for found BTC. These numbers are balance choices and may be tuned after compatibility is restored.

## Current Implementation Summary

Version 2.0.0 replaces the crafting-table upgrades and the kill-an-NPC reward chest with a technician. Mining runs in an additive player step callback, state lives in namespaced FileData keys, and Hub entry settles a completed cycle. It requires Mod API 5 (game 1.5). See [docs/implementation.md](docs/implementation.md).

## Known Limitations

- Co-op is not tested. The boss loot of 2.0.0 passed static checks and a simulated load only.
- The rig stops mining when it is full.
- Rigs upgraded in earlier versions (`miner_1` to `miner_10`) lose their sale value, because their level already counts for the bunker rig.
- Mining counts game steps during raids, not elapsed time.

## In-game language support

All text uses the game language. The 14 catalogs are in [mod/lang](mod/lang), with English fallback. After changing the language, restart the game to update the technician's name and conversation. Item names and descriptions change at once.

## Compatibility

Requires Mod API 5. Positions, IDs and API calls were checked statically against game 1.5.2 (build 27653889). See [docs/compatibility.md](docs/compatibility.md).

## Current Milestone

**Version 2.0.0** — released after the maintainer verified the technician, mining, the carry-over of earlier saves and the rig in Zakov on game 1.5.2.

## Future Direction

- **Feature Evolution:** consider in-game-day timing and balance tuning only after 2.0.0 works reliably.

## Steam Workshop

- Workshop ID: `3485717804`
- [Steam Workshop page](https://steamcommunity.com/sharedfiles/filedetails/?id=3485717804)
- [Immutable Workshop snapshot](docs/reference/workshop/2026-10-06/metadata.md)
- [Workshop documentation index](WORKSHOP.md)
