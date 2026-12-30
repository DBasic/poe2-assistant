"""The active build: user/builds/<build>/build.json, the only place that knows which build is played.

Fields (all optional, the scripts say what they miss):
  name, ascendancy
  core_skills   main damage skills, most important first: passives and mods are measured on them in PoB
  rules         what the agent must keep in mind for this build; printed at session start
  off_build     regular expressions (any case): a passive whose text matches is of no use to this build
  pob_config    PoB configuration for the what-if runs, e.g. {"enemyArmour": 0}
  pob_notes     what PoB does not model for this build
  stages        in order, the last one = the finished build. Each:
    planner       file in planner/, wildcards allowed
    acts          campaign acts it covers; a stage without `acts` is an endgame one
    doc           stage document with the «| Слот |» priority table
    goal          the author's document this stage leads to: source of the planned jewels
    needs_passive, min_level   an endgame stage starts when this node is taken / this level is reached
  guide         settings of extract_build.py (Mobalytics guide -> markdown)
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

from config import BUILD, CFG, USER

PLANNER = BUILD / "planner"


class Plan(NamedTuple):
    name: str
    passives: list[dict]
    skills: list[dict]


@lru_cache
def load(folder: Path = BUILD) -> dict:
    path = folder / "build.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def summary() -> list[str]:
    """Session-start lines: the user's experience, the active build and the next one, each with its rules."""
    out = [f"User: {CFG['experience']}"] if CFG.get("experience") else []
    for label, name in (("Build", CFG.get("active_build")), ("Next build", CFG.get("next_build"))):
        if not name:
            continue
        info = load(USER / "builds" / name)
        out.append(f"{label}: {info.get('name') or name} | core skills: {', '.join(info.get('core_skills') or []) or '?'}"
                   f" | files: user/builds/{name}/ | guide: {(info.get('guide') or {}).get('source_url') or 'none'}"
                   + "".join(f" | RULE: {r}" for r in info.get("rules") or []))
    return out


def stages() -> list[dict]:
    return load().get("stages") or []


def stage(snap: dict, act: object, endgame: bool) -> dict:
    """The stage played now. `act` counts only in the campaign."""
    campaign = [s for s in stages() if s.get("acts")]
    late = [s for s in stages() if not s.get("acts")]
    if not endgame and campaign:
        return next((s for s in campaign if int(act or 1) <= max(s["acts"])), campaign[-1])
    taken = (snap.get("passive_ids") or {}).get("main") or []
    level = int((snap.get("character") or {}).get("level") or 0)
    started = [s for s in late if s.get("needs_passive", None) in (None, *taken) and level >= s.get("min_level", 0)]
    return (started[-1:] or late[:1] or campaign[-1:] or [{}])[0]


def next_campaign_stage(now: dict) -> dict:
    """The campaign stage after `now`; {} when it is the last one."""
    later = stages()[stages().index(now) + 1:] if now in stages() else []
    return later[0] if later and later[0].get("acts") else {}


def final() -> dict:
    return (stages() or [{}])[-1]


def plan(st: dict) -> Plan:
    """The stage's in-game planner file; empty when the stage has none."""
    if not st.get("planner"):
        return Plan("no planner file", [], [])
    path = next(iter(sorted(PLANNER.glob(st["planner"]))), None)
    if not path:
        raise FileNotFoundError(f"build.json: no file {st['planner']} in {PLANNER}")
    data = json.loads(path.read_text(encoding="utf-8"))
    return Plan(path.name, data.get("passives") or [], data.get("skills") or [])


def goal_doc(st: dict) -> Path | None:
    return BUILD / st["goal"] if st.get("goal") else None


def stage_doc(st: dict) -> Path | None:
    return BUILD / st["doc"] if st.get("doc") else None
