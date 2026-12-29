"""Build mechanics/runeshapes.md: every Runeshape Combination (poe2db) with an approximate price.

Prices: the median hourly price on the Currency Exchange over 24 hours in the character's league. A guide to what may be worth
selling; the exact price of a few items comes from exchange_price.py of the market skill.

Usage:
  py scripts/build_runeshapes.py      # rerun to refresh prices or after a patch
"""

from __future__ import annotations

import html
import json
import re
import sqlite3
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / ".agents" / "skills" / "market" / "scripts"))
from exchange_price import PAY, fetch
from poe2_status import POE2BRAIN_DB, SNAPSHOT

URL = "https://poe2db.tw/us/Runeshape_Combinations"
OUT = ROOT / "mechanics" / "runeshapes.md"
HOURS = 24
STEADY = 8  # a currency traded in fewer hours than this is skipped: one odd deal would set the price
FEW = 24  # fewer sales a day than this = the price is marked uncertain
TABS = {"Currency": "Валюта (Currency)", "Runes": "Руни (Runes)", "Gems": "Геми (Gems)",
        "Alloys": "Сплави (Alloys)", "Uniques": "Унікальні предмети (Uniques)"}
# poe2db files a few currency rewards under Runes and Gems
CURRENCY = re.compile(r"^(Perfect Orb of|Blacksmith's|Gemcutter's)")


def text(s: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", s)).split())


def parse(page: str) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {t: [] for t in TABS}
    total = 0
    for tab in TABS:
        body = page.split(f'<div id="{tab}" class="tab-pane', 1)[1].split('class="tab-pane', 1)[0]
        want = int(re.search(r'card-header">[^<]*/(\d+)', body).group(1))
        cards = body.split('<div class="col">')[1:]
        if len(cards) != want:
            raise SystemExit(f"ERROR: {tab}: {len(cards)} rows parsed, the page says {want}")
        total += want
        for card in cards:
            head, level = re.search(r'<div><span>(.*?)</span>\s*<span class="default small">Lv(\d+)', card, re.S).groups()
            name, qty = re.fullmatch(r"(.+?)(?: x(\d+))?", text(head)).groups()
            if "Orb (Level" in name:  # "Greater Exalted Orb (Level 20)": the level is a leftover of the page
                name = name.split(" (Level")[0]
            runes = [re.sub(r"^(Level \d+ - \d+)?\s*| Rune$", "", html.unescape(r).strip())
                     for r in re.findall(r'data-bs-title="([^"]+)"', card)]
            row = {"name": name, "qty": int(qty or 1), "level": int(level), "runes": runes}
            out["Currency" if CURRENCY.match(name) else tab].append(row)
    if total != int(re.search(r"Runeshape Combinations /(\d+)", page).group(1)):
        raise SystemExit("ERROR: the categories do not add up to the page total")
    # one combination gives the Flux of the area's level: keep a single row, priced as the best one
    flux = [r for r in out["Currency"] if r["name"].startswith("Thaumaturgic Flux") and len(r["runes"]) == 3]
    if len({tuple(r["runes"]) for r in flux}) == 1:
        lv = sorted(int(re.search(r"\d+", r["name"]).group()) for r in flux)
        best = next(r for r in flux if f"Level {lv[-1]})" in r["name"])
        best["label"] = f"Thaumaturgic Flux (Level {lv[0]}–{lv[-1]})"
        out["Currency"] = [r for r in out["Currency"] if r is best or r not in flux]
    return out


def day_prices() -> dict[tuple[str, str], tuple[float, int, int]]:
    """(item, pay currency) -> median hourly price, sales, hours with trades over the last HOURS complete hours."""
    league = json.loads(SNAPSHOT.read_text(encoding="utf-8"))["character"]["league"]
    now = int(time.time()) // 3600 * 3600
    trades: dict[tuple[str, str], list[tuple[float, int]]] = {}
    hours = range(now - HOURS * 3600, now, 3600)
    with ThreadPoolExecutor(6) as pool:
        jobs = [pool.submit(fetch, h) for h in hours]
    for h, job in zip(hours, jobs):
        try:
            markets = job.result()
        except (OSError, ValueError, KeyError) as e:
            print(f"{time.strftime('%d.%m %H:00', time.localtime(h))}: no data ({e})")
            continue
        for m in markets:
            if m["league"] != league:
                continue
            a, b = m["market_pair"]
            for item, pay in ((a, b), (b, a)):
                if pay in PAY.values() and (sold := m["volume_traded"][item]):
                    trades.setdefault((item, pay), []).append((m["volume_traded"][pay] / sold, sold))
    if not trades:
        raise SystemExit(f"ERROR: no exchange data for league {league!r}")
    return {k: (statistics.median(p for p, _ in t), sum(n for _, n in t), len(t)) for k, t in trades.items()}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    with urlopen(Request(URL, headers={"User-Agent": "Mozilla/5.0"}), timeout=15) as r:
        tabs = parse(r.read().decode("utf-8"))
    prices = day_prices()
    rate = {"ex": 1.0} | {c: prices[PAY[c], PAY["ex"]][0] for c in ("chaos", "div")}
    db = sqlite3.connect(f"{Path(POE2BRAIN_DB).as_uri()}?mode=ro", uri=True)

    def value(row: dict) -> tuple[float, int] | None:
        """Worth of the whole reward in Exalted and the sales behind it; orders are in whole orbs."""
        ids = [r[0] for r in db.execute("SELECT id FROM base_items WHERE name = ? COLLATE NOCASE", (row["name"],))]
        if PAY["ex"] in ids:
            return float(row["qty"]), FEW
        offers = []
        for cur, pay in PAY.items():
            for i in ids:
                price, sold, hours = prices.get((i, pay), (0, 0, 0)) if i != pay else (0, 0, 0)
                if sold and (cur == "ex" or price * row["qty"] >= 0.95):
                    offers.append((price * row["qty"] * rate[cur], sold, hours))
        steady = [o for o in offers if o[2] >= STEADY]
        if steady:
            return max(steady)[:2]
        return (*max(offers, key=lambda o: o[2])[:1], 0) if offers else None  # rare trades: always marked uncertain

    def show(v: tuple[float, int] | None) -> str:
        if not v:
            return "—"
        for cur, unit in (("div", "div"), ("chaos", "c"), ("ex", "ex")):
            if v[0] >= 0.95 * rate[cur]:
                n = v[0] / rate[cur]
                num = f"{n:.0f}" if n >= 10 or unit == "ex" else f"{n:.1f}".removesuffix(".0")
                return f"{num} {unit}" + (" ?" if v[1] < FEW else "")
        return "<1 ex"

    count = {t: len(rows) for t, rows in tabs.items()}
    lines = [
        "---",
        'title: "Runeshape Combinations: усі комбінації й нагороди"',
        "tags: [poe2, mechanics, runes, verisium, expedition, auto-generated]",
        "patch: 1.0",
        f'updated: "{date.today()}"',
        "---",
        "",
        "# Runeshape Combinations: усі комбінації й нагороди",
        "",
        "Навігація: [[runes-and-verisium|Руни й Verisium Remnants]] · [[map-encounters|Події на мапах]] · [[crafting-guide|Крафт-гайд]]",
        "",
        "> [!summary] Зміст",
        *(f"> {i}. [[#{i}. {title}|{title}]] — {count[t]}" for i, (t, title) in enumerate(TABS.items(), 1)),
        "",
        f"Комбінації: [poe2db]({URL}). Файл створює `scripts/build_runeshapes.py`; перезапуск оновлює ціни.",
        "",
        f"- **≈ Ціна** — за всю нагороду, медіана погодинних цін Currency Exchange за добу до {time.strftime('%d.%m.%Y %H:00')}: "
        f"1 div ≈ {rate['div'] / rate['chaos']:.0f} c (Chaos), 1 c ≈ {rate['chaos']:.0f} ex (Exalted). Лише орієнтир, що може бути дорожчим: "
        "перед вибором дорогої нагороди перевір актуальну.",
        f"- **?** — мало торгів, ціна непевна. **—** — на біржі не торгується або продажів не було.",
        "- **Комбінація** — руни на камені зліва направо. Одна руна на Remnant уже стоїть: доступні лише комбінації, де вона на тому ж місці.",
        "- **Рівень від** — найменший рівень локації за poe2db. Верхні межі poe2db (16, 74) не наведено: комбінації з межею 74 трапляються й на мапах 80 рівня (у грі, 1.0).",
        "- У кожній таблиці найдорожче — зверху. Пошук: `Ctrl+F` за назвою.",
    ]
    unpriced = []
    for i, (tab, title) in enumerate(TABS.items(), 1):
        priced = [(value(r), r) for r in tabs[tab]]
        priced.sort(key=lambda p: (-(p[0][0] if p[0] else -1), -len(p[1]["runes"]), p[1]["name"]))
        unpriced += [r["name"] for v, r in priced if not v and tab != "Uniques"]
        lines += ["", f"## {i}. {title}", ""]
        if tab == "Uniques":
            lines += ["Випадковий унікальний предмет указаного типу, тому ціни немає.", ""]
        lines += ["| Нагорода | ≈ Ціна | Рун | Комбінація | Рівень від |", "|---|---|---|---|---|"]
        for v, r in priced:
            qty = f"{r['qty']}× " if r["qty"] > 1 else ""
            lines.append(f"| **{qty}{r.get('label', r['name'])}** | {show(v)} | {len(r['runes'])} | {' → '.join(r['runes'])} | {r['level']} |")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote {OUT.relative_to(ROOT)}: {count}, sum {sum(count.values())}")
    print("No price:", ", ".join(unpriced))


if __name__ == "__main__":
    main()
