"""Stronghold building graph: which buildings a goal needs and what they cost, for every faction.

Works on data/buildings.json, which holds only facts: a building's own cost and direct requirements,
where a troop is recruited, which troop it is trained from, and what it is paid with.
"""

from __future__ import annotations

FACTIONS = ("ezomyte", "maraketh", "karui")
JADE_SOURCE = "Jade Quarry I"  # troops paid in Jade need the building that generates it


def with_requirements(fac: dict, targets: list[str]) -> list[str]:
    """Targets plus everything they require, each once, in an order that can be built."""
    requires = {b["building"]: b["requires"] for b in fac["buildings"]}
    order: list[str] = []

    def visit(name: str, path: tuple[str, ...]) -> None:
        if name in path:
            raise ValueError(f"requirement cycle: {' -> '.join((*path, name))}")
        if name not in order:
            for need in requires[name]:
                visit(need, (*path, name))
            order.append(name)

    for target in targets:
        visit(target, ())
    return order


def troop_buildings(fac: dict, unlock: dict) -> list[str]:
    """Buildings needed to field a troop, including those of the troop it is trained from."""
    by_name = {u["troop"]: u for u in fac["troop_unlocks"]}
    targets: list[str] = []
    seen: set[str] = set()
    while unlock and unlock["troop"] not in seen:
        seen.add(unlock["troop"])
        targets.insert(0, unlock["recruited_in"])
        if unlock["currency"] == "Jade":
            targets.insert(0, JADE_SOURCE)
        unlock = by_name.get(unlock["trained_from"])
    return with_requirements(fac, targets)


def remaining(fac: dict, chain: list[str], built: list[str] = ()) -> tuple[list[str], int]:
    """What is left to build from a chain and its Supplies cost; a built one implies its requirements."""
    done = set(with_requirements(fac, list(built)))
    cost = {b["building"]: b["cost"] for b in fac["buildings"]}
    left = [name for name in chain if name not in done]
    return left, sum(cost[name] for name in left)


def validate(factions: dict[str, dict]) -> list[str]:
    errs = []
    for key in FACTIONS:
        fac = factions[key]
        names = {b["building"] for b in fac["buildings"]}
        troops = {u["troop"] for u in fac["troop_unlocks"]}
        if not names or not troops:
            errs.append(f"{key}: no buildings or troops parsed")
        found = len(errs)
        for b in fac["buildings"]:
            if not isinstance(b["cost"], int):
                errs.append(f"{key}: {b['building']} has no cost")
            errs += [f"{key}: {b['building']} requires unknown building {r}" for r in b["requires"] if r not in names]
        for u in fac["troop_unlocks"]:
            if u["recruited_in"] not in names:
                errs.append(f"{key}: {u['troop']} is recruited in unknown building {u['recruited_in']}")
            if u["trained_from"] and u["trained_from"] not in troops:
                errs.append(f"{key}: {u['troop']} is trained from unknown troop {u['trained_from']}")
            if u["currency"] == "Jade" and JADE_SOURCE not in names:
                errs.append(f"{key}: {u['troop']} needs Jade, but {JADE_SOURCE} is missing")
        if len(errs) == found:
            try:
                with_requirements(fac, sorted(names))
            except ValueError as e:
                errs.append(f"{key}: {e}")
    return errs
