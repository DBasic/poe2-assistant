"""Render user/character/conquerors.json (written by the `conquerors` skill) into user/character/cards/conquerors.html.

The look comes from conquerors_template.html next to this script: everything up to <body> (font link + <style>)
is copied as is, so edit the design there. The template's own body is only a sample.
Header freshness/Power totals come from user/character/army.json, troop metadata and icons from data/troops.json
and icons/*.webp.

Usage (relative to repo root or skill dir):
  py .agents/skills/conquerors/scripts/render_conquerors.py [path/to/conquerors.json]
    # line 1: user/character/cards/conquerors.html
    # line 2: temp copy with all visible tabs stacked, whose html_preview contentHeight = tallest tab
    # exit 1 + one line per schema error

conquerors.json schema:
  {"generated_at": ISO,
   "mode"?: "battle|commanders|stronghold|overview",
   "title"?: str, "note"?: str,
   "default_tab"?: "battle|commanders|stronghold",
   "battle"?: {
     "mission"?: str, "siege"?: bool, "enemy_power"?: int,
     "enemy"?: [Slot],
     "ally": [Slot],
     "benched"?: {"id": str, "count": int, "rank"?: int, "why": str},
     "sector_why": [{"sector": 1..4, "why": str}],
     "swaps"?: [{"remove"?: TroopRef, "add": TroopRef, "delta"?: str, "why": str}],
     "player_plan"?: {"action": str, "why": str}
   },
   "commanders"?: {
     "note"?: str,
     "items": [{
       "name": str, "power"?: int,
       "status"?: "ok|warn|bad", "status_label"?: str,
       "slots": [Slot],
       "findings"?: [str],
       "actions"?: [{"title": str, "from_id"?: str, "to_id"?: str,
                     "delta"?: str, "delta_kind"?: "up|wait|bad", "why": str}]
     }]
   },
   "stronghold"?: {
     "faction": str, "supplies"?: int, "note"?: str,
     "steps": [{"status"?: "do|wait|no", "label"?: str, "text": str,
                "troop_id"?: str, "cost"?: str, "cost_note"?: str, "why": str}]
   }}

  Slot = {"row": "I|II", "col": 1..4, "id": str, "count"?: int, "rank"?: int,
          "stack_power"?: int, "weak"?: bool, "focus"?: int,
          "source"?: str, "delta"?: str, "delta_kind"?: "up|swap|bad", "replaces"?: str,  # commander delta/replaces auto-computed from army.json if omitted
          "badges"?: [{"text": str, "kind": "insp|invig|endur|heal|shield|good|warn|neu"}]}
         or {"row": "II", "col": 1..4, "siege": true, "name"?: str, "badges"?: [Badge]}
  TroopRef = {"id": str, "count"?: int, "rank"?: int}
  Names in text fields: [troop:...] [aura:...] [elem:...] [tag:...] [sup:...].
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
from datetime import datetime
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL_DIR = HERE.parent
ROOT = next(p for p in HERE.parents if (p / "AGENTS.md").exists())
DATA_DIR = SKILL_DIR / "data"
TROOPS_JSON = DATA_DIR / "troops.json"
ICONS_DIR = SKILL_DIR / "icons"
TEMPLATE = SKILL_DIR / "conquerors_template.html"
ARMY_JSON = ROOT / "user" / "character" / "army.json"
CONQUERORS_JSON = ROOT / "user" / "character" / "conquerors.json"
OUT = ROOT / "user" / "character" / "cards" / "conquerors.html"
MEASURE = Path(tempfile.gettempdir()) / "conquerors_measure.html"

TABS = (
    ("battle", "Бій / Моя армія"),
    ("commanders", "Командири"),
    ("stronghold", "Фортеця"),
)
BADGE_KINDS = ("insp", "invig", "endur", "heal", "shield", "good", "warn", "neu")
STATUS_KINDS = {"do": "Будувати", "wait": "Тримати", "no": "Не зараз"}
CMD_STATUS = {"ok": "Ок", "warn": "Увага", "bad": "Порожня / слабка"}
MARK_KINDS = {"troop": "troop", "aura": "aura", "elem": "elem", "tag": "tag-t", "sup": "sup"}
NAME_RE = re.compile(r"\[(\w+):([^\]]+)\]")

CATAPULT_SVG = (
    '<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<path d="M4 17h15M6 17l9-10M15 7l2-2M12 17l-2-5" stroke="#c9ad74" stroke-width="1.7" stroke-linecap="round"/>'
    '<circle cx="7" cy="18.5" r="2.1" fill="#181613" stroke="#c9ad74" stroke-width="1.4"/>'
    '<circle cx="16.5" cy="18.5" r="2.1" fill="#181613" stroke="#c9ad74" stroke-width="1.4"/>'
    '<circle cx="17.5" cy="4.8" r="1.8" fill="#d48c62"/>'
    "</svg>"
)
SWAP_ARROW_SVG = (
    '<span class="swap-arrow" aria-hidden="true">'
    '<svg viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<path d="M3 8h10M9.5 4.5L13 8l-3.5 3.5" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>'
    "</svg></span>"
)
FOCUS_SVG = (
    '<svg viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<circle cx="8" cy="8" r="5" stroke="currentColor" stroke-width="1.5"/>'
    '<circle cx="8" cy="8" r="1.6" fill="currentColor"/>'
    '<path d="M8 1.5v2.2M8 12.3v2.2M1.5 8h2.2M12.3 8h2.2" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>'
    "</svg>"
)


def load_troops() -> dict[str, dict]:
    data = json.loads(TROOPS_JSON.read_text(encoding="utf-8"))
    return {t["id"]: t for t in data["troops"]}


def icon_path(troop_id: str) -> Path | None:
    p = ICONS_DIR / f"{troop_id}.webp"
    if p.is_file():
        return p
    p_local = ICONS_DIR / "local" / f"{troop_id}.png"
    if p_local.is_file():
        return p_local
    return None


def fmt_num(n: int | float) -> str:
    return f"{int(round(n)):,}".replace(",", " ")


def hhmm(iso: str | None) -> str:
    return datetime.fromisoformat(iso).strftime("%d.%m %H:%M") if iso else "?"


def fmt(text: str | None) -> str:
    def repl(m: re.Match[str]) -> str:
        cls = MARK_KINDS.get(m[1])
        if not cls:
            return m[0]
        return f'<span class="n {cls}">{m[2]}</span>'

    return NAME_RE.sub(repl, escape(text or ""))


def auto_badges(troop: dict) -> list[dict]:
    """Derive concise aura/role badges from troops.json when slot omits explicit badges."""
    fx = (troop.get("effect") or "").lower()
    tags = set(troop.get("tags") or [])
    out: list[dict] = []
    if "aligned allied troops are inspired" in fx:
        out.append({"text": "→ Inspired ×1.5", "kind": "insp"})
    elif "allied troops in front are invigorated" in fx:
        out.append({"text": "▶ Invigorated ×2", "kind": "invig"})
    elif "invigorated" in fx:
        out.append({"text": "▶ Invigorated", "kind": "invig"})
    elif "inspired" in fx:
        out.append({"text": "→ Inspired", "kind": "insp"})
    if "endurance" in fx:
        out.append({"text": "✚ Endurance ×1.5", "kind": "endur"})
    if "heal" in fx or "regenerate" in fx:
        out.append({"text": "✚ Heal сусіди", "kind": "heal"})
    if "75% less damage taken from enemy ranged" in fx:
        out.append({"text": "🛡 -75% Ranged", "kind": "shield"})
    if "empowers adjacent melee" in fx:
        out.append({"text": "✚ Баф сусідам", "kind": "insp"})
    if "targets distant" in fx or "targets enemy back" in fx:
        out.append({"text": "Б'є тил", "kind": "good"})
    if "no damage from unholy" in fx:
        out.append({"text": "Unholy 0", "kind": "good"})
    if "dazes" in fx:
        out.append({"text": "Daze", "kind": "good"})
    if "vampiric" in fx:
        out.append({"text": "Vampiric", "kind": "warn"})
    return out[:2]


def _validate_slots(slots: object, prefix: str, troops: dict[str, dict], errs: list[str]) -> tuple[int, int]:
    """Validate a list of 2x4 slots; returns (troop_count, siege_count)."""
    if not isinstance(slots, list):
        errs.append(f"{prefix}: list required")
        return 0, 0
    seen: set[tuple[str, int]] = set()
    troop_cnt = 0
    siege_cnt = 0
    for i, s in enumerate(slots):
        p = f"{prefix}[{i}]"
        if not isinstance(s, dict):
            errs.append(f"{p}: object required")
            continue
        row, col = s.get("row"), s.get("col")
        if row not in ("I", "II") or col not in (1, 2, 3, 4):
            errs.append(f"{p}: row must be 'I'|'II' and col 1..4")
        elif (row, col) in seen:
            errs.append(f"{p}: duplicate position {row}-{col}")
        else:
            seen.add((row, col))
        if s.get("siege"):
            siege_cnt += 1
            if row != "II":
                errs.append(f"{p}: siege weapon must be in row II")
        else:
            troop_cnt += 1
            tid = s.get("id")
            if tid not in troops:
                errs.append(f"{p}.id: unknown troop '{tid}'")
            elif icon_path(tid) is None:
                errs.append(f"{p}.id: missing icon for '{tid}'")
        for j, b in enumerate(s.get("badges") or []):
            if not isinstance(b, dict) or not b.get("text") or b.get("kind") not in BADGE_KINDS:
                errs.append(f"{p}.badges[{j}]: text + kind in {BADGE_KINDS} required")
        if s.get("focus") is not None and (not isinstance(s["focus"], int) or isinstance(s["focus"], bool) or s["focus"] < 1):
            errs.append(f"{p}.focus: positive integer required")
    return troop_cnt, siege_cnt


def validate(doc: dict, troops: dict[str, dict]) -> list[str]:
    errs: list[str] = []
    if not isinstance(doc.get("generated_at"), str):
        errs.append("generated_at: ISO string required")
    present = [k for k, _ in TABS if doc.get(k) is not None]
    if not present:
        errs.append("at least one tab (battle, commanders, stronghold) is required")
    if doc.get("default_tab") and doc["default_tab"] not in present:
        errs.append(f"default_tab '{doc['default_tab']}' not in present tabs {present}")

    if b := doc.get("battle"):
        if not isinstance(b, dict):
            errs.append("battle: object required")
        else:
            if b.get("enemy") is not None:
                _validate_slots(b["enemy"], "battle.enemy", troops, errs)
            if "ally" not in b:
                errs.append("battle.ally: required")
            else:
                t_cnt, s_cnt = _validate_slots(b["ally"], "battle.ally", troops, errs)
                if b.get("siege"):
                    if s_cnt < 1:
                        errs.append("battle.siege=true requires at least one siege slot in battle.ally Row II")
                    if t_cnt > 7:
                        errs.append(f"battle.siege=true leaves at most 7 troop slots, got {t_cnt}")
            if bench := b.get("benched"):
                if bench.get("id") not in troops:
                    errs.append(f"battle.benched.id: unknown troop '{bench.get('id')}'")
                if not bench.get("why"):
                    errs.append("battle.benched.why: 1-line explanation required")
            sw = b.get("sector_why")
            if not isinstance(sw, list) or not sw:
                errs.append("battle.sector_why: non-empty list of {sector, why} required")
            else:
                for i, item in enumerate(sw):
                    if item.get("sector") not in (1, 2, 3, 4) or not item.get("why"):
                        errs.append(f"battle.sector_why[{i}]: sector 1..4 and non-empty why required")
            for i, sp in enumerate(b.get("swaps") or []):
                for side in ("remove", "add"):
                    ref = sp.get(side)
                    if ref is not None and ref.get("id") not in troops:
                        errs.append(f"battle.swaps[{i}].{side}.id: unknown troop '{ref.get('id')}'")
                if not sp.get("add") or not sp.get("why"):
                    errs.append(f"battle.swaps[{i}]: add and non-empty why required")
            if pp := b.get("player_plan"):
                if not pp.get("action") or not pp.get("why"):
                    errs.append("battle.player_plan: action and non-empty why required")

    if c := doc.get("commanders"):
        if not isinstance(c, dict) or not isinstance(c.get("items"), list):
            errs.append("commanders: object with 'items' list required")
        else:
            for i, item in enumerate(c["items"]):
                p = f"commanders.items[{i}]"
                if not item.get("name"):
                    errs.append(f"{p}.name: required")
                _validate_slots(item.get("slots", []), f"{p}.slots", troops, errs)
                for j, act in enumerate(item.get("actions") or []):
                    ap = f"{p}.actions[{j}]"
                    has_swap = isinstance(act.get("remove"), dict) and isinstance(act.get("add"), dict)
                    if (not has_swap and not act.get("title")) or not act.get("why"):
                        errs.append(f"{ap}: (remove+add or title) and non-empty why required")
                    for side in ("remove", "add"):
                        ref = act.get(side)
                        if isinstance(ref, dict) and ref.get("id") not in troops:
                            errs.append(f"{ap}.{side}.id: unknown troop '{ref.get('id')}'")
                    for fid in ("from_id", "to_id"):
                        if act.get(fid) and act[fid] not in troops:
                            errs.append(f"{ap}.{fid}: unknown troop '{act[fid]}'")

    if sh := doc.get("stronghold"):
        if not isinstance(sh, dict) or not isinstance(sh.get("steps"), list):
            errs.append("stronghold: object with 'steps' list required")
        else:
            if not sh.get("faction"):
                errs.append("stronghold.faction: required")
            for i, st in enumerate(sh["steps"]):
                sp = f"stronghold.steps[{i}]"
                if not st.get("text") or not st.get("why"):
                    errs.append(f"{sp}: text and non-empty why required")
                if st.get("status", "do") not in STATUS_KINDS:
                    errs.append(f"{sp}.status: must be one of {list(STATUS_KINDS)}")
                if st.get("troop_id") and st["troop_id"] not in troops:
                    errs.append(f"{sp}.troop_id: unknown troop '{st['troop_id']}'")

    return errs


def render_unit(slot: dict | None, side: str, troops: dict[str, dict]) -> str:
    if not slot:
        return '<div class="unit empty">—</div>'
    if slot.get("siege"):
        name = slot.get("name") or "Катапульта"
        badges = slot.get("badges") or [{"text": "Б'є ворота", "kind": "insp"}]
        b_html = "".join(f'<span class="ab {b["kind"]}">{escape(b["text"])}</span>' for b in badges)
        return (
            '<div class="unit siege">'
            f'<div class="u-top"><div class="u-ico">{CATAPULT_SVG}</div>'
            '<div class="u-nums"><span class="u-cnt">Облога</span></div></div>'
            f'<div class="u-name">{escape(name)}</div>'
            f'<div class="badges">{b_html}</div></div>'
        )
    t = troops[slot["id"]]
    ico = icon_path(slot["id"])
    img = f'<img src="{ico.as_posix()}" alt="">' if ico else ""
    rank = slot.get("rank") or 0
    rank_html = f'<span class="u-rank">R{rank}</span>' if rank else ""
    cnt = slot.get("count")
    cnt_txt = f"×{cnt}" if cnt is not None else "×?"
    delta = slot.get("delta")
    dk = slot.get("delta_kind") or ("swap" if slot.get("replaces") and not str(delta or "").startswith("+") else "")
    delta_html = f'<span class="u-delta {dk}">{escape(delta)}</span>' if delta else ""
    nums_html = f'<div class="u-nums"><span class="u-cnt">{cnt_txt}</span>{delta_html}</div>' if delta_html else f'<span class="u-cnt">{cnt_txt}</span>'
    badges = slot.get("badges") if slot.get("badges") is not None else ([] if side == "cmd-unit" else auto_badges(t))
    b_html = "".join(f'<span class="ab {b["kind"]}">{escape(b["text"])}</span>' for b in badges)
    badges_block = f'<div class="badges">{b_html}</div>' if b_html else ""
    src_html = f'<div class="u-src">{escape(slot["source"])}</div>' if slot.get("source") else ""
    sub_html = f'<div class="u-sub">{escape(slot["replaces"])}</div>' if slot.get("replaces") else ""
    focus = slot.get("focus")
    focus_html = f'<span class="u-focus" title="Фокус гравця #{focus}">{FOCUS_SVG}{focus}</span>' if focus else ""
    cls = f"unit {side}" + (" weak" if slot.get("weak") else "") + (" swap" if dk == "swap" else "") + (" focus" if focus else "")
    return (
        f'<div class="{cls}">'
        f'<div class="u-top"><div class="u-ico">{img}{rank_html}</div>'
        f'{nums_html}{focus_html}</div>'
        f'<div class="u-name" title="{escape(t["name"])}">{escape(t["name"])}</div>'
        f'{src_html}{sub_html}{badges_block}</div>'
    )


def render_row(row_label: str, slots_by_pos: dict[tuple[str, int], dict], side: str, troops: dict[str, dict]) -> str:
    cells = "".join(render_unit(slots_by_pos.get((row_label, c)), side, troops) for c in (1, 2, 3, 4))
    return f'<div class="bf-row"><div class="row-tag">{row_label}</div>{cells}</div>'


def mini_troop(ref: dict, troops: dict[str, dict]) -> str:
    t = troops[ref["id"]]
    ico = icon_path(ref["id"])
    img = f'<img class="mini-ico" src="{ico.as_posix()}" alt="">' if ico else ""
    cnt = f' ×{ref["count"]}' if ref.get("count") is not None else ""
    rk = f' [R{ref["rank"]}]' if ref.get("rank") else ""
    return f'{img}<span class="n troop">{escape(t["name"])}</span>{cnt}{rk}'


def render_battle(b: dict, troops: dict[str, dict]) -> str:
    enemy_map = {(s["row"], s["col"]): s for s in (b.get("enemy") or [])}
    ally_map = {(s["row"], s["col"]): s for s in b["ally"]}
    why_map = {item["sector"]: item["why"] for item in b["sector_why"]}
    has_enemy = bool(enemy_map)

    ally_power = sum(
        (s.get("stack_power") if s.get("stack_power") is not None else (s.get("count") or 0) * (troops[s["id"]].get("power") or 0))
        for s in b["ally"] if not s.get("siege")
    )
    parts = ['<div class="arena">']
    if has_enemy:
        ep = f" {fmt_num(b['enemy_power'])}" if b.get("enemy_power") else ""
        parts.append(
            f'<div class="arena-top"><span class="ally-lbl">На полі: {fmt_num(ally_power)}</span>'
            f'<span class="enemy-lbl">Ворог:{ep}</span></div>'
        )
        parts.append(
            '<div class="lane-hdr vs">'
            '<span class="col-ally">Тил</span><span class="col-ally">Фронт</span>'
            '<span>⚔</span>'
            '<span class="col-enemy">Фронт ворога</span><span class="col-enemy">Тил ворога</span></div>'
        )
    else:
        parts.append(
            '<div class="lane-hdr solo">'
            '<span class="col-ally">Тил</span><span class="col-ally">Фронт</span>'
            '<span class="col-why">Пояснення</span></div>'
        )

    # Lanes 1 -> 4 top-to-bottom (matching in-game battlefield orientation)
    parts.append('<div class="lanes">')
    for sec in (1, 2, 3, 4):
        u_a2 = render_unit(ally_map.get(("II", sec)), "ally", troops)
        u_a1 = render_unit(ally_map.get(("I", sec)), "ally", troops)
        w_txt = fmt(why_map.get(sec, ""))
        if has_enemy:
            u_e1 = render_unit(enemy_map.get(("I", sec)), "enemy", troops)
            u_e2 = render_unit(enemy_map.get(("II", sec)), "enemy", troops)
            why_block = f'<div class="lane-why-sub">{w_txt}</div>' if w_txt else ""
            parts.append(
                f'<div class="lane"><div class="lane-grid vs">{u_a2}{u_a1}'
                f'<div class="clash-col">⚔</div>{u_e1}{u_e2}</div>{why_block}</div>'
            )
        else:
            parts.append(
                f'<div class="lane"><div class="lane-grid solo">{u_a2}{u_a1}'
                f'<div class="lane-why-inline"><div>{w_txt}</div></div></div></div>'
            )
    parts.append("</div></div>")

    if bench := b.get("benched"):
        t = troops[bench["id"]]
        ico = icon_path(bench["id"])
        img = f'<img src="{ico.as_posix()}" alt="">' if ico else ""
        rk = f' [R{bench["rank"]}]' if bench.get("rank") else ""
        parts.append(
            f'<div class="note-strip"><div class="u-ico">{img}</div>'
            f'<div><strong>У запасі при облозі: {escape(t["name"])} ×{bench["count"]}{rk}</strong> — {fmt(bench["why"])}</div></div>'
        )

    # Reserve swaps
    if swaps := b.get("swaps"):
        rows = []
        for sp in swaps:
            left = f'{mini_troop(sp["remove"], troops)}{SWAP_ARROW_SVG}' if sp.get("remove") else ""
            right = mini_troop(sp["add"], troops)
            delta = f'<span class="act-delta">{escape(sp["delta"])}</span>' if sp.get("delta") else ""
            rows.append(
                f'<div class="act"><div class="act-top"><div class="act-title">{left}{right}</div>{delta}</div>'
                f'<div class="why">{fmt(sp["why"])}</div></div>'
            )
        parts.append(f'<h2>Заміни з резерву</h2><div class="list">{"".join(rows)}</div>')

    # Player spawn plan
    if pp := b.get("player_plan"):
        parts.append(
            f'<div class="note-strip sage"><div class="kicker">План гравця зі спавну по центру</div>'
            f'<div><strong>{fmt(pp["action"])}</strong></div><div class="sub">{fmt(pp["why"])}</div></div>'
        )
    return "".join(parts)


def render_commanders(c: dict, troops: dict[str, dict], prev_army: dict | None = None) -> str:
    parts: list[str] = []
    if c.get("note"):
        parts.append(f'<div class="meta" style="margin-bottom:8px">{fmt(c["note"])}</div>')
    prev_by_cmd: dict[str, dict[tuple[str, int], dict]] = {}
    for pc in (prev_army or {}).get("commanders") or []:
        prev_by_cmd[pc["name"]] = {(s["row"], s["col"]): s for s in pc.get("slots") or []}
    for item in c["items"]:
        raw_slots = item.get("slots") or []
        prev_slots = prev_by_cmd.get(item["name"], {})
        slots: list[dict] = []
        for s in raw_slots:
            sc = dict(s)
            old = prev_slots.get((sc["row"], sc["col"]))
            if old and not sc.get("siege") and sc.get("delta") is None:
                if old.get("id") == sc.get("id") and (old.get("rank") or 0) == (sc.get("rank") or 0):
                    diff = (sc.get("count") or 0) - (old.get("count") or 0)
                    if diff > 0:
                        sc["delta"], sc["delta_kind"] = f"+{diff}", "up"
                        sc.setdefault("replaces", f"було {old.get('count')}")
                    elif diff < 0:
                        sc["delta"], sc["delta_kind"] = f"{diff}", "bad"
                        sc.setdefault("replaces", f"було {old.get('count')}")
                else:
                    sc["delta"], sc["delta_kind"] = "Заміна", "swap"
                    old_name = troops.get(old.get("id", ""), {}).get("name") or old.get("name") or "?"
                    sc.setdefault("replaces", f"замість {old_name} ×{old.get('count')}")
            slots.append(sc)
        slot_map = {(s["row"], s["col"]): s for s in slots}
        power = item.get("power")
        if power is None:
            power = sum(
                (s.get("stack_power") if s.get("stack_power") is not None else (s.get("count") or 0) * (troops[s["id"]].get("power") or 0))
                for s in slots if not s.get("siege")
            )
        st_kind = item.get("status") or ("bad" if not slots else "ok")
        st_lbl = item.get("status_label") or CMD_STATUS.get(st_kind, st_kind)
        block = [
            '<div class="cmd">',
            f'<div class="cmd-hdr"><span class="cmd-name">{escape(item["name"])}</span>'
            f'<div class="cmd-stats"><span>Power <b>{fmt_num(power)}</b></span><span>Слоти <b>{len(slots)}/8</b></span>'
            f'<span class="st-badge {st_kind}">{escape(st_lbl)}</span></div></div>',
        ]
        if slots:
            block.append('<div>')
            block.append(render_row("I", slot_map, "cmd-unit", troops))
            block.append(render_row("II", slot_map, "cmd-unit", troops))
            block.append("</div>")
        if findings := item.get("findings"):
            f_html = "".join(f'<div class="find">{fmt(f)}</div>' for f in findings)
            block.append(f'<div class="findings">{f_html}</div>')
        if actions := item.get("actions"):
            a_rows = []
            for act in actions:
                if act.get("remove") and act.get("add"):
                    suffix = f' <span class="meta">({escape(act["note"])})</span>' if act.get("note") else ""
                    title_html = f'{mini_troop(act["remove"], troops)}{SWAP_ARROW_SVG}{mini_troop(act["add"], troops)}{suffix}'
                else:
                    icons = ""
                    if act.get("from_id") and (p := icon_path(act["from_id"])):
                        icons += f'<img class="mini-ico" src="{p.as_posix()}" alt="">{SWAP_ARROW_SVG}'
                    if act.get("to_id") and (p := icon_path(act["to_id"])):
                        icons += f'<img class="mini-ico" src="{p.as_posix()}" alt="">'
                    title_html = f'{icons}<span>{fmt(act["title"])}</span>'
                dk = act.get("delta_kind") or ""
                delta = f'<span class="act-delta {dk}">{escape(act["delta"])}</span>' if act.get("delta") else ""
                a_rows.append(
                    f'<div class="act"><div class="act-top"><div class="act-title">{title_html}</div>{delta}</div>'
                    f'<div class="why">{fmt(act["why"])}</div></div>'
                )
            block.append(f'<div class="list" style="margin-top:6px">{"".join(a_rows)}</div>')
        block.append("</div>")
        parts.append("".join(block))
    return "".join(parts)


def render_stronghold(sh: dict, troops: dict[str, dict]) -> str:
    sup = f" · Supplies: <b>{fmt_num(sh['supplies'])}</b>" if sh.get("supplies") is not None else ""
    upd = f" · оновлено зі скріна {hhmm(sh['updated_at'])}" if sh.get("updated_at") else ""
    parts = [f'<div class="meta" style="margin-bottom:8px">Фракція: <b>{escape(sh["faction"])}</b>{sup}{upd}</div>']
    if sh.get("note"):
        parts.append(f'<div class="meta" style="margin-bottom:8px">{fmt(sh["note"])}</div>')
    for st in sh["steps"]:
        status = st.get("status") or "do"
        lbl = st.get("label") or STATUS_KINDS[status]
        ico = ""
        if st.get("troop_id") and (p := icon_path(st["troop_id"])):
            ico = f'<img class="mini-ico" style="width:20px;height:20px;border-radius:3px" src="{p.as_posix()}" alt="">'
        cost = ""
        if st.get("cost"):
            cn = f'<small>{escape(st["cost_note"])}</small>' if st.get("cost_note") else ""
            cost = f'<div class="sh-cost">{escape(st["cost"])}{cn}</div>'
        parts.append(
            f'<div class="sh-step {status}"><div class="sh-do"><span class="st-tag">{escape(lbl)}</span>{ico}<span>{fmt(st["text"])}</span></div>'
            f'{cost}<div class="why">{fmt(st["why"])}</div></div>'
        )
    return "".join(parts)


def render_header(doc: dict) -> str:
    army = json.loads(ARMY_JSON.read_text(encoding="utf-8")) if ARMY_JSON.is_file() else {}
    title = doc.get("title") or "Conquerors of Wraeclast"
    stamp = hhmm(army.get("updated_at") or doc.get("generated_at"))
    ap = army.get("active_power")
    rp = sum(x.get("stack_power") or 0 for x in army.get("reserve", []))
    stats = []
    if ap is not None:
        stats.append(f"<span>Армія<b>{fmt_num(ap)}</b></span>")
    if army.get("reserve"):
        stats.append(f"<span>Резерв<b>{fmt_num(rp)}</b></span>")
    sup = doc.get("supplies")
    if sup is None and isinstance(doc.get("stronghold"), dict):
        sup = doc["stronghold"].get("supplies")
    if sup is None:
        sup = army.get("supplies")
    if sup is not None:
        stats.append(f'<span>Supplies<b class="brass">{fmt_num(sup)}</b></span>')
    else:
        stats.append('<span>Supplies<b class="brass">—</b></span>')
    stats_html = f'<div class="stats">{"".join(stats)}</div>' if stats else ""
    return f'<div class="hdr"><div><span class="title">{escape(title)}</span><span class="stamp">{stamp}</span></div>{stats_html}</div>'


def render(doc: dict, troops: dict[str, dict]) -> str:
    head = TEMPLATE.read_text(encoding="utf-8").split("<body>", 1)[0]
    prev_army = json.loads(ARMY_JSON.read_text(encoding="utf-8")) if ARMY_JSON.is_file() else {}
    active = [(k, title) for k, title in TABS if doc.get(k) is not None]
    default_tab = doc.get("default_tab")
    if not default_tab and doc.get("mode") in dict(active):
        default_tab = doc["mode"]
    opened = next((n for n, (k, _) in enumerate(active, 1) if k == default_tab), 1)

    radios = "".join(
        f'<input type="radio" name="t" id="t{n}"{" checked" if n == opened else ""}>'
        for n in range(1, len(active) + 1)
    )
    labels = []
    panes = []
    for n, (key, title) in enumerate(active, 1):
        if key == "battle":
            b = doc["battle"]
            cnt = "Облога" if b.get("siege") else "2×4"
            panes.append(f'<div class="pane" id="p{n}">{render_battle(b, troops)}</div>')
        elif key == "commanders":
            c = doc["commanders"]
            cnt = str(len(c["items"]))
            panes.append(f'<div class="pane" id="p{n}">{render_commanders(c, troops, prev_army)}</div>')
        else:
            sh = doc["stronghold"]
            cnt = str(len(sh["steps"]))
            panes.append(f'<div class="pane" id="p{n}">{render_stronghold(sh, troops)}</div>')
        labels.append(f'<label for="t{n}">{title}<span>{cnt}</span></label>')

    return (
        f'{head}<body><div class="card">{render_header(doc)}{radios}'
        f'<div class="tabs">{"".join(labels)}</div>'
        f'<div class="panes">{"".join(panes)}</div></div></body></html>'
    )


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else CONQUERORS_JSON
    try:
        doc = json.loads(src.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"{src.name}: {exc}")
        sys.exit(1)
    troops = load_troops()
    errs = validate(doc, troops)
    if errs:
        print("\n".join(errs))
        sys.exit(1)
    html = render(doc, troops)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    stack = ".panes{display:grid}.pane{display:block!important;grid-area:1/1;visibility:hidden}</style>"
    MEASURE.write_text(html.replace("</style>", stack, 1), encoding="utf-8")
    print(OUT)
    print(MEASURE)


if __name__ == "__main__":
    main()
