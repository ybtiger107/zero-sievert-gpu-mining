# Windows FileData investigation â€” 2026-11-12

## Evidence

Build `26535665` displayed game version `1.4.13`. Its bundled API 3 reference describes FileData values, missing-key defaults, and mod-name isolation. It gives no guarantee about immediate disk writes, buffering, flushing, transaction boundaries, or save-slot switches. Source inspection establishes the calls below. No gameplay I/O sample was captured.

| Payload and path | Reads | Writes |
| --- | --- | --- |
| Published `enter_hub` | Progress, level, Rig seen, pending, price, spawn flags when applicable | Initial price/seen; pending clear or settlement with progress reset and price; rearm the existing spawn flags |
| Published player step | Six legacy keys per step, plus level reads on an upgrade | Defaults for missing keys, one `Time BTC` write per step while level is positive, and level/spawn-flag updates |
| Published `btc_obj` | Two reads in create; kill counter and pending each step, plus up to five level reads for sprites | `Time BTC kill` per step until handoff completes, including every retry while the cached NPC is missing; a counter reset and `btc log` on handoff |
| Restored init and `player_spawn` | No direct FileData access | No direct writes; spawn creates the worker |
| Restored initialize helper | Version plus five legacy or five canonical values | Six numeric writes on migration, with version last; five unconditional normalization writes on subsequent Hub entries |
| Restored worker | Version, seen, max level, and progress if level is positive; scans up to 11 inventory item IDs | Initialize if the version is missing. Write seen/max on discovery or upgrade. At `4623dfe`, write progress once per positive-level worker step, including when already capped |
| Restored `enter_hub` | Initialize, reapply price, sync Rig, read progress and seen | Three settlement writes (pending, progress reset, price), or one pending clear on an incomplete visit, plus any normalization and Rig changes |
| Restored `btc_obj` | Pending and level each step for sprites | No FileData writes; handoff flags and counter live on the instance |

The Windows Workshop payload matched all 52 tracked files at `workshop-baseline-2026-10-06`. Restoration removed persistent handoff counters and spawn flags. It retained a hot progress write for active mining. The reported approximately 1.5 MB per frame would imply approximately 90 MB/s at 60 frames/s if each frame wrote that much. The report came from the task brief; the Workshop page was unavailable and the public search found no contributor patch to inspect. The engine's actual write rate, physical storage writes and frame-time impact remain unmeasured.

## Correction

`bc0f0ae` skips the worker progress write when the clamped next value equals the stored value. For one active worker at exactly 162,000, source-level progress calls go from one per step to zero until settlement. Below the cap there is still one call per progress-changing step. The fix uses the existing per-step FileData state and adds no checkpoint window. Migration, settlement, pricing, the historical maximum, and NPC-to-chest handoff use the same paths. The Hub normalization and pending-clear writes remain candidates for a separate change. The existing checker and 15 modeled progress boundary cases passed; runtime save integrity for the correction is pending.

## Checkpoint design and remaining evidence

Before buffering, verify FileData's actual persistence behavior and which hooks run before each save, room exit, slot load, mod reload, and graceful quit. `player_spawn` follows player creation and `enter_hub` can follow either a slot load or a transition. `mod_unload` covers menu-driven refresh only. API 3 timers survive rooms but reset on full mod reload, and their pause rules may differ from the worker. The bundled docs expose no stable save-slot identity or guaranteed pre-save and shutdown hook. A room-local counter alone cannot preserve progress through room changes. A shared counter without slot identity risks carrying progress into a different save.

If those lifecycle checks support a design, keep the worker-step counter and flush immediately for durable gameplay transitions and settlement. Choose an accepted checkpoint interval with the maintainer first. A checkpoint every N eligible steps can leave up to N-1 uncheckpointed steps at an abrupt exit between successfully persisted checkpoints. Engine buffering, interruption during the flush, or skipped lifecycle hooks could extend recovery loss. Measure these cases in isolated saves before promising a bound.

The documented `container_opened(chest_instance, chest_id, first_open)` identifies an open, while `item_acquired(item_id, quantity)` supplies no source chest. `npc_died` provides NPC and killer details but supplies no collection receipt. The known incomplete-Hub pending clear can erase an outstanding reward. Leave acknowledgement changes pending evidence that ties item removal to the specific reward chest across reload. `InventoryItemExists` is documented as inventory-only. `StashItemExists` and `InventoryAndStashItemCount` cover unlocked stash pages separately. The historical maximum remains the active mining level after loss or sale.

## Controlled comparison

On an isolated Windows profile, run each payload separately with the same game build, save copy, scene, enabled mods, FPS and observation duration. Use a five-second sample for each of inactive Rig, active Rig below cap, and active Rig at cap. Seed the at-cap state in a disposable fixture and return to an exact hashed payload before sampling. Record progress delta, worker count if instrumented, save-file timestamps, and process logical write operations/bytes. Repeat an unstable sample only when needed. If process counters show a material difference, use a short file I/O trace to attribute writes to paths. Compare pause, Hub/raid, save/reload, two slot switches, settlement and reward count/price/pending state, then graceful and forced exit on disposable saves. Process counters cover all game I/O. They do not measure physical SSD writes.
