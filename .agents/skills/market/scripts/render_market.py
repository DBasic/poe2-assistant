"""Render user/character/market.json (written by the `market` skill) into user/character/cards/market.html.

The look comes from market_template.html next to this script (authentic PoE 2 Trade two-column layout:
left = pure-black item tooltip with ornate SVG rarity banner, properties, tapered diamond dividers,
sockets/runes, P/S tier explicit mods & footer bar; right = verdict, price and gold fee, three main
differences, losses, what else to do, and the rest behind «Усі зміни»).
Everything up to <body> (font link + <style>) is copied as is from market_template.html.
The meta line (character, level, act, gold left, Exalted/Chaos in stash) comes from poe2_status.parse_state()
and stash.json, never from market.json.

Usage:
  py scripts/render_market.py [--app] [path/to/market.json]  # relative to the market skill directory
    # line 1: user/character/cards/market.html
    # line 2: temp copy with all visible tabs stacked, whose html_preview contentHeight = tallest tab
    # exit 1 + one line per schema/gate error
    # --app (the chat is shown in the PoE2 Market app): instead of both files writes
    #   user/character/cards/app/<id>.json {"version", "title", "html", "lots"?}, never overwritten by another card
    #   (id = hash of the content), and prints only its mark "[market-card:<id>]" for the reply.
    #   The app reads this format (soft/poe2-market, src-tauri/src/agent/card.rs): change both together
  py scripts/render_market.py --test [out dir]  # regression test on ../fixtures and the example in ../comparison.md;
    # with a directory: also writes their cards there as <name>.json (app) and <name>.html (chat) to look at

market.json schema (what to write in the comparison fields: ../comparison.md):
  {"generated_at": ISO, "reloaded_at": ISO, "slot": str, "budget": str, "next_stage": str, "note"?: str,
   "conditions": [str],  # every condition the user set for the item («скіл меча не вмикати»); [] = none set
   "current": {"name": str, "base"?: str, "tooltip": Tooltip, "resists": Resists}  # left = full item tooltip; right = char stats from snapshot
              | {"empty": true, "resists": Resists},                                # nothing worn in the slot
   "main": [Main, Main, Main],  # may be left out when no lots were found
   "tabs": {"ready"?: [Lot], "attr_switch"?: [Lot], "craft"?: [Lot]}}
  Resists = all four of [{"name": "Fire|Cold|Lightning|Chaos", "val": int}], uncapped, at the same penalty everywhere
  Main = {"name": str, "was": Value, "rel"?: bool, "better"?: "more|less|none"}
  Change = Main + {"now": Value, "note"?: str}
  Value = number | "7.65%" | "2.6 м" | "13–19" | "є" | "немає"
  Lot = {"verdict": str, "fav"?: bool,
         "name": str, "base"?: str, "tab": str, "row": int,
         "search_url"?: str, "listing_id"?: str,
         "price": str, "gold_fee": int,
         "tooltip": {
           "rarity": "rare|magic|uniq|norm", "runeforged"?: bool,
           "item_class": str,
           "props"?: [{"label": str, "value": str, "aug"?: bool}],
           "ilvl": int,
           "req"?: str, "req_unmet"?: bool,
           "sockets"?: [{"filled": bool, "rune"?: str}],  # for empty sockets; don't repeat text already in rune_mods
           "rune_mods"?: [str],  # exact rune & Bonded: lines printed on the item
           "implicits"?: [str],
           "skills"?: [str],     # granted skills shown in their own separated section (e.g. "Grants Skill: Level 18 Beetle Swarm")
           "mods": [{"tier"?: str, "text": str, "craft"?: bool, "unique"?: bool}],
           "flavor"?: str, "corrupted"?: bool,
           "footer"?: FooterItem | [FooterItem]
         },
         "resists": Resists,      # the whole character with this lot on
         "main": {main name: Value},
         "losses"?: [str], "also"?: str, "changes"?: [Change],
         "quality"?: {"percent": int, "changes": [Change]},  # "was" may be left out when a main number or a change has the same name
         "plan"?: str,            # "also" and "plan" are required in tabs.attr_switch and tabs.craft
         "risks": [{"text": str, "status": "verified|unverified", "source"?: str, "quote"?: str, "condition"?: str, "met"?: bool}],
                              # drawbacks. Every granted skill needs an entry naming it; every top-level condition needs an entry
                              # with the same "condition" text. verified = source (URL or "у грі: ...") + quote, the exact words
                              # there about this item or its kind; a general rule is unverified. [] = no skills, conditions, drawbacks
                              # met = the lot plainly satisfies the condition (verified only): checked, not drawn on the card.
                              # The card draws only text; source and quote show on hover
        }
  Empty tabs are hidden automatically.
  Names in text fields: [gem:...] [cur:...] [rare:...] [magic:...] [norm:...] [uniq:...] [node:...].
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import sys
import tempfile
from datetime import datetime
from functools import lru_cache
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "AGENTS.md").exists())
sys.path.insert(0, str(ROOT / "scripts"))  # poe2_status
MARKET = ROOT / "user" / "character" / "market.json"
TEMPLATE = HERE.parent / "market_template.html"
OUT = ROOT / "user" / "character" / "cards" / "market.html"
APP_CARDS = OUT.parent / "app"
APP_CARD_VERSION = 1
SNAPSHOT = ROOT / "user" / "character" / "snapshot.json"
STASH = ROOT / "user" / "character" / "stash.json"
STATIC_ICONS = ROOT / "data" / "stash-icons" / "static.json"
ICON_DIR = ROOT / "data" / "stash-icons" / "img"
MEASURE = Path(tempfile.gettempdir()) / "market_measure.html"
TABS = (("ready", "Стають одразу"), ("attr_switch", "Перекидання атрибутів"), ("craft", "Крафт-бази"))
KINDS = ("gem", "cur", "rare", "magic", "norm", "uniq", "node")
RARITIES = ("rare", "magic", "uniq", "norm")
NAME_RE = re.compile(r"\[(\w+):([^\]]+)\]")
PRICE_RE = re.compile(r"^\s*([0-9]+(?:[.,][0-9]+)?)\s*x?\s*(.+?)\s*$", re.I)
RES_COLOR = {"Fire": "#cf7e6e", "Cold": "#7ca8cc", "Lightning": "#c9ad74", "Chaos": "#a37bb5"}
RES_SHORT = {"Fire": "Fire", "Cold": "Cold", "Lightning": "Light", "Chaos": "Chaos"}
DELTA_KINDS = ("up", "bad", "wait")
BETTER = ("more", "less", "none")
PLAN_TITLE = {"ready": "Після покупки", "attr_switch": "Перекидання атрибутів", "craft": "Маршрут крафту"}
# The longest texts that keep one line in every width of the card (the narrowest column of facts is 252 px)
MAX = {"verdict": 42, "main": 11, "name": 22, "value": 5, "diff": 6, "note": 45, "losses": 44, "also": 38, "plan": 320}
OLD_FIELDS = {
    "badge": "write `verdict`", "badge_kind": "write `fav`: true on the best lot", "why": "write `verdict`, details in `plan`",
    "diff": "write `main` and `changes` with was and now", "resists_note": "write `also` or `plan`",
    "attr_plan": "write `also` and `plan`", "craft_plan": "write `also` and `plan`",
}
VALUE_RE = re.compile(r"^([+-]?\d+(?:\.\d+)?)(?:-(\d+(?:\.\d+)?))?( ?[мсms]|%)?$")
MARTIAL_WEAPON_WORDS = ("sword", "axe", "mace", "bow", "spear", "crossbow", "quarterstaff", "claw", "dagger", "flail")
RES_CAP = 75
SKILL_RE = re.compile(r"Grants Skill:?\s*(?:Level \d+\s+)?(.+)", re.I)
LISTING_ID_RE = re.compile(r"^[0-9a-fA-F]{64}$")
TRADE_HOSTS = ("www.pathofexile.com", "pathofexile.com")
CUR_ALIASES = {
    "ex": "Exalted Orb",
    "exalt": "Exalted Orb",
    "exalted": "Exalted Orb",
    "exalted orb": "Exalted Orb",
    "chaos": "Chaos Orb",
    "ch": "Chaos Orb",
    "chaos orb": "Chaos Orb",
    "div": "Divine Orb",
    "divine": "Divine Orb",
    "divine orb": "Divine Orb",
    "alch": "Orb of Alchemy",
    "alchemy": "Orb of Alchemy",
    "orb of alchemy": "Orb of Alchemy",
    "regal": "Regal Orb",
    "regal orb": "Regal Orb",
    "vaal": "Vaal Orb",
    "vaal orb": "Vaal Orb",
}
ORN_SVG = (
    '<svg class="orn {side}" viewBox="0 0 24 30" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<path d="M2 15L9 9L13 15L9 21L2 15Z" fill="currentColor" fill-opacity=".28" stroke="currentColor" stroke-width="1.2"/>'
    '<path d="M13 15H21M9 9C11 5 16 3 21 3M9 21C11 25 16 27 21 27" stroke="currentColor" stroke-width="1.1" stroke-linecap="round"/>'
    '<circle cx="9" cy="15" r="1.8" fill="currentColor"/>'
    "</svg>"
)
COINS_SVG = (
    '<svg class="coins" viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<circle cx="6" cy="10" r="4" fill="#b89346" stroke="#5e4718" stroke-width="1"/>'
    '<circle cx="10.5" cy="9.5" r="3.6" fill="#cba658" stroke="#664d1a" stroke-width="1"/>'
    '<circle cx="8.2" cy="6" r="3.4" fill="#d9ba73" stroke="#70551d" stroke-width="1"/>'
    "</svg>"
)


@lru_cache(maxsize=1)
def currency_icons() -> dict[str, str]:
    """Return {currency_name: data_uri} for official icons present in data/stash-icons/img/."""
    out: dict[str, str] = {}
    if not STATIC_ICONS.exists():
        return out
    try:
        groups = json.loads(STATIC_ICONS.read_text(encoding="utf-8")).get("result") or []
    except (OSError, ValueError):
        return out
    wanted = set(CUR_ALIASES.values())
    for g in groups:
        for e in g.get("entries") or []:
            name = e.get("text")
            img = e.get("image")
            if name in wanted and img and name not in out:
                h = hashlib.sha1(img.encode()).hexdigest()[:12]
                p = ICON_DIR / f"{h}.png"
                if p.exists():
                    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
                    out[name] = f"data:image/png;base64,{b64}"
    return out


def parse_value(raw: object) -> dict | None:
    """{"lo", "hi", "unit", "dec"} of a number or range, {"text"} of «є»/«немає», None = not a Value."""
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
        return None
    s = str(raw).strip().replace("−", "-").replace("–", "-").replace("\u00a0", " ")
    if s in ("є", "немає"):
        return {"text": s}
    m = VALUE_RE.match(s)
    if not m:
        return None
    dec = max(len(x.partition(".")[2]) for x in (m[1], m[2] or ""))
    return {"lo": float(m[1]), "hi": float(m[2] or m[1]), "unit": (m[3] or "").strip(), "dec": 0 if isinstance(raw, float) and raw.is_integer() else dec}


def num(x: float, dec: int) -> str:
    """Three digits are enough to compare: 16.05 -> 16.1, 7.65 stays; spaces between thousands."""
    a = round(abs(x), dec)
    dec = min(dec, 0 if a >= 100 else 1 if a >= 10 else 2)
    return f"{a:,.{dec}f}".replace(",", "\u00a0")


def show_value(v: dict) -> str:
    if "text" in v:
        return v["text"]
    unit = v["unit"] if v["unit"] in ("", "%") else "\u00a0" + v["unit"]
    if v["lo"] != v["hi"]:
        return f"{num(v['lo'], v['dec'])}–{num(v['hi'], v['dec'])}{unit}"
    for size, letter in ((1e6, "M"), (1e4, "K")):
        if abs(v["lo"]) >= size:
            k = v["lo"] / (size if letter == "M" else 1e3)
            return ("−" if k < 0 else "") + num(k, 2 if letter == "M" else 1) + letter
    return ("−" if v["lo"] < 0 else "") + num(v["lo"], v["dec"]) + unit


def compare(row: dict) -> dict | str:
    """Was -> now of a main number or a change: what the card shows, or what is wrong with it."""
    was, now = parse_value(row.get("was")), parse_value(row.get("now"))
    if not was or not now:
        bad = "was" if not was else "now"
        return f'{bad} {row.get(bad)!r}: write a full number (28400, not 28.4K), "7.65%", "2.6 м", a range "13–19", or «є» / «немає»'
    out = {"was": show_value(was), "now": show_value(now)}
    better = row.get("better", "more")
    if "text" in was or "text" in now:
        if not ("text" in was and "text" in now):
            return f"{out['was']} and {out['now']} do not compare: use two numbers (0 for nothing) or «є» and «немає»"
        up, small = (now["text"] == "є") - (was["text"] == "є"), False
        out["diff"] = "нове" if up > 0 else "втрата"
    else:
        for v, other in ((was, now), (now, was)):
            if v["lo"] == v["hi"] == 0 and not v["unit"]:  # a bare 0 takes the unit of the other value
                v["unit"] = other["unit"]
        out |= {"was": show_value(was), "now": show_value(now)}
        if was["unit"] != now["unit"]:
            return f"units differ ({out['was']} and {out['now']}): use the same unit in was and now"
        a, b = (was["lo"] + was["hi"]) / 2, (now["lo"] + now["hi"]) / 2
        up = b - a
        small = bool(a) and abs(up / a) < 0.01
        if row.get("rel"):
            if a <= 0:
                return "rel needs was above 0: leave rel out, the difference is then in the unit of the value"
            pct = f"{num(up / a * 100, 1)}%"
            if pct in ("0%", "0.0%"):
                up = 0
            out["diff"] = ("+" if up > 0 else "−") + pct
        else:
            ranged = was["lo"] != was["hi"] or now["lo"] != now["hi"]
            unit = was["unit"] if was["unit"] in ("", "%") else "\u00a0" + was["unit"]
            out["diff"] = ("+" if up > 0 else "−") + num(up, 0 if ranged else max(was["dec"], now["dec"])) + unit
    if not up:
        return out | {"diff": "без змін", "tone": "same"}
    good = {"more": up > 0, "less": up < 0, "none": None}[better if better in BETTER else "more"]
    return out | {"tone": "flat" if small else "chg" if good is None else "gain" if good else "loss"}


def rows_of(m: dict, lot: dict) -> tuple[list[dict], list[dict], list[dict]]:
    """Main numbers, other changes and changes after quality of a lot, each as was -> now."""
    mains = [x | {"now": (lot.get("main") or {}).get(x.get("name"))} for x in m["main"]]
    known = {x.get("name"): x for x in mains + (lot.get("changes") or [])}
    after = [{k: v for k, v in known.get(x.get("name"), {}).items() if k in ("was", "rel", "better")} | x
             for x in (lot.get("quality") or {}).get("changes") or []]
    return mains, lot.get("changes") or [], after


def resist_rows(m: dict, lot: dict) -> list[dict]:
    was = {r["name"]: r["val"] for r in m["current"]["resists"]}
    now = {r["name"]: r["val"] for r in lot["resists"]}
    return [{"name": f"{n} Resistance", "was": f"{was[n]}%", "now": f"{now[n]}%"} for n in RES_COLOR if was[n] != now[n]]


def resist_losses(m: dict, lot: dict) -> str:
    """Resistances that get worse and end under the maximum: «−25% Chaos Resistance, Lightning лише 70%»."""
    was = {r["name"]: r["val"] for r in m["current"]["resists"]}
    lost = [(r["name"], r["val"]) for r in lot["resists"] if r["val"] < min(was[r["name"]], RES_CAP)]
    less = [f"−{was[n] - v}% {n}" for n, v in lost if was[n] < RES_CAP]
    fell = [f"{n} лише {v}%" for n, v in lost if was[n] >= RES_CAP]
    if less:
        less[-1] += " Resistance"
    elif fell:
        fell[0] = fell[0].replace(" лише", " Resistance лише", 1)
    return ", ".join(less + fell)


def texts(m: dict):
    """Yield (path, text) for every free-text field that may carry [kind:Name] marks."""
    for f in ("slot", "budget", "next_stage", "note"):
        yield f, m.get(f)
    cur = m.get("current") or {}
    for f in ("name", "base"):
        yield f"current.{f}", cur.get(f)
    tabs = m.get("tabs") or {}
    for key, _ in TABS:
        for i, lot in enumerate(tabs.get(key) or []):
            p = f"tabs.{key}[{i}]"
            for f in ("verdict", "tab", "also", "plan"):
                yield f"{p}.{f}", lot.get(f)
            for j, r in enumerate(lot.get("risks") or []):
                yield f"{p}.risks[{j}].text", r.get("text") if isinstance(r, dict) else None
            for f in ("losses", "changes"):
                for j, x in enumerate(lot.get(f) or []):
                    yield f"{p}.{f}[{j}]", x if isinstance(x, str) else x.get("note") if isinstance(x, dict) else None


def _validate_tooltip(tip: object, prefix: str, errs: list[str]) -> None:
    if not isinstance(tip, dict):
        errs.append(f"{prefix}.tooltip: object required (full item tooltip, not character stats)")
        return
    if tip.get("rarity") not in RARITIES:
        errs.append(f"{prefix}.tooltip.rarity: must be one of {RARITIES}")
    props = tip.get("props")
    if props is not None:
        if not isinstance(props, list):
            errs.append(f"{prefix}.tooltip.props: list required")
        else:
            for i, pr in enumerate(props):
                if not isinstance(pr, dict) or not isinstance(pr.get("label"), str) or not isinstance(pr.get("value"), str):
                    errs.append(f"{prefix}.tooltip.props[{i}]: object with string 'label' and 'value' required")
    if not tip.get("item_class"):
        errs.append(f"{prefix}.tooltip.item_class: required")
    elif any(w in str(tip["item_class"]).lower() for w in MARTIAL_WEAPON_WORDS):
        plabels = [str(pr.get("label") or "").lower() for pr in (props if isinstance(props, list) else []) if isinstance(pr, dict)]
        if not any("damage" in lbl for lbl in plabels):
            errs.append(f"{prefix}.tooltip.props: weapon missing Damage line (e.g. Physical Damage)")
        if not any("attacks per second" in lbl for lbl in plabels):
            errs.append(f"{prefix}.tooltip.props: weapon missing Attacks per Second")
    if not isinstance(tip.get("ilvl"), int) or tip["ilvl"] < 1:
        errs.append(f"{prefix}.tooltip.ilvl: int >= 1 required")
    mods = tip.get("mods")
    if not isinstance(mods, list) or not mods:
        errs.append(f"{prefix}.tooltip.mods: non-empty list required")
    else:
        for i, md in enumerate(mods):
            if not isinstance(md, dict) or not isinstance(md.get("text"), str) or not md["text"].strip():
                errs.append(f"{prefix}.tooltip.mods[{i}]: object with non-empty string 'text' required")
    foot = tip.get("footer")
    foot_items = foot if isinstance(foot, list) else ([foot] if isinstance(foot, dict) else [])
    for i, fi in enumerate(foot_items):
        if not isinstance(fi, dict) or not isinstance(fi.get("label"), str) or not isinstance(fi.get("value"), str):
            errs.append(f"{prefix}.tooltip.footer[{i}]: object with string 'label' and 'value' required")
            continue
        if fi.get("delta_kind") and fi["delta_kind"] not in DELTA_KINDS:
            errs.append(f"{prefix}.tooltip.footer.delta_kind: must be one of {DELTA_KINDS}")


def _validate_risks(lot: dict, conditions: list[str], p: str, errs: list[str]) -> None:
    risks = lot.get("risks")
    if not isinstance(risks, list) or not all(isinstance(r, dict) for r in risks):
        errs.append(f"{p}.risks: list of objects required, [] if the item has no drawbacks (Gate #7)")
        return
    for j, r in enumerate(risks):
        if not str(r.get("text") or "").strip() or r.get("status") not in ("verified", "unverified"):
            errs.append(f"{p}.risks[{j}]: text and status verified|unverified required (Gate #7)")
        if r.get("status") == "verified":
            if not re.match(r"https?://|у грі:", str(r.get("source") or "")) or not str(r.get("quote") or "").strip():
                errs.append(f"{p}.risks[{j}]: verified needs source (URL or 'у грі: ...') and quote; otherwise use unverified (Gate #7)")
        if r.get("met") and not (r.get("status") == "verified" and r.get("condition")):
            errs.append(f"{p}.risks[{j}]: met only on a verified entry with condition (Gate #7)")
    tip = lot.get("tooltip") if isinstance(lot.get("tooltip"), dict) else {}
    lines = [(s, True) for s in tip.get("skills") or []]
    lines += [(s, False) for s in tip.get("implicits") or []]
    lines += [(x.get("text", ""), False) for x in tip.get("mods") or [] if isinstance(x, dict)]
    for line, is_skill in lines:
        hit = SKILL_RE.search(str(line))
        if hit or is_skill:
            skill = (hit.group(1) if hit else str(line)).strip()
            if not any(skill.lower() in str(r.get("text") or "").lower() for r in risks):
                errs.append(f"{p}.risks: no entry names the granted skill '{skill}' (Gate #7)")
    for c in conditions:
        if not any(r.get("condition") == c for r in risks):
            errs.append(f"{p}.risks: no entry with condition '{c}' (Gate #7)")


def _check_text(raw: object, limit: str, p: str, errs: list[str], extra: str = "") -> str:
    """Length and characters of a text the card draws; returns it without [kind:Name] marks."""
    if not isinstance(raw, str) or not raw.strip():
        errs.append(f"{p}: required non-empty string")
        return ""
    s = NAME_RE.sub(r"\2", raw).strip()
    if len(s) > MAX[limit]:
        errs.append(f"{p}: {len(s)} characters, at most {MAX[limit]}: «{s}». Shorten it{extra}")
    bad = sorted(set(s) & set(";()[]→←·•★" if limit != "plan" else ";★•"))
    if bad:
        errs.append(f"{p}: no {' '.join(bad)} here: «{s}». Write plain words, two facts as two entries; was and now have their own fields")
    return s


def _validate_resists(raw: object, p: str, errs: list[str]) -> bool:
    ok = isinstance(raw, list) and all(isinstance(r, dict) and type(r.get("val")) is int for r in raw) and sorted(str(r.get("name")) for r in raw) == sorted(RES_COLOR)
    if not ok:
        errs.append(f"{p}: all four of {list(RES_COLOR)} required, each once with an int val (Gate #1)")
    elif any("delta" in r for r in raw):
        errs.append(f"{p}: remove delta, the script takes it from current.resists")
    return ok


def _validate_row(row: object, p: str, errs: list[str], limit: str = "name", main: bool = False, in_lot: bool = False) -> dict | None:
    if not isinstance(row, dict):
        errs.append(f"{p}: object with name, was and now required")
        return None
    if not in_lot:  # the names of the main numbers are checked once
        _check_text(row.get("name"), limit, f"{p}.name", errs, ", the note takes the rest" if limit == "name" else ", the unit and the item tell the rest")
    if row.get("better", "more") not in BETTER:
        errs.append(f"{p}.better: one of {BETTER}; less = a smaller number is better (mana cost, damage taken), none = neither")
    if row.get("note") is not None:
        _check_text(row["note"], "note", f"{p}.note", errs)
    res = compare(row)
    if isinstance(res, str):
        errs.append(f"{p}: {res}")
        return None
    for f in ("was", "now"):
        if len(res[f]) > MAX["value"]:
            errs.append(f"{p}.{f}: «{res[f]}» is longer than {MAX['value']} characters: write the average of the range or drop the unit into the name")
    if len(res["diff"]) > MAX["diff"] and res["tone"] != "same":
        errs.append(f"{p}: the difference «{res['diff']}» is longer than {MAX['diff']} characters: add \"rel\": true to show it in percent")
    if res["tone"] == "same" and not main:
        errs.append(f"{p}: nothing changes ({res['was']} and {res['now']}): remove the line")
    return res


def _validate_comparison(m: dict, lot: dict, key: str, p: str, errs: list[str]) -> None:
    verdict = _check_text(lot.get("verdict"), "verdict", f"{p}.verdict", errs)
    if re.search(r"\d", verdict):
        errs.append(f"{p}.verdict: no numbers, they stand right below: «{verdict}». Say in words for whom or why this lot is worth it")
    names = [x["name"] for x in m["main"]]
    vals = lot.get("main")
    if not isinstance(vals, dict) or set(vals) != set(names):
        errs.append(f"{p}.main: the value with this lot on for each of {names}, no more and no less, also when it does not change")
        vals = None
    mains, changes, after = rows_of(m, lot | {"main": vals or {}})
    if vals is not None:
        for x in mains:
            _validate_row(x, f"{p}.main.{x['name']}", errs, "main", True, True)
    seen = set(names)
    for i, x in enumerate(changes):
        r = _validate_row(x, f"{p}.changes[{i}]", errs)
        if not isinstance(x, dict):
            continue
        if x.get("name") in seen:
            errs.append(f"{p}.changes[{i}]: «{x['name']}» is already a main number or an earlier line: remove the line")
        seen.add(x.get("name"))
        if re.search(r"Resist|резист", str(x.get("name")), re.I) and re.search("|".join(RES_COLOR), str(x.get("name"))):
            errs.append(f"{p}.changes[{i}]: remove it, the script writes the resistances from resists")
        if r and r["tone"] == "loss" and r["now"] == "немає" and not lot.get("losses"):
            errs.append(f"{p}.changes[{i}]: «{x['name']}» is lost but losses is empty: name it there («без ...»), or set \"better\": \"none\" if the build does not use it")
    q = lot.get("quality")
    if q is not None:
        if not isinstance(q, dict) or type(q.get("percent")) is not int or not isinstance(q.get("changes"), list) or not q["changes"]:
            errs.append(f"{p}.quality: percent (int) and a non-empty list changes required; leave quality out if it changes nothing")
        else:
            for i, x in enumerate(after):
                if "was" not in x:
                    errs.append(f"{p}.quality.changes[{i}]: was required, no main number or change is called «{x.get('name')}»")
                else:
                    _validate_row(x, f"{p}.quality.changes[{i}]", errs)
    losses = lot.get("losses")
    if losses is not None:
        if not isinstance(losses, list):
            errs.append(f"{p}.losses: list of strings required, leave it out if nothing is lost")
        else:
            said = [_check_text(x, "losses", f"{p}.losses[{i}]", errs) for i, x in enumerate(losses)]
            for i, s in enumerate(said):
                if s and not re.match(r"[−-]\d|без ", s):
                    errs.append(f"{p}.losses[{i}]: «{s}»: start with a minus and a number («−20 Max Rage») or with «без» («без регену від Rage»)")
                for n in names:
                    if n.lower() in s.lower():
                        errs.append(f"{p}.losses[{i}]: remove «{s}», the main number «{n}» already shows it")
                if re.search(r"Resist|резист", s, re.I):
                    errs.append(f"{p}.losses[{i}]: remove «{s}», the script writes lost resistances from resists")
            if len(", ".join(said)) > MAX["losses"]:
                errs.append(f"{p}.losses: {len(', '.join(said))} characters together, at most {MAX['losses']}: keep what decides the purchase, the rest goes to changes")
    if lot.get("also") is not None or key != "ready" or lot.get("plan") is not None:
        _check_text(lot.get("also"), "also", f"{p}.also", errs, ", details go to plan")
    if lot.get("plan") is not None or key != "ready":
        _check_text(lot.get("plan"), "plan", f"{p}.plan", errs)


def _is_trade_search_url(raw: str) -> bool:
    raw = raw.strip()
    if not raw or len(raw) > 8192:
        return False
    u = urlsplit(raw)
    if u.scheme != "https" or (u.hostname or "").lower() not in TRADE_HOSTS or u.port is not None or u.username or u.password:
        return False
    segs = [s for s in u.path.split("/") if s]
    if len(segs) not in (4, 5) or segs[:3] != ["trade2", "search", "poe2"]:
        return False
    return len(segs) == 5 or any(p.startswith("q=") and len(p) > 2 for p in u.query.split("&"))


def validate(m: dict) -> list[str]:
    errs: list[str] = []
    for f in ("generated_at", "reloaded_at", "slot", "budget", "next_stage"):
        if not isinstance(m.get(f), str) or not m[f].strip():
            errs.append(f"{f}: required non-empty string")
        elif f in ("generated_at", "reloaded_at"):
            try:
                datetime.fromisoformat(m[f])
            except ValueError:
                errs.append(f"{f}: valid ISO datetime required")
    conditions = m.get("conditions")
    if not isinstance(conditions, list) or not all(isinstance(c, str) and c.strip() for c in conditions):
        errs.append("conditions: list of strings required, [] if the user set none (Gate #7)")
        conditions = []
    cur = m.get("current")
    if not isinstance(cur, dict) or not (cur.get("name") or cur.get("empty") is True):
        errs.append("current: object with 'name' required, or {\"empty\": true, \"resists\": [...]} when nothing is worn in the slot")
    elif cur.get("empty"):
        pass
    else:
        _validate_tooltip(cur.get("tooltip"), "current", errs)
    old = sorted({f for lots in (m.get("tabs") or {}).values() if isinstance(lots, list) for lot in lots if isinstance(lot, dict) for f in OLD_FIELDS if f in lot}
                 ) if isinstance(m.get("tabs"), dict) else []
    if old:  # one clear answer instead of an error per missing field; the card made from the old data stays as it is
        return ["old market.json format, rewrite the comparison by comparison.md next to SKILL.md:"] + [f"  {f}: {OLD_FIELDS[f]}" for f in old]
    comparable = _validate_resists(cur.get("resists"), "current.resists", errs) if isinstance(cur, dict) else False
    main = m.get("main")
    if isinstance(m.get("tabs"), dict) and not any(m["tabs"].values()):
        comparable = False  # nothing found: a card with only the worn item and the note
    elif not isinstance(main, list) or len(main) != 3 or not all(isinstance(x, dict) for x in main) or len({str(x.get("name")) for x in main}) != 3:
        errs.append("main: exactly 3 objects {name, was} with different names required: the same three numbers for every lot (comparison.md)")
        comparable = False
    else:
        for i, x in enumerate(main):
            if not _validate_row(x | {"now": x.get("was")}, f"main[{i}]", errs, "main", True) or not isinstance(x.get("name"), str):
                comparable = False
    tabs = m.get("tabs")
    if not isinstance(tabs, dict):
        errs.append("tabs: object required")
    else:
        for k in tabs:
            if k not in {t[0] for t in TABS}:
                errs.append(f"tabs.{k}: unknown tab key, use {[t[0] for t in TABS]}")
        for key, _ in TABS:
            lots = tabs.get(key)
            if lots is None:
                continue
            if not isinstance(lots, list):
                errs.append(f"tabs.{key}: list required")
                continue
            for i, lot in enumerate(lots):
                p = f"tabs.{key}[{i}]"
                if not isinstance(lot, dict):
                    errs.append(f"{p}: object required")
                    continue
                for f in ("name", "tab", "price"):
                    if not isinstance(lot.get(f), str) or not lot[f].strip():
                        errs.append(f"{p}.{f}: required non-empty string")
                if not isinstance(lot.get("row"), int) or lot["row"] < 1:
                    errs.append(f"{p}.row: int >= 1 required")
                search_url = lot.get("search_url")
                if search_url is not None and (not isinstance(search_url, str) or not _is_trade_search_url(search_url)):
                    errs.append(f"{p}.search_url: valid https://www.pathofexile.com/trade2/search/poe2/... URL required")
                listing_id = lot.get("listing_id")
                if listing_id is not None:
                    if not isinstance(listing_id, str) or not LISTING_ID_RE.match(listing_id.strip()):
                        errs.append(f"{p}.listing_id: 64 hex characters required")
                    elif not search_url:
                        errs.append(f"{p}.listing_id: requires search_url")
                if not isinstance(lot.get("gold_fee"), int) or lot["gold_fee"] < 0:
                    errs.append(f"{p}.gold_fee: int >= 0 required (Gate #3)")
                _validate_tooltip(lot.get("tooltip"), p, errs)
                _validate_resists(lot.get("resists"), f"{p}.resists", errs)
                if comparable:
                    _validate_comparison(m, lot, key, p, errs)
                _validate_risks(lot, conditions, p, errs)
    for path, t in texts(m):
        for kind, _ in NAME_RE.findall(t or ""):
            if kind not in KINDS:
                errs.append(f"{path}: unknown name kind [{kind}:...], use one of {KINDS}")
    return errs


def fmt(text: str | None) -> str:
    return NAME_RE.sub(lambda m: f'<span class="n {m[1]}">{m[2]}</span>', escape(text or ""))


def hhmm(iso: str | None) -> str:
    return datetime.fromisoformat(iso).strftime("%d.%m %H:%M") if iso else "?"


def fmt_gold(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def render_price(price_str: str) -> str:
    clean = NAME_RE.sub(r"\2", price_str).strip()
    m = PRICE_RE.match(clean)
    if not m:
        return escape(clean)
    qty, cur_raw = m.group(1), m.group(2)
    cur_name = CUR_ALIASES.get(cur_raw.lower(), cur_raw)
    icon_uri = currency_icons().get(cur_name)
    img = f'<img src="{icon_uri}" alt="">' if icon_uri else ""
    return f"{escape(qty)}×{img}<span>{escape(re.sub(r'^Orb of | Orb$', '', cur_name))}</span>"


def load_live() -> tuple[dict, int, tuple[str, str], dict]:
    from poe2_status import parse_state
    from update_snapshot import BONDED_NODE

    st = parse_state()
    snap = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    stats = (snap.get("stats") or {}) | {"bonded": BONDED_NODE in ((snap.get("passive_ids") or {}).get("main") or [])}
    stash = json.loads(STASH.read_text(encoding="utf-8"))
    gold = int(stash.get("gold") or 0)
    cur = (stash.get("currency") or {}).get("items") or {}
    ex = cur.get("Exalted Orb", 0)
    ch = cur.get("Chaos Orb", 0)
    return st, gold, (f"{ex} Ex", f"{ch} Chaos"), stats


def render_res_grid(res_list: list[dict]) -> str:
    cells = ""
    for r in res_list:
        pcls = "rcell cap" if r["val"] >= RES_CAP else ("rcell low" if r["name"] != "Chaos" else "rcell")
        pct = max(0, min(100, int(r["val"] * 100 / RES_CAP)))
        cells += (
            f'<div class="{pcls}">'
            f'<div class="rcell-top"><span>{RES_SHORT[r["name"]]}</span><div>{r["val"]}%</div></div>'
            f'<div class="rbar"><i style="width:{pct}%;background:{RES_COLOR[r["name"]]}"></i></div>'
            f"</div>"
        )
    return f'<div><div class="res-grid">{cells}</div></div>'


def render_current(cur: dict, slot_label: str, stats: dict) -> str:
    attrs = stats.get("attributes") or {}
    attr_html = (
        '<div class="attr-row">'
        f'<div class="apill str"><span>STR</span>{attrs.get("str", "?")}</div>'
        f'<div class="apill dex"><span>DEX</span>{attrs.get("dex", "?")}</div>'
        f'<div class="apill int"><span>INT</span>{attrs.get("int", "?")}</div>'
        "</div>"
    )
    vitals = []
    if stats.get("life"):
        vitals.append(f'<div class="vpill"><span>HP</span><b>{stats["life"]:,}</b></div>'.replace(",", " "))
    if stats.get("mana"):
        vitals.append(f'<div class="vpill"><span>Mana</span><b>{stats["mana"]:,}</b></div>'.replace(",", " "))
    if stats.get("armour"):
        vitals.append(f'<div class="vpill"><span>Armour</span><b>{stats["armour"]:,}</b></div>'.replace(",", " "))
    if stats.get("evasion"):
        vitals.append(f'<div class="vpill"><span>Eva</span><b>{stats["evasion"]:,}</b></div>'.replace(",", " "))
    vitals_html = f'<div class="vitals">{"".join(vitals)}</div>' if vitals else ""
    res_html = render_res_grid(cur["resists"])
    side = (
        f'<div class="side">'
        f'<div class="side-top"><span class="badge fav">Зараз у слоті</span><span class="loc">{escape(slot_label)}</span></div>'
        f'{attr_html}{vitals_html}{res_html}</div>'
    )
    if cur.get("empty"):
        tip_html = f'<div class="tip"><div class="tip-head norm">{ORN_SVG.format(side="l")}{ORN_SVG.format(side="r")}<div class="t-name">Порожній слот</div></div></div>'
    else:
        tip_html = render_tooltip(cur, stats["bonded"])
    return f'<div class="cur-card">{tip_html}{side}</div>'


def render_tooltip(lot: dict, bonded: bool) -> str:
    tip = lot["tooltip"]
    rar = tip["rarity"]
    rf_cls = " runeforged" if tip.get("runeforged") else ""
    name_clean = NAME_RE.sub(r"\2", lot["name"])
    base_html = f'<div class="t-base">{escape(lot["base"])}</div>' if lot.get("base") else ""
    head = (
        f'<div class="tip-head {rar}{rf_cls}">{ORN_SVG.format(side="l")}{ORN_SVG.format(side="r")}'
        f'<div class="t-name">{escape(name_clean)}</div>{base_html}</div>'
    )

    parts = [f'<div class="t-class">{escape(tip["item_class"])}</div>']
    for pr in tip.get("props") or []:
        cls = ' class="aug"' if pr.get("aug") else ""
        parts.append(f'<div class="t-prop">{escape(pr["label"])}: <b{cls}>{escape(pr["value"])}</b></div>')

    parts.append('<div class="t-sep"></div>')
    parts.append(f'<div class="t-prop">Item Level: <b>{tip["ilvl"]}</b></div>')
    if tip.get("req"):
        rcls = ' class="bad"' if tip.get("req_unmet") else ""
        parts.append(f'<div class="t-prop">Requires: <b{rcls}>{escape(tip["req"])}</b></div>')

    socks = tip.get("sockets") or []
    if socks:
        parts.append('<div class="t-sep"></div>')
        s_items = []
        for s in socks:
            scls = "t-sock fill" if s.get("filled") else "t-sock"
            lbl = escape(s.get("rune") or ("Руна" if s.get("filled") else "Вільний сокет"))
            s_items.append(f'<span class="{scls}"><i></i>{lbl}</span>')
        parts.append(f'<div class="t-sockets">{"".join(s_items)}</div>')

    rmods = tip.get("rune_mods") or []
    if rmods:
        if not socks:
            parts.append('<div class="t-sep"></div>')
        rm_rows = []
        for rm in rmods:
            is_b = not bonded and rm.lower().startswith("bonded:")
            rcls = "t-mod bonded" if is_b else "t-mod rune"
            tag = '<span class="tier B" title="Bonded — не працює для твого класу">B</span>' if is_b else '<span class="tier R" title="Руна в сокеті">R</span>'
            rhs = '<span class="inact" title="Не працює для твого класу">×</span>' if is_b else "<span></span>"
            rm_rows.append(f'<div class="{rcls}">{tag}<span class="mtxt">{escape(rm)}</span>{rhs}</div>')
        parts.append(f'<div class="t-mods">{"".join(rm_rows)}</div>')

    imps = tip.get("implicits") or []
    if imps:
        parts.append('<div class="t-sep"></div>')
        imp_rows = "".join(
            f'<div class="t-mod imp"><span class="tier I">I</span><span class="mtxt">{escape(im)}</span><span></span></div>'
            for im in imps
        )
        parts.append(f'<div class="t-mods">{imp_rows}</div>')

    skills = list(tip.get("skills") or [])
    explicit_mods = []
    for md in tip["mods"]:
        if re.match(r"^Grants Skill\b", md["text"].strip(), re.I):
            if md["text"].strip() not in skills:
                skills.append(md["text"].strip())
        else:
            explicit_mods.append(md)

    if skills:
        parts.append('<div class="t-sep"></div>')
        sk_rows = []
        for sk in skills:
            m = re.match(r"^(Grants Skill):?\s+(.+)$", sk, re.I)
            if m:
                sk_rows.append(f'<div class="t-skill">{escape(m.group(1))} <span class="sk-name">{escape(m.group(2))}</span></div>')
            else:
                sk_rows.append(f'<div class="t-skill">{escape(sk)}</div>')
        parts.append(f'<div class="t-skills">{"".join(sk_rows)}</div>')

    if explicit_mods:
        parts.append('<div class="t-sep"></div>')
        mod_rows = []
        for md in explicit_mods:
            tier = "" if rar == "uniq" else (md.get("tier") or "")
            tcls = tier[0].upper() if tier and tier[0].upper() in ("P", "S", "I") else ""
            mcls = "t-mod craft" if md.get("craft") else "t-mod"
            mod_rows.append(
                f'<div class="{mcls}"><span class="tier {tcls}">{escape(tier)}</span>'
                f'<span class="mtxt">{escape(md["text"])}</span><span></span></div>'
            )
        parts.append(f'<div class="t-mods">{"".join(mod_rows)}</div>')
    if tip.get("flavor"):
        parts.append('<div class="t-sep"></div>')
        parts.append(f'<div class="t-flavor">{escape(tip["flavor"])}</div>')
    if tip.get("corrupted"):
        parts.append('<div class="t-corrupt">Corrupted</div>')

    foot_html = ""
    foot = tip.get("footer")
    foot_items = foot if isinstance(foot, list) else ([foot] if isinstance(foot, dict) else [])
    if foot_items:
        f_parts = []
        for fi in foot_items:
            delta = ""
            if fi.get("delta"):
                dk = fi.get("delta_kind", "up")
                delta = f'<span class="d {dk}">{escape(fi["delta"])}</span>'
            f_parts.append(f'<span class="tf-item">{escape(fi["label"])}: <b>{escape(fi["value"])}</b>{delta}</span>')
        foot_html = f'<div class="tip-foot">{"".join(f_parts)}</div>'

    return f'<div class="tip">{head}<div class="tip-body">{"".join(parts)}</div>{foot_html}</div>'


def render_risks(risks: list[dict]) -> str:
    rows = []
    for r in sorted(risks, key=lambda x: x["status"] == "verified"):
        if r.get("met"):
            continue
        ok = r["status"] == "verified"
        proof = f' title="{escape(f"«{r['quote']}» — {r['source']}")}"' if ok else ""
        label = "" if ok else "<b>Не перевірено:</b> "
        rows.append(f'<div class="risk {r["status"]}"{proof}>{label}{fmt(r["text"])}</div>')
    return "".join(rows)


def render_change(r: dict) -> str:
    c = compare(r)
    note = f'<span class="nt">{fmt(r["note"])}</span>' if r.get("note") else ""
    return (
        f'<div class="chg-row {c["tone"]}"><span class="nm">{fmt(r["name"])}</span><span class="was">{c["was"]}</span>'
        f'<span class="ar">→</span><span class="now">{c["now"]}</span><span class="df">{c["diff"]}</span>{note}</div>'
    )


def render_lot(m: dict, lot: dict, key: str, gold: int, bonded: bool, lot_index: int | None = None) -> str:
    cls = "lot fav" if lot.get("fav") else "lot"
    loc = f'<span class="loc">{fmt(lot["tab"])} #{lot["row"]}</span>'
    fee, short = lot["gold_fee"], lot["gold_fee"] - gold
    fee_html = f'<b class="bad">{fmt_gold(fee)},</b><span class="bad">бракує {fmt_gold(short)}</span>' if short > 0 else f"<b>{fmt_gold(fee)}</b>"
    price = f'<div class="price-wrap"><div class="ask-val">{render_price(lot["price"])}</div><div class="fee-line">{COINS_SVG}{fee_html}</div></div>'

    mains, changes, after = rows_of(m, lot)
    cells = ""
    for r in mains:
        c = compare(r)
        cells += f'<div class="{c["tone"]}"><span class="nm">{escape(r["name"])}</span><b>{c["diff"]}</b></div>'

    lost = ", ".join([re.sub(r"^-", "−", x.strip()) for x in lot.get("losses") or []] + [x for x in [resist_losses(m, lot)] if x])
    # a line breaks only between two losses
    lost = " ".join(f"<span>{fmt(x)}</span>" for x in re.split(r"(?<=,) ", lost[:1].upper() + lost[1:])) if lost else ""
    act = f'<div class="lose">{lost}</div>' if lost else ""
    if lot.get("also"):
        act += f'<div class="also"><em>Крім покупки:</em> {fmt(lot["also"])}</div>'
    act = f'<div class="act">{act}</div>' if act else ""

    more = "".join(render_change(r) for r in [x for x in mains if compare(x)["tone"] != "same"] + changes + resist_rows(m, lot))
    if after:
        more += f'<div class="hd">Після {lot["quality"]["percent"]}% якості</div>{"".join(render_change(r) for r in after)}'
    if lot.get("plan"):
        more += f'<div class="hd">{PLAN_TITLE[key]}</div><div class="plan">{fmt(lot["plan"])}</div>'
    if more:
        more = f'<details><summary><span class="shut">Усі зміни</span><span class="open">Сховати зміни</span></summary><div class="changes">{more}</div></details>'

    side = (
        f'<div class="side"><div class="side-top"><span class="verdict">{fmt(lot["verdict"])}</span>{loc}</div>'
        f'{render_risks(lot["risks"])}{price}<div class="three"><div>{cells}</div></div>{act}{more}</div>'
    )
    attr = f' data-card-lot="{lot_index}"' if lot_index is not None else ""
    return f'<div class="{cls}"{attr}>{render_tooltip(lot, bonded)}{side}</div>'


def extract_card_lots(m: dict) -> list[dict[str, str]]:
    """Collect optional trade search links per rendered lot in tab order for --app mode."""
    tabs_data = m.get("tabs") or {}
    out: list[dict[str, str]] = []
    for key, _ in TABS:
        for lot in tabs_data.get(key) or []:
            entry: dict[str, str] = {}
            if isinstance(lot.get("search_url"), str) and lot["search_url"].strip():
                entry["search_url"] = lot["search_url"].strip()
            if isinstance(lot.get("listing_id"), str) and lot["listing_id"].strip():
                entry["listing_id"] = lot["listing_id"].strip().lower()
            out.append(entry)
    return out


def render(m: dict, app_mode: bool = False, live: tuple | None = None) -> str:
    head = TEMPLATE.read_text(encoding="utf-8").split("<body>", 1)[0]
    st, gold, currency, stats = live or load_live()
    stage_lbl = f'Act {st["act"]}' if st.get("act") else "Ендгейм"
    hdr = (
        f'<div class="hdr">'
        f'<div class="meta"><b>{escape(str(st["name"]))}</b><span>рів. {escape(str(st["level"]))}</span><span>{escape(stage_lbl)}</span><span>оновлено {hhmm(m["reloaded_at"])}</span></div>'
        f'<div class="wallet"><b>{COINS_SVG}{fmt_gold(gold)}</b>{"".join(f"<span>{escape(c)}</span>" for c in currency)}</div>'
        f"</div>"
    )
    slot_short = m["slot"].split("(", 1)[0].strip()
    cur_html = render_current(m["current"], slot_short, stats)
    note_html = f'<div class="note-strip">{fmt(m["note"])}</div>' if m.get("note") else ""

    tabs_data = m.get("tabs") or {}
    active_tabs = [(key, title, tabs_data.get(key) or []) for key, title in TABS if tabs_data.get(key)]
    if not active_tabs:
        body = f'{note_html}<div class="meta" style="margin-top:14px">Підходящих лотів у бюджеті не знайдено.</div>'
    else:
        radios = "".join(
            f'<input type="radio" name="t" id="t{n}"{" checked" if n == 1 else ""}>'
            for n in range(1, len(active_tabs) + 1)
        )
        labels = "".join(
            f'<label for="t{n}">{title}<span>{len(lots)}</span></label>'
            for n, (_, title, lots) in enumerate(active_tabs, 1)
        )
        lot_idx = 0
        pane_htmls: list[str] = []
        for n, (key, _, lots) in enumerate(active_tabs, 1):
            lot_parts: list[str] = []
            for lot in lots:
                lot_parts.append(render_lot(m, lot, key, gold, stats["bonded"], lot_idx if app_mode else None))
                lot_idx += 1
            pane_htmls.append(f'<div class="pane" id="p{n}">{"".join(lot_parts)}</div>')
        panes = "".join(pane_htmls)
        body = f'{radios}<div class="tabs">{labels}</div>{note_html}<div class="panes">{panes}</div>'

    return f'{head}<body><div class="card">{hdr}{cur_html}{body}</div></body></html>'


def write_app_card(slot: str, html: str, lots: list[dict[str, str]] | None = None) -> str:
    """Save the card for the PoE2 Market app and return the mark that names it in the reply."""
    card: dict[str, object] = {"version": APP_CARD_VERSION, "title": NAME_RE.sub(r"\2", slot), "html": html}
    if lots and any(lots):
        card["lots"] = lots
    data = json.dumps(card, ensure_ascii=False).encode("utf-8")
    card_id = hashlib.sha256(data).hexdigest()[:16]
    APP_CARDS.mkdir(parents=True, exist_ok=True)
    part = APP_CARDS / f"{card_id}.{os.getpid()}.tmp"
    part.write_bytes(data)
    part.replace(APP_CARDS / f"{card_id}.json")  # the app never sees half a file
    return f"[market-card:{card_id}]"


TEST_LIVE = ({"name": "Персонаж", "level": 92, "act": None}, 1_240_000, ("310 Ex", "145 Chaos"),
             {"attributes": {"str": 178, "dex": 96, "int": 41}, "life": 3080, "mana": 512, "armour": 3310, "evasion": 1204, "bonded": False})


def test_cards() -> dict[str, dict]:
    """Made-up cards: every file of fixtures/ and the example of comparison.md."""
    cards = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((HERE.parent / "fixtures").glob("*.json"))}
    example = re.search(r"```json\n(.*?)```", (HERE.parent / "comparison.md").read_text(encoding="utf-8"), re.S)
    ring = cards["rings"]
    part = json.loads(example[1])
    lot = {k: v for k, v in ring["tabs"]["ready"][0].items() if k in ("name", "base", "tab", "row", "price", "gold_fee", "tooltip", "risks")}
    cards["example"] = ring | {"main": part["main"], "current": ring["current"] | part["current"], "tabs": {"ready": [lot | part["lot"]]}}
    return cards


def run_tests(out: Path | None) -> int:
    failed = 0

    def check(name: str, got: object, want: object) -> None:
        nonlocal failed
        if got != want:
            failed += 1
            print(f"FAIL {name}\n   got:  {got}\n   want: {want}")

    def diff(was: object, now: object, **kw: object) -> object:
        c = compare({"was": was, "now": now} | kw)
        return c if isinstance(c, str) else f"{c['was']}|{c['now']}|{c['diff']}|{c['tone']}".replace("\u00a0", " ")

    # was -> now: numbers, sign, colour
    for args, kw, want in (
        ((412000, 414000), {"rel": True}, "412K|414K|+0.5%|flat"), ((28400, 26500), {"rel": True}, "28.4K|26.5K|−6.7%|loss"),
        ((9999, 10000), {"rel": True}, "9 999|10.0K|без змін|same"), ((1240000, 3100000), {"rel": True}, "1.24M|3.10M|+150%|gain"),
        ((3310, 7112), {}, "3 310|7 112|+3 802|gain"), ((3310, 3320), {}, "3 310|3 320|+10|flat"), ((3310, 3310), {}, "3 310|3 310|без змін|same"),
        ((0, "7.65%"), {}, "0%|7.65%|+7.65%|gain"), (("16.05%", "8.73%"), {}, "16.1%|8.73%|−7.32%|loss"), (("16.05%", "15.99%"), {}, "16.1%|16.0%|−0.06%|flat"),
        ((1.25, 1.34), {}, "1.25|1.34|+0.09|gain"), (("2.6 м", "3.0 м"), {}, "2.6 м|3.0 м|+0.4 м|gain"), ((-10, 5), {}, "−10|5|+15|gain"),
        (("13–19", "18-30"), {"better": "none"}, "13–19|18–30|+8|chg"), (("13–19", 0), {}, "13–19|0|−16|loss"),
        ((40, 32), {"better": "less"}, "40|32|−8|gain"), ((40, 52), {"better": "less"}, "40|52|+12|loss"), ((40, 52), {"better": "less", "rel": True}, "40|52|+30.0%|loss"),
        (("є", "немає"), {}, "є|немає|втрата|loss"), (("немає", "є"), {}, "немає|є|нове|gain"), (("є", "немає"), {"better": "less"}, "є|немає|втрата|gain"),
    ):
        check(f"{args} {kw}", diff(*args, **kw), want)
    for args, kw, word in ((("28.4K", 1), {}, "full number"), (("є", 3), {}, "do not compare"), (("5%", 5), {}, "units differ"), ((0, 5), {"rel": True}, "rel needs"), ((None, 5), {}, "full number")):
        check(f"rejects {args}", word in str(diff(*args, **kw)), True)

    cards = test_cards()
    lot = lambda m: next(iter(m["tabs"].values()))[0]
    # resistances: only those that get worse and end under the maximum
    ring = json.dumps(cards["rings"])
    for vals, want in (((82, 79, 76, 41), "−6% Chaos Resistance"), ((75, 81, 70, 22), "−25% Chaos Resistance, Lightning лише 70%"), ((90, 76, 75, 47), ""),
                       ((60, 79, 70, 47), "Fire Resistance лише 60%, Lightning лише 70%"), ((79, 79, 76, 60), "")):
        m = json.loads(ring)
        lot(m)["resists"] = [{"name": n, "val": v} for n, v in zip(RES_COLOR, vals)]
        check(f"lost resistances {vals}", resist_losses(m, lot(m)), want)

    # every card is accepted, and drawn as a whole
    for name, m in cards.items():
        errs = validate(m)
        check(f"card {name}", errs, [])
        if errs:
            continue
        html = render(m, True, TEST_LIVE)
        n = sum(len(x) for x in m["tabs"].values())
        check(f"card {name}: lots", [html.count(x) for x in ('<div class="three">', 'class="verdict"', "data-card-lot=")], [n, n, n])
        check(f"card {name}: empty «Усі зміни»", '<div class="changes"></div>' in html, False)
        if out:
            out.mkdir(parents=True, exist_ok=True)
            (out / f"{name}.json").write_text(json.dumps([html], ensure_ascii=False), encoding="utf-8")
            (out / f"{name}.html").write_text(render(m, False, TEST_LIVE), encoding="utf-8")
    kinds = render(cards["kinds"], True, TEST_LIVE)
    check("gold that does not cover the fee", "бракує 160.000" in kinds, True)
    m = json.loads(ring)
    m["tabs"]["ready"] = [{k: v for k, v in lot(m).items() if k not in ("changes", "quality", "plan", "losses", "also")} | {"main": {x["name"]: x["was"] for x in m["main"]}, "resists": m["current"]["resists"]}]
    html = render(m, True, TEST_LIVE)
    check("a lot that changes nothing", (validate(m), "<details" in html, html.count("<b>без змін</b>"), 'class="act"' in html), ([], False, 3, False))

    # each broken limit gives one message that says what to do
    def broken(change) -> list[str]:
        m = json.loads(ring)
        change(m, lot(m))
        return validate(m)

    for name, change, word in (
        ("two main numbers", lambda m, l: m["main"].pop(), "exactly 3"),
        ("a lot without a main number", lambda m, l: l["main"].pop("DPS"), "no more and no less"),
        ("a lot with another main number", lambda m, l: l["main"].update({"Life": 3000}), "no more and no less"),
        ("a long main name", lambda m, l: m["main"][0].update(name="DPS Cyclone разом"), "at most 11"),
        ("a verdict with numbers", lambda m, l: l.update(verdict="Дає 7% Leech"), "no numbers"),
        ("a long verdict", lambda m, l: l.update(verdict="Найкраще кільце з усіх, що є зараз на ринку для білда"), "at most 42"),
        ("no verdict", lambda m, l: l.pop("verdict"), "required"),
        ("signs in a name", lambda m, l: l["changes"][0].update(name="Fire → Cold (атаки)"), "no ( ) →"),
        ("a line without a change", lambda m, l: l["changes"][0].update(now=l["changes"][0]["was"]), "remove the line"),
        ("a main number twice", lambda m, l: l["changes"][0].update(name="DPS"), "already a main number"),
        ("a wide range", lambda m, l: l["changes"][0].update(was="268–462", now="300–500"), "average"),
        ("a wide difference", lambda m, l: l["changes"][0].update(was=12000, now=48000), "rel"),
        ("a loss without a minus", lambda m, l: l.update(losses=["Max Rage менше"]), "start with a minus"),
        ("a resistance in losses", lambda m, l: l.update(losses=["−6% Chaos Resistance"]), "the script writes"),
        ("a main number in losses", lambda m, l: l.update(losses=["без Life Leech"]), "already shows it"),
        ("an unnamed lost effect", lambda m, l: l["changes"].append({"name": "Реген від Rage", "was": "є", "now": "немає"}), "losses is empty"),
        ("a long also", lambda m, l: l.update(also="меч із 2.35%+ Leech, 2 STR і ще 19 DEX на поясі"), "at most 38"),
        ("three resistances", lambda m, l: l["resists"].pop(), "all four"),
        ("quality without was", lambda m, l: l["quality"]["changes"][0].update(name="Crit"), "was required"),
        ("the old format", lambda m, l: l.update(why="Добре"), "old market.json format"),
        ("no plan in attr_switch", lambda m, l: m.update(tabs={"attr_switch": [{k: v for k, v in l.items() if k != "plan"}]}), "plan: required"),
    ):
        errs = broken(change)
        check(f"rejects {name}", bool(errs) and any(word in e for e in errs), True)
        if not any(word in e for e in errs):
            print("   " + "\n   ".join(errs))
    print(f"{failed} failed" if failed else f"all pass ({len(cards)} cards)")
    return 1 if failed else 0


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:2] == ["--test"]:
        sys.exit(run_tests(Path(sys.argv[2]) if sys.argv[2:] else None))
    args = [a for a in sys.argv[1:] if a != "--app"]
    src = Path(args[0]) if args else MARKET
    try:
        data = json.loads(src.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"{src.name}: {exc}")
        sys.exit(1)
    errs = validate(data)
    if errs:
        print("\n".join(errs))
        sys.exit(1)
    app_mode = "--app" in sys.argv[1:]
    html = render(data, app_mode=app_mode)
    if app_mode:
        print(write_app_card(data["slot"], html, extract_card_lots(data)))
        return
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    stack = ".panes{display:grid}.pane{display:block!important;grid-area:1/1;visibility:hidden}</style>"
    MEASURE.write_text(html.replace("</style>", stack, 1), encoding="utf-8")
    print(OUT)
    print(MEASURE)


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError as e:  # a new player: say which file is not there yet instead of a traceback
        sys.exit(f"ERROR: {e}. What is not filled in yet: py scripts/check_setup.py")
