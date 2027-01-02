"""Sale price of Currency Exchange items (runes, alloys, currency, essences...) from the exchange's own hourly data.

poe.ninja and `econ price` give a daily average that lags behind a spike or a crash. This prints, per item and payment
currency, the average of the last complete hours, so the trend is visible, and the currency to sell for. The current hour is never published: the
in-game "Market Ratio" outranks this.

Usage (relative to the market skill directory):
  py scripts/exchange_price.py "Rune of Renown" "6x Armourer's Scrap" ...   # Nx = how many are sold at once
Exit 1 = an unknown name or no data from the server.
"""

from __future__ import annotations

import gzip
import json
import math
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
LIQUID = 0.2  # a currency with fewer sales than this share of the busiest one is too slow
CLOSE = 0.9    # payouts this near the best one count as equal: the currency with more sales wins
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
        n = int(qty or 1)
        offers, small = [], []
        for cur, pay in PAY.items():
            row = [next((t for i in ids if i != pay and (t := trades(m, i, pay))), None) for _, m in hours]
            if any(row):
                print(f"  {cur:5} " + " | ".join(f"{h} " + (f"{t[0]:.3g} ({t[1]} sold)" if t else "-") for (h, _), t in zip(hours, row)))
            if row[-1] and rate[cur]:
                price, sold = row[-1]
                exact = price * n
                up = math.ceil(exact)
                orbs = up if exact % 1 >= 0.5 and up <= exact * 1.1 else int(exact)  # orders are in whole orbs
                if orbs:
                    offers.append((orbs * rate[cur], sold, orbs, cur, exact))
                else:
                    small.append(f"{cur}: 1 orb needs {math.ceil(1 / price)} pcs")
        if offers:
            liquid = [o for o in offers if o[1] >= LIQUID * max(x[1] for x in offers)]
            top = max(o[0] for o in liquid)
            value, sold, orbs, cur, exact = max((o for o in liquid if o[0] >= CLOSE * top), key=lambda o: o[1])
            print(f"  SELL {n} pcs FOR {orbs} {cur} (avg {exact:.3g}, ~{value:.3g} ex, {sold} sold last hour)" + "".join(
                f"; else {o[2]} {o[3]} (avg {o[4]:.3g}, ~{o[0]:.3g} ex, {o[1]} sold)" for o in offers if o[3] != cur))
        else:
            print("  no trades in the last hour for this amount: price uncertain")
        if small:
            print("  too few for " + ", ".join(small))
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
