"""Render user/character/market.json (written by the `market` skill) into user/character/cards/market.html.

The look comes from market_template.html next to this script (authentic PoE 2 Trade two-column layout:
left = pure-black item tooltip with ornate SVG rarity banner, properties, tapered diamond dividers,
sockets/runes, P/S tier explicit mods & footer bar; right = Asking Price with official currency icon,
Gold Fee vs gold left, Next-stage resist HUD, structured `vs поточний` diff rows & verdict).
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

market.json schema:
  {"generated_at": ISO, "reloaded_at": ISO, "slot": str, "budget": str, "next_stage": str, "note"?: str,
   "conditions": [str],  # every condition the user set for the item («скіл меча не вмикати»); [] = none set
   "current": {"name": str, "base"?: str, "tooltip": Tooltip,
               "resists": [{"name": "Fire|Cold|Lightning|Chaos", "val": int}]},  # left = full item tooltip; right = char stats from snapshot
   "tabs": {"ready"?: [Lot], "attr_switch"?: [Lot], "craft"?: [Lot]}}
  Lot = {"badge"?: str, "badge_kind"?: "fav|attr|craft|default", "fav"?: bool,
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
         "resists": [{"name": "Fire|Cold|Lightning|Chaos", "val": int, "delta"?: int}],
         "resists_note"?: str,
         "diff": [{"text": str, "val"?: str, "kind": "loss|gain|neu"}],
         "risks": [{"text": str, "status": "verified|unverified", "source"?: str, "quote"?: str, "condition"?: str, "met"?: bool}],
                              # drawbacks. Every granted skill needs an entry naming it; every top-level condition needs an entry
                              # with the same "condition" text. verified = source (URL or "у грі: ...") + quote, the exact words
                              # there about this item or its kind; a general rule is unverified. [] = no skills, conditions, drawbacks
                              # met = the lot plainly satisfies the condition (verified only): checked, not drawn on the card.
                              # The card draws only text; source and quote show on hover
         "attr_plan"?: str,   # required in tabs.attr_switch
         "craft_plan"?: str,  # required in tabs.craft
         "why"?: str}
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
DIFF_KINDS = ("loss", "gain", "neu")
DIFF_ICON = {"loss": "▼", "gain": "▲", "neu": "•"}
DELTA_KINDS = ("up", "bad", "wait")
BADGE_KINDS = ("fav", "attr", "craft", "default")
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


def texts(m: dict):
    """Yield (path, text) for every free-text field that may carry [kind:Name] marks."""
    for f in ("slot", "budget", "next_stage", "note"):
        yield f, m.get(f)
    cur = m.get("current") or {}
    for f in ("name", "base", "meta"):
        yield f"current.{f}", cur.get(f)
    for i, s in enumerate(cur.get("stats") or []):
        yield f"current.stats[{i}].value", s.get("value")
    tabs = m.get("tabs") or {}
    for key, _ in TABS:
        for i, lot in enumerate(tabs.get(key) or []):
            p = f"tabs.{key}[{i}]"
            for f in ("badge", "tab", "resists_note", "attr_plan", "craft_plan", "why"):
                yield f"{p}.{f}", lot.get(f)
            for j, r in enumerate(lot.get("risks") or []):
                yield f"{p}.risks[{j}].text", r.get("text") if isinstance(r, dict) else None
            for j, d in enumerate(lot.get("diff") or []):
                yield f"{p}.diff[{j}].text", d.get("text")
                yield f"{p}.diff[{j}].val", d.get("val")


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
    if not isinstance(cur, dict) or not cur.get("name"):
        errs.append("current: object with 'name' required")
    else:
        _validate_tooltip(cur.get("tooltip"), "current", errs)
        for i, r in enumerate(cur.get("resists") or []):
            if r.get("name") not in RES_COLOR or not isinstance(r.get("val"), int):
                errs.append(f"current.resists[{i}]: name in {list(RES_COLOR)}, int val required")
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
                if lot.get("badge_kind", "default") not in BADGE_KINDS:
                    errs.append(f"{p}.badge_kind: must be one of {BADGE_KINDS}")
                _validate_tooltip(lot.get("tooltip"), p, errs)
                res = lot.get("resists")
                if not isinstance(res, list) or not res:
                    errs.append(f"{p}.resists: non-empty list required (Gate #1)")
                else:
                    for j, r in enumerate(res):
                        if r.get("name") not in RES_COLOR or not isinstance(r.get("val"), int):
                            errs.append(f"{p}.resists[{j}]: name in {list(RES_COLOR)}, int val required")
                        if r.get("delta") is not None and not isinstance(r["delta"], int):
                            errs.append(f"{p}.resists[{j}].delta: int required")
                diff = lot.get("diff")
                if not isinstance(diff, list) or not diff:
                    errs.append(f"{p}.diff: non-empty list required (Gate #4)")
                else:
                    for j, d in enumerate(diff):
                        if not d.get("text") or d.get("kind") not in DIFF_KINDS:
                            errs.append(f"{p}.diff[{j}]: text and kind in {DIFF_KINDS} required")
                _validate_risks(lot, conditions, p, errs)
                if key == "attr_switch" and not lot.get("attr_plan"):
                    errs.append(f"{p}.attr_plan: required for attr_switch tab")
                if key == "craft" and not lot.get("craft_plan"):
                    errs.append(f"{p}.craft_plan: required for craft tab")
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
    return f"{escape(qty)}×{img}<span>{escape(cur_name)}</span>"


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


def render_res_grid(res_list: list[dict], note: str | None = None) -> str:
    cells = ""
    for r in res_list:
        pcls = "rcell cap" if r["val"] >= RES_CAP else ("rcell low" if r["name"] != "Chaos" else "rcell")
        pct = max(0, min(100, int(r["val"] * 100 / RES_CAP)))
        d = ""
        if r.get("delta"):
            sign = "+" if r["delta"] > 0 else ""
            dcls = "up" if r["delta"] > 0 else "bad"
            d = f'<span class="rcell-d {dcls}">{sign}{r["delta"]}</span>'
        cells += (
            f'<div class="{pcls}">'
            f'<div class="rcell-top"><span>{RES_SHORT[r["name"]]}</span><div>{r["val"]}%{d}</div></div>'
            f'<div class="rbar"><i style="width:{pct}%;background:{RES_COLOR[r["name"]]}"></i></div>'
            f"</div>"
        )
    rnote = f'<div class="res-note">{fmt(note)}</div>' if note else ""
    return f'<div><div class="res-grid">{cells}</div>{rnote}</div>'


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
    res_html = render_res_grid(cur.get("resists") or []) if cur.get("resists") else ""
    side = (
        f'<div class="side">'
        f'<div class="side-top"><span class="badge fav">Зараз у слоті</span><span class="loc">{escape(slot_label)}</span></div>'
        f'{attr_html}{vitals_html}{res_html}</div>'
    )
    if cur.get("tooltip"):
        tip_html = render_tooltip(cur, stats["bonded"])
        return f'<div class="cur-card">{tip_html}{side}</div>'
    # fallback if current has no tooltip object
    name_clean = NAME_RE.sub(r"\2", cur["name"])
    base_html = f'<div class="t-base">{escape(cur["base"])}</div>' if cur.get("base") else ""
    s_lines = "".join(f'<div class="t-prop">{escape(s["label"])}: <b>{escape(NAME_RE.sub(r"\\2", s["value"]))}</b></div>' for s in cur.get("stats") or [])
    tip_fb = (
        f'<div class="tip"><div class="tip-head rare">{ORN_SVG.format(side="l")}{ORN_SVG.format(side="r")}'
        f'<div class="t-name">{escape(name_clean)}</div>{base_html}</div>'
        f'<div class="tip-body">{s_lines}</div></div>'
    )
    return f'<div class="cur-card">{tip_fb}{side}</div>'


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


def render_lot(lot: dict, gold: int, bonded: bool, lot_index: int | None = None) -> str:
    fav = bool(lot.get("fav") or lot.get("badge_kind") == "fav")
    cls = "lot fav" if fav else "lot"
    bkind = lot.get("badge_kind", "fav" if fav else "default")
    bcls = f"badge {bkind}" if bkind != "default" else "badge"
    badge = f'<span class="{bcls}">{fmt(lot["badge"])}</span>' if lot.get("badge") else ""
    loc = f'<span class="loc">{fmt(lot["tab"])} · #{lot["row"]}</span>'

    after = gold - lot["gold_fee"]
    after_html = f'<span class="bad">{fmt_gold(after)}</span>' if after < 0 else fmt_gold(after)
    price_block = (
        f'<div class="price-wrap">'
        f'<div class="ask-val">{render_price(lot["price"])}</div>'
        f'<div class="fee-line">Fee: {COINS_SVG}<b>{fmt_gold(lot["gold_fee"])}</b> → {after_html}</div>'
        f"</div>"
    )

    res_block = render_res_grid(lot["resists"], lot.get("resists_note"))

    order = {"loss": 0, "gain": 1, "neu": 2}
    sorted_diff = sorted(lot["diff"], key=lambda x: order.get(x["kind"], 3))
    drows = []
    for d in sorted_diff:
        val_html = f'<span class="dval">{fmt(d["val"])}</span>' if d.get("val") else ""
        drows.append(
            f'<div class="drow {d["kind"]}"><span class="ico">{DIFF_ICON[d["kind"]]}</span>'
            f'<div class="dbody"><span class="dtxt">{fmt(d["text"])}</span>{val_html}</div></div>'
        )
    diff_block = f'<div class="diff-list">{"".join(drows)}</div>'

    callouts = ""
    if lot.get("attr_plan"):
        callouts += f'<div class="callout attr"><b>Перекидання атрибутів:</b> {fmt(lot["attr_plan"])}</div>'
    if lot.get("craft_plan"):
        callouts += f'<div class="callout craft"><b>Маршрут крафту:</b> {fmt(lot["craft_plan"])}</div>'
    why = f'<div class="why">{fmt(lot["why"])}</div>' if lot.get("why") else ""

    side = (
        f'<div class="side">'
        f'<div class="side-top">{badge}{loc}</div>'
        f"{render_risks(lot['risks'])}{price_block}{res_block}{diff_block}{callouts}{why}</div>"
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


def render(m: dict, app_mode: bool = False) -> str:
    head = TEMPLATE.read_text(encoding="utf-8").split("<body>", 1)[0]
    st, gold, currency, stats = load_live()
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
        for n, (_, _, lots) in enumerate(active_tabs, 1):
            lot_parts: list[str] = []
            for lot in lots:
                lot_parts.append(render_lot(lot, gold, stats["bonded"], lot_idx if app_mode else None))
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


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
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
