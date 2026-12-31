# GPU Mining System

## Concept

Add a long-term, risk-based cryptocurrency economy built around finding a rare mining rig, upgrading it with GPUs, waiting through active play, and choosing when to sell or lock in Bitcoin value.

## Sales Points

- Adds a passive progression loop alongside raids and ordinary bunker activity.
- Turns rare electronics into a ten-level upgrade path.
- Combines uncertain BTC prices with a fixed-value USB conversion choice.
- Provides visible rig states and a bunker collection point.

## Intended Player Experience

The player searches for scarce hardware, commits money and materials to upgrades, lets the rig progress during normal play, and periodically collects BTC. The reward is intentionally slow and uncertain: higher rig levels increase output, while price volatility and the fixed-value USB create a risk decision.

## Gameplay / Functional Loop

1. Find a mining rig. While the player has none, one is in a random room of the apartment block in Zakov, on either floor. Electronics boxes can also hold one (1%).
2. Hand it in to the mining technician in the bunker, once.
3. Find, buy, or craft GPUs and hand them in: one card is one level, up to 10.
4. Accumulate a mining cycle during active gameplay.
5. Return to the bunker to finalize the cycle and collect the BTC from the technician.
6. Sell BTC at its current variable value or craft one BTC plus one USB into a fixed-value BTC USB.

## Core Features

- A mining technician in the bunker who takes the rig and graphics cards and pays out BTC.
- A guaranteed mining rig in the Zakov apartments while the player has none. Later visits find an old rig there that may hold a graphics card (10%) or BTC (40%).
- GPU, BTC, and BTC USB items, recipes, loot, values, and sprites.
- Persistent mining time, rig level, ready output, and BTC price.
- Dynamic BTC price between 100,000₽ and 400,000₽ after a completed cycle.
- BTC USB fixed at 250,000₽.
- The bunker rig shows its level and whether BTC is ready.

## Core Invariants

- The mining rig is found as an item and stands in the bunker once handed in. It is not a hideout module.
- Progress requires an installed rig with at least one GPU and accumulated active play; offline real time is not promised.
- Higher rig level yields more BTC per completed cycle.
- BTC price changes only at cycle completion and remains stable until the next cycle.
- BTC USB trades upside for a fixed value; it is a risk-control choice, not always the most profitable choice.
- Hardware and direct BTC drops remain rare enough to support a long-term progression loop.
- Level, progress, uncollected BTC and price of earlier versions carry over.

## Balance and Progression

The published implementation uses ten GPU upgrades, a nominal 45-minute cycle, output equal to rig level, rare loot chances, a 2,000,000₽ GPU value, variable BTC, and a 250,000₽ BTC USB. These numbers are balance choices and may be tuned after compatibility is restored.

## Current Implementation Summary

Version 2.0.0 replaces the crafting-table upgrades and the kill-an-NPC reward chest with a technician. Mining runs in an additive player step callback, state lives in namespaced FileData keys, and Hub entry settles a completed cycle. It requires Mod API 5 (game 1.5). See [docs/implementation.md](docs/implementation.md).

## Known Limitations

- Version 2.0.0 passed static checks only. In-game verification is pending.
- Uncollected BTC does not stack beyond one cycle's quantity.
- Rigs upgraded in earlier versions (`miner_1` to `miner_10`) lose their sale value, because their level already counts for the bunker rig.
- Mining counts game steps during active play, not elapsed time.

## In-game language support

All text uses the game language. The 14 catalogs are in [mod/lang](mod/lang), with English fallback. After changing the language, restart the game to update the technician's name and conversation. Item names and descriptions change at once.

## Compatibility

Requires Mod API 5. Positions, IDs and API calls were checked statically against game 1.5.2 (build 27653889). See [docs/compatibility.md](docs/compatibility.md).

## Current Milestone

**Version 2.0.0** — verify the technician, the carry-over of earlier saves, and the rig in Zakov in the game.

## Future Direction

- **Feature Evolution:** consider in-game-day timing and balance tuning only after 2.0.0 works reliably.

## Steam Workshop

- Workshop ID: `3485717804`
- [Steam Workshop page](https://steamcommunity.com/sharedfiles/filedetails/?id=3485717804)
- [Immutable Workshop snapshot](docs/reference/workshop/2026-10-06/metadata.md)
- [Workshop documentation index](WORKSHOP.md)
