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

## Mutable state follow-up

Runtime target was Windows 1.4.13, Mod API 3, Steam build 26535665. Only the local probe was enabled. The exact probes and filtered save records are under `C:\projects\_backups\zero-sievert-2026-11-12\mutable-state-v4`. The probe used a separate mod namespace and did not change any GPU Mining key.

| Path | Live readback and local file result |
| --- | --- |
| Hub window close, slot 2 | The existing saved struct held 2. StructSet changed it to 3, and a fresh FileDataRead saw 3. The file still held 2. Alt+F4 closed the window without changing the file timestamp or value. Steam relaunch still showed 2. There was no evidence of the normal-save serialization of the mutable state. |
| Completed explicit checkpoint, slot 2 | FileDataWrite seeded 11. The probe changed the live field to 12, wrote the struct, then changed it to 13 without another write. Fresh FileDataRead showed 13 while the local file held 12. A targeted Stop-Process -Force ended the game with the diagnostic modal open. The slot file still held 12 immediately after the kill and after Steam relaunch. |
| Same-process slot 2 → 3 → 2 | A separate FileDataRead through ScriptGet saw 201 after the slot 2 struct was mutated from 200, while the file held 200 until normal save. Slot 3 read its own owner and 300, then saw 301 after mutation. The next slot 2 worker read 201. The files held 201 and 301 under their respective slot tokens. |
| Hub → Forest, slot 3 | A test-only position change placed the player near the conductor. Native departure took the slot from disk 301 and live 302 to disk 302. A newly spawned worker read 302 in `room1`. In playable Forest, the player callback mutated 302 → 303 and independently read 303. The corrected instance lookup found no active diagnostic worker even though the player callback worked. This does not distinguish destruction from deactivation. |
| Forest abandonment → reload to Hub, slot 3 | With live 303 and disk 302, Lose Progress and Exit left the slot file at 302 with the same timestamp. Loading slot 3 in the same process created another worker in `r_hub`, which read 302. |

The extraction helper failed after lookup returned -1. The guard now checks that sentinel explicitly because InstanceExists(-1) had returned true in the player callback. A separate attempt to provoke a combat death did not reach a death screen. In v4 this left successful extraction, death/respawn, and transitions within a raid unverified. See Forest v5 below for the exit results. The abandoned run establishes behavior for the explicit loss path only.

The completed-write test establishes recovery from one game process kill after the checkpoint was visible to another process. It does not establish filesystem atomicity or a loss bound if an interruption overlaps the write, if the previous file becomes unreadable, or if the operating system or storage loses cached data. The earlier player cleanup write rollback still precludes a direct-window-close guarantee.

Each successful worker test fetched the active FileData through a stateless helper and used the returned structure within the callback. The immediate mutation/readback while the file held an older value establishes live mutable behavior in the active context. It gives no guarantee about reference identity across a room or slot reload. An initial attempt to capture a top-level Catspeak local in an exposed helper produced an undefined value at runtime. The corrected probe did not retain an outgoing reference, so it establishes isolation for fresh reads only. A production worker should likewise avoid retaining the structure across callbacks unless a narrower owner and lifetime is demonstrated.

### Production schema and remaining gate

The bundled API describes FileDataRead, FileDataWrite, and StructSet. It exposes no documented mechanism for mutating a stored numeric scalar without rewriting it. Keep `gpu_mining_3485717804_progress_steps` numeric. If the runtime gate is cleared, the smallest compatible candidate is a separate versioned progress struct with one authoritative step count and a one-time import. Read valid canonical v1 progress first, then use the existing legacy migration when canonical state is absent. The new key must explicitly take authority once a valid conversion is committed. Re-entry must reuse the new state, including a valid zero after settlement. A frozen v1 scalar cannot be a live mirror because the engine serializes the struct during native saves. The current v1 code accepts any present version marker, so a downgrade needs an explicit export of the last saved struct step into the numeric key and restoration of the v1 schema before loading. Migration interrupted between writes and the export path need verification before adopting this design. No schema or reward changes were made.

Production remains gated on the playable-raid worker lifecycle and preservation of progress on raid exits. Abandonment drops the memory-only tail. Verify that the production worker can tick once per eligible step in playable Forest and that a return path can preserve the tail. Test a separate explicit checkpoint in a raid if the path normally rolls back the slot snapshot. The new struct was verified using a probe, with no production active-mining throughput measurement. The existing below-cap control is 753,623,543 logical bytes over 5.019 s at about 16–17 FPS. Both the published path and the restored below-cap path call FileDataWrite once per progress-changing step for one worker. An equivalent published/current/candidate comparison, migration checks, and reward quantity and duplicate checks still require an eligible candidate. The cap comparison does not measure active mining.

## Controlled comparison

On an isolated Windows profile, run each payload separately with the same game build, save copy, scene, enabled mods, FPS and observation duration. Use a five-second sample for each of inactive Rig, active Rig below cap, and active Rig at cap. Seed the at-cap state in a disposable fixture and return to an exact hashed payload before sampling. Record progress delta, worker count if instrumented, save-file timestamps, and process logical write operations/bytes. Repeat an unstable sample only when needed. If process counters show a material difference, use a short file I/O trace to attribute writes to paths. Compare pause, Hub/raid, save/reload, two slot switches, settlement and reward count/price/pending state, then graceful and forced exit on disposable saves. Process counters cover all game I/O. They do not measure physical SSD writes.

## Forest v5: worker and raid exits

Tested slot 3 on Windows 1.4.13 / API 3 / Steam build 26535665. The temporary mod used a separate FileData namespace and the current worker's object type, `player_spawn` hook and origin coordinates. The probe counted real worker callbacks in memory alongside an additive `obj_player` step control. A template enumerator used this build's native `obj_mod_generic` index 1023. The initial combined report errored in Hub and was excluded. Its corrected successor used the numeric template index and can identify marked instances independently of the callback tally.

| Boundary | Player steps | Worker steps | Active marked worker |
| --- | ---: | ---: | --- |
| Initial Hub | 120 | 120 | One, marker 3595698 |
| Forest `enter_raid` | — | — | Zero, player had already recorded execution from a different marker 4818020 |
| Playable Forest | 120 | 0 | Zero, last executed marker still 4818020 |
| Hub after abandoning and loading slot 3 | 120 | 120 | One, marker 9930979 |
| Hub after native combat death | 120 | 120 | One, marker 1072226 |
| Playable Forest with manual near-player spawn | 120 | 120 | One, marker 3055118 |

The worker was created and stepped before `enter_raid`, based on its distinct marker written to the Forest player by the worker callback. It was already absent from active enumeration at `enter_raid` on three trips. The 0/120 gameplay result establishes a stopped worker during the sampled interval. Destruction and deactivation remain possible. The manual spawn changed both placement and timing. It proves the template can step in Forest, while the current spawn path does not keep it stepping there. It does not establish duplicate behavior if the original instance reactivates.

In the abandonment run, the player consumed a quick-slot item (2 → 1), then a completed `FileDataWrite` of the live mutable value 201 left slot 3 on disk at 200. Its timestamp and decoded non-mod field digests matched before the write, after the call returned, after gameplay resumed, and after `Lose Progress and Exit`. Reload recovered 200 and restored the item count to two. That raid write did not serialize the tested live inventory change or establish a durable checkpoint. The bundled `FileDataWrite` contract describes a write to the current mod's save data and promises no immediate disk serialization. The previous successful Hub write and process-kill test cannot establish raid durability.

A separate run spawned two vanilla boars with `InstanceCreate`. Native combat killed the player and the native results identified a boar. The `player_death` callback saw live mutable 201 and the slot file still held 200. Using the death screen's Skip returned directly to Hub, where a fresh read saw 201 and the slot file now held 201. Hub entry uses the current production initialization, so the test does not identify which native or mod-originated serialization wrote 201. The numeric key stayed 1000 on both earlier runs because the test had no active production worker in playable Forest. This is not a comparison of changed numeric progress with changed mutable progress for those exits.

For the assisted extraction run, the near-player worker was allowed through 12 steps of the existing numeric mining path, and a separate in-memory mutation changed the mutable marker to 202. The in-raid file still held numeric 1000 and mutable 201. After the assisted run, the game was in Hub and its saved successful-raid counter had increased from 16 to 17. The new Hub worker sample (marker 2954419, 120/120) and the save file both read numeric 1012 and mutable 202. Save Progress and Exit followed by same-process slot 3 reload produced the same pair in both live state and disk, with a new worker (9550695, 120/120). The results or callback popup could not be observed after reconnecting. The file and fresh reads establish preservation through the recorded successful-raid return without identifying when `raid_extracted` ran relative to serialization.

Keep the canonical numeric key and existing legacy path in production. The separate mutable structure is viable for the tested normal Hub save and the two raid-to-Hub flows. A raid `FileDataWrite` alone cannot meet the observed requirement for on-disk checkpoints in playable Forest. Saving at native boundaries alone would leave potentially more than 600 unsettled steps at risk in a long raid once the worker is fixed. A separate journal would need a game-supported storage API, explicit slot identity and safe replay semantics. The shipped documentation reviewed here gives no supported route for that design. First isolate worker spawn timing versus position using the same template and independently marked controls, including after moving away from the spawn. Then seek a supported in-raid persistence mechanism that preserves native rollback, and compare abandonment with changed numeric progress before deciding its policy. Raid subrooms, exact extraction callback ordering, crash or interrupted writes during a raid, and reward regressions still need verification. No production checkpoint candidate or active-mining after measurement was produced.

Reproducible scripts, on-screen readouts transcribed in `observations.md`, and filtered save snapshots are in `C:\projects\_backups\zero-sievert-2026-11-12\raid-lifecycle-v5`.

## GPU v7: additive callback and mutable progress

Windows 1.4.13, Mod API 3, build 26535665. Candidates were installed as local `GPU Mining System` (FileData is isolated by mod name) with the Workshop copy held aside. A test-only reporter added after the production callback sampled 120 player steps on F6. Evidence: `C:\projects\_backups\zero-sievert-2026-11-12\raid-worker-v6` and `gpu-v7`.

Four-worker comparison (v6): `player_spawn` ran with the player at `(0, 0)`, so both early workers were at `(0, 0)`. They stepped 57 times during Forest setup and then stopped. A late worker at `(0, 0)` stayed at 0. A late worker at the player (3072,1328) counted 120/120. It counted 0 at 4433.92,1297.14 (about 1360 px away) and 120 again after the player returned. This shows spatial deactivation. It rules out creation timing, room destruction or lookup error as the cause.

| Check | Result |
| --- | --- |
| `e9d1566` additive callback | Hub 103087→103207 and playable Forest (3264,3632) 103759→103879: delta 120 each |
| Migration, slot 3 numeric 103292 | Structure created with steps = mirror = 103292; 103580→103700, unsaved 408 |
| Active Hub logical writes | 40.018 s: 14,071 operations, 36,975,850 bytes (0.92 MB/s); disk steps 103892→106292, only at 600-step multiples; numeric key unchanged |
| Per-step baseline (`bc0f0ae`, same slot) | 5.019 s: 133,129 operations, 753,623,543 bytes (150 MB/s) at 16–17 FPS |
| Forced kill in Hub | Disk steps 107492 = 103292 + 7×600, unsaved 0; reload resumed at 107492 with mirror synced |
| Playable Forest | 108926→109046 delta 120, unsaved 954, no raid write |
| Lose Progress and Exit | Reload resumed at the native departure value 108179 |
| Slot 2 (numeric 685) | Separate migration, delta 120; Save Progress and Exit stored live steps 1808 |
| Cap and settlement, slot 2 | Test-only seed 161940: Hub reached 162000 (delta 0, cap checkpoint). Reload: pending 1, price 234491→143030, numeric = mirror = 0, one Hub checkpoint at 600 |
| Slot 3 after slot 2 | 108708→108828, mirror 108582, price 199895 unchanged |

About 9.2 MB of logical writes per Hub checkpoint matches about 9.4 MB per step in the baseline. Only the call frequency changed (1 per 600 eligible steps instead of 1 per step). The measured step rate (about 60 per second) is higher than the baseline's 16–17 FPS. This is consistent with the per-step write overhead being removed, but it was not isolated as the cause.

Not run with this exact build: native extraction and genuine death (earlier probes showed both carry the live structure into the Hub), legacy pre-canonical saves, a Steam relaunch after a checkpoint, and multi-mod callback coexistence. A Steam Cloud download replaced a locally edited slot 2 fixture at launch, so the cap was seeded in memory instead.

## GPU v8: extraction, death and pending BTC

Windows 1.4.13, Mod API 3, build 26535665, slot 3 (Rig level 10). The candidates were installed as the local `GPU Mining System`. A separate `GPU Diag Events` mod logged events into its own per-slot FileData, so it did not take over the production event slots. Evidence: `C:\projects\_backups\zero-sievert-2026-11-12\gpu-v8`.

| Check (`84add0e`) | Result |
| --- | --- |
| Extraction | Forest unsaved 2471 (no raid write); `raid_extracted` 130152; Hub 130680 with mirror = numeric = steps; F6 delta 120; reload 131116 |
| Death (rookie bandits) | `player_death` 133447; Hub 133658 with mirror synchronized; F6 delta 120 |

The player keeps stepping on the exit and death screens. That is why Hub values exceed the event values.

Pending BTC loss with `84add0e`: settlement put 10 BTC into chest instance 200682 (`loot_generated` listed 10 `btc` entries). The player took 3. After Save Progress and Exit and a reload, `pending_btc` was 0, the new chest 200922 was generated with 0 items, and the 7 BTC were gone. Every Hub entry generated a new chest instance, and no earlier chest reappeared. Taking an item fires `item_acquired btc x1`; putting it back fires `item_removed` and `item_dropped` with the same chest instance; reopening reports `first_open` false.

| Check (ledger, `8226533` logic) | Result |
| --- | --- |
| Settlement | pending 10, price changed once |
| Take 2, return 1 | pending 9 |
| Reload before full collection | New chest held 9 |
| Hub re-entry after death | `loot_generated` n=9 |
| Second cycle with 9 outstanding (additive build) | pending 19, one price change |
| Take all | 19 acquisitions, pending 0; reload: empty chest, no regeneration |
| Refill build: 4 outstanding + cycle | pending 10 (not 14), one price change |
| Refill build: 13 outstanding (3 player BTC returned) + cycle | pending 13, one price change |
| Slot 2 | Own pending 1 and price 143030 |

Not tested: a crash between taking BTC and the next save, BTC grants by other mods while the reward chest is the last opened container, a Hub re-entry by extraction with BTC outstanding (death re-entry was tested), and a genuine legacy pre-canonical save.
