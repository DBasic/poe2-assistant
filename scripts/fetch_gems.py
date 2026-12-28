"""Cache per-level tables of the build's active gems from poe2db.tw into raw/gem-levels.json.

poe2brain has only a few levels per gem; this has all of them.
Gems = skills in user/character/snapshot.json + every planner/*.build. Skills with no table on poe2db are listed in `no_table`.
advice_facts.py calls ensure_fresh(): refetches when a skill is missing or the cache is not newer than `last_patch`
in patches/1.0.md, so a build change needs no manual run.

Usage:
  py scripts/fetch_gems.py          # refetch now
"""

from __future__ import annotations

import html
import json
import re
import sqlite3
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT = ROOT / "user" / "character" / "snapshot.json"
OUT = ROOT / "raw" / "gem-levels.json"  # the user's own gems: raw/ is not in git
PATCHES = ROOT / "patches" / "1.0.md"
MAX_LEVEL = 30


def text(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def fetch(name: str) -> dict | None:
    url = "https://poe2db.tw/us/" + name.replace(" ", "_").replace("'", "")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        page = urllib.request.urlopen(req, timeout=20).read().decode("utf-8")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    m = re.search(r"Level Effect /\d+.*?<thead>(.*?)</thead>.*?<tbody[^>]*>(.*?)</tbody>", page, re.S)
    if not m:
        return None
    columns = [text(c) for c in re.findall(r"<th[^>]*>(.*?)</th>", m.group(1), re.S)]
    rows = [[text(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)] for r in re.findall(r"<tr[^>]*>(.*?)</tr>", m.group(2), re.S)]
    if not rows or any(len(r) != len(columns) for r in rows):
        raise ValueError(f"{name}: table layout changed")
    return {"url": url, "columns": columns, "levels": {r[0]: r[1:] for r in rows if int(r[0]) <= MAX_LEVEL}}


def wanted() -> list[str]:
    """Skills equipped now (snapshot) and in any stage of the build (planner files)."""
    from build_info import PLANNER
    from poe2_status import POE2BRAIN_DB

    if not POE2BRAIN_DB.exists():
        sys.exit(f"ERROR: {POE2BRAIN_DB} is missing: run setup.ps1")
    con = sqlite3.connect(POE2BRAIN_DB)
    by_id = {i.split("/")[-1]: n for i, n in con.execute("select id, name from gems where is_live_poe2 = 1")}
    con.close()
    names = [s["name"] for s in json.loads(SNAPSHOT.read_text(encoding="utf-8"))["skills"]]
    for plan in sorted(PLANNER.glob("*.build")):
        ids = [s["id"].split("/")[-1] for s in json.loads(plan.read_text(encoding="utf-8")).get("skills") or []]
        names += [by_id[i] for i in ids if i in by_id]  # item- and ascendancy-granted skills are not in poe2brain
    return list(dict.fromkeys(names))


def ensure_fresh() -> str:
    """Refetch when needed; returns one line saying what the cache is worth."""
    patch = re.search(r'^last_patch:\s*"?(\d{4}-\d{2}-\d{2})', PATCHES.read_text(encoding="utf-8"), re.M)
    if not patch:
        sys.exit("ERROR: patches/1.0.md: no `last_patch` in frontmatter")
    cache = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"fetched": "", "gems": {}}
    missing = [n for n in wanted() if n not in cache["gems"] and n not in cache.get("no_table", [])]
    old = cache["fetched"] <= patch[1]  # same day: the page may predate the patch
    if not missing and not old:
        return f"Gem tables: cached {cache['fetched']}, newer than the last patch {patch[1]}"
    why = f"new skills {', '.join(missing)}" if missing else f"cache {cache['fetched'] or 'absent'} not newer than patch {patch[1]}"
    try:
        return f"Gem tables refetched ({why}): {update()}"
    except (OSError, ValueError) as e:
        if not cache["gems"]:
            sys.exit(f"ERROR: gem tables: {e}")
        return f"WARNING: gem tables NOT refreshed ({why}): {e}. Numbers below come from the cache of {cache['fetched']}"


def update() -> str:
    names = wanted()
    with ThreadPoolExecutor(4) as pool:
        found = dict(zip(names, pool.map(fetch, names)))
    gems = {n: g for n, g in found.items() if g}
    if not gems:
        raise ValueError("no gem tables found, nothing written")
    # One line per level: easy to grep and diff.
    body = json.dumps({"fetched": date.today().isoformat(), "no_table": [n for n in names if n not in gems], "gems": gems}, ensure_ascii=False, indent=1)
    body = re.sub(r"\[\s+([^\[\]]*?)\s+\]", lambda m: "[" + re.sub(r"\n\s+", " ", m.group(1)) + "]", body)
    json.loads(body)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(body + "\n", encoding="utf-8")
    missing = [n for n in names if n not in gems]
    return f"{len(gems)} gems" + (f"; no level table on poe2db: {', '.join(missing)}" if missing else "")


def main() -> None:
    print(f"{OUT.relative_to(ROOT)}: {update()}")


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError as e:  # a new player: say which file is not there yet instead of a traceback
        sys.exit(f"ERROR: {e}. What is not filled in yet: py scripts/check_setup.py")
