#!/usr/bin/env python3
"""Static regression checks for ZERO Sievert mod payloads (no game required).

Usage: python3 tools/static_check.py [mod_dir]

Without an argument the GPU Mining payload is checked, including its gameplay
invariants. With a mod directory only the generic Mod API checks run.

These are string-level checks. They reject known failure patterns; they do
not prove Catspeak runtime behavior.
"""
import csv
import pathlib
import re
import sys

DEFAULT_MOD = pathlib.Path(__file__).resolve().parent.parent / "mod"
MOD = pathlib.Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT_MOD
GPU_MINING = MOD == DEFAULT_MOD
EXPOSE_PREFIX = "GpuMining3485717804"
errors = []

IDENT = r"[A-Za-z_]\w*"


def strip(src):
    src = re.sub(r'@?"(?:\\.|[^"\\])*"', '""', src)
    return re.sub(r"--[^\n]*", "", src)


def func_spans(src):
    """Yield (params, body_start, body_end) for every func, outermost first."""
    for m in re.finditer(r"\bfunc\s*\(([^)]*)\)\s*\{", src):
        depth, i = 1, m.end()
        while depth and i < len(src):
            depth += {"{": 1, "}": -1}.get(src[i], 0)
            i += 1
        yield m.group(1), m.end(), i - 1


def top_level_text(src):
    """Source with every function body blanked out."""
    out, last = [], 0
    for _, start, end in sorted(func_spans(src), key=lambda s: s[1]):
        if start < last:
            continue
        out.append(src[last:start])
        last = end
    out.append(src[last:])
    return "".join(out)


scripts = sorted(MOD.rglob("*.script"))
codes = {path: strip(path.read_text(encoding="utf-8", errors="replace")) for path in scripts}

for path, code in codes.items():
    name = path.relative_to(MOD)
    for a, b in (("{", "}"), ("(", ")"), ("[", "]")):
        if code.count(a) != code.count(b):
            errors.append(f"{name}: unbalanced {a}{b}")

    # Mod API 3: a function given to an event, object script, timer or
    # ScriptExpose cannot rely on variables defined outside itself. Reject
    # any top-level binding (let or plain assignment) used inside a func.
    top = top_level_text(code)
    top_names = set(re.findall(rf"^\s*(?:let\s+)?({IDENT})\s*(?:[-+*/]?=)(?!=)", top, re.M))
    for params, start, end in func_spans(code):
        body = code[start:end]
        local = set(re.findall(IDENT, params))
        local |= set(re.findall(rf"\blet\s+({IDENT})", body))
        for inner_params, _, _ in func_spans(body):
            local |= set(re.findall(IDENT, inner_params))
        for top_name in sorted(top_names - local):
            if re.search(rf"(?<![\w.]){re.escape(top_name)}\b", body):
                errors.append(f"{name}: top-level '{top_name}' used inside func")

# ScriptGet names must be exposed by this mod or be one of its script files.
# A ScriptGet outside any func runs immediately, so its ScriptExpose must
# come earlier in the same file.
raw = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in scripts)
exposed = re.findall(r'ScriptExpose\(\s*"([^"]+)"', raw)
script_files = {str(p.relative_to(MOD)) for p in scripts} | {p.name for p in scripts}
for path in scripts:
    text = path.read_text(encoding="utf-8", errors="replace")
    blanked = top_level_text(re.sub(r"--[^\n]*", "", text))
    for m in re.finditer(r'ScriptGet\(\s*"([^"]+)"', blanked):
        expose = re.search(r'ScriptExpose\(\s*"%s"' % re.escape(m.group(1)), text)
        if expose and expose.start() > m.start():
            errors.append(f"{path.name}: ScriptGet('{m.group(1)}') runs before its ScriptExpose")
for wanted in re.findall(r'ScriptGet\(\s*"([^"]+)"', raw):
    if wanted not in exposed and wanted not in script_files:
        errors.append(f"ScriptGet('{wanted}') has no matching ScriptExpose")
if GPU_MINING:
    for name in re.findall(r'ScriptExpose\(\s*"([^"]+)"', raw):
        if not name.startswith(EXPOSE_PREFIX):
            errors.append(f"ScriptExpose name '{name}' is not namespaced")

# Mod API 3: NpcCopy's destination ID must be new, so it must not follow
# NpcCreate of the same ID.
created = set(re.findall(r'NpcCreate\(\s*"([^"]+)"', raw))
for dest in re.findall(r'NpcCopy\(\s*"([^"]+)"', raw):
    if dest in created:
        errors.append(f"NpcCopy destination '{dest}' was already created by NpcCreate")

if GPU_MINING:
    def script(name):
        return (MOD / "scripts" / name).read_text(encoding="utf-8")

    init = (MOD / "init.script").read_text(encoding="utf-8")
    items = script("item.script")
    rigs = script("rig.script")
    hub_rig = script("hub_rig.script")
    technician = script("technician.script")
    apartment = script("apartment_rig.script")

    # Mining speed: 45 minutes with one card, 15 with ten, evenly spaced factors.
    speeds = re.search(r"let speeds = \[([^\]]+)\]", init)
    speeds = [float(v) for v in speeds.group(1).split(",")] if speeds else []
    if len(speeds) != 11 or speeds[0] != 0 or any(abs(speeds[n] - 3 ** ((n - 1) / 9)) > 1e-4 for n in range(1, 11)):
        errors.append("mining speeds are not 3^((n-1)/9)")
    if "let capacities = [0, 2, 2, 3, 3, 3, 3, 4, 4, 4, 5]" not in init:
        errors.append("rig capacities changed")
    if "IrandomRange(8, 20) * 10000" not in init or "progress.price_due >= 162000" not in init:
        errors.append("BTC price is not 80000..200000 in steps of 10000 every 45 minutes in raids")
    # The value of a BTC is fixed when it leaves the rig; a found one is 140000.
    if 'ItemSetPriceValue("btc"' in init or 'ItemSetPriceValue("btc", 140000)' not in items:
        errors.append("the value of found BTC is not fixed at 140000")
    if "while (price_step <= 20)" not in items or "ItemSetPriceValue(locked_id, price_step * 10000)" not in items:
        errors.append("BTC items with fixed prices missing")
    if '"btc_usb",1]' in items.replace(" ", ""):
        errors.append("btc_usb recipe reintroduced")
    # Card price and recipe belong together, see docs/implementation.md.
    recipe = dict((k, int(v)) for k, v in re.findall(r'\["(\w+)",\s*(\d+)\]', items[items.index("-- GPU recipe"):]) if k != "gpu")
    if recipe != {"military_circuit": 3, "ram": 3, "cpu": 4, "ssd": 2, "power_bank": 1, "fan": 4, "wires": 8} \
            or 'ItemSetPriceValue("gpu", 400000)' not in items:
        errors.append(f"card price or recipe changed: {recipe}")
    if 'ItemSetPriceValue("btc_usb", 250000)' not in items:
        errors.append("btc_usb fixed value is not 250000")
    # Older saves hold miner_0..miner_10, so all of them must stay defined.
    # Their levels carry over to the bunker rig, so they must not be worth
    # money or be craftable as well.
    if "while (level <= 10)" not in rigs or 'let rig_id = "miner_" + String(level);' not in rigs \
            or "ItemBarterCreate(rig_id)" not in rigs:
        errors.append("miner_0..miner_10 are not all defined")
    if "ItemSetPriceValue(rig_id, 0)" not in rigs:
        errors.append("rig items have a value")
    if re.search(r'"miner_\d*"[^;]*CraftingRecipe|CraftingRecipe[^;]*miner_', raw, re.S):
        errors.append("rig recipe reintroduced")
    for key in ("state_version", "progress_steps", "rig_seen", "max_rig_level",
                "pending_btc", "btc_price"):
        if f'"gpu_mining_3485717804_{key}"' not in init:
            errors.append(f"canonical key {key} missing")
    if 'FileDataWrite("gpu_mining_3485717804_state_version", 1)' not in init:
        errors.append("migration version 1 not written")
    for legacy in ("Time BTC", "Rig level", "Rig made", "Rig has", "btc price"):
        if f'FileDataRead("{legacy}")' not in init:
            errors.append(f"legacy migration key '{legacy}' not read")
    if re.search(r'ObjectSetScript\(\s*"obj_player"', init):
        errors.append("direct obj_player script override reintroduced")
    # Mining must not depend on a separately spawned object: it is deactivated
    # away from the player in raids (Windows probe v6).
    if not re.search(r'ObjectAddScript\(\s*"obj_player",\s*"step_normal_event"', init):
        errors.append("mining is not an additive obj_player step callback")
    if "gpu_mining_3485717804_worker" in init or '"player_spawn"' in init:
        errors.append("spatial mining worker or player_spawn spawn reintroduced")
    # Mutable progress: the step callback mutates the progress struct and may
    # only write it as the Hub checkpoint (every 600 eligible steps or cap).
    step = re.search(r'ObjectAddScript\(\s*"obj_player",\s*"step_normal_event",\s*func', init)
    if step:
        body = init[step.end():init.find("\n});", step.end())]
        writes = re.findall(r'FileDataWrite\(\s*"([^"]+)"', body)
        if writes or "store_mined" in body:
            errors.append(f"step callback writes {writes}: it may only change the structure in memory")
        if "if (GameIsInRaid() == false) {\n        return;" not in body[:200]:
            errors.append("mining is not limited to raids")
        for needle in ('StructSet(progress, "steps", next_steps)', "next_steps -= 162000", ">= rig_capacity(level)"):
            if needle not in body:
                errors.append(f"mining step missing: {needle}")
    # Pending BTC is the rig's store: never cleared on Hub entry, only
    # reduced by what went into the bag.
    if re.search(r'FileDataWrite\(\s*"gpu_mining_3485717804_pending_btc",\s*0\s*\)', raw):
        errors.append("pending BTC is cleared unconditionally")
    writers = [p.name for p in scripts
               if re.search(r'FileDataWrite\(\s*"gpu_mining_3485717804_pending_btc"', p.read_text(encoding="utf-8"))]
    if sorted(writers) != ["hub_rig.script", "init.script"]:
        errors.append(f"pending BTC is written in {writers}")
    for needle in ('has_space = InventoryAdd({ item : item_id, quantity : 1 })',
                   'FileDataWrite("gpu_mining_3485717804_pending_btc", Clamp(stored - taken, 0, 100))'):
        if needle not in hub_rig:
            errors.append(f"taking BTC out of the rig missing: {needle}")
    for needle in ('FileDataWrite("gpu_mining_3485717804_max_rig_level", Clamp(level + 1, 0, 10))',
                   'FileDataWrite("gpu_mining_3485717804_installed", 1)'):
        if needle not in technician:
            errors.append(f"technician hand-over missing: {needle}")
    # Verified positions: see docs/implementation.md.
    if 'NpcSpawn("gpu3485717804_technician", 551, 1018)' not in init or 'ObjectSpawn("btc_obj", 320, 900)' not in hub_rig:
        errors.append("bunker positions changed")
    for needle in ("[[377, 434], [376, 1121], [337, 965], undefined]", "[[376, 364], [377, 1002], undefined, [1017, 1030]]",
                   "CoopIsAuthority()",
                   'ChestAddSpecialItem("gpu3485717804_rig", "miner_0", 100)', "chest.tipo ="):
        if needle not in apartment:
            errors.append(f"apartment rig missing: {needle}")
    rooms = re.findall(r"\[([01]), ([0-3]), (\d+), (\d+)\]", apartment)
    if len(rooms) != 24 or len(set(rooms)) != 24 or [r[0] for r in rooms].count("0") != 11:
        errors.append("apartment rooms are not 11 on the ground floor and 13 upstairs")
    if len(re.findall(r"\[\[\d+, \d+\](?:, \[\d+, \d+\]){3}\]", apartment)) != 4 or "IrandomRange(0, 23)" not in apartment:
        errors.append("apartment spots are not four per room type")
    if 'ChestAddSpecialItem("electronic_box", "miner_0", 1.22)' not in rigs:
        errors.append("electronics box rig chance is not 1% after decay")
    for old in ("bitcoin_npc", "bitcoin_chest", "SyncRigState", ".hp = 0"):
        if old in raw:
            errors.append(f"kill-the-NPC reward workaround reintroduced: {old}")
    # An event keeps one callback per mod; a second one replaces the first.
    events = re.findall(r'EventAssignFunction\(\s*"([^"]+)"', raw)
    for event in sorted({e for e in events if events.count(e) > 1}):
        errors.append(f"event {event} is assigned more than once")
    if re.search(r"LOCAL TEST|KeyboardCheck", raw):
        errors.append("local test code in the payload")

    # Distant instances sleep before map_generated runs, so nothing can be placed then.
    if 'EventAssignFunction("map_generated"' in raw:
        errors.append("placement on map_generated reintroduced")

    # GetInstanceOfObject fails in the game (1.5.2) for objects made with
    # ObjectCreate, although its documentation allows them.
    for name in re.findall(r'GetInstanceOfObject\(\s*"([^"]+)"', raw):
        if not name.startswith("obj_"):
            errors.append(f"GetInstanceOfObject on the mod's own object {name}")

    # Sprites named with a level must exist for every level.
    for level in range(11):
        for name in (f"rig_{level}.png", f"rig_chest_{level}.png"):
            if not (MOD / "sprite" / name).is_file():
                errors.append(f"sprite {name} missing")
    for name in re.findall(r'SpriteLoad\([^;]*?"(sprite/[^"]+\.png)"', raw):
        if not (MOD / name).is_file():
            errors.append(f"{name} missing")

    # Text: every catalog has the same keys and placeholders, and the scripts
    # use exactly those keys.
    catalogs = {}
    for path in sorted((MOD / "lang").glob("*.csv")):
        with path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.reader(handle))
        if rows[0] != ["Descriptor", "Text"] or any(len(row) != 2 or not row[1].strip() for row in rows):
            errors.append(f"{path.name}: malformed row")
            continue
        catalogs[path.stem] = dict(rows[1:])
        if len(catalogs[path.stem]) != len(rows) - 1:
            errors.append(f"{path.name}: duplicate key")
    english = catalogs.get("english", {})
    if len(catalogs) != 14:
        errors.append(f"{len(catalogs)} language catalogs, expected 14")
    for name, catalog in catalogs.items():
        if f'LanguageAddStrings("{name}","lang/{name}.csv")' not in raw:
            errors.append(f"{name}: catalog is not loaded")
        if set(catalog) != set(english):
            errors.append(f"{name}: keys differ from English: {sorted(set(catalog) ^ set(english))}")
        for key, text in catalog.items():
            if sorted(re.findall(r"\{\w+\}", text)) != sorted(re.findall(r"\{\w+\}", english.get(key, ""))):
                errors.append(f"{name}: placeholders differ in {key}")
    used = set(re.findall(r'Translate\("([^"]+)"\)', raw))
    if used != set(english):
        errors.append(f"text keys used and defined differ: {sorted(used ^ set(english))}")
    if "{ version : 1, steps : numeric_steps, mirror : numeric_steps, unsaved : 0 }" not in init:
        errors.append("progress struct migration from the numeric key missing")

for e in errors:
    print("FAIL:", e)
print(f"{MOD}: {len(scripts)} scripts checked, {len(errors)} failure(s)")
sys.exit(1 if errors else 0)
