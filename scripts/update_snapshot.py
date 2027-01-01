"""Build user/character/snapshot.json from the file downloaded by scripts/ninja_fetch.js.

Usage:
  py scripts/update_snapshot.py <path to ninja-<name>.json>

Fails (exit 1, snapshot untouched) if any required part is missing.
Exit 2 = snapshot written, but poe.ninja data is older than the game log (refresh was throttled).
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

import pob_calc
from config import CLIENT_LOG

ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT = ROOT / "user" / "character" / "snapshot.json"
RAW_DIR = ROOT / "raw" / "poeninja"
SET1 = {"Weapon": "Main Hand", "Offhand": "Off Hand"}
SET2 = {"Weapon2": "Main Hand", "Offhand2": "Off Hand"}
BONDED_NODE = 42253  # Wisdom of the Maji (Shaman): the only source of Bonded modifiers
MOD_KEYS = ["enchantMods", "runeMods", "implicitMods", "explicitMods", "craftedMods", "fracturedMods", "desecratedMods"]


def fail(msg: str) -> None:
    print(f"ERROR: {msg}\nsnapshot.json NOT updated.")
    sys.exit(1)


def clean(s: str) -> str:
    """'+8% to [Resistances|Lightning Resistance]' -> '+8% to Lightning Resistance'."""
    return re.sub(r"\[([^\]|]*)\|?([^\]]*)\]", lambda m: m.group(2) or m.group(1), s)


def prop(item: dict, name: str) -> str | None:
    for p in item.get("properties") or []:
        if clean(p["name"]) == name and p.get("values"):
            return p["values"][0][0]
    return None


def item_summary(it: dict, bonded: bool = False) -> dict:
    out = {
        "name": " — ".join(x for x in (it.get("name"), it.get("typeLine")) if x),
        "base": it.get("baseType"),
        "rarity": it.get("rarity"),
        "ilvl": it.get("ilvl"),
        "requirements": {clean(r["name"]): r["values"][0][0] for r in it.get("requirements") or [] if r.get("values")},
    }
    defs = {k: prop(it, k) for k in ("Armour", "Evasion Rating", "Energy Shield")}
    out["defences"] = {k: v for k, v in defs.items() if v}
    if qual := prop(it, "Quality"):
        out["quality"] = qual
    if sockets := it.get("sockets"):
        out["sockets"] = len(sockets)
    if socketed := it.get("socketedItems"):
        out["socketed"] = [s.get("typeLine") or s.get("baseType") or s.get("name") for s in socketed]
    if it.get("corrupted"):
        out["corrupted"] = True
    phys, aps = prop(it, "Physical Damage"), prop(it, "Attacks per Second")
    if phys and aps:
        lo, hi = (float(x) for x in phys.split("-"))
        out["weapon"] = {"physical": phys, "aps": float(aps), "crit": prop(it, "Critical Hit Chance"), "pdps": round((lo + hi) / 2 * float(aps), 1)}
    mods = []
    for key in MOD_KEYS:
        for m in it.get(key) or []:
            tag = "" if key == "explicitMods" else f" ({key[:-4]})"
            if not bonded and clean(m).startswith("Bonded:"):  # Bonded mods work only with Shaman's Wisdom of the Maji
                tag = f" ({key[:-4]}; INACTIVE: Bonded needs Shaman's Wisdom of the Maji)"
            mods.append(clean(m) + tag)
    out["mods"] = mods
    ids = [m["id"] for group in (it.get("mods") or {}).values() for m in group]
    if ids:
        out["mod_ids"] = ids
    return out


def parse_quests(text: str) -> dict:
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if not lines or lines[0] != "QUEST REWARDS" or "Act 1" not in lines:
        fail("quest rewards block not found or not on tab 'All'")
    claimed, upcoming, act = [], [], None
    body = lines[lines.index("Act 1"):]
    i = 0
    while i < len(body):
        if re.fullmatch(r"Act \d+|Interlude \d+", body[i]):
            act = body[i]
            i += 1
            continue
        title = body[i]
        value = body[i + 1] if i + 1 < len(body) else ""
        (upcoming if value == "Upcoming" else claimed).append(f"{act} {title}" + ("" if value == "Upcoming" else f": {value}"))
        i += 2
    if not claimed and not upcoming:
        fail("quest rewards block is empty")
    return {"claimed": claimed, "upcoming": upcoming}


def parse_overrides(raw: dict | None) -> dict[str, str]:
    """Normalize poe.ninja passiveSkillOverrides (e.g. 'generic_attribute_intelligence_' -> 'int')."""
    out: dict[str, str] = {}
    for k, v in (raw or {}).items():
        s = str(v).lower()
        if "strength" in s:
            out[str(k)] = "str"
        elif "dexterity" in s:
            out[str(k)] = "dex"
        elif "intelligence" in s:
            out[str(k)] = "int"
        else:
            out[str(k)] = str(v)
    return out


def log_level(name: str) -> int | None:
    levels = re.findall(rf": {re.escape(name)} \([\w ]+\) is now level (\d+)", CLIENT_LOG.read_text(encoding="utf-8", errors="replace"))
    return int(levels[-1]) if levels else None


LEVEL_UP_RE = re.compile(r": (\S+) \([\w ]+\) is now level (\d+)")


def own_log(log: str, name: str) -> str:
    """The log from the character's first level-up on: Client.txt also holds the characters played before."""
    first = re.search(rf"^.*: {re.escape(name)} \([\w ]+\) is now level", log, re.M)
    return log[first.start():] if first else ""


def newer_character(log: str, name: str) -> str | None:
    """Another character of the user when the last level-up is theirs. A user's character is the first name to reach
    level 2 after a start in G1_1; other names in the log are party members."""
    mine, starting, last = {name}, False, name
    for line in log.splitlines():
        if 'area "G1_1"' in line:
            starting = True
        elif m := LEVEL_UP_RE.search(line):
            if starting and m[2] == "2":
                mine.add(m[1])
                starting = False
            if m[1] in mine:
                last = m[1]
    return last if last != name else None


# Elemental resistance penalty by AREA LEVEL of the zone you stand in (towns and hideouts included),
# not by act: https://www.poe2wiki.net/wiki/Maximum_Resistances . In game 2026-12-19: level 55 zone -40,
# level 60 town -50. (min area level, penalty), highest first.
AREA_PENALTY = [(65, -60), (60, -50), (54, -40), (45, -30), (33, -20), (16, -10), (1, 0)]
POE2BRAIN_DB = ROOT / "soft" / "poe2brain" / "data" / "poe2.sqlite"
AREA_RE = re.compile(r'^(\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}) .*Generating level \d+ area "([^"]+)"', re.M)
LEVEL_AREA_RE = re.compile(r'Generating level (\d+) area "([^"]+)"')


def area_penalty(level: int) -> int:
    return next(p for lvl, p in AREA_PENALTY if level >= lvl)


def next_penalty_band(level: int) -> tuple[int, int] | None:
    """(min area level, penalty) of the next harsher band, or None at -60."""
    higher = [b for b in AREA_PENALTY if b[0] > level]
    return higher[-1] if higher else None


ENDGAME_HUB = "G_Endgame_Town"  # The Ziggurat Refuge


def campaign_acts() -> dict[str, int]:
    import sqlite3

    if not POE2BRAIN_DB.exists():
        raise FileNotFoundError(f"{POE2BRAIN_DB} is missing: run setup.ps1")
    con = sqlite3.connect(POE2BRAIN_DB)
    acts = dict(con.execute("select area_id, act from campaign_areas"))
    con.close()
    return acts


def combat_areas(log: str, camp: dict[str, int]) -> list[tuple[int, str]]:
    """(area level, area) of campaign zones, maps and the endgame hub in log order, act towns skipped. Once a character
    has reached the endgame, later campaign zones are side visits and are dropped, until a new character starts in G1_1."""
    out, endgame = [], False
    for lvl, a in ((int(l), a) for l, a in LEVEL_AREA_RE.findall(log)):
        if a == "G1_1":
            endgame = False
        elif a == ENDGAME_HUB or (a.startswith("Map") and lvl >= 65):
            endgame = True
        if a == ENDGAME_HUB or a.startswith("Map") or (a in camp and "town" not in a.lower() and not endgame):
            out.append((lvl, a))
    return out


def combat_area_level(log: str | None = None) -> int | None:
    """Area level of the last campaign zone or endgame map entered that is not a town (Client.txt): where the fights are."""
    camp = campaign_acts()
    if log is None:
        log = CLIENT_LOG.read_text(encoding="utf-8", errors="replace")
    levels = [l for l, a in combat_areas(log, camp) if "town" not in a.lower()]
    return levels[-1] if levels else None


def log_acts(log: str | None = None) -> list[tuple[datetime, int]]:
    """(time, act) of every campaign zone entered, in log order. Act comes from poe2brain campaign_areas;
    zones outside the campaign (league, hideout, Sanctum) are skipped, so they never change the act."""
    acts = campaign_acts()
    if log is None:
        log = CLIENT_LOG.read_text(encoding="utf-8", errors="replace")
    return [(datetime.strptime(t, "%Y/%m/%d %H:%M:%S"), acts[a]) for t, a in AREA_RE.findall(log) if a in acts]


def current_stage(log: str | None = None) -> int | str | None:
    """Where the character plays now (Client.txt, shared by all characters): the act of the last campaign zone,
    or "endgame" when the last zone is the endgame hub or a map (see combat_areas for what is skipped)."""
    acts = campaign_acts()
    if log is None:
        log = CLIENT_LOG.read_text(encoding="utf-8", errors="replace")
    areas = combat_areas(log, acts)
    return acts.get(areas[-1][1], "endgame") if areas else None


def current_act(log: str | None = None) -> int | None:
    """Act of the current campaign zone, or None in the endgame."""
    stage = current_stage(log)
    return stage if isinstance(stage, int) else None


RES_STAT_ID = {"fire": "14", "cold": "15", "lightning": "16", "chaos": "17"}  # keys of poe.ninja breakdowns.stats


def ingame_resistances(pob: dict, breakdowns: dict, quests: list[str]) -> dict | None:
    """poe.ninja resistances with the penalty of the last combat zone's area level (campaign zone or map, Client.txt)
    instead of -60%, plus claimed quest rewards, minus charm effects (active only for seconds in game)."""
    act, level = current_act(), combat_area_level()
    if not level:
        return None
    pen = area_penalty(level)
    src = breakdowns.get("sources") or []
    stats = [s for s in (breakdowns.get("stats") or {}).values() if isinstance(s, dict) and s.get("mods")]
    res = dict(pob)
    # resistances whose PoB total already has quest rewards: breakdown source type 7, or since 2026-12-22 type 1
    # "<passive id>:<reward name>" ("49123:The Flame Core"), the name being in the quest list
    in_pob = set()
    qtext = "\n".join(quests)
    is_quest = lambda s: bool(s) and (s[0] == 7 or (s[0] == 1 and s[1].partition(":")[2] in qtext))
    for k in ("fire", "cold", "lightning", "chaos"):
        pen_delta = 0 if k == "chaos" else 60 + pen
        res[k] += pen_delta
        # elemental stats have a -60 base; chaos has no area penalty. Use poe.ninja stat id (14/15/16/17) first.
        by_id = (breakdowns.get("stats") or {}).get(RES_STAT_ID[k])
        if k == "chaos":
            match = [by_id] if isinstance(by_id, dict) and by_id.get("mods") and by_id.get("total") == pob[k] else []
        else:
            match = [s for s in stats if s["mods"][0][1] == -60 and s.get("total") == pob[k]]
            if any(s is by_id for s in match):
                match = [by_id]
        if len(match) == 1:
            # poe.ninja totals are capped at max resistance: rebuild the uncapped value from the mods
            res[k] = sum(m[1] for m in match[0]["mods"]) + pen_delta
            res[k] -= sum(m[1] for m in match[0]["mods"] if "Charm" in (src[m[2]] + ["", ""])[1])
            if any(is_quest(src[m[2]]) for m in match[0]["mods"]):
                in_pob.add(k)
    for n, kind in re.findall(r"([+-]\d+)% to (?:all )?(Fire|Cold|Lightning|Chaos|Elemental) Resistance", qtext):
        for k in (["fire", "cold", "lightning"] if kind == "Elemental" else [kind.lower()]):
            if k not in in_pob:
                res[k] += int(n)
    res["act"] = act
    res["area_level"] = level
    res["penalty"] = pen
    return res


def main() -> None:
    if len(sys.argv) != 2:
        fail("usage: py scripts/update_snapshot.py <ninja-<name>.json>")
    src = Path(sys.argv[1])
    for need, why in ((src, "wrong path of the download"), (CLIENT_LOG, "set game_dir in user/config.json and start the game once"),
                      (POE2BRAIN_DB, "run setup.ps1")):
        if not need.exists():
            fail(f"no file {need}: {why}")
    data = json.loads(src.read_text(encoding="utf-8"))
    m = (data.get("model") or {}).get("charModel")
    if not m:
        fail("no charModel in file")
    if not data.get("quest_all_clicked"):
        fail("quest tab 'All' was not clicked")

    name, level = m.get("name"), m.get("level")
    items = m.get("items") or []
    skills = m.get("skills") or []
    pob = m.get("pathOfBuildingExport")
    for what, ok in (("name", name), ("level", level), ("items", items), ("skills", skills), ("pob code", pob)):
        if not ok:
            fail(f"missing {what}")

    bonded = BONDED_NODE in (m.get("passiveSelection") or [])
    by_slot = {it["itemData"]["inventoryId"]: item_summary(it["itemData"], bonded) for it in items}
    gear = {k: v for k, v in by_slot.items() if k not in SET1 and k not in SET2}
    d = m["defensiveStats"]

    gems = []
    for s in skills:
        g = s.get("allGems") or []
        if not g:
            continue
        lvl = lambda x: (prop(x.get("itemData") or {}, "Level") or "").removesuffix(" (Max)") or None
        active = [x for x in g if not (x.get("itemData") or {}).get("support")]
        act_data = (active[0].get("itemData") or {}) if active else {}
        entry = {
            "name": active[0]["name"] if active else g[0]["name"],
            "level": lvl(active[0]) if active else None,
            "sockets": len(act_data.get("sockets") or []),
            "supports": [x["name"] for x in g if (x.get("itemData") or {}).get("support")],
        }
        if qual := prop(act_data, "Quality"):
            entry["quality"] = qual
        if act_data.get("corrupted"):
            entry["corrupted"] = True
        gems.append(entry)

    checked = m.get("lastCheckedUtc") or data["fetched_at"]
    checked_local = datetime.fromisoformat(checked.replace("Z", "+00:00")).astimezone()

    snap = {
        "fetched_at": checked_local.isoformat(timespec="seconds"),
        "fetched_note": "fetched_at = when poe.ninja last pulled the character from GGG (lastCheckedUtc)",
        "downloaded_at": data["fetched_at"],
        "source_url": data["url"],
        "character": {"name": name, "account": m.get("account"), "league": m.get("league"), "class": m.get("class"), "level": level},
        "stats": {
            "attributes": {"str": d["strength"], "dex": d["dexterity"], "int": d["intelligence"]},
            "life": d["life"], "energy_shield": d["energyShield"], "mana": d["mana"], "spirit": d["spirit"],
            "armour": d["armour"], "evasion": d["evasionRating"], "movement_speed": d["movementSpeed"],
            "resistances_pob": {"fire": d["fireResistance"], "cold": d["coldResistance"], "lightning": d["lightningResistance"], "chaos": d["chaosResistance"]},
            "resistances_note": "PoB calc: endgame -60% penalty; quest rewards included only if poe.ninja enabled them. Not in-game values.",
            "passive_counts": m.get("passiveCounts"),
        },
        "skills": gems,
        "weapon_set_1": {SET1[k]: by_slot[k] for k in SET1 if k in by_slot},
        "weapon_set_2": {SET2[k]: by_slot[k] for k in SET2 if k in by_slot},
        "gear": gear,
        "flasks": [item_summary(f["itemData"]) for f in m.get("flasks") or []],
        "jewels": [item_summary(j["itemData"]) for j in m.get("jewels") or []],
        "quest_rewards": parse_quests(data.get("questText") or ""),
        "passive_ids": {"main": m.get("passiveSelection"), "set1": m.get("passiveSelectionSet1"), "set2": m.get("passiveSelectionSet2")},
        "passive_overrides": parse_overrides(m.get("passiveSkillOverrides")),
        "pob_code": pob,
    }
    est = ingame_resistances(snap["stats"]["resistances_pob"], m.get("breakdowns") or {}, snap["quest_rewards"]["claimed"])
    if est:
        snap["stats"]["resistances_ingame_est"] = est
        snap["stats"]["resistances_ingame_note"] = (
            f"poe.ninja value with the area level {est['area_level']} penalty ({est['penalty']}%) instead of -60%, "
            "+ claimed quest rewards not already in PoB, - charm effects. Uncapped.")

    SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    SNAPSHOT.write_text(json.dumps(snap, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    dst = RAW_DIR / f"{name}.json"
    if src.resolve() != dst.resolve():
        shutil.copyfile(src, dst)

    print(f"OK: {name} level {level}, {len(by_slot)} items, {len(gems)} skills, "
          f"{len(snap['quest_rewards']['claimed'])} quest rewards claimed, poe.ninja checked {snap['fetched_at']}")
    pob_calc.warm()
    core_slots = ("Helm", "BodyArmour", "Gloves", "Boots", "Belt", "Amulet", "Ring", "Ring2")
    missing_slots = [s for s in core_slots if s not in gear]
    if missing_slots:
        print(f"WARNING: empty gear slot(s) in snapshot: {', '.join(missing_slots)} (item swap in progress? Ask before judging stats/resists).")
    game_level = log_level(name)
    log_time = datetime.fromtimestamp(CLIENT_LOG.stat().st_mtime, tz=timezone.utc).astimezone()
    if game_level is not None and game_level != level:
        print(f"WARNING: poe.ninja level {level} != game log level {game_level}: poe.ninja data is stale, refresh later.")
        sys.exit(2)
    if log_time > checked_local:
        print(f"WARNING: game log ({log_time:%H:%M}) is newer than poe.ninja data ({checked_local:%H:%M}): "
              "changes made after that are not in the snapshot.")
        sys.exit(2)


if __name__ == "__main__":
    main()
