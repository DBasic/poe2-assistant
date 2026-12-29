"""Fetch PoE 2 Conquerors of Wraeclast troops, stronghold buildings, and troop icons
from https://poe2conquerors.com into .agents/skills/conquerors/data/ and icons/.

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

BASE_URL = "https://poe2conquerors.com"
UA = {"User-Agent": "Mozilla/5.0"}

SKILL_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = SKILL_DIR / "data"
ICON_DIR = SKILL_DIR / "icons"
TROOPS_JSON = DATA_DIR / "troops.json"
BUILDINGS_JSON = DATA_DIR / "buildings.json"
# Prerequisites the site gets wrong, checked in game: building -> the one required right before it
PREREQ_FIXES = {"Adventurer's Guild": "Tavern II"}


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


def parse_stronghold(faction: str, page_html: str) -> dict:
    tables = re.findall(r"<table\b[^>]*>(.*?)</table>", page_html, re.S)
    troop_unlocks: list[dict] = []
    buildings: list[dict] = []

    for tbl in tables:
        headers = [clean_text(h).lower() for h in re.findall(r"<th\b[^>]*>(.*?)</th>", tbl, re.S)]
        tbody = re.search(r"<tbody>(.*?)</tbody>", tbl, re.S)
        if not tbody:
            continue
        rows = re.findall(r"<tr\b[^>]*>(.*?)</tr>", tbody.group(1), re.S)

        if headers and headers[0] == "troop" and "buildings" in headers:
            for row in rows:
                tds = re.findall(r"<td\b[^>]*>(.*?)</td>", row, re.S)
                if len(tds) < 5:
                    continue
                m_href = re.search(r'href="/troops/([^/"]+)/"', tds[0])
                tid = m_href.group(1) if m_href else ""
                chain = [c.strip() for c in clean_text(tds[3]).split("→") if c.strip()]
                troop_unlocks.append({
                    "troop_id": tid,
                    "troop": clean_text(tds[0]),
                    "power": parse_num(tds[1]),
                    "total_supplies": parse_num(tds[2]),
                    "buildings": chain,
                    "gold_per_unit": parse_num(tds[4]),
                })
        elif headers and any("building" in h for h in headers):
            for row in rows:
                tds = re.findall(r"<td\b[^>]*>(.*?)</td>", row, re.S)
                if len(tds) < 2:
                    continue
                entry = {}
                for h, cell in zip(headers, tds):
                    key = re.sub(r"[^a-z0-9]+", "_", h).strip("_")
                    val = clean_text(cell)
                    num = parse_num(cell)
                    entry[key] = num if (num is not None and re.fullmatch(r"[\d,.\-]+", val)) else val
                buildings.append(entry)

    by_name = {b["building"]: b for b in buildings}
    for name, needs in PREREQ_FIXES.items():
        if name not in by_name:
            continue
        total = by_name[needs]["total_incl_earlier_levels"] + by_name[name]["cost"]
        by_name[name]["total_incl_earlier_levels"] = total
        for u in troop_unlocks:
            if u["buildings"][-1] == name:
                if needs not in u["buildings"]:
                    u["buildings"].insert(-1, needs)
                u["total_supplies"] = total

    return {
        "faction": faction.capitalize(),
        "troop_unlocks": troop_unlocks,
        "buildings": buildings,
    }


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

    strongholds = {}
    for fac in ("ezomyte", "maraketh", "karui"):
        print(f"Fetching /stronghold/{fac}/ ...")
        sh_html = fetch_text(f"{BASE_URL}/stronghold/{fac}/")
        strongholds[fac] = parse_stronghold(fac, sh_html)
        print(
            f"  {fac}: {len(strongholds[fac]['troop_unlocks'])} troop unlocks, "
            f"{len(strongholds[fac]['buildings'])} buildings"
        )

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    TROOPS_JSON.write_text(
        json.dumps({"fetched_at": now, "source": f"{BASE_URL}/troops/", "count": len(troops), "troops": troops}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    BUILDINGS_JSON.write_text(
        json.dumps({"fetched_at": now, "source": f"{BASE_URL}/stronghold/", "factions": strongholds}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    dl, total = download_icons(troops, force=force)
    print(f"Icons: downloaded {dl}, total troops {total} -> {ICON_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
