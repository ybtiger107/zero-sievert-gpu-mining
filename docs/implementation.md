# Current Implementation

This describes version 2.0.0. It requires Mod API 5 (game 1.5). The immutable Workshop snapshot describes the originally published payload.

Version 2.0.0 was checked statically against game 1.5.2 (build 27653889). It has not been played yet.

## Important Source Files

- `mod/init.script`: exposed state helpers, canonical-state migration, mining step, Hub settlement, and spawning of the bunker rig and technician.
- `mod/scripts/item.script`: GPU, BTC, and BTC USB definitions; loot tables; trader stock; recipes.
- `mod/scripts/rig.script`: `miner_0` through `miner_10`.
- `mod/scripts/hub_rig.script`: the rig in the bunker (`btc_obj`), its `[F]` prompt and the screen to take Bitcoin out.
- `mod/scripts/technician.script`: technician, conversation and hand-in of the rig and graphics cards.
- `mod/scripts/apartment_rig.script`: the rig chest in the Zakov apartments.
- `mod/scripts/languages.script`, `mod/lang/`: text in 14 languages.
- `tools/static_check.py`: static regression checks; not part of the Workshop payload.

## Important Flows and Event Hooks

### Initialization and migration

`init.script` defines items first, then text, then the scripts that use it, and registers hooks. Top-level code does not read FileData.

Every `enter_hub` (documented to fire on new game, save load, and raid return) first runs `GpuMining3485717804InitializeState`. The mining step also initializes state through `GpuMining3485717804GetProgress` if the progress structure is missing. On the first canonical initialization of a save only, compatible values are migrated from the published legacy keys; later calls only normalize canonical values.

Callbacks (events, object scripts, dialogue actions, pickers, interactables) cannot rely on variables defined outside themselves. FileData keys and constants are therefore literals inside each function, and shared helpers are exposed with namespaced names and fetched with `ScriptGet` where they are used. `tools/static_check.py` guards these rules and the core invariants.

Mining runs in one additive `ObjectAddScript("obj_player", "step_normal_event", ...)` callback. A separate worker object was deactivated away from the player during raids (Windows probe v6) and is not used.

### Rig and level

The rig counts as installed when `max_rig_level` is above 0 or `installed` is 1. Saves from earlier versions with level 1 or higher are therefore installed without any action, keeping level, progress, uncollected BTC and price. A save that only ever had an empty rig hands it in once.

The level rises only through the technician: one `gpu` is one level, up to 10. The inventory is no longer scanned every step.

`miner_1` to `miner_10` stay defined so older saves load, but have no recipe and no value, because their level already counts for the bunker rig. If one in the bag is above the saved level it can be handed in to raise the level to its own.

### Technician

`gpu3485717804_technician` is copied from `barman` (stands still), belongs to `All Friend`, has no trader, and is spawned at `(551, 1018)` on every `enter_hub`. The rig object stands at `(192, 928)` since 2.0.1. Until 2.0.0 it was at `(320, 900)`, where the pet bed of the Underdogs DLC overlapped it.

The spot is west of the table in the room below the bar, chosen by the maintainer from a screenshot. Talking works within 16 pixels; the nearest NPC with a conversation is The Networker, 74 pixels away.

The sprite combines the vanilla 99PZCX armor (`s_pg_m3_idle`) and HFY Backpack (`s_item_backpack5_game`) in `mod/sprite/technician.png`.

The first choice opens a picker with the level. Tiles: install one graphics card, or hand in the rig while none is installed. The screen reopens only while something can still be done.

The greeting shows the state. The game copies it to each NPC instance, so `text_hello` of the instance is changed too.

### Rig in the Zakov apartments

In a raid on Zakov, one chest is created in a random ordinary room of the apartment block: 11 rooms on the ground floor, 13 upstairs. Left out are the four middle rooms of the ground floor (the boss Dvornik always appears in or between them), the quest room and the side entrance room.

- Without a rig installed, in the bag or in the stash: chest `gpu3485717804_rig` with a guaranteed `miner_0`. It disappears once emptied.
- Otherwise: chest `gpu3485717804_old_rig` with a `gpu` (3%) and a `btc` (20%), rolled separately: card only 2.4%, BTC only 19.4%, both 0.6%, empty 77.6%. For comparison, searching every bag, safe and electronics box in Zakov (about 110) finds a card in roughly one raid of five and BTC in two of five. Its sprite shows what is still in it: `loot_generated` counts the contents, and `item_acquired` after `container_opened` on that chest updates it.

It is a real game chest. Every chest object reads its kind from the instance variable `tipo` when it makes its contents, two steps after creation, so `InstanceCreate` with the object index of any existing box plus a new `tipo` is enough. `tipo` and the staircase below are undocumented.

The game fades chests out without line of sight (`obj_chest_general` step). The object `gpu3485717804_rig_view` draws the chest's current sprite behind it at all times, so the rig is visible through walls. It reads the chest from the player instance: `GetInstanceOfObject` fails for objects made with `ObjectCreate` on game 1.5.2 ("I32 argument is unset"), although the documentation allows them.

The game packs interiors below the outdoor map in an order that is not guaranteed, so a floor is located at runtime from any way onto it: the two staircases, the second entrance (ground floor) or the side entrance (upper floor). The main entrance is 57 pixels from the first staircase. Each of these consists of two objects whose `tele_x`/`tele_y` give the other end, so one end is enough, even the outdoor one.

Rooms are furnished at random from nine variants per room type. `CollisionWalkable` always fails indoors (it only knows the outdoor grid), so each room type has four spots that were checked offline: 32x32 pixels of free floor in all nine variants, reachable from the door.

The game puts instances more than 480x270 pixels from the view to sleep, starting before `map_generated`, and sleeping instances cannot be found by name. Placement on `map_generated` therefore failed in the game. An additive player step chooses the room once per raid and checks twice a second whether its floor can be located. Every way onto a floor locates it, so the chest is there before the player can reach the room.

### Mining and storage

One BTC takes 162,000 points of progress. The mining step adds `3^((n-1)/9)` points per player step with `n` cards, so the time falls by the same factor (1.13) with every card and a new card never loses progress.

| Cards | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Minutes per BTC | 45.0 | 39.8 | 35.3 | 31.2 | 27.6 | 24.4 | 21.6 | 19.1 | 16.9 | 15.0 |
| Rig holds | 2 | 2 | 3 | 3 | 3 | 3 | 4 | 4 | 4 | 5 |

The rig only mines during raids (versions 1.x also mined in the bunker) and stops while it is full. A mined BTC is counted in memory (`mined` in the progress structure) and moved to `pending_btc` on the next Hub entry, because nothing may be written during a raid. An older save with a completed, unsettled cycle still gets that cycle's old reward once.

The rig in the bunker has an `InteractableAdd` row at `(192, 928)`, radius 24, that opens a picker: take all, take one, and the minutes to the next BTC. BTC does not stack, so `InventoryAdd` is called once per BTC and `pending_btc` is reduced by the number that fit.

### Lights

Five `gpu3485717804_rig_light` objects stand on the five cards of the second shelf, where the ready light of 1.x was: green for a stored BTC, blinking green for the next one, blue for a free place, blinking red for a place the current number of cards does not provide. Without a card the light sits on a dark holder. `btc_obj` works out the frames and passes them over the player instance.

### Price

BTC inside the rig follows the price; its value is fixed when it is taken out. The price is one of 13 steps from 80,000 to 200,000. A value belongs to an item definition, so there is one item per step, `btc3485717804_8` to `btc3485717804_20`. BTC found elsewhere (`btc`) is always worth 140,000. The USB wallet can no longer be made and keeps its 250,000.

The price changes on Hub entry for every 45 minutes (162,000 steps) in raids, counted in `price_due`; the rest counts for the next change. Reloading a save or stepping in and out of a raid does not change it.

This limits speculation to the 2 to 5 BTC in the rig, and waiting costs mining time once it is full. In a simulation with 25-minute raids, the best possible timing earned 4 to 5% more than always taking everything, while taking only at the top prices earned about 60% less.

### Economy

Traders pay 25% of an item's value on the standard, survivor and hunter difficulties and share 50,000 rubles of cash per day. Player reports put a good late raid at 130,000 to 140,000 rubles. The values were set together for 25-minute raids and 5 (ordinary) or 11 (farming) electronics boxes per raid, which are assumptions:

- The highest BTC price, 200,000, sells for 50,000: the traders' cash of one day, so every BTC can be sold.
- Mining adds about 15% to late raid income with one card and 45% with ten.
- A card (400,000) sells for 100,000. Installing it earns more after about 10 raid hours.
- A card needs the parts of about 37 electronics boxes. Crafting and selling cards adds about 2,000 rubles per box, against 3,000 for the box itself.
- From the first card to ten takes about 34 ordinary or 20 farming raids; most cards are crafted, about a fifth are found.

### Loot chances and decay

The game decays the contents of 30% of the electronics boxes, cabinets and bags, and then removes each item with a chance of 60%, so 82% of all drops are left. The chances set for these three are divided by 0.82 so that the real ones are 1% for a rig (electronics box), 0.5% for a card in an electronics box, 0.1% for a card and 0.5% for BTC in a cabinet or bag. Safes, bosses and the old rig do not decay.

## Intent / Invariant Mapping

| Intent or invariant | Implementation mechanism |
| --- | --- |
| Rig in the bunker | `installed` and `max_rig_level` in FileData; the found rig is a barter item handed in once |
| Active-play progress | Additive player step callback mutates the namespaced progress structure |
| More cards yield more | Mining speed `3^((n-1)/9)` and storage of 2 to 5 BTC |
| Volatile price without hoarding | New price after raids; the value is fixed when BTC leaves the rig |
| Visible ready state | Five lights on the rig and the rig screen |

## State and Persistence

Canonical `FileDataRead`/`FileDataWrite` keys use Real values:

- `gpu_mining_3485717804_state_version`
- `gpu_mining_3485717804_progress_steps` (`0..162000`)
- `gpu_mining_3485717804_rig_seen` (`0` or `1`)
- `gpu_mining_3485717804_max_rig_level` (`0..10`)
- `gpu_mining_3485717804_installed` (`1` once a rig was handed in; absent before)
- `gpu_mining_3485717804_pending_btc` (`0..100`)
- `gpu_mining_3485717804_btc_price` (`80000..200000`; prices of 1.x are scaled into this range once)

Authoritative progress is the Struct `gpu_mining_3485717804_progress` = `{version: 1, steps: 0..162000, mirror, unsaved, mined, price_due}`. `mirror` and the numeric key are always whole numbers. `state_version` stays `1`: it still governs the scalar keys shared with earlier versions, and the progress authority has its own `version` field, so no scalar schema bump is needed.

- Each eligible step uses `StructSet` on the structure returned by a fresh `FileDataRead`; it never calls `FileDataWrite`. The structure is never cached across callbacks, so no reference survives a save-slot change.
- Raids: no progress write. Native extraction and death carry the live structure into the Hub; Lose Progress and Exit restores the native departure snapshot.
- `enter_hub`: if `steps != mirror` or `unsaved != 0`, sets `mirror = steps`, `unsaved = 0` and writes the numeric key and the structure (Hub-entry checkpoint).
- Normal saves serialize the live structure (Windows evidence), so Save Progress and Exit keeps the latest value.

Migration: when the structure is missing or invalid it is created from the normalized numeric key, after the existing legacy migration for saves without `state_version`. When `numeric != mirror`, an older mod version changed the numeric key after the last mirror, so the numeric value is adopted. Repeated initialization writes nothing. Normalization writes a scalar only when its normalized value differs.

Downgrade: handing in a rig also sets `rig_seen`, so version 1.1 still shows the bunker rig and mines at the saved level. Older versions ignore the structure and continue from the numeric mirror, which equals progress at the last Hub entry or settlement. Progress made after that under this version is lost on downgrade. If the older version then changes the numeric key, upgrading again adopts it. An older version that ends exactly on the old mirror value is indistinguishable and the structure wins.

Durability: progress only changes in raids and is written on Hub entry. A raid crash loses progress since the last game-managed durable save. Interrupted or corrupted disk writes are not handled.

On first initialization, defined `Time BTC`, `Rig level`, and `Rig has` values are rounded and clamped to their supported ranges. `Rig made` sets the canonical flag only when it equals `true` or `1`, and a positive migrated Rig level also sets that flag. An in-range `btc price` is rounded; otherwise the minimum default remains. This is key-specific normalization, not general type validation. Canonical state wins after the version key exists. On later canonical loads, `rig_seen` is normalized to numeric `0` or `1`, and a positive normalized `max_rig_level` forces it to `1` without fabricating a Rig level. The migration cannot recover pending BTC already erased by the published implementation. `Time BTC kill`, `Bitcoin NPC spawned`, `Bitcoin OBJ spawned`, and `btc log` are not migrated or used.

## Vanilla Dependencies

- NPC template `barman`, trader `no_trader`, faction `All Friend`
- The Zakov apartment block rooms and staircase, chest objects such as `obj_chest_electronic_box`; bunker layout around `(192, 928)`
- Loot containers/enemies: `electronic_box`, `cabinet`, `bag`, `safe`, and the boss chests below
- Bosses (since 2.0.0 all nine with their own loot; no decay): graphics card 1% and BTC 1.5% for `bandit_boss_valentin`, `killa` (shown as Kibba), `boss_condo` (Dvornik), `rotking`, `phantom`, `commander_voss`; 0.5% and 1% for the early bosses `bandit_boss_lazar`, `arman`, `bandit_boss_outpost` (Orel). The groups follow the experience in `npc.json`: 70 or more, and 50. Left out: Krampus (seasonal), and the Devil and the Outer Deity, whose chests are shared with ordinary enemies or anomalies
- Trader: `bar`
- Recipe ingredients and crafting categories listed in `item.script`
- Instance variables `text_hello` (NPC), `tipo` (chest), `tele_x`/`tele_y` (stairs), all undocumented

## Custom IDs

- Items: `gpu`, `btc`, `btc3485717804_8` … `btc3485717804_20`, `btc_usb`, `miner_0` … `miner_10`
- NPC and speaker: `gpu3485717804_technician`
- Objects: `btc_obj`, `gpu3485717804_rig_light`, `gpu3485717804_rig_view`; chests `gpu3485717804_rig`, `gpu3485717804_old_rig`
- Numerous sprite names such as `gpu sprite`, `rig 10`, and `rig light`
- Persistence keys listed above

## Cross-Mod Collision Surfaces

- Published item/object IDs such as `gpu`, `btc`, and `btc_obj` remain non-namespaced for compatibility.
- Persistent state is namespaced with Workshop ID `3485717804`.
- Mining uses an additive `obj_player` step callback; the destructive player-step override and the `player_spawn` hook are not used.
- Loot tables, Barman stock, item prices, and crafting lists are shared surfaces.
- The bunker and Zakov coordinates may conflict with other spawned content.

## Known Implementation Debt

- The greeting relies on the undocumented `text_hello` instance variable.
- Text registered at load (technician name and conversation) follows a language change after a restart. Item text follows at once.
- FileData is isolated by mod name. Cached references across save slots remain unverified, so nothing is cached.
- Helper names exposed with `ScriptExpose` are visible to every mod; they are namespaced with the Workshop ID.
- Frame/step counting assumes a stable update cadence and remains intentionally unchanged at 162,000 steps.
- A crash between taking BTC and the next save was not tested.
