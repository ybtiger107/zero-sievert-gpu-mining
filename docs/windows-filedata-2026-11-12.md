# Windows FileData investigation â€” 2026-11-12

## Evidence

Build `26535665` displayed game version `1.4.13`. Its bundled API 3 reference describes FileData values, missing-key defaults, and mod-name isolation. It gives no guarantee about immediate disk writes, buffering, flushing, transaction boundaries, or save-slot switches. Source inspection establishes the calls below. Windows runtime measurements follow.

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

The Windows Workshop payload matched all 52 tracked files at `workshop-baseline-2026-10-06`. Restoration removed persistent handoff counters and spawn flags. It retained a hot progress write for active mining. The reported approximately 1.5 MB per frame would imply approximately 90 MB/s at 60 frames/s if each frame wrote that much. The report came from the task brief; the Workshop page was unavailable and the public search found no contributor patch to inspect. The active and capped runs below establish logical process writes.

## Correction

`bc0f0ae` skips the worker progress write when the clamped next value equals the stored value. For one active worker at exactly 162,000, source-level progress calls go from one per step to zero until settlement. Below the cap there is still one call per progress-changing step. The fix uses the existing per-step FileData state and adds no checkpoint window. Migration, settlement, pricing, the historical maximum, and NPC-to-chest handoff use the same paths. The Hub normalization and pending-clear writes remain candidates for a separate change. The existing checker and 15 modeled progress boundary cases passed; the correction also passed the measured settlement and legacy migration cases below.

## Windows measurements

GetProcessIoCounters sampled total logical game-process writes. The slot JSON and file modification time were checked at both ends.

| Runtime | Seconds | Write operations | Logical bytes | Slot evidence |
| --- | ---: | ---: | ---: | --- |
| Exact bc0f0ae, migrated legacy Rig 10, outdoor Hub at about 16–17 FPS | 5.019 | 133,129 | 753,623,543 | 102,407 → 102,489; 1,308,644-byte file mtime advanced |
| Same slot and build paused | 5.017 | 22 | 3,446 | Progress and mtime unchanged |
| 4623dfe with temporary 161,999-step/Rig 1 seed, Hub at cap | 5.006 | 61,754 | 322,319,651 | 162,000 at both ends; 153,090-byte file mtime advanced |
| bc0f0ae with the same seed, Hub at cap | 5.003 | 630 | 9,611 | Same progress and size; mtime unchanged |

The active run confirms write amplification and the controlled cap run verifies the guard. Exact physical writes, individual serialized sizes, and the reported 1.5 MB/frame remain unverified. Legacy level 10 and price 199,895 migrated. Loading the seeded cap with exact bc0f0ae settled one pending BTC for Rig 1 and rerolled the price from 100,000 to 234,491. Save and reload without collection cleared pending BTC while retaining the price. Chest contents and collection were not observed.

## Checkpoint prerequisite

The maintainer approved a checkpoint every 600 eligible steps and up to 600 unsettled steps of crash loss if the previous checkpoint remains readable. Normal save, shutdown, room/Hub, and slot transitions must flush the correct outgoing save. FileData provides no documented durable-write result or transaction, so an interrupted flush or corrupted file can exceed the approved bound. Settled rewards are outside that loss budget.

A follow-up probe on the same Windows build displayed the saved owner and current FileData token before a lifecycle callback attempted its guarded marker write. The worker control confirmed that the popup and FileData read/write path worked. The runner log omitted even the control's debug output. The callback popup still depended on FileDataRead returning, so a missing popup alone leaves early callback failure or suppressed UI possible.

| Path | Observed order and FileData result |
| --- | --- |
| Slot 2, Hub to Save Progress and Exit | Worker control read back token `19168117`. The game returned to the menu without a worker cleanup, worker destroy, or player cleanup popup. Slot 2 held the control and token only. |
| Same process, load slot 3 | Worker control read back a distinct token, `6717003`. Slot 2 retained its original probe values. |
| Slot 3, Hub to Alt+F4 | Additive player cleanup displayed matching owner and active token `6717003`. The marker appeared in the slot 3 file immediately after close. Slot 2 was unchanged at this point. |
| Relaunch through Steam, before choosing a slot | Both save file timestamps advanced. Slot 3 still contained its token and worker control, but the cleanup marker was gone. Steam logged an upload on exit and reported nothing to download on relaunch. The cause of the rollback is unverified. |

The bundled API 3 game-event list contains no documented pre-save, pre-slot-switch, or shutdown hook. `enter_hub` and `enter_raid` observe arrival; `player_spawn` observes instance creation. `raid_extracted` covers successful extraction before the results screen, and `mod_unload` covers mod-data refresh. None establishes the required order on the ordinary Hub save path. The window-close cleanup can address the outgoing slot during its invocation, but its write did not survive restart. Room transitions and forced process termination were outside this probe.

| Approach | Fit with the current policy |
| --- | --- |
| Retain the current per-step progress write below the cap | Preserves current behavior and avoids a new in-memory loss window. The measured write cost remains. |
| Periodic checkpoints plus a supported pre-save hook | Requires a hook that can access the outgoing slot and commit through the authoritative save on every normal transition. The restart result also requires a durability check before promising a crash-loss bound. |
| Mutate a slot-scoped FileData struct in memory and let the engine serialize it | Verified for Hub Save Progress and Exit and a subsequent Steam relaunch. Direct window close, room changes, memory ownership after a slot switch, and canonical scalar compatibility still need proof. The API documents struct values but gives no guarantee about this persistence behavior. |
| Periodic checkpoints plus the existing lifecycle callbacks | May reduce writes, but can lose the unsaved tail on ordinary save and window close. This requires a different loss policy. |

The struct probe made one FileDataWrite in slot 2 with `struct_trial.step=1`, then used StructSet on the value returned by FileDataRead to set the field to 2. Another FileDataRead saw 2 while the slot file still held 1. Save Progress and Exit wrote 2 to slot 2, and the value survived a normal menu quit and Steam relaunch before loading any slot. Slot 3's probe fields did not change. The probe did not measure write volume, prove reference ownership across transitions, or change the production schema.

No 600-step checkpoint was implemented. The local evidence directory is `C:\projects\_backups\zero-sievert-2026-11-12\save-boundary-v3`.

The documented `container_opened(chest_instance, chest_id, first_open)` identifies an open, while `item_acquired(item_id, quantity)` supplies no source chest. `npc_died` provides NPC and killer details but supplies no collection receipt. The known incomplete-Hub pending clear can erase an outstanding reward. Leave acknowledgement changes pending evidence that ties item removal to the specific reward chest across reload. `InventoryItemExists` is documented as inventory-only. `StashItemExists` and `InventoryAndStashItemCount` cover unlocked stash pages separately. The historical maximum remains the active mining level after loss or sale.

## Controlled comparison

On an isolated Windows profile, run each payload separately with the same game build, save copy, scene, enabled mods, FPS and observation duration. Use a five-second sample for each of inactive Rig, active Rig below cap, and active Rig at cap. Seed the at-cap state in a disposable fixture and return to an exact hashed payload before sampling. Record progress delta, worker count if instrumented, save-file timestamps, and process logical write operations/bytes. Repeat an unstable sample only when needed. If process counters show a material difference, use a short file I/O trace to attribute writes to paths. Compare pause, Hub/raid, save/reload, two slot switches, settlement and reward count/price/pending state, then graceful and forced exit on disposable saves. Process counters cover all game I/O. They do not measure physical SSD writes.
