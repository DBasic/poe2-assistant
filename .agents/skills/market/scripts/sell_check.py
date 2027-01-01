"""Quick-sale price of pasted items (Ctrl+Alt+C text, any number in one file). Used by skill `market`, mode "Sell check".

For each item: search the same base, rarity and good mods at >= 90% of the rolls (Magic: never below the tier of the mod), cheapest first. Fewer than MIN_LOTS lots ->
drop the weakest mod (at most half of them) and search again. A search is priced by its third cheapest lot (the cheapest ones are
often bait). Fewer mods = worse lots too, so the true price lies between the searches: on different sides of `sell_min_ex` (user/config.json) -> UNCLEAR.
A Unique is searched by its high rolls (top fifth of the range), then without them if such lots are few; a Normal or Magic base by its ilvl and extra rune socket.
A lot identical to the item is the user's own listing: shown, not counted.
A text with a "Listed:" line comes from my_lots.js (the user's own lot, mode "My lots"): its price and age are printed too.
Lots always keep the currency they are asked in, and live Divine/Chaos rates are printed on the first line.
Searches run one by one on purpose: trade2 limits requests per IP, parallel runs only fail.

Usage (relative to the market skill directory):
  py scripts/sell_check.py <items.txt>
  py scripts/sell_check.py --from=5 <items.txt>  # go on from item 5 after a rate limit
  py scripts/sell_check.py --parse <items.txt>   # only show the searches, no network
  py scripts/sell_check.py --my-lots-link        # trade2 page with the user's own lots, for my_lots.js
Exit 1 = rate limit or another trade error; the items not priced are listed.
"""

from __future__ import annotations

import base64
import gzip
import json
import os
import re
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "AGENTS.md").exists())
sys.path.insert(0, str(ROOT / "scripts"))
from config import CFG, SELL_MIN_EX
from poe2_status import MOD_HEAD_RE, POE2BRAIN_DB, SNAPSHOT, parse_pasted_item, split_pasted_items

BRAIN = ROOT / "soft" / "poe2brain"
GOOD_TIER = 4       # weaker mods of a Rare do not make its price
MIN_LOTS = 10
MAX_SEARCHES = 3
GAP = 5  # seconds between searches: faster runs get the IP blocked for 5 minutes
KEEP_ILVL = 82
HIGH_ROLL = 0.8     # part of the range from which a roll of a Unique can raise its price
THREE_SOCKETS = re.compile(r"^(Body Armours|Two Hand .+|Quarterstaves|Staves|Bows|Crossbows|Talismans)$")  # extra socket = 3rd here, 2nd elsewhere
JUNK = re.compile(r"per enemy killed|per Enemy Hit|Stun|Light Radius|Duration on you|Attribute Requirements|Thorns|Accuracy", re.I)
LOCAL_DEFENCE = re.compile(r"^(#% increased|# to) (maximum )?(Armour|Evasion|Energy Shield)( Rating)?( and (Evasion|Energy Shield)( Rating)?)?$")
LOCAL_WEAPON = re.compile(r"^(Adds # to # (Physical|Fire|Cold|Lightning|Chaos) Damage|#% increased (Physical Damage|Attack Speed))$")
NUM = re.compile(r"[+-]?(\d+(?:\.\d+)?)(?:\([^)]*\))?")


def trade_league() -> str:
    """League of the character, SSF as its trade parent: the poe2brain default is softcore, whose prices are wrong for Hardcore."""
    snap = json.loads(SNAPSHOT.read_text(encoding="utf-8")) if SNAPSHOT.exists() else {}
    return ((snap.get("character") or {}).get("league") or "Conquerors of Wraeclast").replace("SSF ", "")


os.environ.setdefault("POE2BRAIN_LEAGUE", trade_league())  # read by every poe2 command started from here


def affix_lines(text: str) -> list[tuple[int, str]]:
    """(tier, stat line) of every prefix and suffix."""
    out, tier = [], None
    for line in (x.strip() for x in text.splitlines()):
        if line.startswith("{"):
            head = MOD_HEAD_RE.match(line)
            tier = int(head.group(3) or 1) if head else None
        elif not line or line.startswith("---"):
            tier = None
        elif tier is not None and NUM.search(line):
            out.append((tier, re.sub(r" \((?:desecrated|crafted|fractured)\)$", "", line)))
    return out


def explicit_mods(text: str) -> list[tuple[int, str, float]]:
    """(tier, stat text with #, value) per stat; equal stats of two mods are added up, as the trade site does."""
    mods: dict[str, tuple[int, float]] = {}
    for tier, line in affix_lines(text):
        values = [float(v) for v in NUM.findall(line)]
        stat = NUM.sub("#", line)
        old = mods.get(stat, (99, 0.0))
        mods[stat] = (min(tier, old[0]), old[1] + sum(values) / len(values))
    return [(t, s, v) for s, (t, v) in mods.items()]


def tier_floors(text: str) -> dict[str, float]:
    """Lowest value of the rolled tier per stat: a lot below it has a worse tier. «Adds 73(72-81) to 110(110-123)» -> 91."""
    floors: dict[str, float] = {}
    for _, line in affix_lines(text):
        lows = [min(float(x) for x in m if x) for m in re.findall(r"(\d+(?:\.\d+)?)(?:\((\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)\))?", line)]
        stat = NUM.sub("#", line)
        floors[stat] = floors.get(stat, 0.0) + sum(lows) / len(lows)
    return floors


def high_rolls(text: str) -> list[tuple[str, float]]:
    """(stat, floor) of the near-maximum rolls of a Unique, the highest first; the floor is a tenth of the range below the roll."""
    found = []
    for line in re.findall(r"^\{ Unique Modifier[^}]*\}\r?\n((?:[^{\-\r\n].*\r?\n?)+)", text, re.M):
        for stat in line.splitlines():
            rolls = [tuple(map(float, x)) for x in re.findall(r"(\d+(?:\.\d+)?)\((\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)\)", stat)]
            if not rolls or len(rolls) != len(NUM.findall(stat)) or any(lo >= hi for _, lo, hi in rolls):
                continue  # fixed, negative or reversed values
            part = sum((v - lo) / (hi - lo) for v, lo, hi in rolls) / len(rolls)
            if part >= HIGH_ROLL:
                floor = sum(v - (hi - lo) / 10 for v, lo, hi in rolls) / len(rolls)
                found.append((part, NUM.sub("#", stat.split(" — ")[0].strip()), round(floor, 2)))
    return [(s, f) for _, s, f in sorted(found, key=lambda x: -x[0])]


def prop(text: str, name: str) -> float | None:
    m = re.search(rf"^{name}: ([\d.]+)(?:-([\d.]+))?", text, re.M)
    return (float(m[1]) + float(m[2] or m[1])) / 2 if m else None


def plan(text: str) -> dict:
    """Search arguments common to every try, the stat filters (best first) and the 'keep' flag."""
    it = parse_pasted_item(text)
    if not it:
        return {"name": "?", "skip": "not gear: price it with `trade link` or exchange rates"}
    base_name = " ".join(it["names"])
    if base_name in ("Djinn Barya", "Inscribed Ultimatum"):
        area = re.search(r"^Area Level: (\d+)", text, re.M)
        lvl = int(area[1]) if area else it["ilvl"]
        args = ["--base", base_name]
        if lvl:
            args += ["--min-area-level", str(lvl), "--min-ilvl", str(lvl), "--max-ilvl", str(lvl)]
        return {"name": f"{base_name} (lvl {lvl})" if lvl else base_name, "keep": None, "args": args, "stats": []}
    if it["rarity"] not in ("Normal", "Magic", "Rare", "Unique"):
        return {"name": it["names"][0], "skip": "not gear: price it with `trade link` or exchange rates"}
    out = {"name": " / ".join(it["names"]), "keep": None}
    if it["rarity"] == "Unique":
        args = ["--unique", it["names"][0]] + ([] if re.search(r"^Corrupted\s*$", text, re.M) else ["--uncorrupted"])
        return out | {"args": args, "stats": high_rolls(text), "unique": True}
    con = sqlite3.connect(POE2BRAIN_DB)
    row = con.execute("select name from base_items where is_live_poe2 = 1 and ? like '%' || name || '%' order by length(name) desc limit 1",
                      (" ".join(it["names"]),)).fetchone()
    con.close()
    if not row:
        return out | {"skip": "base not recognised"}
    args = ["--base", row[0], "--rarity", it["rarity"].lower()]
    corrupted = bool(re.search(r"^Corrupted\s*$", text, re.M))
    if not corrupted:
        args.append("--uncorrupted")
    if it["rarity"] != "Rare" and it["ilvl"]:
        args += ["--min-ilvl", str(KEEP_ILVL if it["ilvl"] >= KEEP_ILVL else it["ilvl"] - 2)]  # an unfinished item sells as a crafting base, top tiers start at KEEP_ILVL
        sockets = re.search(r"^Sockets: (.+)$", text, re.M)
        count = len(sockets[1].split()) if sockets else 0
        if count >= (3 if THREE_SOCKETS.match(it["cls"]) else 2):
            args += ["--min-sockets", str(count)]  # Exceptional

    mods = explicit_mods(text)
    quality = re.search(r"^Quality[^:]*: \+(\d+)%", text, re.M)
    q_val = int(quality[1]) if quality else 0
    if q_val > 20:
        args += ["--min-quality", str(q_val)]  # Exceptional / over-quality base
    q20 = max(1.0, 1.2 / (1 + q_val / 100))  # the site shows physical DPS and defences at 20% quality
    aps = prop(text, "Attacks per Second")
    if aps:
        pdps = (prop(text, "Physical Damage") or 0) * aps * q20
        elemental = re.findall(r"^(?:Elemental|Fire|Cold|Lightning|Chaos) Damage: (.+)$", text, re.M)  # several elements share one «Elemental Damage: 73-110 (cold), 4-25 (lightning)» line
        edps = sum((float(a) + float(b)) / 2 for line in elemental for a, b in re.findall(r"([\d.]+)-([\d.]+)", line)) * aps
        kind, main = ("--min-edps", edps) if edps > pdps else ("--min-pdps", pdps)  # total DPS alone lets cheap physical swords price an elemental one
        args += [kind, f"{main * 0.9:.0f}", "--min-dps", f"{(pdps + edps) * 0.9:.0f}"]
        if it["rarity"] == "Rare":  # a magic weapon sells as a crafting base: its damage mod is what the buyer pays for, DPS does not replace it
            mods = [m for m in mods if not LOCAL_WEAPON.match(m[1])]
    defences = [(f, prop(text, n)) for n, f in (("Armour", "--min-ar"), ("Evasion Rating", "--min-ev"), ("Energy Shield", "--min-es"))]
    if any(v for _, v in defences):
        args += [x for f, v in defences if v for x in (f, f"{v * q20 * 0.9:.0f}")]
        mods = [m for m in mods if not LOCAL_DEFENCE.match(m[1])]
    if it["rarity"] == "Rare":
        mods = [m for m in mods if m[0] <= GOOD_TIER and not JUNK.search(m[1])]
    else:
        mods = [m for m in mods if not JUNK.search(m[1])] or mods
    floors = {} if it["rarity"] == "Rare" else tier_floors(text)  # a crafting base is priced by the tier of its mod
    stats = [(s, round(max(v * 0.9, floors.get(s, 0)), 2)) for _, s, v in sorted(mods)]
    stats += [(f"anoint {n.strip()}", None) for n in re.findall(r"^Allocates (.+)$", text, re.M)]
    out["lines"] = {re.sub(r"\(\d[^)]*\)", "", x) for _, x in affix_lines(text)} or set(re.findall(r"^Allocates .+$", text, re.M))

    tiers = [int(t or 1) for _, _, t in it["affixes"]]
    if not corrupted and (it["ilvl"] or 0) >= KEEP_ILVL:
        top = sum(t <= 2 for t in tiers)
        if top == len(tiers) if it["rarity"] != "Rare" else top >= 2 and len(tiers) < 6:
            out["keep"] = f"ilvl {it['ilvl']}, {top} mod(s) T1-T2, {len(tiers)} mod(s) in all"
    return out | {"args": args, "stats": stats}


class StatNotFound(RuntimeError):
    def __init__(self, names: list[str]):
        super().__init__(f"trade stat not found: {', '.join(names)}")
        self.names = names


def search(args: list[str], stats: list[tuple[str, float | None]]) -> dict:
    """The CLI matches stat names loosely and may take a neighbour («... found in Map»), so every resolved name is compared."""
    names = [s for s, _ in stats]
    for _ in range(2):
        time.sleep(max(0.0, search.next_at - time.monotonic()))
        search.next_at = time.monotonic() + GAP
        cmd = ["uv", "--directory", str(BRAIN), "run", "poe2", "trade", "link", "--sort", "price_asc", "--fetch-sample", "10", "--json", *args]
        for name, (_, low) in zip(names, stats):
            cmd += ["-s", name if low is None else f"explicit:{name} >= {low:g}"]
        run = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
        try:
            data = json.loads(run.stdout)
        except ValueError:
            raise RuntimeError((run.stdout + run.stderr).strip()[-300:]) from None
        if data.get("total_matches") is None:  # rate limited: the CLI still returns a link, but no lots
            error = str(data.get("error") or "; ".join(data.get("warnings") or []) or "unknown trade error")
            unknown = [s for name, (s, _) in zip(names, stats) if error.startswith("Unrecognized PoE2 trade stat") and f":{name} >=" in error]
            raise StatNotFound(unknown) if unknown else RuntimeError(error)
        labels = [f["label"] for f in data["resolved_filters"]][-len(stats):] if stats else []
        wrong = [i for i, (s, low) in enumerate(stats) if low is not None and labels[i] != s]
        if not wrong:
            return data
        for i in wrong:
            names[i] = re.sub(r"^#%? ", "", stats[i][0])
    raise StatNotFound([stats[i][0] for i in wrong])


search.next_at = 0.0


def exalted_rates() -> dict[str, float]:
    """Exalted per Divine and per Chaos, the dearest first."""
    run = subprocess.run(["uv", "--directory", str(BRAIN), "run", "poe2", "econ", "rates", "--no-cache", "--json"], capture_output=True, text=True, encoding="utf-8")
    try:
        rates = json.loads(run.stdout)["rates"]
        return {c: float(rates[f"{c}_exalted"]) for c in ("divine", "chaos")}
    except (ValueError, KeyError, TypeError):
        raise RuntimeError(f"no currency rates: {(run.stdout + run.stderr).strip()[-300:]}") from None


def own_lot(text: str) -> str | None:
    """'1 chaos, listed 2 d 5 h ago' of a lot from my_lots.js."""
    listed = re.search(r"^Listed: (\S+)$", text, re.M)
    if not listed:
        return None
    hours = int((datetime.now(timezone.utc) - datetime.fromisoformat(listed[1])).total_seconds() // 3600)
    note = re.search(r"^Note: (?:~\S+ )?(.+)$", text, re.M)
    return f"{note[1] if note else 'no price'}, listed {hours // 24} d {hours % 24} h ago"


def tries(stats: list) -> list[list]:
    """All stats, then without the weakest one, and so on. Two anoints: each alone, since a buyer wants one of them."""
    if len(stats) == 2 and stats[0][1] is None:
        return [[s] for s in stats]
    return [stats[:n] for n in range(len(stats), len(stats) // 2 - 1, -1) if n or not stats][:MAX_SEARCHES]


def price(p: dict, rates: dict[str, float] | None = None) -> list[str]:
    """`rates` (exalted_rates): live Divine/Chaos rates for showing lots and verdicts in listing currencies."""
    lines, asked = [], []

    def ask(x: dict) -> str:
        return f"{x['price_amount']:g} {x['price_currency']}" if rates else f"{x['price_exalted']:.3g} ex"

    for stats in tries(p["stats"])[:MAX_SEARCHES - 1] + [[]] if p.get("unique") and p["stats"] else tries(p["stats"]):
        try:
            data = search(p["args"], stats)
        except StatNotFound as e:
            if not p.get("unique"):
                raise
            rest = price(p | {"stats": [x for x in p["stats"] if x[0] not in e.names]}, rates)
            return [*rest, f"  high roll not searched, check it by hand: {', '.join(e.names)}"]
        lots = sorted((x for x in data.get("sample_listings") or [] if x.get("price_exalted") is not None), key=lambda x: x["price_exalted"])
        own = [x for x in lots if p.get("lines") and p["lines"] == {re.sub(r" \([^)]*\)$", "", m) for m in x["mods"] if not re.search(r" \((?:implicit|rune|enchant)\)$", m) or m.startswith("Allocates ")}]
        lots = [x for x in lots if x not in own]
        asks = [x["price_exalted"] for x in lots]
        filters = "; ".join(s if low is None else f"{s} >= {low:g}" for s, low in stats)
        lines.append(f"  {data['total_matches']} lots | {', '.join(map(ask, lots)) if rates and lots else ', '.join(f'{a:.3g}' for a in asks) or '-'}{'' if rates and lots else ' ex'} | filters: {filters or 'base only'}")
        lines += [f"    identical item listed for {ask(x)}: probably the user's own lot" for x in own]
        lines += [f"    {ask(x)}: {' / '.join(x['mods'])}" for x in lots[:3]]
        lines.append(f"    {data['trade_url']}")
        if asks:
            asked.append(asks[min(2, len(asks) - 1)])
        if data["total_matches"] >= MIN_LOTS and not (stats and stats[0][1] is None):
            break
    if not asked:
        verdict = "NO PRICE: no comparable lots"
    else:
        low, high = min(asked), max(asked)
        if p["stats"] and p["stats"][0][1] is None:
            low = high  # the better of two anoints sets the price
        word = "SELL" if low >= SELL_MIN_EX else "VENDOR" if high < SELL_MIN_EX else "UNCLEAR"
        verdict = f"{word} (sell_min_ex {SELL_MIN_EX:g}): quick sale ~{low:.3g}" + (f"-{high:.3g}" if high > low else "") + " ex"
        for currency, rate in (rates or {}).items():
            if high >= rate:
                verdict += f" = ~{low / rate:.3g}" + (f"-{high / rate:.3g}" if high > low else "") + f" {currency}"
    if p["keep"]:
        verdict += f" | KEEP candidate ({p['keep']}): only if the build uses this base and mods"
    return [f"  => {verdict}", *lines]


def my_lots_link() -> str:
    """The search packed the way trade2 does it itself: gzip of the query JSON, base64url."""
    if not CFG.get("trade_account"):
        sys.exit("ERROR: no trade_account in user/config.json (account name with its #number)")
    query = {"status": {"option": "securable"}, "stats": [{"type": "and", "filters": []}],
             "filters": {"trade_filters": {"filters": {"account": {"input": CFG["trade_account"]}}}}}
    packed = base64.urlsafe_b64encode(gzip.compress(json.dumps(query, separators=(",", ":")).encode(), mtime=0)).decode().rstrip("=")
    return f"https://www.pathofexile.com/trade2/search/poe2/{quote(trade_league())}/{packed}"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if "--my-lots-link" in sys.argv:
        print(my_lots_link())
        return
    parse_only = "--parse" in sys.argv
    files = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(files) != 1:
        sys.exit(__doc__)
    if not POE2BRAIN_DB.exists():
        sys.exit(f"ERROR: {POE2BRAIN_DB} is missing: run setup.ps1")
    texts = split_pasted_items(Path(files[0]).read_text(encoding="utf-8-sig"))
    plans = [plan(t) | {"own": own_lot(t)} for t in texts]
    if not plans:
        sys.exit("ERROR: no items found (needs in-game Ctrl+Alt+C text)")
    start = next((int(a[7:]) for a in sys.argv if a.startswith("--from=")), 1)
    rates = None
    if not parse_only:
        try:
            rates = exalted_rates()
        except RuntimeError as e:
            sys.exit(f"ERROR: {e}")
        print("; ".join(f"1 {c} = {r:.4g} ex" for c, r in rates.items()))
    for i, p in list(enumerate(plans))[start - 1:]:
        print(f"{i + 1}. {p['name']}" + (f" | now {p['own']}" if p["own"] else ""))
        if "skip" in p:
            print(f"  => NO PRICE: {p['skip']}")
        elif parse_only:
            print(f"  {' '.join(p['args'])} | {p['stats']} | own: {p.get('lines')} | keep: {p['keep']}")
        else:
            try:
                print("\n".join(price(p, rates)), flush=True)
            except RuntimeError as e:
                sys.exit(f"ERROR: {e}\nNot priced: {', '.join(x['name'] for x in plans[i:])}. Go on later with --from={i + 1}")


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError as e:  # a new player: say which file is not there yet instead of a traceback
        sys.exit(f"ERROR: {e}. What is not filled in yet: py scripts/check_setup.py")
