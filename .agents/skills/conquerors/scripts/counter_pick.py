"""Counter-picker, troop lookup, and stronghold planner for PoE 2 Conquerors of Wraeclast.

Usage:
  py .agents/skills/conquerors/scripts/counter_pick.py --enemy "Bloodbound Archer,Bloodbound Officer" [--have "Ezomyte Soldier,Hedge Knight" | --from-cache] [--faction ezomyte] [--supplies 156000]
  py .agents/skills/conquerors/scripts/counter_pick.py --commander
  py .agents/skills/conquerors/scripts/counter_pick.py --stronghold ezomyte [--supplies 156000]
  py .agents/skills/conquerors/scripts/counter_pick.py --troop "Royal Knight"

Building costs are what is left to pay: buildings listed in army.json "built" (same faction) are left out.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from stronghold import remaining, troop_buildings, with_requirements

SKILL_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = SKILL_DIR.parent.parent.parent
DATA_DIR = SKILL_DIR / "data"
TROOPS_JSON = DATA_DIR / "troops.json"
BUILDINGS_JSON = DATA_DIR / "buildings.json"
ARMY_JSON = REPO_ROOT / "user" / "character" / "army.json"


def load_data() -> tuple[list[dict], dict]:
    troops = json.loads(TROOPS_JSON.read_text(encoding="utf-8"))["troops"]
    buildings = json.loads(BUILDINGS_JSON.read_text(encoding="utf-8"))["factions"]
    return troops, buildings


def built_in(faction: str) -> list[str]:
    army = json.loads(ARMY_JSON.read_text(encoding="utf-8")) if ARMY_JSON.exists() else {}
    return army.get("built", []) if army.get("faction") == faction else []


def unlock_text(fac: dict, unlock: dict, supplies: int | None = None) -> str:
    left, cost = remaining(fac, troop_buildings(fac, unlock), built_in(fac["faction"].lower()))
    if not left:
        return "already built"
    afford = "" if supplies is None else (" [AFFORD]" if cost <= supplies else " [NEED MORE]")
    return f"{' -> '.join(left)} ({cost} Supplies){afford}"


def find_troop(name: str, troops: list[dict]) -> dict | None:
    q = name.strip().lower()
    for t in troops:
        if t["name"].lower() == q or t["id"] == q:
            return t
    matches = [t for t in troops if q in t["name"].lower() or q in t["id"]]
    return matches[0] if matches else None


def extract_enemy_profile(enemies: list[dict]) -> dict:
    tags = set()
    vulns = set()
    resists = set()
    enemy_elements = set()
    has_ranged = False
    has_shield = False
    has_vampiric = False
    has_unholy = False

    for e in enemies:
        for tg in e["tags"]:
            tags.add(tg)
            if tg == "Ranged":
                has_ranged = True
        fx = e["effect"].lower()
        if "vampiric" in fx:
            has_vampiric = True
        if "uses unholy magic" in fx:
            has_unholy = True
        if "75% less damage taken from enemy ranged" in fx:
            has_shield = True
        for elem in ("fire", "cold", "lightning"):
            if f"100% more damage to troops vulnerable to {elem}" in fx or f"with {elem} damage" in fx:
                enemy_elements.add(elem)
        # Strip attacker clauses ("deals ... to troops ...") before checking enemy's own vuln/resist
        own_fx = re.sub(r"deals \d+% (?:more|less) damage to troops (?:vulnerable|resistant) to \w+", "", fx)
        for elem in ("fire", "cold", "lightning"):
            if f"vulnerable to {elem}" in own_fx:
                vulns.add(elem)
            if f"resistant to {elem}" in own_fx:
                resists.add(elem)

    return {
        "tags": tags,
        "vulns": vulns,
        "resists": resists,
        "enemy_elements": enemy_elements,
        "has_ranged": has_ranged,
        "has_shield": has_shield,
        "has_vampiric": has_vampiric,
        "has_unholy": has_unholy,
    }


def score_counter(troop: dict, profile: dict) -> tuple[float, list[str]]:
    score = 0.0
    reasons: list[str] = []
    fx = troop["effect"].lower()

    # Tag counters (+100% more damage)
    for tag in ("undead", "beast", "human", "gargantuan", "lightweight"):
        tag_cap = tag.capitalize()
        if tag_cap in profile["tags"] and re.search(rf"100% more damage to {tag}s?", fx):
            score += 40
            reasons.append(f"+100% vs {tag_cap}")

    # Ranged defense
    if profile["has_ranged"] and "75% less damage taken from enemy ranged" in fx:
        score += 30
        reasons.append("Shield (-75% vs Ranged)")

    # Anti-shield
    if profile["has_shield"] and "cannot block" in fx:
        score += 30
        reasons.append("Disables enemy Block")

    # Anti-unholy immunity (only troops that take no damage from Unholy Magic, e.g. Royal Knight)
    if profile["has_unholy"] and "no damage from unholy" in fx:
        score += 25
        reasons.append("Immune to Unholy Magic")

    # Elemental matchups
    own_fx = re.sub(r"deals \d+% (?:more|less) damage to troops (?:vulnerable|resistant) to \w+", "", fx)
    for elem in ("fire", "cold", "lightning"):
        if f"100% more damage to troops vulnerable to {elem}" in fx and elem in profile["vulns"]:
            score += 25
            reasons.append(f"Hits {elem.capitalize()} vulnerability (+100%)")
        if f"50% less damage to troops resistant to {elem}" in fx and elem in profile["resists"]:
            score -= 15
            reasons.append(f"Resisted ({elem.capitalize()} -50%)")
        if f"vulnerable to {elem}" in own_fx and elem in profile["enemy_elements"]:
            score -= 20
            reasons.append(f"WARNING: vulnerable to enemy {elem.capitalize()}")

    # Crowd control & support buffs (distinct positioning rules)
    if "dazes" in fx:
        score += 18
        reasons.append("Daze control")
    if "heal" in fx or "regenerate" in fx or "endurance" in fx:
        score += 18
        reasons.append("Heal / Endurance support (adjacent, no diagonals)")
    if "aligned allied troops are inspired" in fx:
        score += 16
        reasons.append("Inspired +50% dmg (aligned column/lane only, in front/behind)")
    elif "allied troops in front are invigorated" in fx:
        score += 16
        reasons.append("Invigorated +100% dmg (ally directly in front)")
    elif "inspired" in fx or "invigorated" in fx:
        score += 16
        reasons.append("Damage aura (adjacent, no diagonals)")
    if "cannot be dazed" in fx:
        score += 5
        reasons.append("Daze-immune")

    # Mild tie-breaker for Power efficiency
    if troop["power"]:
        score += min(10.0, troop["power"] * 0.4)

    return round(score, 1), reasons


def classify_role(troop: dict) -> tuple[str, list[str]]:
    """Classify a troop as front (Row I) or back (Row II) for general Commander rosters."""
    fx = troop["effect"].lower()
    tags = set(troop["tags"])
    roles: list[str] = []
    if "75% less damage taken from enemy ranged" in fx:
        roles.append("Shield")
    if "endurance" in fx:
        roles.append("Endurance(adj)")
    if "heal" in fx or "regenerate" in fx:
        roles.append("Heal(adj)")
    if "aligned allied troops are inspired" in fx:
        roles.append("Inspired(col)")
    elif "invigorated" in fx:
        roles.append("Invigorated(front)")
    elif "empowers adjacent melee" in fx:
        roles.append("ElemBuff(adj)")
    if "dazes" in fx:
        roles.append("Daze")
    if "targets distant" in fx or "targets enemy back" in fx:
        roles.append("BacklineDPS")
    if "vampiric" in fx:
        roles.append("Vampiric")
    if "no damage from unholy" in fx:
        roles.append("UnholyImmune")
    if not roles:
        roles.append("Ranged" if "Ranged" in tags else "Melee")

    # Backline units: Ranged, healers, column/front buffers, or distant-targeters (e.g. Ezomyte Longbowman)
    is_back = (
        "Ranged" in tags
        or "Heal(adj)" in roles
        or "Inspired(col)" in roles
        or "Invigorated(front)" in roles
        or "ElemBuff(adj)" in roles
        or "BacklineDPS" in roles
    )
    return ("II" if is_back else "I"), roles


def show_commander(troops: list[dict]) -> int:
    if not ARMY_JSON.exists():
        print(f"ERROR: {ARMY_JSON} not found. Run identify_troops.py --merge ... --write first.")
        return 1
    cache = json.loads(ARMY_JSON.read_text(encoding="utf-8"))
    commanders = cache.get("commanders")
    if not commanders and cache.get("commander"):
        commanders = [{"name": "Commander #1", "power": cache.get("commander_power") or 0, "slots": cache["commander"]}]
    res = cache.get("reserve", [])
    if not commanders:
        print(f"No commander army cached in {ARMY_JSON} (updated {cache.get('updated_at', '?')}).")
        print("Re-run identify_troops.py --merge ... --write on a screenshot with the Commander panel visible.")
        return 1

    by_id = {t["id"]: t for t in troops}
    res_power = sum(x.get("stack_power") or 0 for x in res)
    for c_obj in commanders:
        cmd = c_obj["slots"]
        cmd_power = c_obj.get("power") or sum(x.get("stack_power") or 0 for x in cmd)
        print(f"\n=== {c_obj['name']}'s Army (updated {cache.get('updated_at', '?')}, Power={cmd_power}, {len(cmd)}/8 slots) ===")
        issues: list[str] = []
        vampiric_slots = []
        for item in cmd:
            t = by_id.get(item["id"])
            if not t:
                continue
            pref_row, roles = classify_role(t)
            sp = item.get("stack_power") or 0
            rk = f" [R{item['rank']}]" if item.get("rank") else ""
            print(f"  [{item['row']}-{item['col']}] x{item['count']:<4} {t['name'] + rk:<24} (StackP={sp:<4}) | {', '.join(roles)}")
            if "Vampiric" in roles:
                vampiric_slots.append(t["name"])
            if item["row"] == "I" and pref_row == "II" and "Shield" not in roles:
                issues.append(f"Row I has backline/support unit: {t['name']} (x{item['count']})")
            if item["row"] == "II" and "Shield" in roles:
                issues.append(f"Row II has Shield tank: {t['name']} (x{item['count']})")
        if not cmd:
            issues.append("Empty army (0/8 slots) — assign troops from Reserve or split Stronghold stacks")
        if len(vampiric_slots) == 1:
            issues.append(f"Solo Vampiric unit ({vampiric_slots[0]}): +20% Vampiric synergy is inactive without another Vampiric stack")
        weak_cmd = [x for x in cmd if (x.get("stack_power") or 0) < 300]
        if weak_cmd and res_power >= 1000:
            names = ", ".join(f"{x['name']} (P{x.get('stack_power') or 0})" for x in weak_cmd)
            issues.append(f"Low-Power stacks (<300) while Reserve has {res_power} Power idle: {names}")
        if issues:
            print("  Findings:")
            for iss in issues:
                print(f"    - {iss}")

    pool_front: list[tuple[int, str, dict, dict, list[str]]] = []
    pool_back: list[tuple[int, str, dict, dict, list[str]]] = []
    for item in res:
        t = by_id.get(item["id"])
        if not t:
            continue
        pref_row, roles = classify_role(t)
        sp = item.get("stack_power") or 0
        rec = (sp, "RES", item, t, roles)
        (pool_front if pref_row == "I" else pool_back).append(rec)
    pool_front.sort(key=lambda x: x[0], reverse=True)
    pool_back.sort(key=lambda x: x[0], reverse=True)

    print(f"\n=== Available Reserve Pool (Your Army untouched, total Power={res_power}) ===")
    print("  Row I (Front - Shields / Melee / Endurance):")
    for sp, _, item, t, roles in pool_front[:6]:
        print(f"    x{item['count']:<4} {t['name']:<24} (StackP={sp:<4}) | {', '.join(roles)}")
    print("  Row II (Back - Ranged / Healers / Buffers):")
    for sp, _, item, t, roles in pool_back[:6]:
        print(f"    x{item['count']:<4} {t['name']:<24} (StackP={sp:<4}) | {', '.join(roles)}")
    print("\nNote: You can Shift+click huge Stronghold stacks (Champion/Royal Knight/Longbowman/Spriggans) to split across multiple Commanders.")
    return 0


def show_stronghold(faction: str, buildings_data: dict, supplies: int | None) -> int:
    key = faction.lower()
    if key not in buildings_data:
        print(f"Unknown faction '{faction}'. Use: ezomyte, maraketh, karui.")
        return 1
    fac = buildings_data[key]
    print(f"=== {fac['faction']} Stronghold (Troop Unlocks) ===")
    for u in fac["troop_unlocks"]:
        print(f"  {u['troop']:<26} Power {u['power']:<3} | {u['price']} {u['currency']}/unit | {unlock_text(fac, u, supplies)}")
    built = built_in(key)
    done = with_requirements(fac, built)
    print(f"\n=== {fac['faction']} Buildings ({len(done)}/{len(fac['buildings'])} built) ===")
    for b in fac["buildings"]:
        name = b["building"]
        _, total = remaining(fac, with_requirements(fac, [name]), built)
        state = "BUILT" if name in done else f"Total left: {total}"
        needs = f" | needs {', '.join(b['requires'])}" if b["requires"] else ""
        print(f"  {name:<24} Cost: {b['cost']:<6} ({state}){needs} | {b['what_it_does']}")
    return 0


def show_troop(name: str, troops: list[dict], buildings_data: dict) -> int:
    t = find_troop(name, troops)
    if not t:
        print(f"Troop not found: {name}")
        return 1
    print(f"=== {t['name']} ({t['faction']}) ===")
    print(f"  Tags: {', '.join(t['tags'])}")
    print(f"  Power: {t['power']} | Life: {t['life']} ({t['life_per_power']}/p) | Damage: {t['damage']} ({t['dmg_per_power']}/p)")
    print(f"  Gold: Atlas {t['atlas_gold']} | Stronghold {t['stronghold_gold']}")
    print(f"  Effect: {t['effect'] or '—'}")
    for fac in buildings_data.values():
        for u in fac["troop_unlocks"]:
            if u["troop_id"] == t["id"]:
                print(f"  Stronghold Unlock ({fac['faction']}): {unlock_text(fac, u)}")
    return 0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # paths and army.json may hold Cyrillic, the pipe is ANSI
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return 0

    troops, buildings_data = load_data()

    enemy_arg = ""
    have_arg = ""
    from_cache = False
    faction = "ezomyte"
    supplies: int | None = None
    stronghold_arg = ""
    troop_arg = ""
    commander_mode = False

    i = 0
    while i < len(args):
        if args[i] == "--enemy" and i + 1 < len(args):
            enemy_arg = args[i + 1]
            i += 2
        elif args[i] == "--have" and i + 1 < len(args):
            have_arg = args[i + 1]
            i += 2
        elif args[i] == "--from-cache":
            from_cache = True
            i += 1
        elif args[i] == "--commander":
            commander_mode = True
            i += 1
        elif args[i] == "--faction" and i + 1 < len(args):
            faction = args[i + 1].lower()
            i += 2
        elif args[i] == "--supplies" and i + 1 < len(args):
            supplies = int(args[i + 1])
            i += 2
        elif args[i] == "--stronghold" and i + 1 < len(args):
            stronghold_arg = args[i + 1]
            i += 2
        elif args[i] == "--troop" and i + 1 < len(args):
            troop_arg = args[i + 1]
            i += 2
        else:
            i += 1

    if troop_arg:
        return show_troop(troop_arg, troops, buildings_data)
    if commander_mode:
        return show_commander(troops)
    if stronghold_arg:
        return show_stronghold(stronghold_arg, buildings_data, supplies)
    if not enemy_arg:
        print("Provide --enemy, --commander, --stronghold, or --troop. Run --help for usage.")
        return 1

    enemies = []
    for raw_name in [x.strip() for x in enemy_arg.split(",") if x.strip()]:
        t = find_troop(raw_name, troops)
        if t:
            enemies.append(t)
        else:
            print(f"WARN: unknown enemy troop '{raw_name}'")

    if not enemies:
        print("No valid enemy troops resolved.")
        return 1

    profile = extract_enemy_profile(enemies)
    print("=== Enemy Composition ===")
    for e in enemies:
        print(f"  - {e['name']} (Power {e['power']}, {', '.join(e['tags'])}) | {e['effect'] or '—'}")
    print(f"  Summary tags: {', '.join(sorted(profile['tags'])) or '—'} | Ranged={profile['has_ranged']} | Shield={profile['has_shield']} | Vampiric={profile['has_vampiric']}")

    unlock_map: dict[str, dict] = {}
    if faction in buildings_data:
        for u in buildings_data[faction]["troop_unlocks"]:
            unlock_map[u["troop_id"]] = u

    if from_cache:
        if not ARMY_JSON.exists():
            print(f"\nWARN: {ARMY_JSON} not found. Run identify_troops.py --merge ... --write first.")
        else:
            cache = json.loads(ARMY_JSON.read_text(encoding="utf-8"))
            by_id = {t["id"]: t for t in troops}
            scored_cache = []
            for loc_name, items in (("ACTIVE", cache.get("active", [])), ("RESERVE", cache.get("reserve", []))):
                for item in items:
                    t = by_id.get(item["id"])
                    if not t:
                        continue
                    sc, reasons = score_counter(t, profile)
                    scored_cache.append((sc, item.get("stack_power") or 0, loc_name, item, t, reasons))
            scored_cache.sort(key=lambda x: (x[0], x[1]), reverse=True)
            print(f"\n=== Best From Your Cached Army & Reserve (updated {cache.get('updated_at', '?')}) ===")
            for sc, sp, loc_name, item, t, reasons in scored_cache[:14]:
                r_txt = "; ".join(reasons) if reasons else "general filler"
                cnt = item.get("count")
                cnt_txt = f"x{cnt}" if cnt is not None else "x?"
                rk = f" [R{item['rank']}]" if item.get("rank") else ""
                warn = " [INCOMPLETE CACHE]" if cnt is None else ""
                print(f"  [{sc:4.1f}] {loc_name:<7} {cnt_txt:<5} {t['name'] + rk:<24} (StackP={sp:<4}) -> {r_txt}{warn}")
    elif have_arg:
        have_troops = [t for n in have_arg.split(",") if n.strip() and (t := find_troop(n, troops))]
        scored_have = []
        for t in have_troops:
            sc, reasons = score_counter(t, profile)
            scored_have.append((sc, t, reasons))
        scored_have.sort(key=lambda x: x[0], reverse=True)
        print("\n=== Best From Your Current Army ===")
        for sc, t, reasons in scored_have:
            r_txt = "; ".join(reasons) if reasons else "general filler"
            print(f"  [{sc:4.1f}] {t['name']:<24} (Power {t['power']}, {', '.join(t['tags'])}) -> {r_txt}")

    # Recommend top faction/campaign counters to recruit or unlock
    pool = [t for t in troops if t["faction"].lower() in (faction, "campaign") or t["id"] in unlock_map]
    scored_pool = []
    for t in pool:
        sc, reasons = score_counter(t, profile)
        if reasons and sc > 0:
            scored_pool.append((sc, t, reasons))
    scored_pool.sort(key=lambda x: x[0], reverse=True)

    print(f"\n=== Top Counters to Recruit / Unlock ({faction.capitalize()} + Campaign) ===")
    seen = set()
    shown = 0
    for sc, t, reasons in scored_pool:
        if t["id"] in seen:
            continue
        seen.add(t["id"])
        u = unlock_map.get(t["id"])
        unlock_txt = ""
        if u:
            unlock_txt = f" | Unlock: {unlock_text(buildings_data[faction], u, supplies)}"
        print(f"  [{sc:4.1f}] {t['name']:<24} (Power {t['power']}) -> {'; '.join(reasons)}{unlock_txt}")
        shown += 1
        if shown >= 10:
            break

    print("\nDeployment reminders: Row I = front (Shields/Melee), Row II = back (Ranged/Healers/Siege). Adjacent buffs work orthogonally only (NO diagonals).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
