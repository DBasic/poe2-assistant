"""Sale price of Currency Exchange items (runes, alloys, currency, essences...) from the exchange's own hourly data.

poe.ninja and `econ price` give a daily average that lags behind a spike or a crash. This prints, per item and payment
currency, the average of the last complete hours, so the trend is visible. The current hour is never published: the
in-game "Market Ratio" outranks this.

Usage (relative to the market skill directory):
  py scripts/exchange_price.py "Rune of Renown" "6x Armourer's Scrap" ...   # Nx = also the value of the whole stack
Exit 1 = an unknown name or no data from the server.
"""

from __future__ import annotations

import gzip
import json
import re
import sqlite3
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "AGENTS.md").exists())
sys.path.insert(0, str(ROOT / "scripts"))
from poe2_status import POE2BRAIN_DB, SNAPSHOT

URL = "https://web.poecdn.com/api/currency-exchange/poe2/{}"
HOURS = 4
CUR = "Metadata/Items/Currency/"
PAY = {"ex": CUR + "CurrencyAddModToRare", "chaos": CUR + "CurrencyRerollRare", "div": CUR + "CurrencyModValues"}


def fetch(hour: int) -> list[dict]:
    req = Request(URL.format(hour), headers={"User-Agent": "Mozilla/5.0", "Accept-Encoding": "gzip"})
    with urlopen(req, timeout=15) as r:
        raw = r.read()
    return json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)["markets"]


def trades(markets: list[dict], item: str, pay: str) -> tuple[float, int] | None:
    """Average price of one item in `pay` and the number sold; None = no trades."""
    for m in markets:
        if set(m["market_pair"]) == {item, pay} and m["volume_traded"][item]:
            return m["volume_traded"][pay] / m["volume_traded"][item], m["volume_traded"][item]
    return None


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    league = json.loads(SNAPSHOT.read_text(encoding="utf-8"))["character"]["league"]
    db = sqlite3.connect(f"file:{Path(POE2BRAIN_DB).as_posix()}?mode=ro", uri=True)
    now = int(time.time()) // 3600 * 3600
    hours = []
    for h in range(now - HOURS * 3600, now, 3600):
        try:
            hours.append((time.strftime("%H:00", time.localtime(h)), [m for m in fetch(h) if m["league"] == league]))
        except (OSError, ValueError, KeyError) as e:
            print(f"{time.strftime('%H:00', time.localtime(h))}: no data ({e})")
    if not any(m for _, m in hours):
        print(f"ERROR: no exchange data for league {league!r}")
        return 1
    rate = {"ex": 1.0}  # newest hour with trades
    for cur in ("chaos", "div"):
        rate[cur] = next((t[0] for _, m in reversed(hours) if (t := trades(m, PAY[cur], PAY["ex"]))), None)
    print(f"{league}; 1 chaos = {rate['chaos'] or 0:.1f} ex, 1 div = {rate['div'] or 0:.0f} ex")
    failed = False
    for arg in sys.argv[1:]:
        qty, name = re.fullmatch(r"(?:(\d+)\s*[x×]\s+)?(.+)", arg.strip(), re.I).groups()
        ids = [r[0] for r in db.execute("SELECT id FROM base_items WHERE name = ? COLLATE NOCASE", (name,))]
        if not ids:
            print(f"\n{name}: UNKNOWN NAME")
            failed = True
            continue
        print(f"\n{name}")
        last = []
        for cur, pay in PAY.items():
            row = [next((t for i in ids if i != pay and (t := trades(m, i, pay))), None) for _, m in hours]
            if any(row):
                print(f"  {cur:5} " + " | ".join(f"{h} " + (f"{t[0]:.3g} ({t[1]} sold)" if t else "-") for (h, _), t in zip(hours, row)))
            if row[-1] and rate[cur]:
                last.append((row[-1][0] * rate[cur] * row[-1][1], row[-1][1]))
        if last:
            one = sum(v for v, _ in last) / sum(n for _, n in last)
            print(f"  last hour, all pairs: ~{one:.3g} ex each" + (f", {qty} = ~{one * int(qty):.3g} ex" if qty else ""))
        else:
            print("  no trades in the last hour: price uncertain")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
