"""Chances of every mod for one orb: `pob2 craft odds` with the mod weights of the poe2brain database.

pob4agents 0.3.2 lacks some mods (Critical Hit Chance on most weapons, more Spell Damage on Wands, Staves, Foci...) and keeps weights from
before 1.0.1, so its own chances are too high on many bases. Weights are community estimates in both: read the result as approximate.

Usage (relative to the craft skill directory):
  py scripts/craft_odds.py --base "<base>" --ilvl N [--lever "<orb>"] [--omen "<omen>"] [--file item.txt] [--find "<text>"]   # also --text, --exclude, --quality, --catalyst; any other flag is an error
"""

from __future__ import annotations

import argparse
import contextlib
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "AGENTS.md").exists())
sys.path.insert(0, str(ROOT / "scripts"))
import pob2
from poe2_status import POE2BRAIN_DB


def plain(text: str) -> str:
    return " ".join(text.split())


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False)
    for flag in ("--base", "--ilvl", "--lever", "--file", "--text", "--quality", "--catalyst"):
        p.add_argument(flag)
    for flag in ("--omen", "--exclude"):
        p.add_argument(flag, action="extend", nargs="+")
    p.add_argument("--find", default="", help="keep only mods with that text")
    opts = vars(p.parse_args(sys.argv[1:] or ["--help"]))
    find = opts.pop("find").lower()
    args = [x for flag, v in opts.items() if v for one in (v if isinstance(v, list) else [v]) for x in (f"--{flag}", one)]
    try:
        data = pob2.call("craft", "odds", *args, "--outcomes")
    except (pob2.Pob2Error, FileNotFoundError) as e:
        sys.exit(f"ERROR: {e}")
    with contextlib.closing(sqlite3.connect(f"{POE2BRAIN_DB.as_uri()}?mode=ro", uri=True)) as con:
        rows = con.execute("select mod_id, source_pool, family_id, affix_side, display_tier, required_level, weight, stat_text from mod_tiers where base_group_slug = ?",
                           (data["baseSlug"],)).fetchall()
    weights = {(pool, mod): weight for mod, pool, _, _, _, _, weight, _ in rows}
    mods = []  # (family, side, tier, level, weight, text)
    for x in data["outcomes"]:
        mods += [(x["familyId"], x["slot"], t["displayTier"], t["ilvlReq"], weights.get((x["sourcePool"], t["modId"]), t["weight"]), plain(t["statText"])) for t in x["tiers"]]
    sides = {x["slot"] for x in data["outcomes"]}
    ids, texts = ({plain(t[k]) if k == "statText" else t[k] for x in data["outcomes"] for t in x["tiers"]} for k in ("modId", "statText"))
    known = {family for mod, _, family, _, _, _, _, text in rows if mod in ids or plain(text) in texts}  # both programs name some mods differently
    lost = defaultdict(list)
    if any(x["sourcePool"] == "normal" for x in data["outcomes"]):
        for _, pool, family, side, tier, level, weight, text in rows:
            if pool == "normal" and side in sides and family not in known and level <= data["ilvl"] and weight:
                lost[family].append((family, side, tier, level, weight, plain(text)))
    for tiers in lost.values():  # an orb with a least mod level still gives the best tier of a mod that has none that high
        mods += [t for t in tiers if t[3] >= data["minModLevelFloor"]] or [max(tiers, key=lambda t: t[3])]
    total = sum(m[4] for m in mods)
    print(f"{data['base']} ilvl {data['ilvl']}, {data['lever']}, omens: {', '.join(map(str, data['omens'])) or '-'} | pool {total}, in pob2 {data['totalPoolWeight']}: its chances x{data['totalPoolWeight'] / total:.2f}")
    families = defaultdict(list)
    for m in mods:
        families[m[1], m[0]].append(m)
    for (side, family), tiers in sorted(families.items(), key=lambda x: (x[0][0], -sum(m[4] for m in x[1]))):
        tiers.sort(key=lambda m: m[2])
        if find and not any(find in m[5].lower() for m in tiers):
            continue
        print(f"  {side} {sum(m[4] for m in tiers) / total:6.2%} any tier{' (not in pob2; impossible if the item has a mod of this group)' if family in lost else ''} | "
              + " | ".join(f"T{m[2]} {m[4] / total:.2%} {m[5]}" for m in tiers[:None if find else 1]))


if __name__ == "__main__":
    main()
