"""Fetch PoE 2 Conquerors of Wraeclast data into .agents/skills/conquerors/data/ and icons/:
troops and icons from https://poe2conquerors.com, stronghold buildings and what each one requires
from https://vaal.tools. buildings.json holds facts only; chains and totals are computed by stronghold.py.

Usage:
  py .agents/skills/conquerors/scripts/fetch_conquerors.py           # fetch data + missing icons
  py .agents/skills/conquerors/scripts/fetch_conquerors.py --force   # re-download all icons too
"""

from __future__ import annotations

import html as html_lib
import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

from stronghold import FACTIONS, validate

BASE_URL = "https://poe2conquerors.com"
BUILDINGS_URL = "https://vaal.tools/mechanics/conquerors-of-wraeclast/"
UA = {"User-Agent": "Mozilla/5.0"}

SKILL_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = SKILL_DIR / "data"
ICON_DIR = SKILL_DIR / "icons"
TROOPS_JSON = DATA_DIR / "troops.json"
BUILDINGS_JSON = DATA_DIR / "buildings.json"


def fetch_bytes(url: str, timeout: int = 20) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def fetch_text(url: str) -> str:
    return fetch_bytes(url).decode("utf-8", errors="ignore")


def clean_text(raw: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", raw)
    txt = html_lib.unescape(txt)
    return re.sub(r"\s+", " ", txt).strip()


def parse_num(raw: str) -> int | float | None:
    s = clean_text(raw).replace(",", "")
    if not s or s in ("—", "-", "–"):
        return None
    try:
        return int(s) if "." not in s else float(s)
    except ValueError:
        return None


def parse_troops(page_html: str) -> list[dict]:
    troops: list[dict] = []
    tbody = re.search(r"<tbody>(.*?)</tbody>", page_html, re.S)
    if not tbody:
        raise RuntimeError("Could not find <tbody> on /troops/")

    for tr in re.findall(r"<tr\b([^>]*)>(.*?)</tr>", tbody.group(1), re.S):
        attrs, inner = tr
        m_id = re.search(r'id="([^"]+)"', attrs)
        tid = m_id.group(1) if m_id else ""
        tds = re.findall(r"<td\b[^>]*>(.*?)</td>", inner, re.S)
        if len(tds) < 11:
            continue

        m_img = re.search(r'src="([^"]+)"', tds[0])
        icon_path = m_img.group(1) if m_img else ""
        name = clean_text(tds[0])
        faction = clean_text(tds[1])
        tags = [clean_text(t) for t in re.findall(r'<span class="tag">(.*?)</span>', tds[2], re.S)]
        effect = clean_text(tds[10])
        if effect in ("—", "-", "–"):
            effect = ""

        troops.append({
            "id": tid or re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-"),
            "name": name,
            "faction": faction,
            "tags": tags,
            "power": parse_num(tds[3]),
            "life": parse_num(tds[4]),
            "damage": parse_num(tds[5]),
            "life_per_power": parse_num(tds[6]),
            "dmg_per_power": parse_num(tds[7]),
            "atlas_gold": parse_num(tds[8]),
            "stronghold_gold": parse_num(tds[9]),
            "effect": effect,
            "icon_url": f"{BASE_URL}{icon_path}" if icon_path.startswith("/") else icon_path,
            "icon_file": f"{tid}.webp" if tid else "",
        })
    return troops


def parse_strongholds(page_html: str, troops: list[dict]) -> dict[str, dict]:
    by_id = {t["id"]: t for t in troops}
    factions = {f: {"faction": f.capitalize(), "buildings": [], "troop_unlocks": []} for f in FACTIONS}

    for card in re.findall(r'<article class="conquerors-overview-card.*?</article>', page_html, re.S):
        m = re.search(r'<h3 id="(buildings|units)-(.+?)-card">(.*?)</h3>', card, re.S)
        fac = re.search(r'class="conquerors-card-faction">(.*?)<', card)
        if not m or not fac or fac.group(1).lower() not in factions:
            continue
        kind, slug, name = m.group(1), m.group(2), clean_text(m.group(3))
        out = factions[fac.group(1).lower()]
        links = {
            title: [clean_text(x) for x in re.findall(r"<li>(.*?)</li>", items, re.S)]
            for title, items in re.findall(r'conquerors-card-relation"><h4>(.*?)</h4><ul[^>]*>(.*?)</ul>', card, re.S)
        }
        if kind == "buildings":
            cost = re.search(r'data-stat="supplyCost">(.*?)</dd>', card, re.S)
            desc = re.search(r'class="conquerors-card-description">(.*?)</p>', card, re.S)
            out["buildings"].append({
                "building": name,
                "cost": parse_num(clean_text(cost.group(1)).removesuffix(" Supplies")),
                "requires": links.get("Requires", []),
                "what_it_does": clean_text(desc.group(1)),
            })
        elif "Recruited in" in links:
            jade = re.search(r'data-stat="bastionCost">.*?([\d,]+) Jade', card, re.S)
            out["troop_unlocks"].append({
                "troop_id": slug,
                "troop": name,
                "power": by_id[slug]["power"],
                "recruited_in": links["Recruited in"][0],
                "trained_from": links.get("Requires", [None])[0],
                "price": parse_num(jade.group(1)) if jade else by_id[slug]["stronghold_gold"],
                "currency": "Jade" if jade else "Gold",
            })
    return factions


def download_icons(troops: list[dict], force: bool = False) -> tuple[int, int]:
    ICON_DIR.mkdir(parents=True, exist_ok=True)
    todo = []
    for t in troops:
        if not t["icon_url"] or not t["icon_file"]:
            continue
        dest = ICON_DIR / t["icon_file"]
        if force or not dest.exists() or dest.stat().st_size == 0:
            todo.append((t["icon_url"], dest))

    if not todo:
        return 0, len(troops)

    ok = 0
    failed = []

    def _dl(item: tuple[str, Path]) -> tuple[Path, bool]:
        url, dest = item
        try:
            data = fetch_bytes(url, timeout=20)
            dest.write_bytes(data)
            return dest, True
        except Exception:
            return dest, False

    with ThreadPoolExecutor(max_workers=6) as pool:
        for f in as_completed([pool.submit(_dl, item) for item in todo]):
            dest, success = f.result()
            if success:
                ok += 1
            else:
                failed.append(dest.name)

    if failed:
        print(f"WARN: failed to download {len(failed)} icons: {', '.join(failed[:10])}", file=sys.stderr)
    return ok, len(troops)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # Cyrillic paths and names, the pipe is ANSI
    force = "--force" in sys.argv[1:]
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    print("Fetching /troops/ ...")
    troops_html = fetch_text(f"{BASE_URL}/troops/")
    troops = parse_troops(troops_html)
    print(f"Parsed {len(troops)} troops.")

    print("Fetching stronghold buildings ...")
    strongholds = parse_strongholds(fetch_text(BUILDINGS_URL), troops)
    if errs := validate(strongholds):
        print("ERROR: stronghold data is inconsistent, nothing written:", *errs, sep="\n  ", file=sys.stderr)
        return 1
    for fac, sh in strongholds.items():
        print(f"  {fac}: {len(sh['troop_unlocks'])} troop unlocks, {len(sh['buildings'])} buildings")

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    TROOPS_JSON.write_text(
        json.dumps({"fetched_at": now, "source": f"{BASE_URL}/troops/", "count": len(troops), "troops": troops}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    BUILDINGS_JSON.write_text(
        json.dumps({"fetched_at": now, "source": BUILDINGS_URL, "factions": strongholds}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    dl, total = download_icons(troops, force=force)
    print(f"Icons: downloaded {dl}, total troops {total} -> {ICON_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
