"""Quick-sale price of pasted items (Ctrl+Alt+C text, any number in one file). Used by skill `market`, mode "Sell check".

For each item: search the same base, rarity and good mods at >= 90% of the rolls (Magic: never below the tier of the mod), cheapest first. Fewer than MIN_LOTS lots ->
drop the weakest mod (at most half of them) and search again. A search is priced by its third cheapest lot (the cheapest ones are
often bait). Fewer mods = worse lots too, so the true price lies between the searches: on different sides of `sell_min_ex` (user/config.json) -> UNCLEAR.
A Unique is searched by its high rolls (top fifth of the range), then without them if such lots are few; a Normal or Magic base by its ilvl and extra rune socket.
A mod the trade site does not know is left out: the verdict is UNCLEAR then, or NO PRICE if nothing is left to search by.
A lot identical to the item is the user's own listing: shown, not counted.
A text with a "Listed:" line comes from my_lots.js (the user's own lot, mode "My lots"): its price and age are printed too.
Lots always keep the currency they are asked in, and live Divine/Chaos rates are printed on the first line.
Searches run one by one on purpose: trade2 limits requests per IP, parallel runs only fail. The pace follows the site's own limits
(class Pace) and leaves a fifth of each to the app and the user, so a long check pauses; the same search is never sent twice.
A check that would pause is offered to the browser first: it writes sell_search.js with the searches of every item, and a trade2 tab where the
user is logged in, with twice the limits, sends them. An item's next search depends only on the number of lots, so the page decides that itself
and one round trip is enough. --found puts the answers where the searches without a login keep theirs: the prices are made by the same code.

Usage (relative to the market skill directory):
  py scripts/sell_check.py <items.txt>
  py scripts/sell_check.py --from=5 <items.txt>  # go on from item 5 after a rate limit
  py scripts/sell_check.py --no-browser <items.txt>  # do not offer the browser: no such tool, not logged in, or the page failed
  py scripts/sell_check.py --found=<sell-search.json> <items.txt>  # price the items from the answers the page has saved
  py scripts/sell_check.py --parse <items.txt>   # only show the searches, no network
  py scripts/sell_check.py --my-lots-link        # trade2 page with the user's own lots, for my_lots.js
  py scripts/sell_check.py --test-live           # one real search: an ordinary stat and one with | in its id; --test cannot see that the site or pob2 changed
  py scripts/sell_check.py --test                # regression test of both routes on a made-up site, no network; the page script needs node
Exit 1 = rate limit (with the wait) or another trade error; the items not priced are listed.
"""

from __future__ import annotations

import base64
import contextlib
import copy
import gzip
import hashlib
import io
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "AGENTS.md").exists())
sys.path.insert(0, str(ROOT / "scripts"))
import pob2
from config import CFG, SELL_MIN_EX
from poe2_status import MOD_HEAD_RE, POE2BRAIN_DB, SNAPSHOT, parse_pasted_item, split_pasted_items

BRAIN = ROOT / "soft" / "poe2brain"
GOOD_TIER = 4       # weaker mods of a Rare do not make its price
MIN_LOTS = 10
MAX_SEARCHES = 3
GAP = 5  # least seconds between searches
RESERVE = 0.2  # share of every limit left to the app and the user: they search from the same IP
MAX_WAIT = 660  # a longer pause ends the check: only the windows of hours need it
# Requests per seconds without a login, until an answer with headers tells the real ones
SEARCH_LIMITS = {10: 5, 60: 15, 300: 30, 21600: 300}
FETCH_LIMITS = {4: 12, 12: 16, 300: 50, 21600: 1000}
# Not in the headers: the 26th search gets a 429 with nothing but «Retry-After: 600» while they show 25 of 30. Its window is a guess: that wait
UNLISTED = (25, 600)
LIMITS = pob2.RUNTIME / "cache" / "trade2_ratelimit_intl.json"  # pob2 keeps the last X-Rate-Limit headers here
SPENT = LIMITS.with_name("sell-check-searches.json")  # times of the last searches, for the next run
RUNNING = LIMITS.with_name("sell-check-running.json")  # one check at a time: {job, until, why}
JOB = LIMITS.with_name("sell-search-job.json")  # the searches given to the page
PAGE_SCRIPT = Path(__file__).with_name("sell_search.js")
PAGE_LIMITS = {60: 6, 300: 24}  # searches per seconds the page allows itself, for the forecast only
KEEP_ILVL = 82
HIGH_ROLL = 0.8     # part of the range from which a roll of a Unique can raise its price
THREE_SOCKETS = re.compile(r"^(Body Armours|Two Hand .+|Quarterstaves|Staves|Bows|Crossbows|Talismans)$")  # extra socket = 3rd here, 2nd elsewhere
JUNK = re.compile(r"per enemy killed|per Enemy Hit|Stun|Light Radius|Duration on you|Attribute Requirements|Thorns|Accuracy", re.I)
LOCAL_DEFENCE = re.compile(r"^(#% increased|# to) (maximum )?(Armour|Evasion|Energy Shield)( Rating)?( and (Evasion|Energy Shield)( Rating)?)?$")
LOCAL_WEAPON = re.compile(r"^(Adds # to # (Physical|Fire|Cold|Lightning|Chaos) Damage|#% increased (Physical Damage|Attack Speed))$")
# flags of `plan` -> (group, filter, bound) of a Trade2 query
RANGES = {"--min-ilvl": ("type_filters", "ilvl", "min"), "--max-ilvl": ("type_filters", "ilvl", "max"), "--min-quality": ("type_filters", "quality", "min"),
          "--min-area-level": ("misc_filters", "area_level", "min"), "--min-sockets": ("equipment_filters", "total_augment_sockets", "min"),
          **{f"--min-{x}": ("equipment_filters", x, "min") for x in ("dps", "pdps", "edps", "ar", "ev", "es")}}
NUM = re.compile(r"[+-]?(\d+(?:\.\d+)?)(?:\([^)]*\))?")


def trade_league() -> str:
    """League of the character, SSF as its trade parent: the default is softcore, whose prices are wrong for Hardcore."""
    snap = json.loads(SNAPSHOT.read_text(encoding="utf-8")) if SNAPSHOT.exists() else {}
    return ((snap.get("character") or {}).get("league") or "Conquerors of Wraeclast").replace("SSF ", "")


os.environ.setdefault("POE2BRAIN_LEAGUE", trade_league())  # read by `poe2 econ`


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
        return {"name": "?", "skip": "not gear: price it with `pob2 trade search` or exchange rates"}
    base_name = " ".join(it["names"])
    if base_name in ("Djinn Barya", "Inscribed Ultimatum"):
        area = re.search(r"^Area Level: (\d+)", text, re.M)
        lvl = int(area[1]) if area else it["ilvl"]
        args = ["--base", base_name]
        if lvl:
            args += ["--min-area-level", str(lvl), "--min-ilvl", str(lvl), "--max-ilvl", str(lvl)]
        return {"name": f"{base_name} (lvl {lvl})" if lvl else base_name, "keep": None, "args": args, "stats": []}
    if it["rarity"] not in ("Normal", "Magic", "Rare", "Unique"):
        return {"name": it["names"][0], "skip": "not gear: price it with `pob2 trade search` or exchange rates"}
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

    if it["rarity"] == "Rare" and not corrupted and it["affixes"]:
        kinds = [k for k, _, _ in it["affixes"]]
        free = {k: (2 if it["cls"].startswith("Jewel") else 3) + sum(int(n) for n in re.findall(rf"^([+-]\d) {k} Modifiers? allowed", text, re.M | re.I)) - kinds.count(k) for k in ("prefix", "suffix")}
        out["open"] = ", ".join(f"{n} {k}" for k, n in free.items() if n > 0)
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


class Rejected(RuntimeError):
    """The site refuses this one search (HTTP 400, too complex); others may still work."""


class Unfinished(RuntimeError):
    """The search was not made, the earlier ones of the item hold."""


class RateLimited(Unfinished):
    def __init__(self, seconds: float):
        super().__init__(f"rate limit of the trade site, wait {math.ceil(seconds / 60)} min")


class Pace:
    """One rate limit of trade2. pob2 saves the X-Rate-Limit headers of each answer to a file; their state counts the requests of
    everybody on this IP. It uses a limit up to the end, so the room for others is kept here."""

    def __init__(self, policy: str, limits: dict[int, int], unlisted: tuple[int, int] | None = None):
        self.policy = policy
        self.windows = {("ip", seconds): (limit, []) for seconds, limit in limits.items()}  # (limit, times of the requests, oldest first)
        if unlisted:
            self.windows["unlisted", unlisted[1]] = (unlisted[0], [])
        self.seen = self.free_at = 0.0  # free_at: end of a block by the site

    def read(self) -> bool:
        """Take in the newest saved answer, of this run or another one; False = no new one with a state."""
        try:
            saved = json.loads(LIMITS.read_text(encoding="utf-8"))["policies"][self.policy]
            at = saved["updatedAtSec"]  # an answer without limits, as a bare 429, changes only retryAfterEpochSec
            rows = [(rule["rule"], limit, state) for rule in saved["rules"] for limit, state in zip(rule["limits"], rule["states"])]
            states = [((rule, limit["periodSec"]), limit["maxHits"], max(0, limit["maxHits"] - state["curHits"])) for rule, limit, state in rows]
            self.free_at = max([saved["retryAfterEpochSec"], *(at + state["activeTimeoutSec"] for _, _, state in rows if state["activeTimeoutSec"])])
        except (OSError, ValueError, KeyError, TypeError):
            return False
        if at <= self.seen:
            return False
        self.seen = at
        windows, new = {}, 0
        for key, limit, left in states:
            known = [t for t in self.windows.get(key, (0, []))[1] if t > at - key[1]]
            used = limit - left
            windows[key] = (limit, known[max(0, len(known) - used):] + [at] * (used - len(known)))  # requests of others: as late as possible
            if key[1] <= MAX_WAIT:
                new = max(new, used - len(known))
        if windows:
            self.windows = windows | {key: (limit, times + [at] * new) for key, (limit, times) in self.windows.items() if key[0] == "unlisted"}
        return bool(windows)

    def count(self, now: float) -> None:
        for _, times in self.windows.values():
            times.append(now)

    def delay(self, now: float, left: int) -> float:
        """Seconds until one more request leaves the reserve untouched. `left`: the least number of requests the check still needs. If they
        do not fit into our share of the window, its last 40% are spread over the rest of the window: during one long pause the requests of others would stay unseen. Shorter windows are over too soon for that, in longer ones it takes hours."""
        delay = self.free_at - now
        for (_, seconds), (limit, times) in self.windows.items():
            ours = max(1, limit - max(2, math.ceil(limit * RESERVE)))
            live = [t for t in times if t > now - seconds]
            if len(live) >= ours:
                delay = max(delay, live[-ours] + seconds + 1 - now)
            elif len(live) + left > ours and len(live) >= ours * 0.6 and 60 < seconds <= MAX_WAIT:
                delay = max(delay, live[-1] + (live[0] + seconds - live[-1]) / (ours - len(live) + 1) - now)
        return max(0.0, delay)


PACES = [Pace("search", SEARCH_LIMITS, UNLISTED), Pace("fetch", FETCH_LIMITS)]  # a search needs one of each


def load_spent() -> None:
    """The searches of earlier runs; the headers do not show all of them."""
    with contextlib.suppress(OSError, ValueError):
        times = json.loads(SPENT.read_text(encoding="utf-8"))
        for _, known in PACES[0].windows.values():
            known[:] = times


def save_spent() -> None:
    _, times = PACES[0].windows["unlisted", UNLISTED[1]]
    with contextlib.suppress(OSError):
        SPENT.write_text(json.dumps(times[-UNLISTED[0]:]), encoding="utf-8")


def wait_turn() -> None:
    """Returns when a search may go; RateLimited if the site blocks the IP or the wait is too long."""
    left = 1 + len(search.later - search.done.keys())
    hold(GAP + 120, "another check is running")
    time.sleep(max(0.0, search.next_at - time.time()))
    while True:
        for pace in PACES:
            pace.read()
        now = time.time()
        delay = max(pace.delay(now, left) for pace in PACES)
        if not delay:
            break
        if delay > MAX_WAIT or any(pace.free_at > now for pace in PACES):
            raise RateLimited(delay)
        if delay > 30:
            print(f"  (pause of {math.ceil(delay)} s: the limits of the trade site)")
        hold(delay + 120, "another check is running")
        time.sleep(delay)
    search.next_at = now + GAP


def duration(searches: int, items: int) -> float:
    """Seconds for that many searches of so many different items if nobody else uses the limits."""
    paces = copy.deepcopy(PACES)
    start = now = time.time()
    for i in range(searches):
        left = math.ceil((searches - i) * items / searches)
        now += max(pace.delay(now, left) for pace in paces)
        for pace in paces:
            pace.count(now)
        now += GAP
    return now - start


def stat_ids(stat: str) -> list[str]:
    """Trade ids of a stat by its exact text, [] = the site does not know it. An id may hold a |: `enchant.stat_2954116742|16142` is one
    anoint. Several ids can share a text (Spirit of an item and of the character), and a mod of the item itself is marked «(Local)»."""
    if stat not in stat_ids.known:
        kind, text = ("enchant", f"Allocates {stat[7:]}") if stat.startswith("anoint ") else ("explicit", stat)
        found = pob2.call("trade", "stats", text, "--all-types", "--limit", "100")["entries"]
        plain = re.sub(r"[+-]#", "#", text)
        stat_ids.known[stat] = [x["id"] for x in found if x["groupType"] == kind and re.sub(r"[+-]#", "#", x["text"]) in (plain, f"{plain} (Local)")]
    return stat_ids.known[stat]


stat_ids.known = {}


def make_query(args: list[str], stats: list[tuple[str, float | None]]) -> dict:
    """The Trade2 query of a search; its format: docs/trade-filters.md."""
    if unknown := [s for s, _ in stats if not stat_ids(s)]:
        raise StatNotFound(unknown)
    query = {"status": {"option": "securable"}, "stats": [{"type": "and", "filters": []}], "filters": {}}

    def put(group: str, name: str, value: dict) -> None:
        query["filters"].setdefault(group, {"filters": {}})["filters"].setdefault(name, {}).update(value)

    put("trade_filters", "collapse", {"option": "true"})  # one lot per seller: pob2 adds it to every search, so the page must have it too
    flags = iter(args)
    for flag in flags:
        if flag == "--uncorrupted":
            put("misc_filters", "corrupted", {"option": "false"})
        elif flag == "--base":
            query["type"] = next(flags)
        elif flag == "--unique":
            query["name"] = next(flags)
            put("type_filters", "rarity", {"option": "unique"})
        elif flag == "--rarity":
            put("type_filters", "rarity", {"option": next(flags)})
        else:
            group, name, bound = RANGES[flag]
            put(group, name, {bound: json.loads(next(flags))})
    for stat, low in stats:
        filters = [{"id": i} if low is None else {"id": i, "value": {"min": low}} for i in stat_ids(stat)]
        if len(filters) == 1:
            query["stats"][0]["filters"] += filters
        else:
            query["stats"].append({"type": "count", "value": {"min": 1}, "filters": filters})
    return query


def trade_url(search_id: str) -> str:
    return f"https://www.pathofexile.com/trade2/search/poe2/{quote(trade_league())}/{search_id}"


def answer(total: int, url: str, lots: list[tuple[float, str, list[str]]]) -> dict:
    """What `price` needs of a search; lots: (amount, currency, mods). A lot in a currency without a rate is left out."""
    return {"total_matches": total, "trade_url": url, "sample_listings": [
        {"price_exalted": amount * search.rates[currency], "price_amount": amount, "price_currency": currency, "mods": mods}
        for amount, currency, mods in lots if currency in search.rates]}


def search(args: list[str], stats: list[tuple[str, float | None]]) -> dict:
    key = (*args, *stats)
    if key in search.done:
        if isinstance(search.done[key], Exception):
            raise search.done[key]
        return search.done[key]
    if search.ended:
        raise Unfinished(search.ended)
    query = make_query(args, stats)
    wait_turn()
    try:
        data = pob2.call("trade", "search", "--query", json.dumps({"query": query, "sort": {"price": "asc"}}), "--fetch", "10", "--league", trade_league())
    finally:
        for pace in PACES:
            if not pace.read():
                pace.count(time.time())
        save_spent()
    if data.get("total") is None:  # pob2 answers a refusal of the site with a link and no error
        if data.get("degradedReason") == "rate_limited" or data.get("httpStatus") == 429:
            raise RateLimited(max(60, max(pace.free_at for pace in PACES) - time.time()))
        raise (Rejected if data.get("httpStatus") == 400 or data.get("degradedReason") == "guest_complexity_cap" else RuntimeError)(str(data.get("errorMessage") or data.get("degradedReason") or "no answer of the trade site"))
    if data["queryPayload"]["query"]["stats"] != query["stats"]:
        raise Rejected("without a login pob2 sends only a simplified search")
    search.done[key] = answer(data["total"], data["searchUrl"] or data["tradeUrl"], [(x["priceAmount"], x["priceCurrency"], x["mods"]) for x in data["listings"] or []])
    return search.done[key]


search.next_at = 0.0
search.done = {}
search.rates = {"exalted": 1.0}  # currency -> Exalted
search.later = set()  # first search of every item after the current one
search.ended = ""  # why the page sent no more searches; set = none are sent from here either


def other_check(job: str) -> str | None:
    """Why a check must wait: another one runs, in the browser too, or the site blocks the searches. An offer for the same items does not count."""
    with contextlib.suppress(OSError, ValueError, KeyError):
        held = json.loads(RUNNING.read_text(encoding="utf-8"))
        if held["until"] > time.time() and held["job"] != job:
            return f"{held['why']}, until {datetime.fromtimestamp(held['until']):%H:%M} at most"
    return None


def hold(seconds: float, why: str, job: str | None = None) -> None:
    with contextlib.suppress(OSError):
        RUNNING.write_text(json.dumps({"job": job, "until": time.time() + seconds, "why": why}), encoding="utf-8")


def release(job: str | None = None) -> None:
    with contextlib.suppress(OSError, ValueError, KeyError):
        if json.loads(RUNNING.read_text(encoding="utf-8"))["job"] == job:
            RUNNING.unlink()


def page_time(searches: int) -> float:
    """Seconds for that many searches in the browser if nobody else uses the limits."""
    times: list[float] = []
    for _ in range(searches):
        times.append(max([times[-1] + GAP if times else 0.0, *(times[-n] + seconds + 1 for seconds, n in PAGE_LIMITS.items() if len(times) >= n)]))
    return times[-1] if times else 0.0


def page_item(p: dict, job: dict) -> dict | None:
    """The searches of an item for the page; an unknown stat is kept for `price`, which meets it again. None = nothing to search."""
    queries = []
    for stats in attempts(p):
        try:
            query = make_query(p["args"], stats)
        except StatNotFound as e:
            job["searches"].append([p["args"], stats, None, e.names])
            rest = without(p, e.names)
            return page_item(rest, job) if rest else None
        job["searches"].append([p["args"], stats, query, []])
        queries.append(query)
    anoints = p["stats"] and p["stats"][0][1] is None
    return {"enough": 1e9 if anoints else MIN_LOTS, "query": queries[0], "more": [{k: v for k, v in q.items() if v != queries[0].get(k)} for q in queries[1:]]}


def offer_page(plans: list[dict], job_id: str, seconds: float) -> Path:
    """Writes the page script with the searches of these items, and the same searches for `take_found`."""
    job = {"id": job_id, "searches": []}
    items = [x for p in plans if "skip" not in p and (x := page_item(p, job))]
    rows = ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in items)  # an item per line: agents cut long lines
    filled = re.sub(r"const JOB = null;.*", lambda _: f"const JOB = {{league: {json.dumps(trade_league())}, items: [\n{rows}\n]}};", PAGE_SCRIPT.read_text(encoding="utf-8"), count=1)
    JOB.parent.mkdir(parents=True, exist_ok=True)
    JOB.write_text(json.dumps(job), encoding="utf-8")
    script = JOB.with_name("sell-search.js")
    script.write_text(re.sub(r"^ *//.*\n", "", filled, flags=re.M), encoding="utf-8")  # the agent copies the text: no comments of ours
    hold(seconds + 900, "another check is given to the browser", job_id)
    return script


def site_mods(item: dict) -> list[str]:
    """Mod lines of a lot as the site sends it, in the words of pob2: [Physical|Physical] is a link, all but explicit mods are marked."""
    lines = []
    for kind in ("enchant", "rune", "implicit", "fractured", "explicit", "desecrated", "crafted"):
        for mod in item.get(f"{kind}Mods") or []:
            text = mod if isinstance(mod, str) else str(mod.get("description") or "")
            lines.append(re.sub(r"\[(?:[^\]|]*\|)?([^\]]*)\]", r"\1", text).strip() + ("" if kind == "explicit" else f" ({kind})"))
    return list(dict.fromkeys(lines))


def take_found(file: Path, job_id: str) -> None:
    """Puts what the page has found into `search.done`, as if it was searched here."""
    found = json.loads(file.read_text(encoding="utf-8"))
    job = json.loads(JOB.read_text(encoding="utf-8")) if JOB.exists() else {}
    if job.get("id") != job_id:
        sys.exit("ERROR: the last searches given to the browser were for other items")
    answers = [answer(f["total"], trade_url(f["id"]),
                      [(x["listing"]["price"]["amount"], x["listing"]["price"]["currency"], site_mods(x["item"])) for x in f["lots"]
                       if x["listing"].get("price") and x["listing"].get("fee") is not None]) for f in found["found"]]
    for args, stats, query, names in job["searches"]:
        key = (*args, *map(tuple, stats))
        if names:
            search.done[key] = StatNotFound(names)
        elif query == found["rejected"]:
            search.done[key] = Rejected(found["stopped"])
        else:  # by the query itself: a copying mistake in an id would give 0 lots without an error
            search.done |= {key: a for f, a in zip(found["found"], answers) if f["query"] == query}
    search.ended = found["stopped"] if found["stopped"] != "done" else "the page did not make this search: its text was not copied exactly"
    load_spent()
    known = PACES[0].windows["unlisted", UNLISTED[1]][1]
    known[:] = sorted({*known, *found["times"]})  # the same requests fill the limits without a login
    save_spent()
    release(job_id)
    if found["until"]:
        search.ended += f", wait {math.ceil((found['until'] - time.time()) / 60)} min"
        hold(found["until"] - time.time(), "the trade site blocks the searches")


def exalted_rates() -> dict[str, float]:
    """Exalted per Divine and per Chaos, the dearest first; `search` gets the rates of all currencies."""
    run = subprocess.run(["uv", "--directory", str(BRAIN), "run", "poe2", "econ", "rates", "--no-cache", "--json"], capture_output=True, text=True, encoding="utf-8")
    try:
        rates = json.loads(run.stdout)["rates"]
        search.rates = {c: float(x) for c, x in rates["rates_in_exalted"].items()}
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


def attempts(p: dict) -> list[list]:
    """Stat filters of each search of an item, in order; the last ones are needed only when lots are few."""
    return tries(p["stats"])[:MAX_SEARCHES - 1] + [[]] if p.get("unique") and p["stats"] else tries(p["stats"])


def without(p: dict, names: list[str]) -> dict | None:
    """The item without the stats the trade site does not know; None = nothing left that makes its price."""
    stats = [x for x in p["stats"] if x[0] not in names]
    return p | {"stats": stats, "left_out": [*p.get("left_out", []), *names]} if stats or p.get("unique") else None


def price(p: dict, rates: dict[str, float] | None = None) -> list[str]:
    """`rates` (exalted_rates): live Divine/Chaos rates for showing lots and verdicts in listing currencies."""
    lines, asked = [], []

    def ask(x: dict) -> str:
        return f"{x['price_amount']:g} {x['price_currency']}" if rates else f"{x['price_exalted']:.3g} ex"

    for stats in attempts(p):
        try:
            data = search(p["args"], stats)
        except StatNotFound as e:
            rest = without(p, e.names)
            return price(rest, rates) if rest else [f"  => NO PRICE: the trade site does not know its mods, check it by hand: {', '.join([*p.get('left_out', []), *e.names])}"]
        except Unfinished as e:
            if lines:
                e.add_note("\n".join(["  => NOT FINISHED, found so far:", *lines]))
            raise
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
        word = "UNCLEAR" if p.get("left_out") else "SELL" if low >= SELL_MIN_EX else "VENDOR" if high < SELL_MIN_EX else "UNCLEAR"
        verdict = f"{word} (sell_min_ex {SELL_MIN_EX:g}): quick sale ~{low:.3g}" + (f"-{high:.3g}" if high > low else "") + " ex"
        for currency, rate in (rates or {}).items():
            if high >= rate:
                verdict += f" = ~{low / rate:.3g}" + (f"-{high / rate:.3g}" if high > low else "") + f" {currency}"
    if p["keep"]:
        verdict += f" | KEEP candidate ({p['keep']}): only if the build uses this base and mods"
    if p.get("open"):
        lines.insert(0, f"  OPEN slots: {p['open']}: a buyer can craft there, a lot without them is no cap")
    if p.get("left_out"):
        lines.insert(0, f"  searched without mods the trade site does not know, check by hand: {', '.join(p['left_out'])}")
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
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)  # an agent reads the lots while the check runs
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
    found = next((a[8:] for a in sys.argv if a.startswith("--found=")), None)
    job_id = hashlib.sha1("\0".join(texts).encode()).hexdigest()
    rates = None
    if not parse_only:
        if not found and (busy := other_check(job_id)):
            sys.exit(f"ERROR: {busy}")
        try:
            rates = exalted_rates()
        except RuntimeError as e:
            sys.exit(f"ERROR: {e}")
        print("; ".join(f"1 {c} = {r:.4g} ex" for c, r in rates.items()))
        todo = [[(*p["args"], *stats) for stats in attempts(p)] for p in plans[start - 1:] if "skip" not in p]
        low, high = len({x[0] for x in todo}), len({key for x in todo for key in x})
        load_spent()
        for pace in PACES:
            pace.read()
        usual = (low + high) // 2  # some items need one search, some all of theirs
        if found:
            take_found(Path(found), job_id)
        elif "--no-browser" not in sys.argv and duration(usual, low) - usual * GAP > 30:
            again = f"--from={start} " if start > 1 else ""
            try:
                script = offer_page(plans[start - 1:], job_id, page_time(high))
            except RuntimeError as e:
                sys.exit(f"ERROR: {e}")
            print(f"{len(plans) - start + 1} items, {low}-{high} searches: {math.ceil(duration(low, low) / 60)}-{math.ceil(duration(high, low) / 60)} min without a login, "
                  f"{math.ceil(page_time(low) / 60)}-{math.ceil(page_time(high) / 60)} min in a browser tab where the user is logged in to the trade site.\n"
                  f"NOTHING SEARCHED YET. Run the whole text of {script} in such a tab, then price the download: {again}--found=<sell-search.json>. Not possible: {again}--no-browser")
            return
        elif high * GAP > 60:
            print(f"{len(plans) - start + 1} items, {low}-{high} searches: {math.ceil(duration(low, low) / 60)}-{math.ceil(duration(high, low) / 60)} min, "
                  "longer if the app or the user searches too")
    try:
        price_all(plans, start, rates, parse_only)
    finally:
        if price_all.no_price:
            print(f"No price: {', '.join(price_all.no_price)}")
        if not parse_only and not found:
            release()


def price_all(plans: list[dict], start: int, rates: dict[str, float] | None, parse_only: bool) -> None:
    price_all.no_price = []
    refused = False  # the last search: twice in a row is the site, not the item
    for i, p in list(enumerate(plans))[start - 1:]:
        print(f"{i + 1}/{len(plans)}. {p['name']}" + (f" | now {p['own']}" if p["own"] else ""))
        if "skip" in p:
            print(f"  => NO PRICE: {p['skip']}")
            price_all.no_price += [] if parse_only else [f"{i + 1}. {p['name']}"]
        elif parse_only:
            print(f"  {' '.join(p['args'])} | {p['stats']} | own: {p.get('lines')} | keep: {p['keep']}")
        else:
            search.later = {(*x["args"], *attempts(x)[0]) for x in plans[i + 1:] if "skip" not in x}
            try:
                lines, refused = price(p, rates), False
            except RuntimeError as e:
                if refused or not isinstance(e, Rejected):
                    for found in getattr(e, "__notes__", []):
                        print(found)
                    sys.exit(f"ERROR: {e}\nNot priced: {', '.join(x['name'] for x in plans[i:])}. Go on later with --from={i + 1}")
                lines, refused = [f"  => NO PRICE: the site refuses its search, check it by hand: {e}"], True
            print("\n".join(lines))
            if "=> NO PRICE" in lines[0]:
                price_all.no_price.append(f"{i + 1}. {p['name']}")


class FakeSite:
    """Stands in for the clock and for `subprocess.run`: counts requests as trade2 does and saves the headers as pob2 does."""
    SEARCH, FETCH = "search", "fetch"

    def __init__(self, headers: bool = True, others: int = 0, used: tuple[int, int] = (0, 0), refuse: tuple[str, int] | None = None,
                 bare_429: bool = False, block: float = 0, bad: tuple[str, ...] = (), dead: bool = False, search_limits: dict[int, int] = SEARCH_LIMITS):
        self.now = self.start = 1e9
        self.bad, self.dead = bad, dead  # bad: items whose search the site refuses with 400; dead: no answer at all
        self.headers, self.refuse, self.bare_429 = headers, refuse, bare_429  # refuse: 429 for the n-th request of a policy, bare: with Retry-After only
        self.limits = {self.SEARCH: search_limits | {UNLISTED[1]: UNLISTED[0]}, self.FETCH: FETCH_LIMITS}
        self.sent = {self.SEARCH: [], self.FETCH: []}
        count, ago = used
        self.others = [self.start - ago] * count + [self.start + i * 300 / others for i in range(others * 30)]  # searches of the app: before and during
        self.worst, self.refused_at = 0.0, None
        self.stats = []  # stat groups of the searches
        self.policies = {p: {"updatedAtSec": 0, "retryAfterEpochSec": 0, "rules": []} for p in self.limits}
        if count or block:
            self.save(self.SEARCH, block)

    def used(self, policy: str, seconds: int) -> int:
        times = self.sent[policy] + (self.others if policy == self.SEARCH else [])
        return sum(self.now - seconds < t <= self.now for t in times)

    def save(self, policy: str, block: float = 0) -> None:
        saved = self.policies[policy]
        if block:
            saved["retryAfterEpochSec"] = self.now + block
        if self.headers and not (block and self.bare_429):
            limits = {s: n for s, n in self.limits[policy].items() if s != UNLISTED[1]}
            saved |= {"updatedAtSec": self.now, "rules": [{"rule": "ip", "limits": [{"maxHits": n, "periodSec": s} for s, n in limits.items()],
                                                          "states": [{"curHits": self.used(policy, s), "periodSec": s, "activeTimeoutSec": 0} for s in limits]}]}
        LIMITS.write_text(json.dumps({"policies": self.policies}), encoding="utf-8")

    def request(self, policy: str) -> bool:
        self.now += 1
        self.sent[policy].append(self.now)
        self.worst = max([self.worst, *(self.used(policy, s) / n for s, n in self.limits[policy].items())])
        if self.worst > 1 or self.refuse == (policy, len(self.sent[policy])):
            self.refused_at = self.refused_at or self.now
            self.save(policy, 1800)
            return False
        if self.headers:
            self.save(policy)
        return True

    def sleep(self, seconds: float) -> None:
        self.now += seconds

    def run(self, cmd: list[str], **_) -> subprocess.CompletedProcess:
        def reply(**data) -> subprocess.CompletedProcess:
            return subprocess.CompletedProcess(cmd, 0, json.dumps({"ok": True, **data}), "")

        if "rates" in cmd:
            return reply(rates={"divine_exalted": 300, "chaos_exalted": 20, "rates_in_exalted": {"exalted": 1, "divine": 300, "chaos": 20}})
        if "stats" in cmd:
            text = cmd[cmd.index("stats") + 1]
            kind = "enchant" if text.startswith("Allocates ") else "explicit"
            ids = [] if "Unknown" in text else [f"{kind}.stat_1|7"] if kind == "enchant" else [text, f"{text} 2"] if "Spirit" in text else [text]
            return reply(entries=[{"id": i, "groupType": kind, "text": text} for i in ids] + [{"id": "x", "groupType": kind, "text": f"{text} in Map"}])
        query = json.loads(cmd[cmd.index("--query") + 1])["query"]
        self.stats.append(query["stats"])
        sent = self.request(self.SEARCH)
        if self.dead:
            return reply(total=None, degradedReason="http_error", errorMessage="ConnectError")
        if query.get("name") in self.bad:
            return reply(total=None, degradedReason="http_error", httpStatus=400, errorMessage="Invalid query")
        if not (sent and self.request(self.FETCH)):
            return reply(total=None, degradedReason="rate_limited", httpStatus=429)
        lot = {"priceAmount": 7, "priceCurrency": "exalted", "mods": ["a mod"]}
        return reply(total=3, searchUrl=trade_url("q"), listings=[lot] * 3, queryPayload={"query": query})  # few lots: every item needs all its searches


def run_tests() -> int:
    global JOB, LIMITS, PACES, POE2BRAIN_DB, RUNNING, SELL_MIN_EX, SPENT
    SELL_MIN_EX = 5.0  # not the one of the user: the made-up lots cost 7
    new_paces, failed, real_run = copy.deepcopy(PACES), 0, subprocess.run

    def check(name: str, ok: bool) -> None:
        nonlocal failed
        failed += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {name}")

    def price_lots(names: list[str], rolls: tuple[int, ...] = (2,), after: FakeSite | None = None, flags: tuple[str, ...] = ("--no-browser",), **site) -> tuple[FakeSite, str, str]:
        """(site, printed text, error) of a check of Uniques, or of whole item texts; high rolls of each in turn, 0-2 = 1-3 searches. `after`: a second run on the same site."""
        global PACES
        mods = [f"{{ Unique Modifier }}\n+{30 + i}(10-{30 + i}) to {x}\n" for i, x in enumerate(("Strength", "Dexterity"))]
        out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        if not after:
            for file in LIMITS.parent.iterdir():
                file.unlink()
        with contextlib.redirect_stdout(out):
            PACES = copy.deepcopy(new_paces)
            search.next_at, search.done, search.ended, stat_ids.known = 0.0, {}, "", {}
            items = LIMITS.with_name("items.txt")
            items.write_text("\n".join(n if "\n" in n else f"Item Class: Rings\nRarity: Unique\n{n}\nGold Ring\n--------\nItem Level: 80\n--------\n{''.join(mods[:rolls[i % len(rolls)]])}" for i, n in enumerate(names)), encoding="utf-8")
            fake = after or FakeSite(**site)
            subprocess.run, time.time, time.sleep, sys.argv = fake.run, lambda: fake.now, fake.sleep, ["sell_check.py", *flags, str(items)]
            error = ""
            try:
                main()
            except SystemExit as e:
                error = str(e)
        return fake, out.buffer.getvalue().decode("utf-8").replace("\r", ""), error

    def lots(count: int) -> list[str]:
        return [f"Ring {i}" for i in range(1, count + 1)]

    tmp = tempfile.TemporaryDirectory()
    LIMITS = Path(tmp.name) / "limits.json"
    bases = tempfile.TemporaryDirectory()
    POE2BRAIN_DB = Path(bases.name) / "bases.db"
    with contextlib.closing(sqlite3.connect(POE2BRAIN_DB)) as con, con:
        con.execute("create table base_items as select 'Gold Ring' as name, 1 as is_live_poe2")
    SPENT, RUNNING, JOB = (LIMITS.with_name(x) for x in ("spent.json", "running.json", "job.json"))
    site, out, error = price_lots(lots(4), flags=())
    check("a short check keeps one search per GAP", not error and [b - a for a, b in zip(site.sent[site.SEARCH], site.sent[site.SEARCH][1:])] == [GAP] * 11)
    check("a short check prints no forecast", "searches:" not in out)
    mix = (0, 1, 2)
    site, out, error = price_lots(lots(10), mix, flags=())
    spent = len(site.sent[site.SEARCH])
    check(f"10 usual lots: {spent} searches in {(site.now - site.start) / 60:.1f} min without a pause, at most {site.worst:.0%}",
          not error and spent == 19 and "pause of" not in out and site.now - site.start < spent * GAP * 1.1 and site.worst <= 0.8)
    _, out, error = price_lots(lots(10), mix, after=site)
    check(f"the same right after it pauses: at most {site.worst:.0%}", not error and "pause of" in out and site.worst <= 0.8)
    for count in (30, 50):
        site, _, error = price_lots(lots(count), mix)
        check(f"{count} usual lots: {len(site.sent[site.SEARCH])} searches in {(site.now - site.start) / 60:.1f} min, at most {site.worst:.0%}", not error and site.worst <= 0.8)
    for count in (10, 30, 50):
        site, out, error = price_lots(lots(count))
        check(f"{count} lots: {count * 3} searches in {(site.now - site.start) / 60:.1f} min, at most {site.worst:.0%} of a limit",
              not error and len(site.sent[site.SEARCH]) == count * 3 and out.count("=> SELL") == count and site.worst <= 0.8)
    forecast = re.match(r"1 divine.*\n50 items, 50-150 searches: \d+-(\d+) min", out)
    check("a long check starts with a true forecast", forecast is not None and abs(int(forecast[1]) - (site.now - site.start) / 60) < 3)
    site, _, error = price_lots(lots(10), search_limits=SEARCH_LIMITS | {300: 10})
    check(f"headers stricter than the defaults: at most {site.worst:.0%}", not error and site.worst <= 0.8)
    site, _, _ = price_lots(lots(6))
    price_lots(lots(6), after=site)  # the first searches have already left the window of 5 minutes in the headers
    check(f"two runs in a row: at most {site.worst:.0%}", len(site.sent[site.SEARCH]) == 36 and site.worst <= 0.8)
    site, _, error = price_lots(lots(50), others=2)
    check(f"others on the same limits: at most {site.worst:.0%}", not error and site.worst <= 0.9)
    site, out, error = price_lots(lots(3), used=(19, 200))
    check("nearly full window: waits for room", not error and "pause of" in out and site.worst <= 0.8)
    site, _, error = price_lots(lots(1), used=(290, 400))
    check("full window of hours: stops, sends nothing", not site.sent[site.SEARCH] and "wait " in error)
    site, _, error = price_lots(lots(50), headers=False)
    check(f"no headers: {(site.now - site.start) / 60:.1f} min, at most {site.worst:.0%}", not error and site.worst <= 0.8)
    for policy in (FakeSite.SEARCH, FakeSite.FETCH):
        site, out, error = price_lots(lots(6), refuse=(policy, 8), bare_429=policy == FakeSite.SEARCH)
        check(f"429 on a {policy}: no more requests, nothing lost",
              site.refused_at == max(map(max, site.sent.values())) and out.count("=> SELL") == 2 and "NO PRICE" not in out
              and "3/6. Ring 3 / Gold Ring\n  => NOT FINISHED" in out and "wait 30 min" in error and "Not priced: Ring 3 / Gold Ring, Ring 4" in error and "--from=3" in error)
    site, _, error = price_lots(lots(3), block=900)
    check("a block in the saved state: sends nothing", not site.sent[site.SEARCH] and "wait 15 min" in error and "--from=1" in error)
    site, out, error = price_lots(["Ring 1", "Ring 2", "Ring 1"], rolls=(0,))
    check("equal items cost one search", not error and len(site.sent[site.SEARCH]) == 2 and out.count("=> SELL") == 3)

    def rare(name: str, *mods: str) -> str:
        affixes = "".join(f'{{ Prefix Modifier "X" (Tier: 1) }}\n+50(40-60) to maximum {x}\n' for x in mods if x != "Allocates")
        return f"Item Class: Rings\nRarity: Rare\n{name}\nGold Ring\n--------\nItem Level: 80\n--------\n{'Allocates Unknown' if 'Allocates' in mods else ''}\n--------\n{affixes}"

    mixed = ["Ring 1", rare("Half", "Life", "Unknown"), rare("None", "Unknown"), rare("Anoint", "Allocates"), "Ring 5"]
    end = "No price: 3. None / Gold Ring, 4. Anoint / Gold Ring\n"

    def judge(out: str, error: str) -> bool:
        """One line of each kind: priced, priced without a mod, not searched at all."""
        return not error and out.count("=> SELL") == 2 and out.count("=> UNCLEAR") == 1 and out.count("=> NO PRICE") == 2 and out.count("by hand: ") == 3 and out.endswith(end)

    site, out, error = price_lots(mixed, (0,))
    check("mods the site does not know: the others get a price", judge(out, error))
    site, out, error = price_lots([rare("Open", "Life", "Mana"), rare("Full", "Life", "Mana", "Spirit") + "".join('{ Suffix Modifier "Y" (Tier: 1) }\n' * 3)], (0,))
    check("open slots of a Rare are printed", not error and out.count("OPEN slots: ") == 1 and "OPEN slots: 1 prefix, 3 suffix" in out)
    anoint = "Item Class: Amulets\nRarity: Normal\nGold Ring\n--------\nItem Level: 80\n--------\nAllocates Deep Freeze\nAllocates Pure Power\n"
    site, out, error = price_lots([anoint], (0,))
    check("anoints are searched by whole ids", not error and out.count("=> SELL") == 1 and site.stats == [[{"type": "and", "filters": [{"id": "enchant.stat_1|7"}]}]] * 2 and len(site.sent[site.SEARCH]) == 2)
    site, out, error = price_lots([rare("Two ids", "Spirit")], (0,))
    check("a stat with two ids is searched by either", not error and [len(g["filters"]) for g in site.stats[0]] == [0, 2] and site.stats[0][1]["type"] == "count")
    site, out, error = price_lots([anoint], (0,), refuse=(FakeSite.SEARCH, 1))
    check("  429 there: no more requests", "wait 30 min" in error and len(site.sent[site.SEARCH]) == 1)
    site, out, error = price_lots(lots(4), (0,), bad=("Ring 2",))
    check("a search refused with 400 costs one item", not error and out.count("=> SELL") == 3 and out.endswith("No price: 2. Ring 2 / Gold Ring\n"))
    site, _, error = price_lots(lots(6), (0,), bad=tuple(lots(6)))
    check("the site refuses everything: stops at the second item", len(site.sent[site.SEARCH]) == 2 and "--from=2" in error)
    site, _, error = price_lots(lots(6), (0,), dead=True)
    check("a dead site: stops at the first search", len(site.sent[site.SEARCH]) == 1 and "ConnectError" in error and "--from=1" in error)

    found = LIMITS.with_name("sell-search.json")

    def page(names: list[str], flags: tuple[str, ...] = (), after: FakeSite | None = None, spoil: tuple[str, str] = ("", ""), **web) -> tuple[FakeSite, str, dict]:
        """(site, offer, report of the page) of the first half of the browser route."""
        offer_site, offer, _ = price_lots(names, mix, flags=flags, after=after)
        found.unlink(missing_ok=True)
        script = JOB.with_name("sell-search.js").read_text(encoding="utf-8").replace(*spoil, 1)
        run = real_run(["node", str(PAGE_SCRIPT.with_name("sell_search_test.js")), str(found), json.dumps({"start": offer_site.now} | web)], input=script, capture_output=True, text=True, encoding="utf-8")
        report = json.loads(run.stdout) if run.stdout else sys.exit(run.stderr)
        offer_site.now, offer_site.others = report["end"], report["sent"]  # one counter for both routes
        return offer_site, offer, report

    if not shutil.which("node"):
        print("SKIPPED the browser route: no node")
    else:
        for count in (30, 50):
            plain = re.sub(r"  \(pause.*\n", "", price_lots(lots(count), mix)[1]).split("\n", 2)[2]  # without the rates and the forecast
            site, offer, web = page(lots(count))
            check(f"browser, {count} usual lots: {len(web['sent'])} searches in {(web['end'] - web['sent'][0]) / 60:.1f} min, at most {web['worst']:.0%}",
                  web["status"]["stopped"] == "done" and web["worst"] <= 0.5 and not site.sent[site.SEARCH] and "NOTHING SEARCHED YET" in offer)
            check("  evaluate returns at once, progress is there", not web["first"]["stopped"] and web["again"]["items"] == f"0 of {count}")
            most = re.search(r"-(\d+) min in a browser", offer)
            check("  true forecast", most is not None and abs(int(most[1]) - (web["end"] - web["sent"][0]) / 60) < 2)
            check("  no names of sellers in the file", "SELLER" not in found.read_text(encoding="utf-8"))
            check("  nobody else starts a check meanwhile", "given to the browser" in price_lots(["Other"], after=site)[2])
            site, out, error = price_lots(lots(count), mix, after=site, flags=(f"--found={found}",))
            check("  the same verdicts as without a login, no more searches", not error and not site.sent[site.SEARCH] and out.split("\n", 1)[1] == plain)
            site, out, error = price_lots(lots(3), after=site)
            check(f"  the next check without a login waits for room: at most {site.worst:.0%}", not error and "pause of" in out)
        _, _, web = page(lots(30), total=20)
        check("browser, enough lots: one search per item", len(web["sent"]) == 30)
        start = 1e9
        user = [start + 60 + i * 15 for i in range(40)]  # 20 in 5 minutes
        _, _, web = page(lots(30), others=user)
        quiet = [t for t in web["sent"] if start + 360 < t < user[-1]]
        check(f"browser, the user searches too: {len(quiet)} searches of ours meanwhile, {(web['end'] - start) / 60:.1f} min, at most {web['worst']:.0%}", web["status"]["stopped"] == "done" and len(quiet) <= 6 and web["worst"] <= 0.7)
        _, _, web = page(lots(30), others=[start - 60] * 40)
        check("browser, the user took more than our share: one search, then a wait", web["status"]["stopped"] == "done" and web["sent"][1] - web["sent"][0] > 300)
        _, _, web = page(lots(30), others=[start - 7000] * 300)
        check("browser, our share of 6 hours is used up: stops", len(web["sent"]) == 1 and "limit of hours" in web["status"]["stopped"] and json.loads(found.read_text(encoding="utf-8"))["until"] == 0)
        for kind in ("search", "fetch"):
            site, _, web = page(lots(30), refuse=[kind, 20])
            check(f"browser, 429 on a {kind}: no more requests", web["sentAfterRefusal"] == 0 and "HTTP 429" in web["status"]["stopped"])
            site, out, error = price_lots(lots(30), mix, after=site, flags=(f"--found={found}",))
            check("  keeps what it has, says where to go on", out.count("=> SELL") == 10 and "--from=11" in error and "wait 30 min" in error and not site.sent[site.SEARCH])
            check("  nothing starts while the site blocks", "blocks the searches" in price_lots(lots(30), mix, after=site)[2])
            site.now += 1800
            site, offer, web = page(lots(30), flags=("--from=11",), after=site)
            _, out, error = price_lots(lots(30), mix, after=site, flags=("--from=11", f"--found={found}"))
            check("  goes on after it", not error and out.count("=> SELL") == 20 and "--from=11 --found" in offer)
        site, _, web = page(lots(30), login=False)
        check("browser, not logged in: stops after one search, saves nothing", len(web["sent"]) == 1 and not web["fetches"] and "not logged in" in web["status"]["stopped"] and not found.exists())
        check("  goes on without a login", not price_lots(lots(30), mix, after=site)[2])
        names = [*lots(30), *mixed]
        site, _, web = page(names)
        _, out, error = price_lots(names, mix, after=site, flags=(f"--found={found}",))
        check("browser, mods the site does not know: the others get a price", web["status"]["stopped"] == "done" and not error and out.count("=> SELL") == 32
              and out.count("=> UNCLEAR") == 1 and out.endswith("No price: 33. None / Gold Ring, 34. Anoint / Gold Ring\n"))
        site, _, web = page(lots(30), bad="Ring 1")
        _, out, error = price_lots(lots(30), mix, after=site, flags=(f"--found={found}",))
        check("browser, a search refused with 400: the page stops, the check goes on after that item", len(web["sent"]) == 1 and "No price: 1. Ring 1 / Gold Ring" in out and "--from=2" in error)
        site, _, _ = page(lots(30), spoil=('"Ring 2"', '"Ring 9999"'))
        check("browser, a mistake in the copied text is seen", "not copied exactly" in price_lots(lots(30), mix, after=site, flags=(f"--found={found}",))[2])
    tmp.cleanup()
    bases.cleanup()
    print(f"{failed} failed" if failed else "all pass")
    return 1 if failed else 0


def test_live() -> int:
    """One real search; its lots must carry both mods."""
    exalted_rates()
    load_spent()
    anoint = "anoint Deep Freeze"
    try:
        found = search(["--rarity", "rare"], [("# to maximum Life", 10), (anoint, None)])
    finally:
        release()
    lots = [x["mods"] for x in found["sample_listings"]]
    ok = bool(lots) and "|" in stat_ids(anoint)[0] and all(any("to maximum Life" in m for m in x) and any("Allocates Deep Freeze" in m for m in x) for x in lots)
    print(f"{'ok' if ok else 'FAIL'}: {found['total_matches']} lots, the first: {' / '.join(lots[0]) if lots else '-'}\n{found['trade_url']}")
    return 0 if ok else 1


if __name__ == "__main__":
    if sys.argv[1:] == ["--test"]:
        sys.exit(run_tests())
    if sys.argv[1:] == ["--test-live"]:
        sys.exit(test_live())
    try:
        main()
    except FileNotFoundError as e:  # a new player: say which file is not there yet instead of a traceback
        sys.exit(f"ERROR: {e}. What is not filled in yet: py scripts/check_setup.py")
