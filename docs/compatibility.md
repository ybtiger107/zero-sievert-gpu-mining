# Compatibility Audit

> **Version 2.0.0:** requires Mod API 5. The inventory scan, the NPC-kill reward chest, the reward ledger and the rig upgrade recipes discussed below no longer exist. Current design and the static checks against game 1.5.2 are in [implementation.md](implementation.md). The audit below is kept as the record for 1.x.

Static audit updated for Compatibility Restoration Phase 1 on 2026-10-06 and re-audited on 2026-10-28. No Windows runtime result is claimed.

## Game Baseline

- Latest statically inspected baseline: Game 1.4.6, Mod API 3, Steam build `26249078` (`_game-baseline-2026-10-28/steamapps/appmanifest_1782120.acf`, installed 2026-10-28 01:48 UTC; `data.win` compiled 2026-10-27 16:46 UTC, matching the 2026-10-27 "Improved Enemy AI" update).
- Previous baseline, kept unchanged: build `25269476` (`_game-baseline/`, installed 2026-10-06; `data.win` compiled 2026-09-12). It predates the 2026-10-16 AI rewrite.
- Between the two builds, `exposed_values.txt` removed no API used here. Item, weapon, and trader data is unchanged; `npc.json`, `npc_preset.json`, and `chest.json` changed. The vanilla templates, containers, trader, and recipe ingredients this mod uses are still present.
- Mod API 3 documents that event, object, and timer callbacks cannot rely on variables defined outside themselves (Examples 31, 35, 40), that `ScriptGet` should be called inside the function that uses a helper (Example 40), that FileData is a per-mod store isolated by mod name, that `NpcCopy` creates its destination ID, and that `EventAssignFunction` keeps one callback per event per mod.

## Verified Compatible (Static)

- Referenced vanilla containers, bosses, trader, NPC template, ingredients, and core objects are present in captured current game data.
- All referenced PNG assets exist in the published payload.
- Current documentation supports the Phase 1 APIs used for custom objects, object scripts, additive object scripts, inventory checks, file data, and NPC/chest configuration.

## Verified Incompatible

- The published implementation wrote Boolean values through `FileDataWrite`, whose documented value types are Real, String, Array, and Struct. Phase 1 replaces persisted flags with numeric `0/1` and moves runtime flags to instance state.
- The published player-step callback referenced `btc_price` outside the callback where it was declared. Phase 1 reads, validates, saves, and explicitly applies canonical price state.

## Suspicious / Needs Investigation

- A user reported “Crash with new version” on 2026-09-16; no stack trace or author response was visible.
- Mining runs as an additive `obj_player` step callback; the spatially deactivated `player_spawn` worker is removed (Windows v6/v7).
- The NPC-kill chest handoff remains; collection is acknowledged through documented events (see GM-5).
- Users reported rigs becoming unpickable when dropped and mining not completing after the stated time.
- Published custom content IDs remain global for save/content compatibility; canonical persistence is namespaced.

## Windows Runtime Test Required

- Clean load on the current game build and reproduction of the September 2026 crash report.
- Fresh save and existing-save migration, including numeric interpretation of legacy Boolean `Rig made` values.
- Worker count and lifecycle through hub, raids, room changes, death, reload, pause, and menus.
- Whether `InventoryItemExists` includes the stash.
- All ten upgrades, stash/inventory detection, save/reload, raid time, bunker time, and exact cycle duration.
- BTC-ready sprite, output count by level, collection, repeated cycles, and price persistence.
- Whether changing the item definition price updates already-owned BTC instances.
- BTC USB conversion and fixed value.
- Dropped-rig recovery and safe failure behavior.
- Mixed-mod tests with mods that alter `obj_player`, items, crafting, loot, traders, or bunker spawns.

## Cross-Mod Compatibility Risks

- The direct player-step replacement risk is removed.
- The additive `obj_player` step callback coexists with vanilla and other mods' callbacks by contract; a failing callback from another mod does not stop it.
- Non-namespaced published item, object, NPC, chest, and sprite identifiers; legacy FileData keys may remain in existing saves but are no longer written.
- New canonical FileData keys are namespaced; published content IDs are intentionally unchanged in Phase 1.
- Shared loot tables and Bar trader stock.
- Fixed bunker coordinates and copied NPC template.

## Content / Update Debt

- Decide whether mining should remain frame-based active play or use in-game days; a user requested the latter.
- Preserve the historical 45-minute nominal behavior until a deliberate balance decision is made.
- Define a reliable `PENDING -> COLLECTED` transition only after chest collection can be observed without inventory-delta heuristics.
- Replace the dropped-NPC chest workaround only if collection semantics and output persistence remain intact.
- Record the tested ZERO Sievert build after Windows validation.

## 2026-10-28 Audit Findings

| ID | Severity | Location | Finding | Origin | Status |
| --- | --- | --- | --- | --- | --- |
| GM-1 | P0 (likely) | `mod/init.script` constants/helpers | Top-level `let` values and helpers were read inside event/object callbacks. Mod API 3 states that such callbacks cannot rely on outside variables. The first correction (`5a35905`) used plain Catspeak globals, which the same documentation does not guarantee either. | Restoration (`4f8a91a`); incomplete fix `5a35905` | Corrected statically: keys and constants are literals inside each function; helpers use namespaced `ScriptExpose` and are fetched with `ScriptGet` inside callbacks. Runtime confirmation pending (issue #3) |
| GM-2 | P3 | `mod/init.script` initialization | State was initialized and the BTC price applied only from top-level `init` code. Mod API 3 examples do read and write FileData from `init`, so the earlier claim that FileData is unavailable there is withdrawn. Initializing on `enter_hub` with a worker fallback is kept because it is idempotent and also covers whatever save-slot semantics FileData has. | Restoration (`4f8a91a`) | Kept as hardening; save-slot semantics unverified |
| GM-3 | P2 | `btc_obj` create/step | `btc_inst` was unset when the first NPC lookup failed (an unset instance read), and the lookup was never retried, which stalled reward delivery (known issue 10). | Published | Fixed: explicit init and per-step retry |
| GM-4 | P3 | rig-state sync helper | Restoration dropped the published reset of the superseded tier's sprite, so a stale BTC-ready sprite could persist for that tier. | Restoration | Fixed |
| GM-5 | P1 | `enter_hub` pending clearing | Pending BTC is cleared by the next Hub entry with incomplete progress, including save load. Uncollected BTC can therefore be lost. This is the published anti-duplication behavior. | Published | Fixed in `6df1519`: entitlement kept until acknowledged collection via `loot_generated`, `container_opened`, `item_acquired` and `item_dropped`; settlement refills to `Max(outstanding, level)` |
| GM-6 | P2 | worker / `player_spawn` | Worker duplication and lifetime are unverified; a duplicate would multiply mining speed. | Restoration | Fixed in `1a253c4`: worker removed; additive player callback measured 120/120 in Hub and playable Forest |
| GM-7 | P2 | NPC lookup / kill | Depends on the undocumented `npc_name` and `hp` instance variables. The October AI rewrite is the main risk. | Published | Open: issues #2 and #3 |
| GM-8 | P2 | `InventoryItemExists` | Stash coverage is undocumented, so mining uses the historical maximum and continues after the Rig is lost. | Intentional compromise | Open: issue #4 |
| GM-9 | — | `bitcoin_npc` | `NpcCopy` without `NpcCreate` is the correct Mod API 3 usage: `NpcCopy` creates the destination ID, which must be new. | Published | No change needed |
| GM-10 | — | `FileDataRead` docs | Mod API 3 now states that a missing key returns `undefined` when no default is given, which matches the code. | Documentation | Resolved by documentation |
| GM-12 | P2 | FileData scope | Mod API 3 isolates FileData by mod name. Whether legacy keys written by the published mod under older builds are still visible, and whether the store is per save slot, is not documented. If they are not visible, legacy saves migrate to defaults. The `meta.ini` name `GPU Mining System` must not change. | External change | Open: legacy-save test (issue #3) |
| GM-11 | P3 | `mod/sprite/rig_chest_6_btc (1).png` | Unreferenced duplicate asset. | Published | Left unchanged (Workshop payload parity) |

Release readiness: not ready. The static corrections are complete and the payload is ready for Windows runtime testing on build `26249078`. Issues #1–#4 must pass first, including a fresh save, a save from the published `v1.0.1` (GM-1, GM-12), and two save slots in one session.

`python3 tools/static_check.py` rejects the original top-level `let` captures, the plain-global variant, `ScriptGet` names without a matching earlier `ScriptExpose`, `NpcCopy` onto an ID already created by `NpcCreate`, and drift in core invariants. It is a string-level check, not proof of Catspeak runtime behavior.

## 2026-11-12 Windows validation

Build `26535665` ran on Windows. The runtime probe returned game `1.4.13` and Mod API `3`. Bundled docs still label themselves Game 1.4.6 / Mod API 3. Build 26249078 was compared through the prior audit findings; its binaries and reference data were unavailable.

- Exact `07a5297` migrated a real legacy save and advanced progress. Active mining produced 753.6 MB of logical process writes over 5.019 seconds. The cap guard passed a same-scene A/B and settlement. An exact save/reload without collection cleared pending BTC. See [Windows FileData investigation](windows-filedata-2026-11-12.md).
- Normal Save Progress and Exit left none of the tested lifecycle flush markers, despite a successful worker step control. The approved 600-step direction needs a verified pre-save boundary. Issues #1–#4 remain open. The static checker and 15 modeled worker boundary cases passed.

Readiness: RUNTIME TESTED WITH BLOCKERS.

## 2026-11-14 mutable progress (`87838a1`)

- Progress authority moved to the `gpu_mining_3485717804_progress` Struct; ordinary steps mutate memory only. Hub checkpoint every 600 eligible steps or at the cap; no raid writes. The numeric key keeps its Real type as a mirror written at Hub entry and settlement.
- Windows active Hub, slot 3, level 10: 36,975,850 logical bytes and 14,071 write operations in 40.018 s, versus 753,623,543 bytes in 5.019 s for the per-step baseline. Details and lifecycle results are in the [Windows FileData investigation](windows-filedata-2026-11-12.md#gpu-v7-additive-callback-and-mutable-progress).
- Downgrading to an older version resumes from the numeric mirror (last Hub entry or settlement).
- Extraction and death with `a6ec2e5` preserved the live structure and synchronized the mirror (Windows v8). Pending BTC loss (GM-5) is fixed in `6df1519`.
- Still open: stash coverage (issue #4), NPC variable dependencies (GM-7), the original September crash report, and a runtime test of a genuine legacy (pre-canonical) save under this build.
