"""How many passive points ahead are worth planning, from the XP each level needs and the character's own pace.

Minutes for level L = XP(L -> L+1) / (pace * base XP of the area's monsters * level adjustment).
Pace = that same formula solved for the last WINDOW levels in Client.txt, so gear, map content and deaths are in it.
Only minutes inside combat areas count: a gap over BREAK_MIN between log lines, or time in town, is no play at all, so
days without the game change nothing. Horizon = levels that fit in BUDGET_H of such play, from 1 to MAX_POINTS.

Numbers and formulas: https://www.poe2wiki.net/wiki/Experience (covers 1.0.0), XP table also https://poe2db.tw/us/Experience
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import datetime

MAX_POINTS = 5
BUDGET_H = 8  # hours inside areas: the only number chosen by judgement
WINDOW = 3  # checked at every level-up of one character's log: 3 hit the levels really gained most often
BREAK_MIN = 5  # 5, 10 or 20 give the same pace within 1%
DEFAULT_PACE = 100  # no finished level in the log yet; measured paces: 15-40 in the campaign, 80-270 in maps

# XP from level N to N+1, N = 1..99: differences of the total XP, the same on both sites
NEED = [int(x) for x in """
525 1235 2021 3403 5002 7138 10053 13804 18512 24297 31516 39878 50352 62261 76465 92806 112027 133876 158538 187025
218895 255366 295852 341805 392470 449555 512121 583857 662181 747411 844146 949053 1064952 1192712 1333241 1487491
1656447 1841143 2046202 2265837 2508528 2776124 3061734 3379914 3723676 4099570 4504444 4951099 5430907 5957868 6528910
7153414 7827968 8555414 9353933 10212541 11142646 12157041 13252160 14441758 15731508 17127265 18635053 20271765 22044909
23950783 26019833 28261412 30672515 33287878 36118904 39163425 42460810 46024718 49853964 54008554 58473753 63314495
68516464 74132190 80182477 86725730 93748717 101352108 109524907 118335069 127813148 138033822 149032391 160890604
173648795 187372170 202153736 218041909 235163399 253547862 273358532 294631836 317515914""".split()]
# XP of a normal monster of level 1..80, the same above 80 (level 32 has no wiki value: interpolated)
BASE = [int(x) for x in """
17 18 20 24 31 43 57 75 96 120 150 181 219 261 308 358 416 482 549 623 704 796 881 968 1093 1232 1377 1541 1715 1902 2110
2329 2572 2833 3108 3404 3722 4038 4382 4730 5109 5519 5934 6389 6870 7373 7903 8478 9067 9703 10380 11091 11843 12619
13459 14343 15264 16253 17278 18374 19518 20735 22001 23355 24494 25211 26020 28634 31491 34639 38100 41931 46103 50688
55765 61373 67522 74226 81664 100000""".split()]

TIME_RE = re.compile(r"\d{4}/\d\d/\d\d \d\d:\d\d:\d\d")
AREA_RE = re.compile(r'Generating level (\d+) area "([^"]+)"')
NO_COMBAT_RE = re.compile(r"town|hideout", re.I)


def monster_xp(level: int, area: int) -> float:
    """XP of a normal monster of the area's level for a character of this level."""
    over = level - area if level >= area else max(0, area - level - min(7, 3 + level // 16))
    gap = max(((level + 5) / (level + 5 + over ** 2.5)) ** 1.3, 0.01)
    high = 0.985 ** max(level - 65, 0) * 0.925 ** max(level - 90, 0) * 0.53 ** max(level - 95, 0)
    return BASE[min(area, 80) - 1] * gap * high


def played(log: str, name: str) -> dict[int, Counter]:
    """{character level: minutes by area level}; the last one is the level in progress."""
    level_re = re.compile(rf": {re.escape(name)} \([\w ]+\) is now level (\d+)")
    out: dict[int, Counter] = {}
    level = prev = area = None
    for line in log.splitlines():
        if not TIME_RE.match(line):
            continue
        now = datetime.strptime(line[:19], "%Y/%m/%d %H:%M:%S")
        if level and area and (gap := (now - prev).total_seconds() / 60) <= BREAK_MIN:
            out[level][area] += gap
        prev = now
        if m := AREA_RE.search(line):
            area = None if NO_COMBAT_RE.search(m[2]) else int(m[1])
        elif m := level_re.search(line):
            level = int(m[1])
            out[level] = Counter()
    return out


def horizon(log: str, name: str, level: int) -> tuple[int, list[float], str]:
    """(points ahead worth planning, hours to each of the next MAX_POINTS levels one by one, how it was measured)."""
    if level >= 100:
        return 0, [], "level 100: no more points from levels"
    minutes = played(log, name)
    work = {lv: sum(t * monster_xp(lv, a) for a, t in areas.items()) for lv, areas in minutes.items()}
    done = [lv for lv in sorted(work) if lv < level and work[lv]][-WINDOW:]
    pace = sum(NEED[lv - 1] for lv in done) / sum(work[lv] for lv in done) if done else DEFAULT_PACE
    recent = sum((minutes[lv] for lv in done[-1:]), Counter()) + minutes.get(level, Counter())
    area = recent.most_common(1)[0][0] if recent else min(level, 80)
    hours = []
    for lv in range(level, min(level + MAX_POINTS, 100)):
        left = NEED[lv - 1] - (pace * work.get(level, 0) if lv == level else 0)
        # areas below the top maps grow with the character
        hours.append(max(left, 0) / (pace * monster_xp(lv, max(area, min(area + lv - level, 80)))) / 60)
    points = sum(sum(hours[:i + 1]) <= BUDGET_H for i in range(len(hours)))
    source = f"pace {pace:.0f} from levels {done[0]}-{done[-1]}" if done else f"default pace {DEFAULT_PACE}, no finished level in the log"
    return max(points, 1), hours, f"{source}, area level {area}"
