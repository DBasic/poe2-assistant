"""Render user/character/advice.json (written by the `advice` skill) into user/character/cards/advice.html.

The look comes from advice_template.html next to this script: everything up to <body> (font link + <style>) is copied as is,
so edit the design there. The template's own body is only a sample. The meta line (level, act, snapshot/stash
freshness) comes from poe2_status.parse_state() and stash.json, never from advice.json.

Usage (relative to the advice skill directory):
  py scripts/render_advice.py   # line 1: advice.html; line 2: a temp copy with all tabs stacked, whose
                                   #   html_preview contentHeight = tallest tab; exit 1 + one line per schema error
  py scripts/render_advice.py --diff   # nothing rendered: steps of the last committed card whose names
                                   #   appear in no step of the same tab now (a check for lost steps)

advice.json schema:
  {"generated_at": ISO, "trigger": "snapshot|stash|manual", "note"?: str,
   "only"?: ["atlas"]   the user asked for these tabs alone: write just them. The render copies every other tab from the
                        last committed card, marks it with its own date and opens the first of these tabs
   "gems":     {"note"?: str, "sections": [Section]},
   "loadout":  {"note"?: str, "resists"?: Resists, "sections": [Section]},
   "passives": {"note"?: str, "sections": [Section]},
   "atlas"?:   {"note"?: str, "sections": [Section]}}
  Section = {"title": str, "note"?: str, "steps": [Step]}
  Step    = {"status"?: "do|wait|no", "label"?: str, "text": str, "why"?: str,
             "gain"?: str, "gain_note"?: str, "odds"?: [{"label": str, "pct": number}],
             "tags"?: ["plan" | "popular N/M" | "find"], "pick"?: true}
            or {"use": id, ...}: a draft step of advice_facts.py (raw/advice-draft.json). Fields given here replace the
            draft's, "why_add" is appended to its why. The render writes the full step into advice.json, and refuses
            drafts made from another snapshot or stash.
            tags say where the choice comes from, required on every do/wait step of Loadout, Passive Skills and Gems (but
            «Рівні гемів»); pick = the agent's own choice, one per tab.
            status wait → label «Чекає», no → «Не робити» unless "label" is given ("" hides the label).
  Resists = {"title": str, "note"?: str, "rows": [{"name": "Fire|Cold|Lightning|Chaos", "now": int, "next": int}]}
            bar length = next / 75 (cap).
  Names in any text field: [gem:Perforate] [cur:Exalted Orb] [rare:Victory Trail] [uniq:Bristleboar] [node:Life] [icon:boss].
  Everything else is plain text (HTML is escaped).
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from datetime import datetime
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "AGENTS.md").exists())
sys.path.insert(0, str(ROOT / "scripts"))  # poe2_status
sys.path.insert(0, str(HERE))  # advice_facts
ADVICE = ROOT / "user" / "character" / "advice.json"
TEMPLATE = HERE.parent / "advice_template.html"
OUT = ROOT / "user" / "character" / "cards" / "advice.html"
STASH = ROOT / "user" / "character" / "stash.json"
ICONS = HERE.parent / "icons"
MEASURE = Path(tempfile.gettempdir()) / "advice_measure.html"
TABS = (("gems", "Gems"), ("loadout", "Loadout"), ("passives", "Passive Skills"), ("atlas", "Atlas"))
REQUIRED_TABS = ("gems", "loadout", "passives")
LEVELS = "Рівні гемів"  # raising a gem already in use is not a choice between sources
TRIGGERS = ("snapshot", "stash", "manual")
STATUS = {"do": "", "wait": "Чекає", "no": "Не робити"}
TAG_RE = re.compile(r"plan|popular \d+/\d+|find")
KINDS = ("gem", "cur", "rare", "uniq", "node", "icon")
NAME_RE = re.compile(r"\[(\w+):([^\]]+)\]")
RES_COLOR = {"Fire": "#b86152", "Cold": "#6994b8", "Lightning": "#c4b362", "Chaos": "#9e6aa8"}
RES_CAP = 75


def texts(a: dict):
    """Yield (path, text) for every free-text field that may carry [kind:Name] marks."""
    yield "note", a.get("note")
    for key, _ in TABS:
        tab = a.get(key) or {}
        yield f"{key}.note", tab.get("note")
        res = tab.get("resists") or {}
        yield f"{key}.resists.title", res.get("title")
        yield f"{key}.resists.note", res.get("note")
        for i, s in enumerate(tab.get("sections") or []):
            yield f"{key}.sections[{i}].title", s.get("title")
            yield f"{key}.sections[{i}].note", s.get("note")
            for j, st in enumerate(s.get("steps") or []):
                for f in ("text", "why", "label"):
                    yield f"{key}.sections[{i}].steps[{j}].{f}", st.get(f)


def fill_drafts(a: dict) -> list[str]:
    """Replace every {"use": id} step by the full draft step and save advice.json; returns errors, then nothing is saved."""
    slots = [(s["steps"], i) for key, _ in TABS for s in (a.get(key) or {}).get("sections") or []
             for i, st in enumerate(s.get("steps") or []) if "use" in st]
    if not slots:
        return []
    from advice_facts import DRAFT, draft_inputs

    draft = json.loads(DRAFT.read_text(encoding="utf-8")) if DRAFT.is_file() else {}
    if draft.get("inputs") != draft_inputs():
        return ["drafts are missing or made from another snapshot/stash: rerun advice_facts.py"]
    if bad := [steps[i]["use"] for steps, i in slots if steps[i]["use"] not in draft["steps"]]:
        return [f"no draft step: {b}" for b in bad]
    for steps, i in slots:
        own = steps[i]
        full = {**draft["steps"][own["use"]], **{k: v for k, v in own.items() if k not in ("use", "why_add")}}
        if own.get("why_add"):
            full["why"] = f"{full.get('why', '')} {own['why_add']}".strip()
        steps[i] = full
    ADVICE.write_text(json.dumps(a, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return []


def committed() -> dict:
    """The last committed card; {} before the first one."""
    return json.loads(subprocess.run(["git", "show", "HEAD:character/advice.json"], cwd=ROOT / "user", capture_output=True).stdout or "{}")


def keep_tabs(a: dict) -> None:
    """Partial card ("only"): add the tabs it lacks from the last committed card, with the date they were written, and save."""
    missing = [k for k, _ in TABS if a.get("only") and k not in a and k not in a["only"]]
    if not missing:
        return
    old = committed()
    for k in missing:
        if old.get(k):
            a[k] = {"generated_at": old["generated_at"], **old[k]}
    ADVICE.write_text(json.dumps(a, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def validate(a: dict) -> list[str]:
    errs: list[str] = []
    if bad := set(a.get("only") or []) - {k for k, _ in TABS}:
        errs.append(f"only: unknown tabs {sorted(bad)}")
    errs += [f"{k}: listed in only, but missing" for k in a.get("only") or [] if k not in a]
    if a.get("trigger") not in TRIGGERS:
        errs.append(f"trigger must be one of {TRIGGERS}")
    if not isinstance(a.get("generated_at"), str):
        errs.append("generated_at: missing string")
    for key, _ in TABS:
        tab = a.get(key)
        if tab is None and key not in REQUIRED_TABS:
            continue
        if not isinstance(tab, dict) or not isinstance(tab.get("sections"), list):
            errs.append(f"{key}: object with a 'sections' list required")
            continue
        if sum(bool(st.get("pick")) for s in tab["sections"] for st in s.get("steps") or []) > 1:
            errs.append(f"{key}: more than one pick")
        for i, s in enumerate(tab["sections"]):
            p = f"{key}.sections[{i}]"
            if not s.get("title"):
                errs.append(f"{p}.title missing")
            for j, st in enumerate(s.get("steps") or []):
                q = f"{p}.steps[{j}]"
                if not st.get("text"):
                    errs.append(f"{q}.text missing")
                if st.get("status", "do") not in STATUS:
                    errs.append(f"{q}.status must be one of {list(STATUS)}")
                if bad := [t for t in st.get("tags") or [] if not TAG_RE.fullmatch(t)]:
                    errs.append(f"{q}.tags: unknown {bad}, use plan, popular N/M, find")
                if (key in REQUIRED_TABS and "generated_at" not in tab and s.get("title") != LEVELS and st.get("status") != "no"
                        and not st.get("tags")):  # generated_at = a tab carried over from an older card
                    errs.append(f"{q}.tags missing: say where the choice comes from, plan, popular N/M or find")
                if {"plan", "find"} <= set(st.get("tags") or []):
                    errs.append(f"{q}.tags: find means not in the plan")
                if sum(o.get("pct", 0) for o in st.get("odds") or []) > 100.5:
                    errs.append(f"{q}.odds sum over 100%")
        for k, r in enumerate((tab.get("resists") or {}).get("rows") or []):
            if r.get("name") not in RES_COLOR or not all(isinstance(r.get(x), int) for x in ("now", "next")):
                errs.append(f"{key}.resists.rows[{k}]: name in {list(RES_COLOR)}, int now/next required")
    for path, t in texts(a):
        for kind, name in NAME_RE.findall(t or ""):
            if kind not in KINDS:
                errs.append(f"{path}: unknown name kind [{kind}:…], use one of {KINDS}")
            elif kind == "icon" and not (ICONS / f"{name}.webp").is_file():
                errs.append(f"{path}: missing icon {ICONS / (name + '.webp')}")
    return errs


def fmt(text: str | None) -> str:
    """Escape plain text, then turn [kind:Name] marks into coloured names or inline icons."""
    def repl(m: re.Match[str]) -> str:
        if m[1] == "icon":
            src = (ICONS / f"{m[2]}.webp").as_posix()
            return f'<img class="ico" src="{src}" alt="">'
        return f'<span class="n {m[1]}">{m[2]}</span>'

    return NAME_RE.sub(repl, escape(text or ""))


def hhmm(iso: str | None) -> str:
    return datetime.fromisoformat(iso).strftime("%d.%m %H:%M") if iso else "?"


def header(a: dict) -> str:
    from poe2_status import parse_state

    st = parse_state()
    stage = f"Act {st['act']}" if st["act"] else "ендгейм" if st["endgame"] else "Act ?"
    note = f'<div class="hdr-note">{fmt(a["note"])}</div>' if a.get("note") else ""
    return f'<div class="hdr"><div class="title">{escape(st["name"])}<span>рівень {st["level"]} · {stage}</span></div>{note}</div>'


def footer(a: dict) -> str:
    from poe2_status import parse_state

    st = parse_state()
    stash = json.loads(STASH.read_text(encoding="utf-8"))
    parts = [
        f"snapshot {hhmm(st['fetched_raw'])}",
        f"стеш {hhmm(stash.get('stash', {}).get('updated_at'))}",
        f"порада {hhmm(a['generated_at'])} ({a['trigger']})",
    ]
    return f'<div class="ftr">{escape(" · ".join(parts))}</div>'


def step(st: dict) -> str:
    status = st.get("status", "do")
    label = st["label"] if "label" in st else STATUS[status]
    cls = f"step {status}" if status != "do" else "step"
    if st.get("pick"):
        cls += " pick"
    tags = (["★ my pick"] if st.get("pick") else []) + (st.get("tags") or [])
    tags = "".join(f'<span class="tag {"my" if t[0] == "★" else t.split()[0]}">{escape(t)}</span>' for t in tags)
    tags = f'<div class="tags">{tags}</div>' if tags else ""
    lab = f'<span class="st">{escape(label)}</span>' if label else ""
    gain = ""
    if st.get("gain"):
        small = f'<small>{fmt(st.get("gain_note"))}</small>' if st.get("gain_note") else ""
        gain = f'<div class="gain">{fmt(st["gain"])}{small}</div>'
    why = f'<div class="why">{fmt(st.get("why"))}</div>' if st.get("why") else ""
    odds = ""
    if st.get("odds"):
        odds = '<div class="odds">' + "".join(
            f'<span>{fmt(o["label"])}</span><i style="width:{min(100, o["pct"]):g}%"></i><b>{o["pct"]:g}%</b>'
            for o in st["odds"]
        ) + "</div>"
    return f'<div class="{cls}"><div class="do">{tags}{lab}{fmt(st["text"])}</div>{gain}{why}{odds}</div>'


def resists(r: dict) -> str:
    rows = "".join(
        f'<span class="res-name">{x["name"]}</span><span class="bar"><i style="width:{max(0, min(100, x["next"] * 100 / RES_CAP)):.0f}%;'
        f'background:{RES_COLOR[x["name"]]}"></i><s></s></span><b>{x["now"]} → {x["next"]}</b>'
        for x in r.get("rows") or []
    )
    note = f'<div class="res-note">{fmt(r.get("note"))}</div>' if r.get("note") else ""
    return f'<h2>{fmt(r.get("title"))}</h2><div class="res-box"><div class="res">{rows}</div>{note}</div>'


def pane(n: int, tab: dict) -> str:
    body = [f'<div class="tab-age">Вкладка від {hhmm(tab["generated_at"])}, відтоді не оновлювалась</div>'] if tab.get("generated_at") else []
    if tab.get("note"):
        body.append(f'<div class="note-strip">{fmt(tab["note"])}</div>')
    if tab.get("resists"):
        body.append(resists(tab["resists"]))
    for s in tab["sections"]:
        body.append(f'<h2>{fmt(s["title"])}</h2>')
        if s.get("note"):
            body.append(f'<div class="sec-note">{fmt(s["note"])}</div>')
        body += [step(st) for st in s.get("steps") or []]
    if not tab["sections"]:
        body.append('<div class="sec-note" style="margin-top:12px">Зараз нічого.</div>')
    return f'<div class="pane" id="p{n}">{"".join(body)}</div>'


def render(a: dict) -> str:
    head = TEMPLATE.read_text(encoding="utf-8").split("<body>", 1)[0]
    active = [(k, title) for k, title in TABS if k in REQUIRED_TABS or a.get(k) is not None]
    opened = next((n for n, (k, _) in enumerate(active, 1) if k in (a.get("only") or [])), 1)
    radios = "".join(
        f'<input type="radio" name="t" id="t{n}"{" checked" if n == opened else ""}>' for n in range(1, len(active) + 1)
    )
    labels = "".join(
        f'<label for="t{n}">{title}<span>{sum(len(s.get("steps") or []) for s in a[key]["sections"])}</span></label>'
        for n, (key, title) in enumerate(active, 1)
    )
    panes = "".join(pane(n, a[key]) for n, (key, _) in enumerate(active, 1))
    return (
        f'{head}<body><div class="card">{header(a)}{radios}<div class="tabs">{labels}</div>'
        f'<div class="panes">{panes}</div>{footer(a)}</div></body></html>'
    )


def lost_steps(new: dict) -> list[str]:
    """Steps of the committed advice.json whose [kind:Name] set is not covered by one step of the same tab in `new`."""
    old = committed()

    def steps(a: dict, key: str) -> list[tuple[str, str, set]]:
        return [(s["title"], st["text"], {n for _, n in NAME_RE.findall(s["title"] + st["text"])})
                for s in (a.get(key) or {}).get("sections") or [] for st in s.get("steps") or []]

    return [f"{key} / {title}: {text}" for key, _ in TABS for title, text, names in steps(old, key)
            if not any(names <= have for _, _, have in steps(new, key))]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        advice = json.loads(ADVICE.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"advice.json: {exc}")
        sys.exit(1)
    errs = fill_drafts(advice)
    if not errs:
        keep_tabs(advice)
        errs = validate(advice)
    if errs:
        print("\n".join(errs))
        sys.exit(1)
    if "--diff" in sys.argv:
        print("\n".join(lost_steps(advice)) or "no lost steps")
        return
    html = render(advice)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    # measuring copy: all tabs stacked in one grid cell, so its height = the tallest tab (html_render frame height)
    stack = ".panes{display:grid}.pane{display:block!important;grid-area:1/1;visibility:hidden}</style>"
    MEASURE.write_text(html.replace("</style>", stack, 1), encoding="utf-8")
    print(OUT)
    print(MEASURE)


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError as e:  # a new player: say which file is not there yet instead of a traceback
        sys.exit(f"ERROR: {e}. What is not filled in yet: py scripts/check_setup.py")
