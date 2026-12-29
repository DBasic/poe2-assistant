"""Session-start and per-turn status for agents: live level/zone from Client.txt + snapshot freshness.

Usage:
  py scripts/poe2_status.py                         # plain text (SessionStart / manual)
  py scripts/poe2_status.py --if-stale              # plain text only when stale (Claude UserPromptSubmit);
                                                    #   also an item-advice reminder + Item facts (slots, tiers by ilvl
                                                    #   vs equipped, blocked essences) if the prompt has "Item Class:";
                                                    #   pasted currency also gets its Currency Exchange price
  py scripts/poe2_status.py --antigravity           # JSON injectSteps (Antigravity SessionStart)
  py scripts/poe2_status.py --antigravity --if-stale  # JSON injectSteps only on invocationNum==0 & stale (Antigravity PreInvocation);
                                                      #   plus the same item reminder (prompt from "lastUserInput")
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path

import build_info
from config import CLIENT_LOG, progress

ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT = ROOT / "user" / "character" / "snapshot.json"
STASH = ROOT / "user" / "character" / "stash.json"
COOLDOWN_SEC = 180  # matches poe.ninja's 3-minute refresh cooldown in ninja_fetch.js

EVENT_RE = re.compile(
    r"^(\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}) .*(?:"
    r'Generating level \d+ area "[^"]+"|'
    r"You have entered |"
    r": .+ \([\w ]+\) is now level \d+|"
    r"Successfully allocated passive skill"
    r")"
)


def parse_state() -> dict[str, object]:
    snap = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    name = snap["character"]["name"]
    fetched = datetime.fromisoformat(snap["fetched_at"])
    log = CLIENT_LOG.read_text(encoding="utf-8", errors="replace")
    log_time = datetime.fromtimestamp(CLIENT_LOG.stat().st_mtime).astimezone()

    levels = re.findall(rf": {re.escape(name)} \([\w ]+\) is now level (\d+)", log)
    areas = re.findall(r'Generating level \d+ area "([^"]+)"', log)
    level = levels[-1] if levels else str(snap["character"]["level"])  # no level-up in this log yet
    area = areas[-1] if areas else "?"
    from update_snapshot import current_stage

    stage = current_stage(log)
    act = stage if isinstance(stage, int) else None

    last_event_time: datetime | None = None
    for line in reversed(log.splitlines()):
        m = EVENT_RE.match(line)
        if m:
            last_event_time = datetime.strptime(m.group(1), "%Y/%m/%d %H:%M:%S").astimezone()
            break

    now = datetime.now().astimezone()
    age_sec = max(0.0, (now - fetched).total_seconds())
    # auto-refresh at most once a day: only a snapshot from a previous day can be stale
    is_stale = bool(
        fetched.date() < now.date() and last_event_time and last_event_time > fetched and age_sec > COOLDOWN_SEC
    )

    return {
        "name": name,
        "level": level,
        "area": area,
        "act": str(act) if act else None,
        "endgame": stage == "endgame",
        "fetched": fetched,
        "fetched_raw": snap["fetched_at"],
        "log_time": log_time,
        "last_event_time": last_event_time,
        "age_min": int(age_sec // 60),
        "is_stale": is_stale,
    }


def format_status(st: dict[str, object], if_stale: bool) -> str | None:
    if if_stale:
        if not st["is_stale"]:
            return None
        ev = st["last_event_time"]
        ev_str = f"{ev:%H:%M}" if isinstance(ev, datetime) else "?"
        act_str = f" (Act {st['act']})" if st["act"] else " (endgame)" if st["endgame"] else ""
        return (
            f"user/character/snapshot.json is STALE ({st['age_min']}m old, fetched {st['fetched']:%H:%M}; "
            f"last zone/level/passive event {ev_str}, now level {st['level']} in {st['area']}{act_str}). "
            "Refresh it from poe.ninja BEFORE any gear, weapon, skill, or stat advice."
        )

    act_str = f" (Act {st['act']})" if st["act"] else " (endgame)" if st["endgame"] else ""
    lines = [
        f"PoE2 live state (Client.txt, {st['log_time']:%Y-%m-%d %H:%M}): {st['name']} level {st['level']}, "
        f"last area {st['area']}{act_str}",
    ]
    if st["is_stale"]:
        ev = st["last_event_time"]
        ev_str = f"{ev:%H:%M}" if isinstance(ev, datetime) else "?"
        lines.append(
            f"user/character/snapshot.json is STALE ({st['age_min']}m old, fetched_at {st['fetched_raw']}, "
            f"last zone/level/passive event {ev_str}). Before gear/skill advice, refresh it from poe.ninja as AGENTS.md describes."
        )
    else:
        lines.append(f"user/character/snapshot.json is fresh (fetched_at {st['fetched_raw']}).")
    stash_line = format_stash_summary()
    if stash_line:
        lines.append(stash_line)
    gear_line = format_gear_summary()
    if gear_line:
        lines.append(gear_line)
    next_line = format_next_stage(st["act"])
    if next_line:
        lines.append(next_line)
    lines.extend(format_supports(st["act"], st["endgame"]))
    lines.extend(build_info.summary())
    try:
        ws_line = format_weapon_sets()
    except Exception as e:  # one bad line must not hide the rest
        ws_line = f"Weapon Set passives failed: {e}"
    if ws_line:
        lines.append(ws_line)
    asc_line = format_ascendancy()
    if asc_line:
        lines.append(asc_line)
    try:
        import link_game_files

        files_line = link_game_files.status_line(link_game_files.current_stage())
    except Exception as e:
        files_line = f"Game files check failed: {e}"
    if files_line:
        lines.append(files_line)
    docs_line = format_docs_check()
    if docs_line:
        lines.append(docs_line)
    return "\n".join(lines)


def format_setup() -> str | None:
    try:
        import check_setup

        issues = check_setup.check()
    except Exception as e:
        return f"Setup check failed: {e}"
    if not issues:
        return None
    return f"Setup check ({len(issues)} not filled in; tell the user what each costs them, offer to fix it with skill `setup`): " + " | ".join(issues)


def format_docs_check() -> str | None:
    try:
        import check_docs

        issues = check_docs.check()
    except Exception as e:
        return f"Docs check failed: {e}"
    if not issues:
        return None
    return f"Docs check ({len(issues)} issue(s), see AGENTS.md): " + " | ".join(issues)


def format_weapon_sets() -> str | None:
    """Passives allocated to each Weapon Set in snapshot pob_code; None when no set holds an allocated node."""
    import base64
    import zlib
    from collections import Counter

    from passives import POB_TREE, base_class, lua_block, node_info

    snap = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    code = snap.get("pob_code") or ""
    if not code:
        return None
    xml = zlib.decompress(base64.urlsafe_b64decode(code + "=" * (-len(code) % 4))).decode("utf-8")
    spec = re.search(r'<Spec [^>]*\bnodes="([\d,]*)"', xml)
    taken = set(spec.group(1).split(",")) if spec else set()
    sets = {n: [x for x in ids.split(",") if x in taken] for n, ids in re.findall(r'<WeaponSet(\d) nodes="([\d,]*)"', xml)}
    if not any(sets.values()):
        return None
    lua = (POB_TREE / "1_0" / "tree.lua").read_text(encoding="utf-8")
    cls = base_class(lua, snap["character"]["class"])
    lua = lua_block(lua, lua.index("\n\tnodes={"))  # the groups table reuses the same [id] keys
    parts = []
    for n, ids in sorted(sets.items()):
        if ids:
            infos = [node_info(lua, int(x), cls) for x in ids]
            names = Counter(name for name, _ in infos)
            attrs = [f"{name}: {s}" for name, stats in infos for s in stats if re.match(r"\+\d+ to .*(Strength|Dexterity|Intelligence|Attributes)", s)]
            parts.append(f"WS{n}: " + ", ".join(k if c == 1 else f"{k} x{c}" for k, c in names.items())
                         + (f" [ONLY in WS{n}, so other sets have less: {'; '.join(attrs)}]" if attrs else ""))
    return "Weapon Set passives (snapshot pob_code, allocated only): " + " | ".join(parts)


# Key needed per trial: mechanics/ascension-trials.md
TRIAL_KEYS = {
    3: "Djinn Barya area level 60+ (3 floors) or Inscribed Ultimatum area level 75+ (10 trials)",
    4: "Djinn Barya area level 75+ (4 floors) or Inscribed Ultimatum area level 75+ (10 trials + The Trialmaster)",
}


def format_ascendancy() -> str | None:
    """Ascendancy nodes held now (Client.txt allocate/unallocate replay) and points spent.

    Manifold Master's Weapon Masteries are free (1 per Weapon Set), so they cost no point; 2 points per trial.
    """
    from update_snapshot import own_log

    name = json.loads(SNAPSHOT.read_text(encoding="utf-8"))["character"]["name"]
    log = own_log(CLIENT_LOG.read_text(encoding="utf-8", errors="replace"), name)
    if not log:
        return "Ascendancy: this PC's Client.txt has no level-up of the character yet; ask which trials are done"
    held: dict[str, str] = {}
    for verb, nid, name in re.findall(r"Successfully (allocated|unallocated) passive skill id: (Ascendancy\w+), name: ([^\r\n]+)", log):
        if verb == "allocated":
            held[nid] = name.strip()
        else:
            held.pop(nid, None)
    if not held:
        return None
    names = list(held.values())
    free = sum(n.startswith("Weapon Mastery:") for n in names) if "Manifold Master" in names else 0
    points = len(names) - free
    return (
        f"Ascendancy (Client.txt): {points}/8 points = {points // 2} trial(s) done, next is trial {points // 2 + 1}"
        + (f", needs {TRIAL_KEYS[points // 2 + 1]}" if points // 2 + 1 in TRIAL_KEYS else "")
        + f" | nodes: {', '.join(names)}" + (f" ({free} Weapon Mastery free via Manifold Master)" if free else "")
    ) if points < 8 else f"Ascendancy (Client.txt): 8/8 points, all trials done | nodes: {', '.join(names)}"


def hand_items(snap: dict) -> list[tuple[str, str, dict]]:
    """(Weapon Set, slot, item) of everything held; poe.ninja keeps the third set among the gear (Weapon3, Offhand3)."""
    out = [(f"WS{n}", slot, it) for n in (2, 1) for slot, it in (snap.get(f"weapon_set_{n}") or {}).items()]
    third = {"Weapon3": "Main Hand", "Offhand3": "Off Hand"}
    return out + [("WS3", third[slot], it) for slot, it in (snap.get("gear") or {}).items() if slot in third]


def format_gear_summary() -> str | None:
    try:
        snap = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    except Exception:
        return None
    st = snap.get("stats") or {}
    attr = st.get("attributes") or {}
    res = st.get("resistances_ingame_est") or {}
    parts = [f"{attr.get('str', '?')} STR/{attr.get('dex', '?')} DEX/{attr.get('int', '?')} INT, {st.get('life', '?')} HP"]
    if res:
        parts.append(
            f"Res(area lvl {res.get('area_level', '?')}, {res.get('penalty', '?')}%; uncapped, towns differ) "
            f"{res.get('fire', '?')}/{res.get('cold', '?')}/{res.get('lightning', '?')}, Chaos {res.get('chaos', '?')}"
        )
    for label, slot, it in hand_items(snap):
        pdps = (it.get("weapon") or {}).get("pdps")
        name = (it.get("name") or "?").split(" — ")[0]
        parts.append(f"{label} {slot}: {name}" + (f" ({pdps} pDPS)" if pdps else ""))
    gear = snap.get("gear") or {}
    for slot, short in (("Helm", "Helm"), ("BodyArmour", "Body"), ("Gloves", "Gloves"), ("Boots", "Boots"), ("Belt", "Belt"), ("Amulet", "Amulet"), ("Ring", "Ring1"), ("Ring2", "Ring2")):
        it = gear.get(slot)
        if not it:
            continue
        name = (it.get("name") or "?").split(" — ")[0]
        tag = " [Unique]" if it.get("rarity") == "Unique" else ""
        parts.append(f"{short}: {name}{tag}")
    charms = []
    for f in snap.get("flasks") or []:
        if "Charm" not in (f.get("base") or ""):
            continue
        cname = (f.get("name") or "?").split(" — ")[0]
        if f.get("rarity") in ("Normal", "Magic"):
            exp = sum(1 for m in f.get("mods") or [] if "(implicit)" not in m)
            if exp < 2:
                cname += f" ({exp}/2 mods)"
        charms.append(cname)
    belt_slots = next((m for m in (gear.get("Belt") or {}).get("mods") or [] if "Charm Slot" in m), "no charm-slot mod")
    quest_slots = [q for q in (snap.get("quest_rewards") or {}).get("claimed") or [] if "Charm Slot" in q]
    parts.append(f"Charms {len(charms)} equipped = slots in use (belt: {belt_slots}; quest: {'; '.join(quest_slots) or 'none'}): {', '.join(charms) or '-'}")
    return "Gear (snapshot): " + " | ".join(parts)


def format_supports(act: object, endgame: bool = False) -> list[str]:
    """Current supports per skill (snapshot), differences from the planner file of the current stage (build.json),
    and in the campaign the supports the next stage adds."""
    try:
        snap = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    except Exception:
        return []
    skills = snap.get("skills") or []
    # skills granted by an equipped item's mod (e.g. SwordImplicitGrantsTwoHandParry1): they leave with the item
    granted = {
        re.sub(r"^(?:TwoHand|OneHand)|\d+$", "", mid.split("Grants", 1)[1])
        for it in [*(snap.get("gear") or {}).values(), *(w for k in ("weapon_set_1", "weapon_set_2") for w in (snap.get(k) or {}).values())]
        for mid in it.get("mod_ids") or [] if "Grants" in mid
    }
    unused = set(re.findall(r"unused-skill: ([^`\n]+)", progress()))
    have: dict[str, list[str]] = {}
    items = []
    for s in skills:
        n, sup = s["name"], s.get("supports") or []
        if n in have and not sup and not s.get("sockets"):
            continue
        if n not in have or len(sup) > len(have[n]):
            have[n] = sup
        lvl = f" L{s['level']}" if s.get("level") else ""
        qual = f" Q{s['quality']}" if s.get("quality") else ""
        sock = f" [{len(sup)}/{s['sockets']}]" if s.get("sockets") is not None else ""
        src = " (from weapon/item: leaves with it)" if n.replace(" ", "") in granted else ""
        if n in unused:
            src += " (UNUSED per progress.md: ignore when judging gear)"
        items.append(f"{n}{src}{lvl}{qual}{sock}: {' + '.join(sup) or '-'}")
    out = ["Supports (snapshot): " + " | ".join(items)]
    req_line = format_support_req(skills)
    if req_line:
        out.append(req_line)
    if not POE2BRAIN_DB.exists():
        return out
    import sqlite3

    con = sqlite3.connect(POE2BRAIN_DB)
    gems = {gid.split("/")[-1]: (name, tier) for gid, name, tier in con.execute("select id, name, uncut_gem_tier from gems where is_live_poe2 = 1")}
    con.close()

    def wanted(st: dict) -> dict[str, list[str]]:
        """{skill: supports} of a stage's planner; skills without supports or unknown to poe2brain are left out."""
        got = {}
        for sk in build_info.plan(st).skills:
            sups = [gems.get(x["id"].split("/")[-1], (x["id"].split("/")[-1],))[0] for x in sk.get("support_skills") or []]
            if sups and (skill := gems.get(sk["id"].split("/")[-1])):
                got[skill[0]] = sups
        return got

    try:
        now = build_info.stage(snap, act, endgame)
        name, plan, later = build_info.plan(now).name, wanted(now), wanted(build_info.next_campaign_stage(now))
    except (OSError, ValueError) as e:
        return [*out, f"Build plan failed: {e}"]
    diffs = [f"{skill}: not equipped" if skill not in have else f"{skill}: plan {' + '.join(want)} (you: {' + '.join(have[skill]) or '-'})"
             for skill, want in plan.items() if sorted(want) != sorted(have.get(skill) or [])]
    if diffs:
        out.append(
            f"vs plan {name}: " + " | ".join(diffs)
            + " -- may be intentional (e.g. missing sockets/passives); check passives.py before suggesting changes"
        )
    owned = {x for sups in have.values() for x in sups}
    missing = {x: skill for skill, sups in reversed(later.items()) for x in sups if x not in owned}
    if missing:
        tiers = dict(gems.values())
        uncut = (json.loads(STASH.read_text(encoding="utf-8")).get("stash") or {}).get("uncut_gems") or {} if STASH.exists() else {}
        levels = {int(m.group(1)): n for k, n in uncut.items() if (m := re.match(r"Uncut Support Gem \(Level (\d+)\)", k))}
        out.append(
            "Next-stage supports not socketed yet, required Uncut Support level: "
            + " | ".join(f"{x} -> {s} (uncut L{tiers.get(x, '?')})" for x, s in missing.items())
            + " | stash uncut support: " + (", ".join(f"L{lv} x{n}" for lv, n in sorted(levels.items())) or "none")
        )
    return out


POE2BRAIN_DB = ROOT / "soft" / "poe2brain" / "data" / "poe2.sqlite"


def format_next_stage(act: object) -> str | None:
    """Resistances at the next harsher area-level penalty band (campaign or maps alike), plus the next act's
    permanent quest rewards when the character is in a campaign act (poe2brain). None once -60% applies."""
    import sqlite3

    from update_snapshot import area_penalty, next_penalty_band

    res = (json.loads(SNAPSHOT.read_text(encoding="utf-8")).get("stats") or {}).get("resistances_ingame_est") or {}
    level = res.get("area_level")
    if not level:
        return "Next stage: area level unknown -- find the last combat zone in Client.txt before judging resistances"
    band = next_penalty_band(level)
    if not band:
        return None
    drop = band[1] - area_penalty(level)
    label = f"area level {band[0]}+"
    parts = [
        f"Next stage ({label}, res {drop:+d}%): Res "
        + "/".join(str(res[k] + drop) if isinstance(res.get(k), int) else "?" for k in ("fire", "cold", "lightning"))
        + " before quest rewards still to come. Judge gear/res at the area level the item will be worn in"
    ]
    if act and POE2BRAIN_DB.exists():
        nxt = int(act) + 1
        con = sqlite3.connect(POE2BRAIN_DB)
        rows = con.execute("select source, stat_text from quest_rewards where act = ? order by quest_key", (nxt,)).fetchall()
        con.close()
        if rows:
            parts.append(f"Act {nxt} quest rewards: " + "; ".join(f"{s}: {t[:70]}" for s, t in rows))
    return " | ".join(parts)


def format_support_req(skills: list) -> str | None:
    """One requirement shared by ALL socketed supports on the character: +5 of its color per support gem."""
    import sqlite3

    sups = [x for s in skills for x in (s.get("supports") or [])]
    if not sups or not POE2BRAIN_DB.exists():
        return None
    con = sqlite3.connect(POE2BRAIN_DB)
    colors = dict(con.execute("select name, color from gems where gem_kind in ('support', 'lineage_support') and is_live_poe2 = 1"))
    con.close()
    attr = (json.loads(SNAPSHOT.read_text(encoding="utf-8")).get("stats") or {}).get("attributes") or {}
    need = {"r": 0, "g": 0, "b": 0}
    unknown = []
    for x in sups:
        c = colors.get(x)
        if c in need:
            need[c] += 5
        elif c != "w":  # white: no attribute requirement
            unknown.append(x)
    parts = [f"{lbl} {need[c]}/{attr.get(k, '?')}" for c, lbl, k in (("r", "STR", "str"), ("g", "DEX", "dex"), ("b", "INT", "int"))]
    line = (
        f"Support req (all {len(sups)} socketed supports, +5 per gem of its color, need/have): " + ", ".join(parts)
        + ". Each added support raises this total by 5"
    )
    return line + (f"; color unknown: {', '.join(unknown)}" if unknown else "")


def format_stash_summary() -> str | None:
    if not STASH.exists():
        return None
    try:
        s = json.loads(STASH.read_text(encoding="utf-8"))
    except Exception:
        return None
    parts = []
    if s.get("gold") is not None:
        parts.append(f"{s['gold']} gold")
    cur = (s.get("currency") or {}).get("items") or {}
    key_orbs = [
        ("Divine Orb", "Div"),
        ("Chaos Orb", "Chaos"),
        ("Exalted Orb", "Ex"),
        ("Orb of Transmutation", "Transm"),
        ("Orb of Augmentation", "Aug"),
        ("Regal Orb", "Regal"),
        ("Orb of Alchemy", "Alch"),
        ("Artificer's Orb", "Artificer"),
    ]
    orb_str = ", ".join(f"{cur[k]} {lbl}" for k, lbl in key_orbs if cur.get(k))
    if orb_str:
        parts.append(orb_str)
    st = s.get("stash") or {}
    counts = [
        (sum((st.get("runes") or {}).values()), "runes"),
        (sum((st.get("essences") or {}).values()), "essences"),
        (sum((st.get("forgemarks") or {}).values()), "forgemarks"),
        (sum((st.get("uncut_gems") or {}).values()), "uncut gems"),
        (sum((st.get("charms") or {}).values()), "charms"),
    ]
    st_str = ", ".join(f"{n} {lbl}" for n, lbl in counts if n)
    if st_str:
        parts.append(st_str)
    if not parts:
        return None
    upd = (s.get("stash") or {}).get("updated_at") or (s.get("currency") or {}).get("updated_at") or "?"
    return f"Stash cache (updated {upd[:16]}): " + " | ".join(parts) + " -> details in user/character/stash.json"


def read_hook_input() -> dict:
    """Hook stdin JSON (Claude UserPromptSubmit or Antigravity PreInvocation); {} if absent."""
    if sys.stdin.isatty():
        return {}
    try:
        data = json.loads(sys.stdin.read().strip() or "{}")
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


ITEM_REMINDER = (
    "Item pasted. If this conversation is a sale check, use skill `market`, mode `Sell check`, and ignore the rest. Before advising: (1) compare it with the same slot in user/character/snapshot.json; "
    "(2) before deciding the item's fate, weigh three options with pros and cons in numbers: "
    "craft it (its finished ceiling vs the equipped item: guaranteed steps from stash.json or buyable — essence, "
    "desecration bone, omens — then random orbs, with cost and risk; crafting a clean magic base destroys its trade value), "
    "sell it on trade (name it as an option; price check only when the user asks), or leave it; "
    "(3) if recommending a swap, calculate exact resulting STR/DEX/INT against all equipped gear and "
    "current skills/supports (verify gem colors/reqs via poe2brain) and check passives.py if attributes/passives "
    "are affected — never guess ('if something turns red'); "
    "(4) if recommending crafting, sockets, runes, essences, or respec, check user/character/stash.json; "
    "(5) compare finished states, not raw drops: note crafted mods (essence/rune) on the equipped item "
    "and whether stash.json can put them on the new one; "
    "(6) weigh every axis of the slot before the first reply — resistances, attributes, damage (skill levels), "
    "life/ES as % of current total, sustain, rarity, base implicit and open slots — and say when the difference is marginal; "
    "(7) if snapshot level < Client.txt level, use the user's current numbers or ask; "
    "(8) judge every resistance change at the Next stage numbers below (next harsher area-level penalty), "
    "not current ones; with no Next stage line -60% already applies, so use the current numbers; state those numbers in the reply; "
    "(9) use the Item facts lines below: weigh the best tiers each item can still roll, open slots and blocked essences; "
    "(10) a resource missing from stash.json can still drop or be bought: name where it comes from and compute the item "
    "with and without it, never drop the option; "
    "(11) check what each orb you name does on this rarity (crafting/crafting-guide.md section 3) before advising it."
)

SELL_REMINDER = (
    "Item pasted to check for sale: use skill `market`, mode `Sell check`. Only the market price and a verdict per item "
    "(sell / vendor / keep as a crafting base): no comparison with the equipped gear, resistances, attributes or build damage."
)
SELL_RE = re.compile(r"прода[жвйт]|вартує|скільки кошту|цін[аиун]|sell|price|worth", re.I)
USE_RE = re.compile(r"куп|брати|одяг|вдяг|апгрейд|замін|крафт|кращ|upgrade|equip|craft|buy", re.I)

OFF_HAND = ("Shields", "Bucklers", "Quivers", "Foci")
NOT_IN_HANDS = ("Jewels", "Charms", "Life Flasks", "Mana Flasks")
ITEM_SLOTS = {
    "Helmets": ["Helm"], "Body Armours": ["BodyArmour"], "Gloves": ["Gloves"], "Boots": ["Boots"],
    "Belts": ["Belt"], "Amulets": ["Amulet"], "Rings": ["Ring", "Ring2"],
}
MOD_HEAD_RE = re.compile(r'\{ (?:[A-Z]\w+ )*?(Prefix|Suffix) Modifier "([^"]+)"(?: \(Tier: (\d+)\))?')


def split_pasted_items(prompt: str) -> list[str]:
    """One text per pasted item, so mods of different items never mix."""
    return [x for x in re.split(r"(?=^Item Class: )", prompt, flags=re.M) if x.startswith("Item Class: ")]


def is_sell_check(prompt: str) -> bool:
    """The user's own words decide; several items without any words are a sale check too."""
    own = "\n".join(x for x in re.split(r"\r?\n", prompt) if re.search(r"[а-яіїєґ]", x, re.I)) or prompt.split("Item Class:", 1)[0]
    if USE_RE.search(own):
        return False
    return bool(SELL_RE.search(own)) or (not own.strip() and len(split_pasted_items(prompt)) > 1)


def parse_pasted_item(prompt: str) -> dict | None:
    """Item Class / Rarity / name / ilvl / affixes / implicits / pDPS from an in-game Ctrl+C item text."""
    m = re.search(r"Item Class: (.+)\r?\nRarity: (\w+)\r?\n((?:.*\r?\n)+?)--------", prompt)
    if not m:
        return None
    it = {"cls": m.group(1).strip(), "rarity": m.group(2), "names": [x.strip() for x in m.group(3).splitlines() if x.strip()]}
    il = re.search(r"Item Level: (\d+)", prompt)
    it["ilvl"] = int(il.group(1)) if il else None
    it["affixes"] = [(s.lower(), n, t) for s, n, t in MOD_HEAD_RE.findall(prompt)]
    imp = re.search(r"\{ Implicit Modifier[^}]*\}\r?\n((?:[^{\-\r\n].*\r?\n?)+)", prompt)
    it["implicits"] = [x.strip() for x in imp.group(1).splitlines() if x.strip()] if imp else []
    pd = re.search(r"Physical Damage: (\d+)-(\d+)", prompt)
    aps = re.search(r"Attacks per Second: ([\d.]+)", prompt)
    it["pdps"] = round((int(pd.group(1)) + int(pd.group(2))) / 2 * float(aps.group(1)), 1) if pd and aps else None
    return it


def gem_quality(con, skills: list) -> list[str]:
    """Gems below 20% quality: Prisms needed and the full bonus. Source: poe2brain `quality_stats` (gave the same bonus as the game for
    Rending Dash and Herald of Blood). `alt_quality_stats` is the Gemling Legionnaire's bonus; poe2db mixes the two."""
    out = []
    for s in skills:
        row = con.execute("select quality_stats_json from gems where name = ? and is_live_poe2 = 1 and gem_kind in ('active', 'spirit')", (s["name"],)).fetchone()
        have = int(re.sub(r"\D", "", str(s.get("quality") or "")) or 0)
        bonus = "; ".join(json.loads(row[0] or "[]")).replace("\n", " ") if row else ""
        if bonus and have < 20:
            out.append(f"{s['name']} {have}% -> 20%: {-(-(20 - have) // 5)} Gemcutter's Prism; full bonus at 20%: {bonus}")
    return out


def format_item_facts(prompt: str) -> list[str]:
    """Facts an agent must weigh for a pasted item: open slots, best tiers by ilvl vs the equipped item, blocked essences."""
    import sqlite3

    it = parse_pasted_item(prompt)
    if not it or not POE2BRAIN_DB.exists():
        return []
    con = sqlite3.connect(POE2BRAIN_DB)
    if "Gemcutter's Prism" in it["names"]:
        lines = gem_quality(con, json.loads(SNAPSHOT.read_text(encoding="utf-8"))["skills"])
        con.close()
        return ["Gem quality (snapshot; which bonus quality gives is settled by this data, no screenshot needed; the wording can differ from the game: 'radius/duration is N' = +N):", *(lines or ["all gems at 20%"])]
    q = lambda sql, *a: con.execute(sql, a).fetchall()  # noqa: E731
    row = q("select name, poe2db_slug, max_prefixes, max_suffixes, implicits_json from base_items "
            "where is_live_poe2 = 1 and ? like '%' || name || '%' order by length(name) desc limit 1", " ".join(it["names"]))
    if not row or it["ilvl"] is None:
        con.close()
        if it["rarity"] in ("Currency", "Gem"):
            return []  # format_exchange_prices covers it
        return [f"Item facts: base or ilvl not recognised for '{' / '.join(it['names'])}': look it up with poe2brain wiki base"]
    base, slug, maxp, maxs, _ = row[0]

    def family(affix: str) -> str:
        r = q("select family_id from mod_tiers where base_group_slug = ? and affix_name = ? and source_pool = 'normal' limit 1", slug, affix)
        return r[0][0] if r else "?"

    def best(group: str, ilvl: int) -> dict[str, str]:
        out: dict[str, tuple[int, str]] = {}
        for side, fam, txt, lvl in q("select affix_side, family_id, stat_text, required_level from mod_tiers where base_group_slug = ? "
                                     "and source_pool = 'normal' and affix_side in ('prefix', 'suffix') and required_level <= ?", group, ilvl):
            if fam not in out or lvl > out[fam][0]:
                out[fam] = (lvl, txt)
        return {f: t for f, (_, t) in out.items()}

    def slots(rarity: str, n_p: int, n_s: int, mp: int, ms: int) -> str:
        cap = {"Normal": (0, 0), "Magic": (1, 1)}.get(rarity, (mp, ms))
        return f"prefixes {n_p}/{cap[0]}, suffixes {n_s}/{cap[1]} (Rare cap {mp}/{ms})"

    occ = {family(n): (s, n, t) for s, n, t in it["affixes"]}
    n_p = sum(1 for s, _, _ in it["affixes"] if s == "prefix")
    new_line = (f"Item facts (pasted): {base} ilvl {it['ilvl']} {it['rarity']}, {slots(it['rarity'], n_p, len(it['affixes']) - n_p, maxp, maxs)}; "
                f"mods: {', '.join(f'{n} = {f} T{t or "?"}' for f, (s, n, t) in occ.items()) or '-'}; "
                f"implicit: {'; '.join(it['implicits']) or '-'}" + (f"; {it['pdps']} pDPS" if it["pdps"] else ""))
    lines = [new_line]
    for sk in re.findall(r"Grants Skill: (?:Level \d+ )?(.+)", prompt):
        lines.append(f"Grants Skill: {sk.strip()}: read its full text (poe2db) for drawbacks. A persistent buff granted by an item "
                     "is always active and has no toggle; a support reserving more Spirit than is free disables it (player reports, 1.0), but with Spirit gems in use it may switch back on at each zone change: count its drawback as permanent until tested")

    snap = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    if it["cls"] in ITEM_SLOTS:
        eq = [(s, (snap.get("gear") or {}).get(s)) for s in ITEM_SLOTS[it["cls"]]]
    elif it["cls"] in NOT_IN_HANDS:
        eq = [(f"{key} {n}", x) for key in ("jewels", "flasks") for n, x in enumerate(snap.get(key) or [], 1)
              if (key == "jewels") == (it["cls"] == "Jewels") and (it["cls"] == "Jewels" or it["cls"].removesuffix("s") in (x.get("base") or ""))]
    else:  # a shield is compared with off-hand items, a weapon with weapons (one can be held in either hand)
        eq = [(f"{ws} {slot}", x) for ws, slot, x in hand_items(snap)
              if (slot == "Off Hand" and not x.get("weapon")) == (it["cls"] in OFF_HAND)]
    eq = [(s, e) for s, e in eq if e]
    if not eq:
        lines.append(f"Equipped {it['cls']}: none in snapshot.json")
    for slot, e in eq:
        erow = q("select poe2db_slug, max_prefixes, max_suffixes from base_items where name = ? and is_live_poe2 = 1", e.get("base") or "")
        eslug, emp, ems = erow[0] if erow else (slug, maxp, maxs)
        efam = {}
        for mid in e.get("mod_ids") or []:
            r = q("select affix_side, family_id from mod_tiers where mod_id = ? limit 1", mid)
            if r and r[0][0] in ("prefix", "suffix"):
                efam[r[0][1]] = r[0][0]
        e_p = sum(1 for v in efam.values() if v == "prefix")
        grants = [re.sub(r"^(?:TwoHand|OneHand)|\d+$", "", mid.split("Grants", 1)[1]) for mid in e.get("mod_ids") or [] if "Grants" in mid]
        pdps = (e.get("weapon") or {}).get("pdps")
        lines.append(f"Equipped {slot}: {e.get('base')} ilvl {e.get('ilvl')} {e.get('rarity')}, "
                     f"{slots(e.get('rarity') or '', e_p, len(efam) - e_p, emp, ems)}; mods: {'; '.join(e.get('mods') or []) or '-'}"
                     + (f"; {pdps} pDPS" if pdps else "") + (f"; grants skill: {', '.join(grants)} (lost on swap)" if grants else ""))
        if e.get("ilvl") and e.get("rarity") != "Unique":
            bn, be = best(slug, it["ilvl"]), best(eslug, int(e["ilvl"]))
            diff = [f"{f}: {bn.get(f, '-')} vs {be.get(f, '-')}" for f in sorted(set(bn) | set(be)) if bn.get(f) != be.get(f)]
            lines.append(f"Best tiers still rollable (pasted ilvl {it['ilvl']} vs equipped ilvl {e['ilvl']}, differing families): "
                         + (" | ".join(diff) or "none"))

    stash = (json.loads(STASH.read_text(encoding="utf-8")).get("stash") or {}).get("essences") or {} if STASH.exists() else {}
    ess = q("select currency_name, family_id, stat_text, required_level from mod_tiers where base_group_slug = ? and source_pool = 'essence'", slug)
    blocked = [f"{c} ({f}, taken by '{occ[f][1]}')" for c, f, _, _ in ess if f in occ]
    have = [f"{c}: {t} (mod level {lvl}, requires char level {int(lvl * 0.8)})" for c, f, t, lvl in ess if c in stash and f not in occ]
    lines.append("Essences on the pasted item: blocked by an existing mod of the same group: " + (", ".join(blocked) or "none")
                 + " | usable from stash.json: " + ("; ".join(have) or "none")
                 + " | others can drop or be bought on the Currency Exchange: count them as an option")
    con.close()
    return lines


def format_exchange_prices(prompt: str) -> str | None:
    """Hourly Currency Exchange trades of the pasted currency, runes etc., so that a price never comes from a daily average."""
    import subprocess

    # Lineage supports are the only gems traded there
    items = [it for x in split_pasted_items(prompt) if (it := parse_pasted_item(x))
             and (it["rarity"] == "Currency" or it["rarity"] == "Gem" and re.search(r"\bLineage\b", x))]
    names = list(dict.fromkeys(it["names"][0] for it in items))
    if not names:
        return None
    script = Path(__file__).resolve().parent.parent / ".agents" / "skills" / "market" / "scripts" / "exchange_price.py"
    try:
        res = subprocess.run([sys.executable, str(script), *names], capture_output=True, encoding="utf-8", timeout=9)
        out = res.stdout.strip() or f"failed: {res.stderr.strip()[-200:]}"
    except (OSError, subprocess.TimeoutExpired) as e:
        out = f"failed ({type(e).__name__}): run exchange_price.py of skill `market` before stating a price"
    return "Exchange price (the only price to quote; sell for the currency in the SELL line, never `econ price`):\n" + out


def main() -> None:
    antigravity = "--antigravity" in sys.argv
    if_stale = "--if-stale" in sys.argv
    hook_input = read_hook_input() if if_stale else {}

    if antigravity and if_stale and int(hook_input.get("invocationNum", 0) or 0) != 0:
        print("{}")
        return

    try:
        text = format_status(parse_state(), if_stale=if_stale) if SNAPSHOT.exists() and CLIENT_LOG.exists() else None
    except Exception as e:  # hook must never block a session
        text = None if if_stale else f"poe2_status failed: {e}"

    if not if_stale:
        text = "\n".join(filter(None, [text, format_setup()]))

    # Claude sends the prompt as "prompt", Antigravity as "lastUserInput"
    prompt = str(hook_input.get("prompt") or hook_input.get("lastUserInput") or "")
    if if_stale and "Item Class:" in prompt and is_sell_check(prompt):
        text = "\n".join(filter(None, [text, SELL_REMINDER]))
    elif if_stale and "Item Class:" in prompt:
        try:
            st = parse_state()
            next_line = format_next_stage(st["act"])
        except Exception:
            next_line = None
        try:
            facts = [line for item in split_pasted_items(prompt) for line in format_item_facts(item)]
        except Exception as e:  # hook must never block a session
            facts = [f"Item facts failed: {e}"]
        text = "\n".join(filter(None, [text, ITEM_REMINDER, next_line, *facts]))
    if if_stale and "Item Class:" in prompt:
        text = "\n".join(filter(None, [text, format_exchange_prices(prompt)]))

    if antigravity:
        if text:
            print(json.dumps({"injectSteps": [{"systemMessage": {"systemMessage": text}}]}, ensure_ascii=False))
        else:
            print("{}")
    elif text:
        print(text)


if __name__ == "__main__":
    main()
