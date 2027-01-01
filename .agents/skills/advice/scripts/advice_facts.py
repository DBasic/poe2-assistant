"""All facts the `advice` skill needs, in one run: status lines, gem upgrades, per-slot gear facts, passives, PoB numbers
with draft steps, Atlas, stash.

Reports facts only (what is missing, what an item carries, what breaks without it); the verdicts are the agent's.
Never reads user/character/advice.json. Exit 1 = a source is missing or unreadable (e.g. no gear-priority table in the
stage doc): fix it, never fall back to an older source.

Everything about the build comes from its build.json (scripts/build_info.py): stages, core skills, useless passives.
Gear priorities: the table whose header starts with "| Слот |" in the stage's `doc`. First cell holds the snapshot slot(s)
in backticks, the next two hold mod names from MODS in backticks (required, wanted), the last is free text. A stage without
`doc` (the campaign as a rule) uses GENERIC and says so.

PoB numbers come from pob_calc.py (cached per build). Draft steps go to DRAFT; advice.json takes one by {"use": id} and
render_advice.py fills it in. A draft says what a step gives and costs, never that it should be taken.

Usage (relative to the advice skill directory):
  py scripts/advice_facts.py
  py scripts/advice_facts.py --warm   # only fills the PoB cache; update_snapshot.py and identify_stash.py start it in the background
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import sys
from collections import Counter
from datetime import date, datetime
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "AGENTS.md").exists())
sys.path.insert(0, str(ROOT / "scripts"))

import build_info
import fetch_gems
import passives
import pob_calc
import poe2_status
import xp_pace
from config import progress

ATLAS_ORDER = ROOT / "guides" / "atlas-fubgun.md"
DRAFT = ROOT / "raw" / "advice-draft.json"  # raw/ is not in git
OPTIONS = ROOT / "raw" / "passive-options.txt"
PEERS = build_info.BUILD / "peers"  # poe.ninja characters of this very build, not in git


def map_tier() -> tuple[int, int | None, datetime | None]:
    """(highest map tier entered by the current character, character level, Client.txt time).
    Map tier = area level - 64 (T1 = area 65); 0 = no map yet. Irradiated maps (+1 area level) read one tier higher."""
    from update_snapshot import CLIENT_LOG, LEVEL_AREA_RE, log_level

    snapshot = ROOT / "user" / "character" / "snapshot.json"
    if not CLIENT_LOG.exists() or not snapshot.exists():
        return 0, None, None
    log = CLIENT_LOG.read_text(encoding="utf-8", errors="replace")
    tier = 0
    for lvl, area in LEVEL_AREA_RE.findall(log):
        if area == "G1_1":
            tier = 0  # a new character
        elif area.startswith("Map") and not area.startswith("MapUberBoss") and "town" not in area.lower() and "Hideout" not in area:
            tier = max(tier, min(16, int(lvl) - 64))
    name = json.loads(snapshot.read_text(encoding="utf-8"))["character"]["name"]
    return tier, log_level(name), datetime.fromtimestamp(CLIENT_LOG.stat().st_mtime)


# Options about these are listed by name only: of no use to the build. No list = nothing is left out
OFF_BUILD = re.compile("|".join(build_info.load().get("off_build") or [r"(?!)"]), re.I)
POB_SLOTS = {"Helm": "Helmet", "BodyArmour": "Body Armour", "Ring": "Ring 1", "Ring2": "Ring 2", "Main Hand": "Weapon 1", "Off Hand": "Weapon 2"}
# Mod name used in the priority tables -> mod_tiers families. Skill levels share one family: SKILL_LEVELS tells them apart by mod id.
# LOCAL_DEFENCE = the armour, evasion or energy shield of the base itself, whichever it has.
LOCAL_DEFENCE = ["DefencesPercent", "BaseLocalDefences", "BaseLocalDefencesAndDefencePercent", "BaseLocalDefencesAndLife", "DefencesPercentAndStunThreshold"]
SKILL_LEVELS = {"+Melee": "MeleeSkill", "+Spell": "SpellGems", "+Projectile": "ProjectileSkill", "+Minion": "MinionSpellSkill"}
MODS = {
    "Life": ["IncreasedLife"],
    "Res": ["FireResistance", "ColdResistance", "LightningResistance", "AllResistances"],
    "Chaos Res": ["ChaosResistance"],
    "Armour": [*LOCAL_DEFENCE, "IncreasedPhysicalDamageReductionRating", "IncreasedPhysicalDamageReductionRatingPercent"],
    "Evasion": [*LOCAL_DEFENCE, "IncreasedEvasionRating", "EvasionRatingPercent"],
    "ES": [*LOCAL_DEFENCE, "IncreasedEnergyShield", "EnergyShieldPercent"],
    "MS": ["MovementVelocity"],
    "STR": ["Strength", "AllAttributes"],
    "DEX": ["Dexterity", "AllAttributes"],
    "INT": ["Intelligence", "AllAttributes"],
    **{name: ["IncreaseSocketedGemLevel"] for name in SKILL_LEVELS},
    "Flat Phys": ["PhysicalDamage"],
    "% Phys": ["LocalPhysicalDamagePercent"],
    "Attack Speed": ["IncreasedAttackSpeed"],
    "Mana Leech": ["ManaLeech"],
    "Ailment Magnitude": ["AilmentEffect"],
    "Mana": ["IncreasedMana", "MaximumManaIncreasePercent"],
    "Mana Regen": ["ManaRegeneration"],
    "Life Regen": ["LifeRegeneration"],
    "Spirit": ["BaseSpirit", "LocalIncreasedSpiritPercent"],
    "Accuracy": ["IncreasedAccuracy"],
    "Crit Chance": ["CriticalStrikeChanceIncrease", "SpellCriticalStrikeChanceIncrease"],
    "Crit Damage": ["CriticalStrikeMultiplier"],
    "Spell Damage": ["SpellDamage", "WeaponCasterDamagePrefix", "SpellDamageAndMana"],
    "Cast Speed": ["IncreasedCastSpeed"],
    "Fire Damage": ["FireDamage", "FireDamagePercentage"],
    "Cold Damage": ["ColdDamage", "ColdDamagePercentage"],
    "Lightning Damage": ["LightningDamage", "LightningDamagePercentage"],
    "Chaos Damage": ["IncreasedChaosDamage"],
    "Elemental Attack": ["IncreasedWeaponElementalDamagePercent"],
    "Minion Damage": ["MinionDamage"],
    "Minion Life": ["MinionLife"],
    "Block": ["IncreasedShieldBlockPercentage"],
    "Rarity": ["ItemFoundRarityIncrease", "ItemFoundRarityIncreasePrefix"],
}
GENERIC = (["Life", "Res"], [], "—")  # slots of a stage without a priority table; boots also need MS, weapons are judged by hand
ELEMENTS = ("fire", "cold", "lightning", "chaos")
ATTRS = {"str": "Strength", "dex": "Dexterity", "int": "Intelligence"}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


# --- gear -------------------------------------------------------------------------------------------------------------

def priorities(doc: Path) -> dict[str, tuple[list[str], list[str], str]]:
    """{snapshot slot: (required mods, wanted mods, free text)} from the stage doc's table; exits when absent or invalid."""
    table = re.search(r"^\| Слот \|.*\n\|[-| :]+\|\n((?:\|.*\n?)+)", doc.read_text(encoding="utf-8"), re.M)
    if not table:
        sys.exit(f"ERROR: {doc.name}: no gear-priority table (header '| Слот |')")
    out = {}
    for row in table.group(1).splitlines():
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", row.strip("| "))]
        if len(cells) != 4:
            sys.exit(f"ERROR: {doc.name}: priority row needs 4 cells: {row}")
        slots, need, want = (re.findall(r"`([^`]+)`", c) for c in cells[:3])
        unknown = [m for m in need + want if m not in MODS]
        if not slots or not need or unknown:
            sys.exit(f"ERROR: {doc.name}: row without slot or required mods, or unknown mods {unknown}: {row}")
        out.update({s: (need, want, cells[3]) for s in slots})
    return out


def is_mod(name: str, family: str, mod_id: str) -> bool:
    return family in MODS[name] and SKILL_LEVELS.get(name, "") in mod_id


def carried(mods: list[str]) -> tuple[dict[str, int], list[str]]:
    """Resistances, attributes and flat life an item gives, plus related lines that could not be parsed."""
    got: Counter = Counter()
    odd = []
    for m in mods:
        if "INACTIVE" in m:
            continue
        line = re.sub(r" \((?:implicit|rune|crafted|fractured|desecrated|enchant)\)$", "", m)
        if r := re.fullmatch(r"([+-]\d+)% to all Elemental Resistances", line):
            got.update({e: int(r[1]) for e in ELEMENTS[:3]})
        elif r := re.fullmatch(r"([+-]\d+)% to (\w+)(?: and (\w+))? Resistances?", line):
            got.update({e.lower(): int(r[1]) for e in r.groups()[1:] if e})
        elif r := re.fullmatch(r"([+-]\d+) to all Attributes", line):
            got.update({a: int(r[1]) for a in ATTRS})
        elif r := re.fullmatch(r"([+-]\d+) to (Strength|Dexterity|Intelligence)(?: and (\w+))?", line):
            got.update({a: int(r[1]) for a, n in ATTRS.items() if n in r.groups()[1:]})
        elif r := re.fullmatch(r"([+-]\d+) to maximum Life", line):
            got["life"] += int(r[1])
        elif re.search(r"Resistance|Strength|Dexterity|Intelligence|Attributes\b|maximum Life", line):
            odd.append(line)
    return dict(got), odd


def requirements(items: dict[str, dict], gem_req: dict[str, dict[str, int]], sup_req: dict[str, int]) -> dict[str, tuple[int, str]]:
    """Highest STR/DEX/INT requirement and what asks for it."""
    out = {}
    for a, name in ATTRS.items():
        asks = [(int((it.get("requirements") or {}).get(name[:3], 0)), it["name"].split(" — ")[0]) for it in items.values()]
        asks += [(r.get(a, 0), g) for g, r in gem_req.items()] + [(sup_req.get(a, 0), "supports")]
        out[a] = max(asks)
    return out


def gear_section(con: sqlite3.Connection, snap: dict, stash: dict, doc: Path | None, gem_req: dict, sup_req: dict, cand: dict) -> list[str]:
    prio = priorities(doc) if doc else {}
    source = doc.name if doc else "build.json"
    items = dict(snap["gear"])
    for key in ("weapon_set_1", "weapon_set_2"):
        for slot, it in (snap.get(key) or {}).items():
            items[slot if slot not in items else f"{slot} ({key})"] = it
    stats = snap["stats"]
    res, have = stats["resistances_ingame_est"], stats["attributes"]
    essences = stash.get("essences") or {}

    def tiers(group: str, name: str, ilvl: int, pool: str = "normal") -> list[tuple]:
        fams = MODS[name]
        rows = con.execute(
            f"select mod_id, family_id, stat_text, required_level, affix_side, currency_name from mod_tiers where base_group_slug = ? "
            f"and source_pool = ? and required_level <= ? and family_id in ({','.join('?' * len(fams))})", (group, pool, ilvl, *fams)).fetchall()
        return [r for r in rows if is_mod(name, r[1], r[0])]

    def best(group: str, name: str, ilvl: int) -> str:
        top: dict[str, tuple] = {}
        for r in tiers(group, name, ilvl):
            if r[1] not in top or r[3] > top[r[1]][3]:
                top[r[1]] = r
        return " / ".join(f"{r[2]} [{r[4]}]" for r in top.values())

    out = [] if doc else ["NOTE: this stage has no priority table (`doc` in build.json): slots are checked only for life, resistances and boots speed; judge weapons and build mods yourself"]
    out += [f"Priorities: {source}. Resists now {'/'.join(str(res[e]) for e in ELEMENTS)} (uncapped, cap 75), "
           + ", ".join(f"{a.upper()} {have[a]} vs highest need {v} ({who})" for a, (v, who) in requirements(items, gem_req, sup_req).items())]
    for slot in [s for s in prio if s not in items]:
        out.append(f"* {slot}: EMPTY; stage wants {', '.join(prio[slot][0])}; {prio[slot][2]}")
    for slot, it in items.items():
        key = re.sub(r" \(.*", "", slot)
        if doc and key not in prio:
            sys.exit(f"ERROR: {source}: no priority row for slot `{key}`")
        weapon = key.startswith(("Main Hand", "Off Hand", "Offhand"))
        need, want, note = prio.get(key) or (([], [], "—") if weapon else ([*GENERIC[0], "MS"], *GENERIC[1:]) if key == "Boots" else GENERIC)
        base = con.execute("select poe2db_slug, max_prefixes, max_suffixes from base_items where name = ? and is_live_poe2 = 1", (it["base"],)).fetchone()
        if not base:
            sys.exit(f"ERROR: base '{it['base']}' ({slot}) is not in poe2brain: update it")
        group, max_p, max_s = base
        ilvl, unique = int(it["ilvl"]), it["rarity"] == "Unique"
        pdps = (it.get("weapon") or {}).get("pdps")
        out.append(f"* {slot}: {it['name']} [{it['rarity']}] ilvl {ilvl}" + (f", {pdps} pDPS" if pdps else "")
                   + (f", quality {it['quality']}" if it.get("quality") else "") + (", CORRUPTED" if it.get("corrupted") else ""))
        active = [m for m in it["mods"] if "INACTIVE" not in m]
        out.append(f"    mods: {'; '.join(active)}")
        if it.get("sockets"):
            out.append(f"    sockets {it['sockets']}: {', '.join(it.get('socketed') or []) or 'EMPTY'}")
        affixes = []
        for mid in it.get("mod_ids") or []:
            r = con.execute("select affix_side, family_id, stat_text, base_group_slug from mod_tiers where mod_id = ? and affix_side in ('prefix', 'suffix') "
                            "order by base_group_slug = ? desc limit 1", (mid, group)).fetchone()
            if r:
                affixes.append((mid, *r[:3]))
        if unique:
            named = any(n in it["name"] for n in re.findall(r"\*\*([^*]+)\*\*", note))
            out.append(f"    UNIQUE, {'named for this slot by the stage doc' if named else 'NOT named by the stage doc'}: {note}")
        else:
            n_p = sum(a[1] == "prefix" for a in affixes)
            cap = (1, 1) if it["rarity"] == "Magic" else (max_p, max_s)
            out.append(f"    affixes: prefixes {n_p}/{cap[0]}, suffixes {len(affixes) - n_p}/{cap[1]}")
            for mid, side, fam, txt in affixes:
                stem = re.sub(r"\d+_*$", "", mid)
                top = [r for r in con.execute("select mod_id, stat_text, required_level from mod_tiers where base_group_slug = ? and source_pool = 'normal' "
                                              "and family_id = ? and required_level <= ? order by required_level desc", (group, fam, ilvl))
                       if re.sub(r"\d+_*$", "", r[0]) == stem]
                if top and top[0][0] != mid:
                    out.append(f"      {txt} [{side}]: best at this ilvl {top[0][1]}")
            for title, names in (("required", need), ("wanted", want)):
                miss = [n for n in names if not any(is_mod(n, a[2], a[0]) for a in affixes)]
                out.append(f"    {title}: has {', '.join(n for n in names if n not in miss) or '-'}" + (f" | MISSING {', '.join(miss)}" if miss else ""))
                for n in miss:
                    here, new = best(group, n, ilvl), best(group, n, 82)
                    if new and n not in ("Res", "Chaos Res", "STR", "DEX", "INT"):
                        cand["mods"] += [(key, n, re.sub(r" \[\w+\]$", "", x)) for x in new.split(" / ")]
                    out.append(f"      {n}: " + (f"at ilvl {ilvl} {here or '-'}" + (f"; at ilvl 82 {new}" if new != here else "") if new else "this base cannot roll it"))
                    ess = [f"{r[5]} x{essences[r[5]]}: {r[2]}" for r in tiers(group, n, 100, "essence") if r[5] in essences]
                    if ess:
                        out.append(f"        stash essences: {'; '.join(dict.fromkeys(ess))}")
            if note and note != "—":
                out.append(f"    doc note: {note}")
        got, odd = carried(it["mods"])
        after_res = {e: res[e] - got.get(e, 0) for e in ELEMENTS}
        rest = requirements({s: i for s, i in items.items() if s != slot}, gem_req, sup_req)
        breaks = [f"{e} {v} < 75" for e, v in after_res.items() if e != "chaos" and v < 75]
        breaks += [f"{a.upper()} {have[a] - got.get(a, 0)} < {v} ({who})" for a, (v, who) in rest.items() if have[a] - got.get(a, 0) < v]
        gone = [m for m in active if re.search(r"to Level of all|Leech", m)]
        out.append(f"    without it: res {'/'.join(str(v) for v in after_res.values())}, "
                   + "/".join(f"{have[a] - got.get(a, 0)} {a.upper()}" for a in ATTRS) + f", -{got.get('life', 0)} flat life"
                   + (f", loses {'; '.join(gone)}" if gone else "") + f" | BREAKS: {', '.join(breaks) or 'nothing'}")
        if odd:
            out.append(f"    NOT COUNTED above, add by hand: {'; '.join(odd)}")
    if not any("Mana Leech" in need + want for need, want, _ in prio.values()):
        return out
    leech = [s for s, it in items.items() if any(re.search(r"Leech.* as Mana", m) for m in it["mods"])]
    out.append(f"Mana Leech on: {', '.join(leech) or 'NOTHING'}")
    return out


# --- gems -------------------------------------------------------------------------------------------------------------

def jewel_section(snap: dict, goal: Path | None) -> list[str]:
    """Jewels worn, the ones in the author's goal document, and what similar players wear."""
    key = lambda name: re.sub(r"[^a-z]", "", name.split("—")[0].lower())  # the guide writes names without apostrophes
    out = [f"* {j['name']} [{j['rarity']}]: {'; '.join(j['mods'])}" for j in snap["jewels"]]
    worn, sockets = {key(j["name"]) for j in snap["jewels"]}, set(snap["passive_ids"]["main"])
    block = re.search(r"### Jewel Sockets.*?(?=\n#|\Z)", goal.read_text(encoding="utf-8"), re.S) if goal else None
    out.append(f"Author's jewels, {goal.name} (tag `plan`):" if block else "NOTE: no author's jewel list: build.json stage has no `goal` with «### Jewel Sockets»")
    for name, unique, node, mods in re.findall(r"- \*\*(.+?)\*\*( \*\(Unique\)\*)? \(`node-(\d+)`\)(?: — (.+))?", block[0] if block else ""):
        out.append(f"  {name}" + (f": {mods}" if mods else "") + f" | socket {node} {'taken' if int(node) in sockets else 'NOT taken'}"
                   + ((" | worn" if key(name) in worn else " | MISSING") if unique else ""))
    peers = [load(f)["jewels"] for f in sorted(PEERS.glob("*.json")) if not f.name.startswith("_")]
    if peers:
        top = lambda names: ", ".join(f"{n} {c}/{len(peers)}" for n, c in Counter(names).most_common(8))
        out.append("Similar players, uniques: " + top(n for p in peers for n in {j["name"].split(" — ")[0] for j in p if j["rarity"] == "Unique"}))
        out.append("Similar players, rare jewel mods: " + top(m for p in peers for m in {m for j in p if j["rarity"] == "Rare" for m in j["mod_ids"]}))
    return out


def gem_requirements(snap: dict, tables: dict) -> dict[str, dict[str, int]]:
    out = {}
    for s in snap["skills"]:
        t = tables.get(s["name"])
        row = t and t["levels"].get(str(s.get("level")))
        if row:
            out[s["name"]] = {a: int(row[t["columns"].index(n[:3]) - 1] or 0) for a, n in ATTRS.items() if n[:3] in t["columns"]}
    return out


def support_requirements(con: sqlite3.Connection, snap: dict) -> dict[str, int]:
    colors = dict(con.execute("select name, color from gems where gem_kind in ('support', 'lineage_support') and is_live_poe2 = 1"))
    n = Counter(colors.get(x) for s in snap["skills"] for x in s.get("supports") or [])
    return {"str": 5 * n["r"], "dex": 5 * n["g"], "int": 5 * n["b"]}


def uncut(stash: dict, kind: str) -> dict[int, int]:
    return {int(m[1]): n for k, n in (stash.get("uncut_gems") or {}).items() if (m := re.fullmatch(rf"Uncut {kind} Gem \(Level (\d+)\)", k))}


# orb -> sockets it SETS on a gem with fewer, whatever the gem has now: one Perfect takes 2 straight to 5 (https://poe2db.tw/us/Perfect_Jewellers_Orb)
SOCKET_ORBS = {"Lesser Jeweller's Orb": 3, "Greater Jeweller's Orb": 4, "Perfect Jeweller's Orb": 5}


def socket_orbs(skill: dict, stash: dict) -> list[tuple[str, int]]:
    """[(orb that adds sockets to this gem, how many are in stash)], cheapest first; empty at 5 sockets."""
    return [(o, stash["currency"].get(o, 0)) for o, n in SOCKET_ORBS.items() if n > int(skill.get("sockets") or 0)]


def gem_section(con: sqlite3.Connection, snap: dict, stash: dict, tables: dict, planner: build_info.Plan, level: int, cand: dict) -> list[str]:
    have = snap["stats"]["attributes"]
    gear = [*snap["gear"].values(), *(snap.get("weapon_set_1") or {}).values()]
    bonus = [(int(m[1]), m[2]) for it in gear for x in it["mods"] if (m := re.search(r"\+(\d+) to Level of all (.*?) ?Skills", x))]
    out = ["Uncut in stash: " + " | ".join(
        f"{k} " + (", ".join(f"L{lv} x{n}" for lv, n in sorted(uncut(stash, k).items(), reverse=True)[:5]) or "none") for k in ("Skill", "Spirit", "Support")),
        "Gear bonus: " + (", ".join(f"+{n} {t or 'all'}" for n, t in bonus) or "none") + " (numbers below are the gem's own level, as its in-game tooltip shows them, without this bonus)"]
    names = {i.split("/")[-1]: (n, tier, c) for i, n, tier, c in con.execute("select id, name, uncut_gem_tier, color from gems where is_live_poe2 = 1")}
    final = {names.get(sk["id"].split("/")[-1], ("?",))[0] for sk in build_info.plan(build_info.final()).skills}
    peers = [{s["name"]: len(s.get("supports") or []) for s in load(f)["skills"]} for f in sorted(PEERS.glob("*.json")) if not f.name.startswith("_")]
    out.append("Jeweller's Orbs in stash: " + ", ".join(f"{o} x{stash['currency'].get(o, 0)}" for o in SOCKET_ORBS)
               + ". A Greater or Perfect one with a skill below to use it is a step on the card")
    for s in snap["skills"]:
        name, lvl = s["name"], int(s.get("level") or 0)
        row = con.execute("select gem_kind from gems where name = ? and is_live_poe2 = 1 and gem_kind in ('active', 'spirit')", (name,)).fetchone()
        head = f"* {name} L{lvl}, quality {s.get('quality') or '0'}, supports {len(s.get('supports') or [])}/{s.get('sockets') or 0}"
        head += "" if name in final or not final else ", LEAVES THE BUILD by the final stage"
        if not row:
            out.append(head + ": granted by an item or the ascendancy, no uncut gem")
            continue
        if s.get("corrupted"):
            head += ", CORRUPTED (no Prism, Jeweller's Orb or Vaal; Uncut gems still level it, a Vaal +1/-1 stays on top: check its tooltip)"
        elif lvl >= 19:
            cand["vaal"].append(name)
        if orbs := socket_orbs(s, stash):
            more = sum(p.get(name, 0) > int(s["sockets"]) for p in peers)
            head += ", more sockets by ONE of: " + ", ".join(f"{o} -> {SOCKET_ORBS[o]} ({k} in stash)" for o, k in orbs) + (f", {more}/{len(peers)} similar players have more supports than its sockets" if peers else "")
        if name not in tables:
            out.append(head + ": NO LEVEL TABLE, upgrade gain unknown")
            continue
        t = tables[name]
        kind = "Spirit" if row[0] == "spirit" else "Skill"
        cols = t["columns"][1:]
        steps = []
        for lv in sorted((x for x in uncut(stash, kind) if x > lvl), reverse=True):
            req = dict(zip(cols, t["levels"].get(str(lv)) or []))
            if not req:
                steps.append(f"L{lv}: not in the table")
                continue
            short = [f"level {req['Requires Level']}"] if int(req["Requires Level"]) > level else []
            short += [f"{n[:3]} {req[n[:3]]} (have {have[a]})" for a, n in ATTRS.items() if int(req.get(n[:3]) or 0) > have[a]]
            a, b = t["levels"].get(str(lvl)), t["levels"].get(str(lv))
            diff = [f"{c[:45]} {x} -> {y}" for c, x, y in zip(cols, a, b) if x != y and c not in ("Requires Level", "Str", "Dex", "Int")] if a and b else ["level outside the table"]
            if not short:
                cand["levels"].append((name, lvl, lv, uncut(stash, kind)[lv], kind))
            steps.append(f"L{lv}{' BLOCKED by ' + ', '.join(short) if short else ''}: {'; '.join(diff) or 'no change'}")
        out.append(head + ": " + ("; or ".join(steps) if steps else f"no higher uncut {kind} gem in stash"))
    if cand["vaal"]:
        prism = "Gemcutter's Prism"
        out.append(f"Vaal option (optional gamble on a SPARE copy, 20% quality and sockets first; +1 level 12.5%, rules in crafting-guide.md §7): {', '.join(cand['vaal'])}; "
                   f"in stash: Vaal Orb x{stash['currency'].get('Vaal Orb', 0)}, {prism} x{stash['currency'].get(prism, 0)}")
    out += [f"  quality: {x}" for x in poe2_status.gem_quality(con, snap["skills"])]
    # supports the stage plan wants and the skill lacks
    held = {s["name"]: s.get("supports") or [] for s in snap["skills"]}
    for sk in planner.skills:
        skill = names.get(sk["id"].split("/")[-1], ("?",))[0]
        for x in sk.get("support_skills") or []:
            n, tier, c = names.get(x["id"].split("/")[-1], (x["id"].split("/")[-1], "?", "?"))
            if skill in held and n not in held[skill]:
                cand["supports"].append((skill, n, tier, [names.get(y["id"].split("/")[-1], ("?",))[0] for y in sk["support_skills"]]))
                out.append(f"  plan support missing on {skill}: {n} (uncut support L{tier}+, +5 {dict(r='STR', g='DEX', b='INT').get(c, '?')})")
    return out


# --- passives ---------------------------------------------------------------------------------------------------------

def passive_section(snap: dict, log: str, planner: build_info.Plan, level: int, cand: dict) -> list[str]:
    points, hours, h_note = xp_pace.horizon(log, snap["character"]["name"], level)
    ids = passives.string_ids()
    lua = (passives.POB_TREE / "1_0" / "tree.lua").read_text(encoding="utf-8")
    cls = passives.base_class(lua, snap["character"]["class"])
    lua = passives.lua_block(lua, lua.index("\n\tnodes={"))
    graph, names, starts, notables = passives.build_graph(lua, cls)

    def stats_of(n: int) -> str:
        return "; ".join(passives.node_info(lua, n, cls)[1]).replace("\\n", " ")

    refunded = passives.refunded_from_log(log, snap["character"]["name"], ids, snap["fetched_at"])
    shared = (set(snap["passive_ids"]["main"]) - refunded) | starts
    taken = {ids[s] for s in passives.taken_from_log(log, snap["character"]["name"]) if s in ids} | shared
    unused = set(re.findall(r"unused-weapon-set:\s*(\d)", progress()))
    skipped = {int(s) for s in re.findall(r"skip-passive:\s*(\d+)", progress())}
    out = [f"Horizon (lvl {level}): {points} pts from levels, plus free points, {xp_pace.MAX_POINTS} at most; hours inside areas to each next level: "
           + f"{', '.join(f'{h:.1f}' for h in hours) or '-'} ({h_note})"]
    plans = [planner] + [p for p in [build_info.plan(build_info.final())] if p != planner]
    switches = {s.get("needs_passive") for s in build_info.stages()}
    for plan in plans:
        nodes = plan.passives
        sets: dict[int, set] = {}
        for p in nodes:
            if p["id"] in ids:
                sets.setdefault(ids[p["id"]], set()).add(p.get("weapon_set"))
        left = [n for n in sets if n in graph and n not in taken and n not in skipped]
        out.append(f"{plan.name}: {len(left)} main-tree nodes left"
                   + (f"; UNKNOWN plan ids: {', '.join(unknown)}" if (unknown := [p["id"] for p in nodes if p["id"] not in ids]) else ""))
        prev = passives.shortest_paths(graph, taken, set(sets))
        # notables plus the nodes that switch the build to its next stage
        reach = sorted((len(passives.path_to(prev, taken, n)), n) for n in left if n in prev and (n in notables or n in switches))
        for cost, n in reach[:12]:
            path = passives.path_to(prev, taken, n)
            ws = ", ".join((f"Set {w}" + (" UNUSED NOW: option for another set" if str(w) in unused else "")) if w else "all sets" for w in sorted(sets[n], key=lambda w: w or 0))
            cand["nodes"].append((names[n].strip(), n, path, [names[x].strip() for x in path], ws))
            # a node listed for all sets and a set too is the ordinary-point root of that set's branch
            steps = [f"{names[x]}" + (" [all sets: ordinary point]" if None in sets.get(x, ()) and None not in sets[n] else "") + (f" ({stats_of(x)})" if names[x] != "Attribute" else "") for x in path[:-1]]
            beyond = " [BEYOND HORIZON]" if cost > points else ""
            out.append(f"  {cost} pts [{ws}] {names[n]} (id {n}){beyond}: {stats_of(n)}"
                       + (f" | via {' > '.join(steps)}" if steps else "") + f" | from taken {names[prev[path[0]]]} (id {prev[path[0]]})")
        if left:
            break  # the next stage's plan matters only when this one is finished
    plan_ids = [{ids[p["id"]] for p in plan.passives if p["id"] in ids} for plan in plans]
    out += weapon_set_audit(graph, names, starts, {n for n in snap["passive_ids"]["main"] if n in graph}, plans[-1].passives, ids)
    options = passive_options(lua, graph, names, notables, taken, shared, skipped, plan_ids, stats_of, cand)
    OPTIONS.write_text("\n".join(options) + "\n", encoding="utf-8")
    out += [x for x in options if x.startswith("NOTE")]
    out.append(f"ALL OPTIONS, plan or not, up to {xp_pace.MAX_POINTS} pts: read {OPTIONS} whole ({len(options)} lines) before choosing passives")
    out.append("Free points and Weapon Set points are not visible in the data: ask or read them from a screenshot. `passives.py --path \"<node>\"` for other nodes")
    return out


def weapon_set_audit(graph: dict, names: dict, starts: set, main: set, nodes: list[dict], ids: dict) -> list[str]:
    """Every node taken with an ordinary point that the final plan puts in one Weapon Set only, and whether it can move there."""
    want: dict[int, set] = {}
    for p in nodes:
        if p["id"] in ids:
            want.setdefault(ids[p["id"]], set()).add(p.get("weapon_set"))
    out = ["Weapon Set audit (snapshot): shared now, one set in the final plan; list ALL of them when Weapon Sets are discussed"]
    for w in (1, 2, 3):
        group = {n for n in main if want.get(n) == {w}}
        movable = set(group)
        while True:  # a shared node must stay connected through shared nodes
            seen, queue = set(starts), list(starts)
            for node in queue:
                new = [x for x in graph[node] if x in main and x not in seen and x not in movable]
                seen.update(new)
                queue += new
            lost = {n for n in main - movable - seen if graph[n] & main}
            back = {n for n in movable if any(x in lost for x in graph[n])}
            if not back:
                break
            movable -= back
        movable |= {n for n in group - movable if len((graph[n] & main) - movable) == 1}  # a leaf holds nothing
        for label, part in (("can move", movable), ("CANNOT move, holds a shared node or socket", group - movable)):
            if part:
                out.append(f"  Set {w}, {label} ({len(part)}): " + ", ".join(sorted(f"{names[n].strip()} {n}" for n in part)))
    return out


def passive_options(lua: str, graph: dict, names: dict, notables: set, taken: set, shared: set, skipped: set, plan_ids: list[set], stats_of, cand: dict) -> list[str]:
    """Every notable, keystone and jewel socket up to MAX_POINTS points away, in the plan or not. Nearest first, never ranked."""
    keystones = {int(re.findall(r"\n\t\t\[(\d+)\]=\{", lua[max(0, m.start() - 5000):m.start()])[-1]) for m in re.finditer("isKeystone=true", lua)}
    peers = [load(f)["passive_ids"] for f in sorted(PEERS.glob("*.json")) if not f.name.startswith("_")]
    count = Counter(n for p in peers for n in {x for v in p.values() for x in v or []})
    prev = passives.shortest_paths(graph, taken, set().union(*plan_ids))
    # Jewel Sockets cannot hang off Weapon Set nodes: measure their distance from shared (ordinary) nodes only
    prev_shared = passives.shortest_paths(graph, shared, set().union(*plan_ids))
    out = [f"Options up to {xp_pace.MAX_POINTS} pts by distance (not a ranking); N/{len(peers)} = similar players who took it"
           if peers else f"NOTE: no players of this build saved in {PEERS.relative_to(ROOT).as_posix()}/: popularity unknown, use the plan and your own look"]
    left_out = []
    targets = [n for n in graph if n not in taken and n not in skipped
               and ((names[n] == "Jewel Socket" and n in prev_shared) or (names[n] != "Jewel Socket" and n in prev and (n in notables or n in keystones)))]
    def path_for(n: int) -> tuple[list[int], dict[int, int]]:
        return (passives.path_to(prev_shared, shared, n), prev_shared) if names[n] == "Jewel Socket" else (passives.path_to(prev, taken, n), prev)
    for cost, n in sorted((len(path_for(n)[0]), n) for n in targets):
        if cost > xp_pace.MAX_POINTS:
            break
        name, stats = names[n].strip(), stats_of(n)
        marks = [m for m, on in (("plan", n in plan_ids[0]), ("final plan", n not in plan_ids[0] and n in plan_ids[-1]),
                                 (f"{count[n]}/{len(peers)}", count[n]), ("keystone", n in keystones)) if on]
        if OFF_BUILD.search(stats) and not marks:
            left_out.append(f"{name} {cost}p")
            continue
        path, p_map = path_for(n)
        root = p_map[path[0]]
        if stats and n not in {x[1] for x in cand["nodes"]} and (n in plan_ids[0] | plan_ids[-1] or count[n] >= 3):
            cand["options"].append((name, path))
        if root not in plan_ids[-1] and "?" != names[root] and n not in plan_ids[-1]:
            marks.append(f"TEMPORARY: hangs on {names[root].strip()}, which the final plan drops")
        via = [names[x].strip() + (f" ({t})" if (t := stats_of(x)) and names[x] != "Attribute" else "") for x in path[:-1]]
        near = f" at {names[root].strip()}" if names[n] == "Jewel Socket" else ""
        text = (f"  {cost}p {name}{near} (id {n})" + (f" [{', '.join(marks)}]" if marks else "") + f": {stats}"
                   + (f" | via {' > '.join(f'{k}x {v}' if k > 1 else v for v, k in Counter(via).items())}" if via else ""))
        out.append(text.replace("% increased ", "% inc ").replace(" increased ", " inc "))
    if left_out:
        out.append(f"  Not for this weapon/damage by keyword, names only: {', '.join(left_out)}")
    return out


# --- PoB numbers and draft steps ---------------------------------------------------------------------------------------

def pob_section(snap: dict, stash: dict, cand: dict) -> tuple[list[str], dict[str, dict]]:
    """Every candidate the sections above collected, measured in PoB: (lines, {draft id: step})."""
    skills = {s["name"]: s for s in snap["skills"]}
    named = build_info.load().get("core_skills") or []
    # early acts: the main skill may not be there yet, so measure on the skill with most supports
    core = [s for s in named if s in skills] or [max(skills, key=lambda s: len(skills[s].get("supports") or []))]
    jobs: list[tuple[str, str, dict, dict | None]] = []  # (id, line title, job, draft)

    for name, old, lv, count, kind in cand["levels"]:
        jobs.append((f"gem:{name}@{lv}", f"{name} L{old} -> L{lv}", {"skill": name, "gem_edits": [{"skill": name, "gem": name, "op": "set", "level": lv}]},
                     {"text": f"Підняти [gem:{name}] {old} → {lv}", "why": f"1 із {count} [cur:Uncut {kind} Gem (Level {lv})]."}))
    held_uncut = uncut(stash, "Support")
    for name, new, tier, plan in cand["supports"]:
        have, free = skills[name].get("supports") or [], int(skills[name].get("sockets") or 0) - len(skills[name].get("supports") or [])
        lv = min((x for x in held_uncut if str(tier).isdigit() and x >= int(tier)), default=None)
        why = f"1 із {held_uncut[lv]} [cur:Uncut Support Gem (Level {lv})]." if lv else f"Бракує [cur:Uncut Support Gem (Level {tier})]."
        # a free socket, or in place of each support the plan does not have; a full skill with only plan supports needs one more socket
        spare = [] if free > 0 else [x for x in have if x not in plan]
        for out in spare or [None]:
            edit = {"skill": name, "gem": out, "op": "replace_support", "support": new} if out else {"skill": name, "gem": new, "op": "add_support"}
            text = f"[gem:{name}]: замінити [gem:{out}] на [gem:{new}]" if out else f"[gem:{name}]: поставити [gem:{new}]" + ("" if free > 0 else " у новий сокет")
            draft = {"text": text, "why": why, "tags": ["plan"]}
            orbs = [] if out or free > 0 else socket_orbs(skills[name], stash)
            orb = next((x for x in orbs if x[1]), orbs[0] if orbs else None)
            if orb:
                why += f" Сокет: 1 із {orb[1]} [cur:{orb[0]}]." if orb[1] else f" Сокет: бракує [cur:{orb[0]}]."
                draft["why"] = why
            if not lv or (orb and not orb[1]):
                draft |= {"status": "wait"}
            jobs.append((f"sup:{name}+{new}" + (f"-{out}" if out else ""), f"{name}: {f'{out} -> ' if out else '+ '}{new}"
                         + ("" if out or free > 0 else " (NO FREE SOCKET)"), {"skill": name, "gem_edits": [edit]}, draft))
    taken = {n for v in snap["passive_ids"].values() for n in v or []}
    for name, n, path, route, ws in cand["nodes"]:
        attrs = route.count("Attribute")
        draft = {"text": f"Взяти [node:{name}] ({ws})", "why": f"{len(path)} очк.: {' → '.join(route)}." + (f" Attribute: {attrs}, обрати STR/DEX/INT." if attrs else ""), "tags": ["plan"]}
        for s in core:
            jobs.append((f"node:{n}", f"{name} [{ws}], {len(path)} pts, on {s}", {"skill": s, "nodes": [x for x in path if x not in taken]}, draft))
    for name, path in cand["options"]:
        jobs.append(("", f"Option {name}, {len(path)} pts, on {core[0]}", {"skill": core[0], "nodes": [x for x in path if x not in taken]}, None))
    for name in core:  # the next level even without the gem in stash: it can be bought
        lv = int(skills[name]["level"]) + 1
        if lv <= 20 and not any(x[0] == name for x in cand["levels"]):
            jobs.append(("", f"{name} L{lv - 1} -> L{lv} (NOT IN STASH, price it)", {"skill": name, "gem_edits": [{"skill": name, "gem": name, "op": "set", "level": lv}]}, None))
        if name in cand["vaal"]:
            jobs.append(("", f"{name} L{lv - 1} -> L21 (Vaal +1 and an Uncut L20)", {"skill": name, "gem_edits": [{"skill": name, "gem": name, "op": "set", "level": 21}]}, None))
    for slot, mod, text in dict.fromkeys(cand["mods"]):
        line = re.sub(r"\((\d+(?:\.\d+)?)[^\d.)]+\d+(?:\.\d+)?\)", r"\1", text)
        jobs.append(("", f"{slot}: missing {mod} as '{line}'", {"skill": core[0], "slot": POB_SLOTS.get(slot, slot), "add": [line]}, None))

    base_skills = list(dict.fromkeys(j[2]["skill"] for j in jobs))
    res = pob_calc.run(snap["pob_code"], [j[2] for j in jobs] + [{"skill": s} for s in base_skills])
    base = dict(zip(base_skills, res[len(jobs):]))
    out, drafts = ["Change against the snapshot build; `no change` = PoB does not model it, so the effect is unknown, not zero. Mod lines use the lowest roll of the top tier. Set-only passives are measured as if active for the skill named. " + build_info.load().get("pob_notes", "")], {}
    if core != named:
        out.append(f"NOTE: measured on {', '.join(core)}; core skills in build.json: {', '.join(named) or 'none'}")
    out += [f"NOTE: the build as it is, by PoB: {w}" for w in dict.fromkeys(w for b in base.values() for w in b.get("warnings") or [])]
    for (did, title, job, draft), r in zip(jobs, res):
        b = base[job["skill"]]
        if err := r.get("error") or b.get("error"):
            out.append(f"  {title}: ERROR {err}")
            continue  # no draft: the step cannot be done as is
        dps, ehp = pob_calc.pct(r["effective_dps"], b["effective_dps"]), pob_calc.pct(r["total_ehp"], b["total_ehp"])
        mana = (b["mana_cost"], r["mana_cost"])
        got = [f"DPS {dps:+}%"] if dps else []
        got += [f"EHP {ehp:+}%"] if ehp else []
        got += [f"life {r['life'] - b['life']:+.0f}"] if r["life"] != b["life"] else []
        got += [f"mana {mana[0]:.0f} -> {mana[1]:.0f}"] if mana[0] != mana[1] else []
        broken = b["attributes_met"] and not r["attributes_met"]  # unmet before the change too: not the change's fault
        got += ["ATTRIBUTES NOT MET"] if broken else []
        got += [w for w in r["warnings"] if w not in b["warnings"]]
        usable = draft and not broken
        out.append(f"  {title}: {', '.join(got) or 'no change'}" + (f"  <{did}>" if usable else ""))
        if usable:
            step = drafts.setdefault(did, dict(draft))
            if dps and dps > float(step.get("gain", "0").strip("+%") or 0):
                step |= {"gain": f"{dps:+.0f}%" if abs(dps) >= 1 else f"{dps:+}%", "gain_note": f"урон {job['skill']}"}
            if mana[0] != mana[1] and not did.startswith("node:"):
                step["why"] += f" Мана: {mana[0]:.0f} → {mana[1]:.0f}."
    return out, drafts


# --- atlas ------------------------------------------------------------------------------------------------------------

def atlas_section(con: sqlite3.Connection, stash: dict, log: str) -> list[str]:
    by_name: dict[str, list[tuple]] = {}
    for nid, name, stats, tree, conn in con.execute("select node_id, name, stats_json, subtree, connections_json from atlas_nodes"):
        by_name.setdefault(name, []).append((nid, json.loads(stats), tree, json.loads(conn)))
    held: dict[str, str] = {}
    # the user says a logged node is not taken: `atlas-not-taken: <id> <log time>` in progress.md hides log lines up to then
    denied = dict(re.findall(r"atlas-not-taken:\s*(\S+) (\S+ \d\d:\d\d:\d\d)", progress()))
    for at, un, sid, name in re.findall(r"^(\S+ \S+) .*Successfully (un)?allocated passive skill id: ([^,]+), name: ([^\r\n]+)", log, re.M):
        if at <= denied.get(sid, ""):
            continue
        if un:
            held.pop(sid, None)
        elif name.strip() in by_name and not sid.startswith("Ascendancy"):
            held[sid] = name.strip()
    tree_ids = passives.string_ids()
    taken = [n for s, n in held.items() if s not in tree_ids]
    maps = re.findall(r'^(\S+ \S+) .*Generating level (\d+) area "(Map\w+)"', log, re.M)
    out = [f"Highest map tier entered: T{map_tier()[0]} (entered, not proven completed); last maps: "
           + ", ".join(f"{a[3:]} T{int(lv) - 64} {t[5:16]}" for t, lv, a in list({(a, lv): (t, lv, a) for t, lv, a in maps}.values())[-5:]),
           "Waystones: " + (", ".join(f"{k} x{n}" for k, n in (stash.get("waystones") or {}).items()) or "none in stash.json"),
           "Tablets: " + (", ".join(f"{k} x{n}" for k, n in (stash.get("tablets") or {}).items()) or "none in stash.json"),
           f"Atlas nodes taken (Client.txt, {len(taken)}): {', '.join(taken) or '-'}"]
    order = re.search(r"\*\*Шлях перших \d+ очок.*?\n((?:\d+\. .*\n)+)", ATLAS_ORDER.read_text(encoding="utf-8"))
    if not order:
        sys.exit(f"ERROR: {ATLAS_ORDER.name}: no numbered path «Шлях перших N очок»")
    path = list(dict.fromkeys(n for n in re.findall(r"`([^`]+)`", order[1]) if n in by_name))
    todo = [n for n in path if n not in taken]
    out.append(f"Next by {ATLAS_ORDER.name} ({len(todo)} of {len(path)} left):")
    taken_ids = {x[0] for n in taken for x in by_name[n]}
    for n in todo[:5]:
        nid, stats, tree, conn = next((x for x in by_name[n] if x[2] == "Generic"), by_name[n][0])
        out.append(f"  {n} [{tree}{', adjacent to a taken node' if taken_ids & set(conn) else ''}]: {'; '.join(stats)}".replace("\n", " "))
    # The log names a node without its tree id: of same-name nodes nobody can tell which are taken, so they are counted
    sure = {x[0] for n in set(taken) for x in by_name[n] if taken.count(n) >= len(by_name[n])}
    out.append("Open Atlas nodes (next to a taken one; the game may still ask for a boss or a quest):")
    for n, same in sorted(by_name.items(), key=lambda kv: (kv[1][0][2], kv[0])):
        free = [x for x in same if x[1] and x[0] not in sure and sure & set(x[3])]
        if free:
            twins = f", {taken.count(n)} of {len(same)} with this name taken" if len(same) > 1 else ""
            out.append(f"  {n} [{free[0][2]}{twins}]: {'; '.join(free[0][1])}".replace("\n", " "))
    empty = sorted({x[2] for v in by_name.values() for x in v} - {x[2] for n in taken for x in by_name[n]})
    if denied:
        out.append(f"Not taken by the user's word, unless logged again later (progress.md): {', '.join(denied)}")
    out.append(f"Subtrees with nothing taken: {', '.join(empty) or '-'}")
    out.append("Not visible in the data: completed fortress maps, free Atlas points, map layout (needs a screenshot)")
    return out


def draft_inputs() -> str:
    """Fingerprint of the files the drafts were made from; render_advice.py refuses drafts of other data."""
    return hashlib.sha1(poe2_status.SNAPSHOT.read_bytes() + poe2_status.STASH.read_bytes()).hexdigest()


def main() -> None:
    warm = "--warm" in sys.argv
    sys.stdout.reconfigure(encoding="utf-8")
    if not poe2_status.POE2BRAIN_DB.exists():
        sys.exit(f"ERROR: {poe2_status.POE2BRAIN_DB} is missing")
    snap, stash_file = load(poe2_status.SNAPSHOT), load(poe2_status.STASH)
    if "resistances_ingame_est" not in snap["stats"]:
        sys.exit("ERROR: the snapshot has no in-game resistances: Client.txt held no combat zone yet. Enter one, then refresh the snapshot")
    stash = {**(stash_file.get("stash") or {}), "currency": (stash_file.get("currency") or {}).get("items") or {}}
    log = poe2_status.CLIENT_LOG.read_text(encoding="utf-8", errors="replace")
    con = sqlite3.connect(poe2_status.POE2BRAIN_DB)
    state = poe2_status.parse_state()

    print(f"# Status ({date.today()})\n" + poe2_status.format_status(state, if_stale=False))
    print("\n# Gems\n" + fetch_gems.ensure_fresh())
    tables = load(fetch_gems.OUT)["gems"]
    stage = build_info.stage(snap, state["act"], bool(state["endgame"]))
    planner = build_info.plan(stage)
    cand: dict[str, list] = {"levels": [], "vaal": [], "supports": [], "nodes": [], "options": [], "mods": []}
    print("\n".join(gem_section(con, snap, stash, tables, planner, int(state["level"]), cand)))
    print("\n# Gear")
    print("\n".join(gear_section(con, snap, stash, build_info.stage_doc(stage), gem_requirements(snap, tables), support_requirements(con, snap), cand)))
    print("\n# Jewels\n" + "\n".join(jewel_section(snap, build_info.goal_doc(stage))))
    print("\n# Passives\n" + "\n".join(passive_section(snap, log, planner, int(state["level"]), cand)))
    lines, drafts = pob_section(snap, stash, cand)
    if warm:
        return
    DRAFT.write_text(json.dumps({"inputs": draft_inputs(), "steps": drafts}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n# PoB (<id> = a draft step for advice.json: {\"use\": id})\n" + "\n".join(lines))
    if state["endgame"]:
        print("\n# Atlas\n" + "\n".join(atlas_section(con, stash, log)))
    print("\n# Stash")
    for k, v in stash.items():
        if isinstance(v, dict) and k not in ("uncut_gems", "waystones", "tablets"):
            print(f"{k}: " + ", ".join(f"{n} {c}" for n, c in v.items()))


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError as e:  # a new player: say which file is not there yet instead of a traceback
        sys.exit(f"ERROR: {e}. What is not filled in yet: py scripts/check_setup.py")
