"""Passive tree check: what the character took (Client.txt) vs the guide planner order.

Node string IDs (as in Client.txt and Mobalytics .build files) -> skill number via poe2brain passive_nodes
(1.0), then PoB2 TreeData/0_5/tree.json (the 1.0 tree.lua has no real string IDs). Names/stats come from TreeData/1_0/tree.lua, using the class
option for switchable nodes (Duelist and Mercenary share start nodes; Client.txt logs the Mercenary name).

Usage:
  py scripts/passives.py            # planner file picked from the current stage (act, or endgame plan)
  py scripts/passives.py --act 2    # force a planner act (1, 2, 3, 4, 5 or 6)
  py scripts/passives.py --plan maps   # force the stage whose planner name (build.json) holds this text
  py scripts/passives.py --path "Devastation" "Singular Purpose"   # every main-tree node with that name:
                                                                   # stats, points to reach it, guide-planner flag
"""

from __future__ import annotations

import heapq
import json
import os
import re
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

import build_info
from config import CLIENT_LOG, progress

ROOT = Path(__file__).resolve().parent.parent
# Tree data of the PoB copy that `poe2 bootstrap pob2` downloads (setup.ps1); the variables are poe2brain's own.
POB_CACHE = Path(os.environ.get("POE2BRAIN_CACHE_DIR") or Path.home() / ".cache" / "poe2brain")
POB_TREE = Path(os.environ.get("POE2BRAIN_POB2_DIR") or POB_CACHE / "pob2" / "PathOfBuilding-PoE2") / "src" / "TreeData"
SNAPSHOT = ROOT / "user" / "character" / "snapshot.json"
# Greatsword blade in 1.0 tree.lua has a stray collinear edge jumping over 3 intermediate Two Handed Damage nodes.
SKIP_EDGES = {(37084, 58815), (58815, 37084)}


def lua_block(text: str, start: int) -> str:
    """Return the {...} block that opens at or after `start`."""
    i = text.index("{", start)
    depth = 0
    for j in range(i, len(text)):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return text[i : j + 1]
    raise ValueError("unbalanced lua block")


def node_info(lua: str, skill: int, cls: str) -> tuple[str, list[str]]:
    m = re.search(rf"\n\t\t\[{skill}\]=\{{", lua)
    if not m:
        return "?", []
    block = lua_block(lua, m.start())
    opt = re.search(rf"\b{cls}=\{{", block)
    if opt:
        block = lua_block(block, opt.start())
    name = re.search(r'\bname="([^"]*)"', block)
    stats_m = re.search(r"\bstats=\{", block)
    stats = re.findall(r'="([^"]*)"', lua_block(block, stats_m.start())) if stats_m else []
    return (name.group(1) if name else "?"), stats


def build_graph(lua: str, cls: str) -> tuple[dict[int, set[int]], dict[int, str], set[int], set[int]]:
    """Main-tree adjacency, node names as `cls` sees them, `cls`'s start node(s) (they count as taken)
    and notables (ascendancy, other class starts and images skipped)."""
    graph: dict[int, set[int]] = {}
    names: dict[int, str] = {}
    starts: set[int] = set()
    notables: set[int] = set()
    edges = []
    for m in re.finditer(r"\n\t\t\[(\d+)\]=\{", lua):
        block = lua_block(lua, m.start())
        own_start = re.search(r"\bclassesStart=\{[^}]*\"" + re.escape(cls) + '"', block)
        if "ascendancyName=" in block or ("classesStart=" in block and not own_start) or "isOnlyImage=true" in block:
            continue
        skill = int(m.group(1))
        if own_start:
            starts.add(skill)
        graph[skill] = set()
        opt = re.search(rf"\b{cls}=\{{", block)
        name = re.search(r'\bname="([^"]*)"', lua_block(block, opt.start()) if opt else block)
        names[skill] = name.group(1) if name else "?"
        if "isNotable=true" in block:
            notables.add(skill)
        conn = re.search(r"\bconnections=\{", block)
        if conn:
            edges += [(skill, int(o)) for o in re.findall(r"\bid=(\d+)", lua_block(block, conn.start()))]
    for a, b in edges:
        if a in graph and b in graph and (a, b) not in SKIP_EDGES:
            graph[a].add(b)
            graph[b].add(a)
    return graph, names, starts, notables


def leads_to(graph: dict[int, set[int]], taken: set[int], plan: set[int]) -> dict[int, list[int]]:
    """For each plan node reachable from `taken` through plan nodes only: the plan nodes reached through it."""
    parent: dict[int, int | None] = {s: None for s in taken if s in graph}
    queue = list(parent)
    for node in queue:
        for nxt in graph[node]:
            if nxt in plan and nxt not in parent:
                parent[nxt] = node
                queue.append(nxt)
    beyond: dict[int, list[int]] = {n: [] for n in parent}
    for node in parent:
        up = parent[node]
        while up is not None and up not in taken:
            beyond[up].append(node)
            up = parent[up]
    return beyond


def shortest_paths(graph: dict[int, set[int]], taken: set[int], guide: set[int]) -> dict[int, int | None]:
    """Predecessor map. A guide node is reached through guide nodes only when possible (the player follows the in-game
    planner, even if a detour outside it is shorter); every other node by the fewest points."""
    allowed = guide | taken
    inside = _fewest({n: graph[n] & allowed for n in graph if n in allowed}, taken, guide)
    return {**_fewest(graph, taken, guide), **inside}


def _fewest(graph: dict[int, set[int]], taken: set[int], guide: set[int]) -> dict[int, int | None]:
    """Fewest unallocated nodes from the taken nodes to every node; ties go to the path
    with the most guide-planner nodes. Returns the predecessor map."""
    prev: dict[int, int | None] = {s: None for s in taken if s in graph}
    best = {s: (0, 0) for s in prev}
    heap = [(0, 0, s) for s in prev]
    while heap:
        points, off_guide, node = heapq.heappop(heap)
        if (points, off_guide) > best[node]:
            continue
        for nxt in graph[node]:
            cost = (points + 1, off_guide + (nxt not in guide))
            if nxt not in best or cost < best[nxt]:
                best[nxt], prev[nxt] = cost, node
                heapq.heappush(heap, (*cost, nxt))
    return prev


def path_to(prev: dict[int, int | None], taken: set[int], node: int) -> list[int]:
    path = []
    while node is not None and node not in taken:
        path.append(node)
        node = prev[node]
    return path[::-1]


def string_ids() -> dict[str, int]:
    """String ID -> skill number: 0.5 PoB2 tree, overridden by the 1.0 tree of poe2brain (it knows the Duelist nodes)."""
    ids = {
        n["stringId"]: int(k)
        for k, n in json.loads((POB_TREE / "0_5" / "tree.json").read_text(encoding="utf-8"))["nodes"].items()
        if isinstance(n, dict) and "stringId" in n
    }
    db = ROOT / "soft" / "poe2brain" / "data" / "poe2.sqlite"
    if db.exists():
        con = sqlite3.connect(db)
        ids.update((s, int(n)) for s, n in con.execute("select string_id, node_id from passive_nodes where string_id is not null"))
        con.close()
    return ids


def refunded_from_log(log: str, char: str, ids: dict[str, int], fetched_at: str) -> set[int]:
    """Nodes refunded after the snapshot and not taken again: it still lists them. An earlier refund says nothing:
    the log can miss the allocation that followed it, the snapshot does not."""
    since = datetime.fromisoformat(fetched_at).astimezone().strftime("%Y/%m/%d %H:%M:%S")
    gone = {s for t, s in re.findall(r"^(\S+ \S+) .*Successfully unallocated passive skill id: ([^,]+),", log, re.M) if t > since}
    return {ids[s] for s in gone - set(taken_from_log(log, char)) if s in ids}


def base_class(lua: str, cls: str) -> str:
    """The snapshot holds the ascendancy, tree options use the base class. `lua` = the whole tree.lua."""
    seen: list[str] = []
    for kind, name in re.findall(r'\b(internalId="[^"]+"|integerId=\d+),\s*name="([^"]+)"', lua_block(lua, lua.index("\n\tclasses={"))):
        if kind.startswith("integerId"):  # a class closes the list of its ascendancies
            if cls in seen or cls == name:
                return name
            seen = []
        else:
            seen.append(name)
    raise ValueError(f"class or ascendancy '{cls}' is not in tree.lua")


def taken_from_log(log: str, char: str) -> list[str]:
    """Node string IDs the character holds now (Client.txt allocate/unallocate replay)."""
    first = re.search(rf"^(\S+ \S+) .*: {re.escape(char)} \(", log, re.M)
    taken: list[str] = []
    if first:
        for line in log[first.start() :].splitlines():
            m = re.search(r"Successfully (un)?allocated passive skill id: ([^,]+),", line)
            if m and m.group(1):
                if m.group(2) in taken:
                    taken.remove(m.group(2))
            elif m and m.group(2) not in taken:  # the log repeats an allocation without a refund in between
                taken.append(m.group(2))
    return taken


def main() -> None:
    snap = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    char, cls = snap["character"]["name"], snap["character"]["class"]
    id_to_skill = string_ids()
    lua = (POB_TREE / "1_0" / "tree.lua").read_text(encoding="utf-8")
    cls = base_class(lua, cls)
    lua = lua_block(lua, lua.index("\n\tnodes={"))  # the groups table reuses the same [id] keys

    overrides: dict[str, str] = snap.get("passive_overrides") or {}
    stat_labels = {"str": "STR (+5 Strength)", "dex": "DEX (+5 Dexterity)", "int": "INT (+5 Intelligence)"}

    def describe(sid: str, is_taken: bool = False) -> str:
        skill = id_to_skill.get(sid)
        if skill is None:
            return f"{sid} (unknown id)"
        name, stats = node_info(lua, skill, cls)
        if name == "Attribute":
            if is_taken:
                chosen = overrides.get(str(skill))
                if chosen:
                    return f"Attribute [{stat_labels.get(chosen, chosen)}] (id {skill})"
                return f"Attribute [? — not in snapshot yet] (id {skill})"
            return "Attribute — +5 to any Attribute (your choice)"
        return f"{name} — {'; '.join(stats)}" if stats else name

    log = CLIENT_LOG.read_text(encoding="utf-8", errors="replace")
    taken = taken_from_log(log, char)
    levels = re.findall(rf": {re.escape(char)} \([\w ]+\) is now level (\d+)", log)
    level = int(levels[-1]) if levels else snap["character"]["level"]

    act, endgame = None, False
    explicit_act = "--act" in sys.argv
    if explicit_act:
        act = int(sys.argv[sys.argv.index("--act") + 1])
    else:
        from update_snapshot import current_stage

        stage = current_stage(log)
        endgame = stage == "endgame"
        act = stage if isinstance(stage, int) else 6 if endgame else 1
    plan_arg = sys.argv[sys.argv.index("--plan") + 1].lower() if "--plan" in sys.argv else None
    if plan_arg:
        stage = next((s for s in build_info.stages() if plan_arg in s.get("planner", "").lower()), None)
        if not stage:
            sys.exit(f"--plan {plan_arg}: no such planner in build.json")
    else:
        stage = build_info.stage(snap, act, endgame)
    planner = build_info.plan(stage)
    guide = list(dict.fromkeys(p["id"] for p in planner.passives))

    attrs = snap.get("stats", {}).get("attributes", {})
    fetched = snap.get("fetched_at", "?")
    ov_counts = {k: sum(1 for v in overrides.values() if v == k) for k in ("str", "dex", "int")}
    print(f"{char} ({cls}) level {level}: {len(taken)} passives taken (log), planner: {planner.name}")
    print(
        f"Attributes (snapshot {fetched}): STR {attrs.get('str', '?')} / DEX {attrs.get('dex', '?')} / INT {attrs.get('int', '?')} "
        f"| Attribute nodes: {ov_counts['str']} STR / {ov_counts['dex']} DEX / {ov_counts['int']} INT"
    )
    print("Taken:")
    for sid in taken:
        print(f"  {'ok ' if sid in guide else 'OFF'} {describe(sid, is_taken=True)}")
    graph, names, starts, notables = build_graph(lua, cls)
    snap_main = set((snap.get("passive_ids") or {}).get("main") or [])
    taken_skills = {id_to_skill[s] for s in taken if s in id_to_skill} | (snap_main - refunded_from_log(log, char, id_to_skill, snap["fetched_at"])) | starts
    # Travel check spans this act's and the next act's plans in campaign; in endgame, only the active plan.
    plan_ids = set(guide)
    if not plan_arg and stage.get("acts"):
        plan_ids |= {p["id"] for p in build_info.plan(build_info.next_campaign_stage(stage)).passives}
    beyond = leads_to(graph, taken_skills, {id_to_skill[i] for i in plan_ids if i in id_to_skill})

    def role(sid: str) -> str:
        skill = id_to_skill.get(sid)
        if skill not in beyond:
            return "not connected to the plan yet"
        ahead = beyond[skill]
        if not ahead:
            return "leaf: leads to no other guide node, judge it on its own stats"
        named = [names[s] for s in ahead if s in notables]
        return f"travel to {', '.join(dict.fromkeys(named)) if named else f'{len(ahead)} guide node(s)'}"

    skipped = {int(s) for s in re.findall(r"skip-passive:\s*(\d+)", progress())}
    todo = [sid for sid in guide if sid not in taken and id_to_skill.get(sid) not in taken_skills]  # the log may be shorter than the character
    shown = [sid for sid in todo if id_to_skill.get(sid) not in skipped]
    print(f"Next by guide ({len(todo)} left in this stage's plan; weigh each against current stats, it is not an order):")
    for sid in shown[:15]:
        print(f"  -> {describe(sid)} [{role(sid)}]")
    for sid in todo:
        if id_to_skill.get(sid) in skipped:
            print(f"  -- SKIPPED by user (progress.md): {describe(sid)} (id {id_to_skill[sid]}) [{role(sid)}]")

    if "--path" in sys.argv:
        skill_to_id = {v: k for k, v in id_to_skill.items()}
        guide_skills = {id_to_skill[pid] for pid in plan_ids if pid in id_to_skill}
        targets, in_path = [], False
        for arg in sys.argv[1:]:
            if arg.startswith("--"):
                in_path = arg == "--path"
            elif in_path:
                targets.append(arg)
        final = build_info.plan(build_info.final()).passives if endgame else []
        prev = shortest_paths(graph, taken_skills, guide_skills | {id_to_skill[p["id"]] for p in final if p["id"] in id_to_skill})

        def stats_of(skill: int) -> str:
            name, stats = node_info(lua, skill, cls)
            return f"{name} — {'; '.join(stats)}" if stats else name

        for target in targets:
            matches = [s for s, n in names.items() if n == target]
            if not matches:
                print(f"Path to {target}: not found (no such main-tree node)")
                continue
            matches.sort(key=lambda s: (s not in taken_skills, len(path_to(prev, taken_skills, s)) if s in prev else 999))
            print(f"Path to {target}: {len(matches)} main-tree node(s) with this name, nearest first; stats differ, quote the exact one")
            for skill in matches[:10]:
                flag = " [guide planner]" if skill in guide_skills else ""
                if skill in taken_skills:
                    print(f"  taken{flag}: {stats_of(skill)} (id {skill})")
                    continue
                if skill not in prev:
                    print(f"  unreachable{flag}: {stats_of(skill)} (id {skill})")
                    continue
                path = path_to(prev, taken_skills, skill)
                print(f"  {len(path)} pts{flag}: {stats_of(skill)} (id {skill})")
                if len(path) > 1:
                    print(f"     via: {' > '.join(node_info(lua, s, cls)[0] for s in path[:-1])}")
                # Where to start in game: the taken node the path leaves from and the nearest taken notable to it
                # (allocation order in the log says nothing about position on the tree).
                start = prev[path[0]]
                seen, queue, near = {start: 0}, [start], None
                for node in queue:
                    if node in notables:
                        near = node
                        break
                    for nxt in graph[node]:
                        if nxt in taken_skills and nxt not in seen:
                            seen[nxt] = seen[node] + 1
                            queue.append(nxt)
                where = f", {seen[near]} taken node(s) from your notable {names[near]}" if near is not None else ""
                print(f"     from: your taken {describe(skill_to_id[start], is_taken=True) if start in skill_to_id else names[start]}{where}")
            if len(matches) > 10:
                print(f"  ... {len(matches) - 10} more, farther away")


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError as e:  # a new player: say which file is not there yet instead of a traceback
        sys.exit(f"ERROR: {e}. What is not filled in yet: py scripts/check_setup.py")
