"""Identify PoE2 1x1 stash/currency/inventory items on a screenshot using official trade2 icons,
read their stack counts (top-left digits) and tiers/levels (bottom-right Roman numerals).

Usage:
  py scripts/identify_stash.py --fetch                       # download icons from data/stash-icons/static.json
  py scripts/identify_stash.py <screenshot.png>              # identify all 1x1 items (all groups)
  py scripts/identify_stash.py <screenshot.png> --groups Currency,Runes,Essences,Forgemarks,UncutGems
  py scripts/identify_stash.py <screenshot.png> --json       # machine-readable result
  py scripts/identify_stash.py <screenshot.png> --write currency|stash
                                                             # replace that part of user/character/stash.json
                                                             #   (refuses a currency stack that lost a digit vs the cache
                                                             #   and occupied cells with nothing recognized; --force)
  py scripts/identify_stash.py --test                        # regression test on data/stash-icons/fixtures
  py scripts/identify_stash.py --harvest-glyphs              # rebuild glyphs.json from labelled fixtures
  py scripts/identify_stash.py --cut-icons <row.png> "A,B"   # icons for items renamed in game before static.json
                                                             #   (one row of stash cells, left to right; renames.json)

Source: https://www.pathofexile.com/api/trade2/data/static (saved to data/stash-icons/static.json).
"""

from __future__ import annotations

import datetime
import hashlib
import json
import sys
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import cv2
import numpy as np

import pob_calc

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "data" / "stash-icons"
IMG_DIR = DIR / "img"
STATIC_JSON = DIR / "static.json"
CHARMS_JSON = DIR / "charms.json"
TABLETS_JSON = DIR / "tablets.json"
RENAMES_JSON = DIR / "renames.json"
_renames = json.loads(RENAMES_JSON.read_text(encoding="utf-8"))
RENAMES = _renames["names"]  # old static name -> in-game name
LOCAL_ICONS = _renames.get("icons", {})  # in-game name -> icon cut from a screenshot (data/stash-icons/local/)
GLYPHS_JSON = DIR / "glyphs.json"
FIXTURES = DIR / "fixtures"
STASH_JSON = ROOT / "user" / "character" / "stash.json"
MIN_SCORE = 0.78
NEAR_MISS = 0.60  # with a 0.10 lead: a catalog icon that missed acceptance (non-catalog items lead by <= 0.07)
RIVALS = 0.20  # candidates this close on shape are decided by colour_error()
MIN_COLOUR_LEAD = 1.2  # the right icon beats the next one by >= 1.49 times in all fixtures; less = UNSURE
OCCUPIED_V50 = 20  # median brightness: highlighted (occupied) cell 28+, empty cell 5-11
MIN_BRIGHTNESS_RATIO = 0.55  # cell p97 brightness / icon p97: dimmed empty Currency Tab slots ~0.3, dark real icons ~0.85+
ICON_TO_PITCH = 0.97  # icon size / measured cell pitch on a stash tab
PAD = 48  # border so icons cut by the screenshot edge still fit a full template

DEFAULT_GROUPS = [
    "Currency",
    "Runes",
    "Essences",
    "Forgemarks",
    "UncutGems",
    "Charms",
    "Abyss",
    "Expedition",
    "Delirium",
    "Breach",
    "Ritual",
    "Vaal",
    "Verisium",
    "Fragments",
    "Waystones",
    "Tablets",
]

NO_COUNT_GROUPS = {"UncutGems", "Charms", "Waystones", "Tablets", "Fragments"}  # the rest always show a stack count, even 1

# stash.json section per group for --write stash (other groups go to stash.<group lower-case>)
STASH_SECTIONS = {
    "Runes": "runes",
    "Forgemarks": "forgemarks",
    "Abyss": "abyss",
    "Essences": "essences",
    "UncutGems": "uncut_gems",
    "Charms": "charms",
}


def imread(path: str | Path, flags: int) -> np.ndarray | None:
    """cv2.imread that opens any path: on Windows OpenCV itself fails on a non-ASCII one (Cyrillic user name)."""
    try:
        data = np.fromfile(path, np.uint8)
    except OSError:
        return None
    return cv2.imdecode(data, flags) if data.size else None


def img_filename(image_path: str) -> str:
    ext = ".webp" if image_path.lower().endswith(".webp") else ".png"
    return hashlib.sha1(image_path.encode("utf-8")).hexdigest()[:12] + ext


def icon_path(image_path: str) -> Path:
    return DIR / image_path if image_path.startswith("local/") else IMG_DIR / img_filename(image_path)


def load_static(groups: list[str] | None = None) -> list[dict]:
    if not STATIC_JSON.exists():
        sys.exit(f"missing {STATIC_JSON}")
    data = json.loads(STATIC_JSON.read_text(encoding="utf-8"))
    wanted = set(groups) if groups else set(DEFAULT_GROUPS)
    out = []
    for g in data.get("result") or []:
        gid = g.get("id")
        if gid not in wanted:
            continue
        for e in g.get("entries") or []:
            if e.get("image"):
                name = RENAMES.get(e["text"], e["text"])
                out.append({"group": gid, "id": e["id"], "text": name, "image": e["image"]})
                if name in LOCAL_ICONS:  # new in-game icon; the old one stays for older screenshots
                    out.append({"group": gid, "id": e["id"], "text": name, "image": LOCAL_ICONS[name]})
    for gid, path in (("Charms", CHARMS_JSON), ("Tablets", TABLETS_JSON)):
        if gid not in wanted or not path.exists():
            continue
        for e in json.loads(path.read_text(encoding="utf-8")):
            if e.get("url"):
                out.append({"group": gid, "id": e["id"], "text": e["text"], "image": e["url"]})
    return out


def fetch(groups: list[str] | None = None) -> int:
    entries = load_static(groups)
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    unique = {e["image"]: icon_path(e["image"]) for e in entries if not e["image"].startswith("local/")}
    todo = [(url, p) for url, p in unique.items() if not p.exists()]
    if not todo:
        print(f"OK: all {len(unique)} unique icons already present in {IMG_DIR}")
        return 0

    def dl(url: str, path: Path) -> str | None:
        try:
            full = url if url.startswith("http") else "https://web.poecdn.com" + url
            req = urllib.request.Request(full, headers={"User-Agent": "Mozilla/5.0"})
            path.write_bytes(urllib.request.urlopen(req, timeout=20).read())
            return None
        except Exception as ex:
            return f"{url}: {ex}"

    errs = []
    with ThreadPoolExecutor(max_workers=12) as ex:
        futs = [ex.submit(dl, u, p) for u, p in todo]
        for f in as_completed(futs):
            err = f.result()
            if err:
                errs.append(err)
    print(f"Fetched {len(todo) - len(errs)}/{len(todo)} new icons ({len(unique)} total unique in {IMG_DIR})")
    if errs:
        for e in errs[:5]:
            print("  ERR:", e)
        return 1
    return 0


def load_refs(groups: list[str] | None = None) -> list[dict]:
    entries = load_static(groups)
    refs, by_image = [], {}
    for e in entries:
        p = icon_path(e["image"])
        if not p.exists():
            sys.exit(f"missing {p.name}: run with --fetch")
        if e["image"] in by_image:
            by_image[e["image"]]["names"].append(e["text"])
            continue
        im = imread(p, cv2.IMREAD_UNCHANGED)
        if im is None or im.ndim < 3 or im.shape[2] < 4:
            continue
        h, w = im.shape[:2]
        if not (0.75 <= w / h <= 1.33):
            continue
        mask = (im[:, :, 3] > 180).astype(np.uint8) * 255
        # Mask out the stack count (top-left, wide enough for 3-digit counts on stackables) and Roman numeral (bottom-right)
        count_w = 0.45 if e["group"] in NO_COUNT_GROUPS else 0.65
        mask[: int(h * 0.28), : int(w * count_w)] = 0
        mask[int(h * 0.72) :, int(w * 0.70) :] = 0
        if e["group"] == "UncutGems":  # room for XVIII
            mask[int(h * 0.66) :, int(w * 0.28) :] = 0
        if e["group"] == "Tablets":  # uses left, 2 digits
            mask[int(h * 0.66) :, int(w * 0.50) :] = 0
        if "Wombgift" in e["text"]:  # level, bottom-left
            mask[int(h * 0.66) :, : int(w * 0.55)] = 0
        v = cv2.cvtColor(im[:, :, :3], cv2.COLOR_BGR2HSV)[:, :, 2]
        ref = {
            "group": e["group"],
            "names": [e["text"]],
            "bgr": im[:, :, :3],
            "mask": mask,
            "v97": max(1.0, float(np.percentile(v[im[:, :, 3] > 180], 97))),
        }
        by_image[e["image"]] = ref
        refs.append(ref)
    return refs


def text_mask(shot: np.ndarray) -> np.ndarray:
    """Pixels of in-game overlay text: near-white strokes with a black outline right next to them."""
    hsv = cv2.cvtColor(shot, cv2.COLOR_BGR2HSV)
    white = (hsv[:, :, 2] > 165) & (hsv[:, :, 1] < 70)
    dark = (hsv[:, :, 2] < 60).astype(np.uint8)
    near_dark = cv2.dilate(dark, np.ones((3, 3), np.uint8), iterations=2) > 0
    return (white & near_dark).astype(np.uint8) * 255


def detect_blobs(shot: np.ndarray) -> tuple[list[tuple[int, int, int, int]], np.ndarray]:
    """Detect bright occupied item regions (ignoring dimmed empty Currency Tab slots)."""
    hsv = cv2.cvtColor(shot, cv2.COLOR_BGR2HSV)
    s, v = hsv[:, :, 1], hsv[:, :, 2]
    fg = ((v > 88) | ((s > 75) & (v > 60))).astype(np.uint8) * 255
    # Erase long thin UI border lines (>160px) before closing so items never glue to stash borders
    h_lines = cv2.morphologyEx(fg, cv2.MORPH_OPEN, np.ones((1, 160), np.uint8))
    v_lines = cv2.morphologyEx(fg, cv2.MORPH_OPEN, np.ones((160, 1), np.uint8))
    fg = cv2.subtract(fg, cv2.bitwise_or(h_lines, v_lines))
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))

    num, _, stats, _ = cv2.connectedComponentsWithStats(fg)
    img_h, img_w = shot.shape[:2]
    blobs = []
    for i in range(1, num):
        x, y, w, h, area = stats[i]
        if w < 18 or h < 18 or area < 180:
            continue
        if w > img_w * 0.85 and h > img_h * 0.85:
            continue
        blobs.append((int(x), int(y), int(w), int(h)))
    return blobs, v


def calibrate_icon_size(shot: np.ndarray, blobs: list[tuple[int, int, int, int]], refs: list[dict]) -> int:
    """Find the on-screen 1x1 icon size: from single-cell blob sizes when there are enough of them
    (merged multi-cell blobs and score-based scale tests are unreliable on full stash tabs),
    otherwise by testing a few candidate scales on the clearest blobs."""
    single = [max(b[2], b[3]) for b in blobs if max(b[2], b[3]) <= 110]
    if len(single) >= 5:
        return int(np.percentile(single, 75))

    cands = sorted(
        blobs,
        key=lambda b: (0 if 0.65 <= b[2] / b[3] <= 1.55 else 1, -min(b[2], b[3])),
    )[:5]
    if not cands:
        return 68

    coarse_z = 22
    coarse_refs = [
        (
            cv2.resize(r["bgr"], (coarse_z, coarse_z), interpolation=cv2.INTER_AREA),
            cv2.resize(r["mask"], (coarse_z, coarse_z), interpolation=cv2.INTER_NEAREST),
        )
        for r in refs
    ]
    img_h, img_w = shot.shape[:2]
    test_sizes = [44, 52, 60, 66, 72, 78, 86, 94]
    size_scores = {z: 0.0 for z in test_sizes}

    for x, y, w, h in cands:
        cx, cy = x + w // 2, y + h // 2
        for z in test_sizes:
            half = int(z * 0.72) + 4
            crop = shot[max(0, cy - half) : min(img_h, cy + half), max(0, cx - half) : min(img_w, cx + half)]
            if crop.shape[0] < z or crop.shape[1] < z:
                continue
            k = coarse_z / z
            small = cv2.resize(
                crop,
                (max(coarse_z + 2, int(round(crop.shape[1] * k))), max(coarse_z + 2, int(round(crop.shape[0] * k)))),
                interpolation=cv2.INTER_AREA,
            )
            best = max(
                float(np.nan_to_num(cv2.matchTemplate(small, t, cv2.TM_CCOEFF_NORMED, mask=m), nan=-1).max())
                for t, m in coarse_refs
            )
            if best > 0.72:
                size_scores[z] += best

    best_z = max(test_sizes, key=lambda z: size_scores[z])
    return best_z if size_scores[best_z] > 0 else 68


def split_blobs(blobs: list[tuple[int, int, int, int]], icon_z: int) -> list[tuple[int, int, int, int]]:
    """Split merged multi-cell blobs into 1x1 cell boxes; drop boxes too thin to hold an icon
    (tab bars, frame slivers)."""
    cells = []
    for x, y, w, h in blobs:
        nx = max(1, round(w / (icon_z * 1.02))) if w > icon_z * 1.45 else 1
        ny = max(1, round(h / (icon_z * 1.02))) if h > icon_z * 1.45 else 1
        cw, ch = w / nx, h / ny
        if min(cw, ch) < icon_z * 0.45:
            continue
        for iy in range(ny):
            for ix in range(nx):
                cells.append((int(x + ix * cw), int(y + iy * ch), int(cw), int(ch)))
    return cells


def grid_edges(shot: np.ndarray, axis: int) -> tuple[list[int], float]:
    """Cell border positions along one axis (0 = x, 1 = y) and the cell pitch, measured from the grid lines of a
    stash tab; ([], 0) without evenly spaced lines. Lines are thin ridges along most of the shot; at small UI
    scales some fade, so a line may be missing: the pitch bridges it."""
    g = shot.max(axis=2).astype(np.int16)
    if axis == 0:
        g = g.T
    size = g.shape[0]
    ridge = np.zeros(g.shape, bool)
    ridge[3:-3] = g[3:-3] - np.maximum(g[:-6], g[6:]) >= 3
    lines: list[int] = []
    for i in np.where(ridge.mean(axis=1) >= 0.55)[0]:
        if not lines or i - lines[-1] > 4:
            lines.append(int(i))
    best: tuple[int, int, float] = (0, 0, 0.0)  # lines hit, first line, pitch
    for k, a in enumerate(lines):
        for b in lines[k + 1 :]:
            if not 30 <= b - a <= 140:
                continue
            last, steps, hits, step = b, 1, 2, float(b - a)
            for n in lines:
                m = round((n - last) / step)
                if n > last and m >= 1 and abs(n - last - m * step) <= 2:
                    last, steps, hits = n, steps + m, hits + 1
                    step = (last - a) / steps  # the pitch can be fractional: refine it over the whole run
            if hits >= 3 and hits >= 0.7 * (steps + 1) and hits > best[0]:
                best = (hits, a, step)
                end = last
    if not best[0]:
        return [], 0
    _, start, pitch = best
    edges = [round(start + i * pitch) for i in range(round((end - start) / pitch) + 1)]
    # the outermost cells end at the tab frame (1-3 px off the step) or at the edge of the crop
    near = lambda pos: any(abs(pos - b) <= 0.12 * pitch for b in (0, size, *lines))
    if near(start - pitch):
        edges.insert(0, round(start - pitch))
    if near(end + pitch):
        edges.append(round(end + pitch))
    if edges[0] >= pitch or size - edges[-1] >= pitch:  # part of the shot is not covered: its items would be lost
        return [], 0
    return edges, pitch


def grid_cells(shot: np.ndarray) -> tuple[list[tuple[int, int, int, int]], int]:
    """(occupied cells of a stash tab, cell pitch), or ([], 0) when the shot has no regular grid (Currency Tab)."""
    (xs, px), (ys, py) = grid_edges(shot, 0), grid_edges(shot, 1)

    def single(size: int, p: float) -> list[int]:  # a crop one cell high (or wide) has no lines along that side
        return [round((size - p) / 2), round((size + p) / 2)] if p and abs(size - p) <= 0.15 * p else []

    if not xs:
        xs, px = single(shot.shape[1], py), py
    if not ys:
        ys, py = single(shot.shape[0], px), px
    if not xs or not ys or abs(px - py) > 0.03 * px:  # cells are square
        return [], 0
    pitch = round((px + py) / 2)
    v = shot.max(axis=2)
    m = max(2, pitch // 14)  # skip the border lines
    return [(x, y, pitch, pitch) for y in ys[:-1] for x in xs[:-1]
            if np.median(v[max(0, y + m) : y + pitch - m, max(0, x + m) : x + pitch - m]) >= OCCUPIED_V50], pitch


# Slot centres of the Currency Tab (px, any origin: only their relative places matter). The game never moves them.
SLOT = 70  # slot side
CURRENCY_SLOTS = [
    *((x, y) for y in (79, 169, 259, 349, 439) for x in (71, 152, 233)),  # Transmutation ... Chaos, 3 tiers each
    *((x, y) for y in (79, 169) for x in (341, 431, 521)), (386, 259), (476, 259),
    (629, 79), (710, 79), (791, 79), (791, 169), (611, 286), (701, 286), (791, 286), (701, 376), (791, 376), (791, 493),
    *((x, 610) for x in (296, 386, 476, 566)),  # shards
    *((x, y) for y in (709, 790) for x in (188, 269, 350, 431, 512, 593, 674)),  # free slots
]


def navy_mask(shot: np.ndarray) -> np.ndarray:
    """Background of occupied slots: the game paints it navy, empty slots stay grey."""
    b, g, r = (c.astype(np.int16) for c in cv2.split(shot))
    return ((b >= 20) & (b <= 70) & (b - r >= 12) & (b - g >= 12)).astype(np.uint8)


def occupied_slots(navy: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Slot-sized navy squares. An icon that covers most of its slot can break the square: see currency_cells."""
    navy = cv2.morphologyEx(navy, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    num, _, stats, _ = cv2.connectedComponentsWithStats(navy)
    return [tuple(int(a) for a in s[:4]) for s in stats[1:num] if 50 <= s[2] <= 100 and 50 <= s[3] <= 100]


def currency_cells(navy: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Occupied slots of the Currency Tab: the visible squares give the offset of the slot map, then every slot of
    the map is checked by its navy rim (occupied >= 0.43, empty <= 0.06). [] when the shot does not fit the map."""
    seen = [(x + w / 2, y + h / 2) for x, y, w, h in occupied_slots(navy)]
    best: list[tuple[float, float]] = []
    for ox, oy in ((x - sx, y - sy) for x, y in seen for sx, sy in CURRENCY_SLOTS):
        fit = [(x - sx, y - sy) for x, y in seen for sx, sy in CURRENCY_SLOTS
               if abs(x - sx - ox) <= 2 and abs(y - sy - oy) <= 2]
        best = max(best, fit, key=len)
    if len(best) < 3 or len(best) < len(seen):
        return []
    dx, dy = np.median(np.array(best), axis=0)
    cells = []
    for sx, sy in CURRENCY_SLOTS:
        x, y = round(sx + dx - SLOT / 2), round(sy + dy - SLOT / 2)
        slot = navy[max(0, y) : y + SLOT, max(0, x) : x + SLOT]
        if min(slot.shape) < 0.85 * SLOT:  # outside a partial shot
            continue
        rim = np.ones(slot.shape, bool)
        rim[7:-7, 7:-7] = False
        if slot[rim].mean() >= 0.25:
            cells.append((x, y, SLOT, SLOT))
    return cells


# ---------- overlay text (stack counts, Roman numerals) ----------

GLYPH_H = 18  # glyph templates are stored with the glyph body this tall (px), plus a 2px outline margin scaled alike
GLYPH_MIN_SCORE = 0.72
GLYPH_SCALES = (0.9, 1.0, 1.1, 1.2, 1.3)  # x harvested glyph height
GLYPH_MIN_BRIGHT = 180  # min(B,G,R) of overlay text strokes is ~230+; icon highlights in that channel stay lower
TEXT_KINDS = {"count": "0123456789", "tier": "IVX"}
ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10,
         "XI": 11, "XII": 12, "XIII": 13, "XIV": 14, "XV": 15, "XVI": 16, "XVII": 17, "XVIII": 18, "XIX": 19, "XX": 20}


def text_boxes(cx: int, cy: int, z: int) -> dict[str, tuple[int, int, int, int]]:
    """Where the stack count (top-left) and the Roman numeral (bottom-right) of a 1x1 item are drawn.
    The boxes stay inside the item's own cell: the cell borders at +-0.5 icon read as '1' / 'I'."""
    return {
        "count": (cx - int(0.47 * z), cy - int(0.47 * z), cx + int(0.45 * z), cy - int(0.02 * z)),
        "tier": (cx - int(0.10 * z), cy, cx + int(0.47 * z), cy + int(0.47 * z)),
    }


def cell_text_boxes(x: int, y: int, p: int) -> dict[str, tuple[int, int, int, int]]:
    """The same two places in a measured cell (top-left corner, pitch). The game draws text at a fixed place of the
    cell, while a matched icon can be a few px off and cut a digit. On all fixtures the count reads the same with
    its left edge at 0-0.06 of the pitch, the numeral with its left edge at 0.22-0.30 and its right at 0.955-1."""
    return {
        "count": (x + round(0.03 * p), y + round(0.03 * p), x + round(0.93 * p), y + round(0.48 * p)),
        "tier": (x + round(0.26 * p), y + round(0.50 * p), x + round(0.97 * p), y + round(0.97 * p)),
    }


def clip_box(box: tuple[int, int, int, int], shape: tuple[int, ...]) -> tuple[int, int, int, int]:
    x0, y0, x1, y1 = box
    return max(0, x0), max(0, y0), min(shape[1], x1), min(shape[0], y1)


def segment_glyphs(tmask: np.ndarray, box: tuple[int, int, int, int], z: int) -> list[tuple[int, int, int, int]]:
    """Glyph boxes (absolute x, y, w, h) of one clean text line, left to right. Only used to harvest
    templates from labelled fixtures, where a wrong split is caught by comparing with the label length."""
    x0, y0, x1, y1 = clip_box(box, tmask.shape)
    num, _, stats, _ = cv2.connectedComponentsWithStats(tmask[y0:y1, x0:x1])
    comps = [stats[i][:4] for i in range(1, num) if 0.17 * z <= stats[i][3] <= 0.30 * z and stats[i][2] <= 0.25 * z]
    if not comps:
        return []
    tallest = max(comps, key=lambda s: s[3])
    rc = tallest[1] + tallest[3] / 2
    line = sorted((s for s in comps if abs(s[1] + s[3] / 2 - rc) <= 0.06 * z), key=lambda s: s[0])
    return [(x0 + x, y0 + y, w, h) for x, y, w, h in line]


def load_glyphs() -> dict:
    if not GLYPHS_JSON.exists():
        return {}
    data = json.loads(GLYPHS_JSON.read_text(encoding="utf-8"))
    out = {
        kind: {"ratio": d["ratio"], "chars": {ch: np.array(t, np.uint8) for ch, t in d["chars"].items()}}
        for kind, d in data.items()
    }
    # match only the glyph strokes and their dark outline: the icon showing through between strokes
    # (gold Exalted, blue Augmentation) must not change the score
    for kind in out.values():
        kind["masks"] = {ch: cv2.dilate((t >= GLYPH_MIN_BRIGHT).astype(np.uint8) * 255, np.ones((5, 5), np.uint8))
                         for ch, t in kind["chars"].items()}
    return out


def read_line(v_chan: np.ndarray, box: tuple[int, int, int, int], z: int, kind: dict, alphabet: str) -> str:
    """Read one line of overlay text by sliding glyph templates over the box (robust to icon pixels
    touching the glyphs, unlike splitting a binary mask into components). v_chan is min(B, G, R):
    white text is bright in it while coloured icon parts (blue Augmentation, gold Chaos) are dark."""
    x0, y0, x1, y1 = clip_box(box, v_chan.shape)
    region0 = v_chan[y0:y1, x0:x1]
    if region0.size == 0:
        return ""
    # text size relative to the icon differs between tabs (stash vs Currency tab): search several scales
    # at once and let the best-scoring glyph win each spot. Candidates are (score, x, y, w, h, char) in px.
    cands = []
    for f in GLYPH_SCALES:
        k = GLYPH_H / (kind["ratio"] * f * z)
        region = cv2.resize(region0, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_LINEAR)
        for ch in alphabet:
            t = kind["chars"].get(ch)
            if t is None or t.shape[0] > region.shape[0] or t.shape[1] > region.shape[1]:
                continue
            res = np.nan_to_num(cv2.matchTemplate(region, t, cv2.TM_CCOEFF_NORMED, mask=kind["masks"][ch]),
                                nan=-1, posinf=-1, neginf=-1)
            ys, xs = np.where(res >= GLYPH_MIN_SCORE)
            th, tw = t.shape
            # correlation ignores contrast, so also demand near-white strokes (a dim ridge on an icon is not text)
            cands += [(float(res[y, x]), x / k, y / k, tw / k, th / k, ch) for y, x in zip(ys, xs)
                      if region[y : y + th, x : x + tw].max() >= GLYPH_MIN_BRIGHT]
    cands.sort(reverse=True)
    free = lambda c, ps: all(min(c[1] + c[3], p[1] + p[3]) - max(c[1], p[1]) <= 0.35 * min(c[3], p[3]) for p in ps)
    picked: list[tuple] = []
    for c in cands:
        if free(c, picked):
            picked.append(c)
    if not picked:
        return ""
    # one line on the best glyph's baseline, split at gaps wider than half a glyph; keep the best glyph's group
    best = picked[0]
    bcy, bh = best[2] + best[4] / 2, best[4]
    line = sorted((p for p in picked if abs(p[2] + p[4] / 2 - bcy) <= 0.2 * bh), key=lambda p: p[1])
    groups, cur = [], [line[0]]
    for p in line[1:]:
        if p[1] - (cur[-1][1] + cur[-1][3]) > 0.5 * bh:
            groups.append(cur)
            cur = []
        cur.append(p)
    groups.append(cur)
    group = next(g for g in groups if best in g)
    return "".join(p[5] for p in group)


def read_text(v_chan: np.ndarray, item: dict, glyphs: dict) -> None:
    cell = item["cell"]
    boxes = cell_text_boxes(*cell) if cell else text_boxes(item["cx"], item["cy"], item["z"])
    s = read_line(v_chan, boxes["count"], item["z"], glyphs["count"], TEXT_KINDS["count"]) if "count" in glyphs else ""
    if not cell and not s and "count" in glyphs and item["group"] not in NO_COUNT_GROUPS:
        # the icon was located a few px too far right and the box cut the digit: look further left
        x0, y0, x1, y1 = boxes["count"]
        s = read_line(v_chan, (x0 - int(0.08 * item["z"]), y0, x1, y1), item["z"], glyphs["count"], TEXT_KINDS["count"])
    if not cell and item["group"] == "UncutGems":  # XVIII is wider than the box: a cut X reads as VIII
        x0, y0, x1, y1 = boxes["tier"]
        boxes["tier"] = (x0 - int(0.14 * item["z"]), y0, x1, y1)
    r = read_line(v_chan, boxes["tier"], item["z"], glyphs["tier"], TEXT_KINDS["tier"]) if "tier" in glyphs else ""
    item["count_text"], item["tier_text"] = s, r
    item["count"] = int(s) if s.isdigit() else 1
    item["tier"] = ROMAN.get(r)

def resolve_name(item: dict) -> str:
    """Pick the exact name when one icon serves several items (uncut gem levels, currency tiers)."""
    names, tier = item["names"], item.get("tier")
    if len(names) == 1:
        return names[0]
    if tier:
        for n in names:
            if n.endswith(f"(Level {tier})"):
                return n
        if tier <= len(names) and not any("(Level " in n for n in names):
            return names[tier - 1]
    if any("(Level " in n for n in names):
        return names[0].split(" (Level ")[0] + " (Level ?)"
    return names[0]


# ---------- detection ----------

def colour_error(crop: np.ndarray, ref: dict, box: tuple[int, int, int]) -> float:
    """Share of the cell's pixels the icon does not explain: 0 = the same picture, only darker or brighter."""
    x, y, z = box
    icon = cv2.resize(ref["bgr"], (z, z), interpolation=cv2.INTER_AREA)
    mask = cv2.resize(ref["mask"], (z, z), interpolation=cv2.INTER_NEAREST)
    inner = cv2.erode(mask, np.ones((3, 3), np.uint8))  # without the rim blended with the cell; thin charms have no inside
    keep = (inner if cv2.countNonZero(inner) >= 0.3 * cv2.countNonZero(mask) else mask) > 0
    a, b = (cv2.GaussianBlur(im.astype(np.float32), (5, 5), 0)[keep].ravel() for im in (crop[y:y + z, x:x + z], icon))
    return 1.0 - float(a @ b) ** 2 / max(float(a @ a) * float(b @ b), 1e-9)


def detect(path: str, groups: list[str] | None = None, refs: list[dict] | None = None,
           glyphs: dict | None = None) -> tuple[list[dict], int, int, list[tuple[int, int]]]:
    """Return (items, cells_checked, icon_size, unknown). Coordinates are in the original screenshot; unknown =
    centres of occupied cells where nothing was recognized (gear, an item missing from the catalog, a misread)."""
    shot = imread(path, cv2.IMREAD_COLOR)
    if shot is None:
        sys.exit(f"cannot read {path}")
    grid, pitch = grid_cells(shot)
    navy = navy_mask(shot)
    if not grid:
        grid, pitch = currency_cells(navy), SLOT
    occupied = grid or occupied_slots(navy)
    shot = cv2.copyMakeBorder(shot, PAD, PAD, PAD, PAD, cv2.BORDER_CONSTANT, value=(0, 0, 0))
    refs = refs if refs is not None else load_refs(groups)
    glyphs = glyphs if glyphs is not None else load_glyphs()
    clean = shot  # inpainting the text was tested and damages icons (Exalted 0.94 -> 0.77); masks cover it

    blobs, v_chan = detect_blobs(shot)
    text_chan = shot.min(axis=2)
    if not blobs:
        return [], 0, 0, []
    if grid:
        icon_z = round(pitch * ICON_TO_PITCH)
        cells = [(x + PAD, y + PAD, w, h) for x, y, w, h in grid]
    else:
        icon_z = calibrate_icon_size(clean, blobs, refs)
        cells = split_blobs(blobs, icon_z)

    coarse_z = 24
    coarse_refs = [
        (
            cv2.resize(r["bgr"], (coarse_z, coarse_z), interpolation=cv2.INTER_AREA),
            cv2.resize(r["mask"], (coarse_z, coarse_z), interpolation=cv2.INTER_NEAREST),
        )
        for r in refs
    ]
    fine_scales = sorted({max(24, icon_z + d) for d in (-6, -3, 0, 3)})
    fine_refs = {
        z: [
            (
                cv2.resize(r["bgr"], (z, z), interpolation=cv2.INTER_AREA),
                cv2.resize(r["mask"], (z, z), interpolation=cv2.INTER_NEAREST),
            )
            for r in refs
        ]
        for z in fine_scales
    }

    img_h, img_w = clean.shape[:2]
    refined_cache: dict[tuple[int, int], tuple[np.ndarray, np.ndarray]] = {}
    found = []
    for x, y, w, h in cells:
        cx, cy = x + w // 2, y + h // 2
        half = pitch // 2 + 5 if grid else int(max(fine_scales) * 0.72) + 6  # a measured cell: do not look at neighbours
        x0, y0 = max(0, cx - half), max(0, cy - half)
        x1, y1 = min(img_w, cx + half), min(img_h, cy + half)
        crop = clean[y0:y1, x0:x1]
        v_crop = v_chan[y0:y1, x0:x1]
        ch, cw = crop.shape[:2]

        # Stage 1: coarse pass at 24px -> top 20 candidates
        scale_k = coarse_z / max(icon_z, 1)
        small_crop = cv2.resize(
            crop,
            (max(coarse_z + 2, int(round(cw * scale_k))), max(coarse_z + 2, int(round(ch * scale_k)))),
            interpolation=cv2.INTER_AREA,
        )
        coarse_scores = []
        for i, (t, m) in enumerate(coarse_refs):
            res = cv2.matchTemplate(small_crop, t, cv2.TM_CCOEFF_NORMED, mask=m)
            coarse_scores.append((float(np.nan_to_num(res, nan=-1, posinf=-1, neginf=-1).max()), i))
        coarse_scores.sort(reverse=True)
        top_ids = [i for _, i in coarse_scores[:20]]

        # Stage 2: fine pass on top 20 candidates
        scores = []
        for i in top_ids:
            best_sc, best_box = -1.0, None
            for z in fine_scales:
                if z > ch or z > cw:
                    continue
                t, m = fine_refs[z][i]
                res = np.nan_to_num(cv2.matchTemplate(crop, t, cv2.TM_CCOEFF_NORMED, mask=m), nan=-1, posinf=-1, neginf=-1)
                _, sc, _, loc = cv2.minMaxLoc(res)
                if sc > best_sc:
                    best_sc = float(sc)
                    best_box = (loc[0], loc[1], z)
            scores.append((best_sc, i, best_box))
        scores.sort(reverse=True, key=lambda s: s[0])
        # Stage 2b: 1px scale refinement when coarse-step fine match is below 0.85
        # (thin-line icons like Charms drop sharply even 1-2px off true scale)
        if scores and scores[0][0] < 0.85:
            for idx in range(min(3, len(scores))):
                best_sc, i, best_box = scores[idx]
                if best_box is None:
                    continue
                bz = best_box[2]
                for d in (-2, -1, 1, 2):
                    z = bz + d
                    if z < 24 or z > ch or z > cw or z in fine_refs:
                        continue
                    key = (i, z)
                    if key not in refined_cache:
                        r = refs[i]
                        refined_cache[key] = (
                            cv2.resize(r["bgr"], (z, z), interpolation=cv2.INTER_AREA),
                            cv2.resize(r["mask"], (z, z), interpolation=cv2.INTER_NEAREST),
                        )
                    t, m = refined_cache[key]
                    res = np.nan_to_num(cv2.matchTemplate(crop, t, cv2.TM_CCOEFF_NORMED, mask=m), nan=-1, posinf=-1, neginf=-1)
                    _, sc, _, loc = cv2.minMaxLoc(res)
                    if sc > best_sc:
                        best_sc = float(sc)
                        best_box = (loc[0], loc[1], z)
                scores[idx] = (best_sc, i, best_box)
            scores.sort(reverse=True, key=lambda s: s[0])
        # Shape only shortlists: essences of one tier share it and differ in tint, which the shape score discards.
        rivals = [c for c in scores if c[2] is not None and scores[0][0] - c[0] < RIVALS]
        colour_lead = 99.0
        if len(rivals) > 1:
            errors = sorted((colour_error(crop, refs[c[1]], c[2]), k) for k, c in enumerate(rivals))
            colour_lead = errors[1][0] / max(errors[0][0], 1e-6)
            ranked = [rivals[k] for _, k in errors]
            scores = ranked + [c for c in scores if c not in ranked]
        top_sc, top_i, top_box = scores[0]
        sec_sc = max((c[0] for c in scores[1:]), default=0.0)
        # A clear winner (gap >= 0.15) is accepted from 0.62: thin charm icons score 0.65 on a highlighted cell.
        sure = top_sc >= MIN_SCORE or (top_sc >= 0.62 and top_sc - sec_sc >= 0.15)
        # Near miss on an occupied (highlighted) cell: keep it as UNSURE so --write refuses instead of dropping it.
        # Rings/jewels/idols that are not in the catalog also score ~0.60-0.68, but with gaps <= 0.07.
        near = (not sure and top_sc >= NEAR_MISS and top_sc - sec_sc >= 0.10
                and float(np.percentile(v_crop, 50)) >= OCCUPIED_V50)
        if (sure or near) and top_box is not None:
            bx, by, bz = top_box
            v_patch = v_crop[by : by + bz, bx : bx + bz]
            if near or (v_patch.size and float(np.percentile(v_patch, 97)) >= MIN_BRIGHTNESS_RATIO * refs[top_i]["v97"]):
                found.append({
                    "cx": x0 + bx + bz // 2,
                    "cy": y0 + by + bz // 2,
                    "cell": (x, y, pitch) if grid else None,
                    "z": bz,
                    "score": top_sc,
                    "ref": top_i,
                    "second": (scores[1][0], scores[1][1]),
                    "unsure": near or colour_lead < MIN_COLOUR_LEAD,
                    "colour_lead": colour_lead,
                })

    found.sort(key=lambda f: f["score"], reverse=True)
    dedup = []
    min_dist2 = (icon_z * 0.55) ** 2
    for f in found:
        if any((f["cx"] - d["cx"]) ** 2 + (f["cy"] - d["cy"]) ** 2 < min_dist2 for d in dedup):
            continue
        dedup.append(f)
    dedup.sort(key=lambda f: (round(f["cy"] / max(icon_z, 1)), f["cx"]))

    items = []
    for f in dedup:
        r1, r2 = refs[f["ref"]], refs[f["second"][1]]
        item = {"group": r1["group"], "names": r1["names"], "score": round(f["score"], 3),
                "cx": f["cx"], "cy": f["cy"], "cell": f["cell"], "z": icon_z,
                "colour_lead": round(f["colour_lead"], 2),
                "runner_up": short_name(r2["names"]), "runner_up_score": round(f["second"][0], 3)}
        read_text(text_chan, item, glyphs)
        item["name"] = ("UNSURE " if f["unsure"] else "") + resolve_name(item)
        item["cx"] -= PAD
        item["cy"] -= PAD
        items.append(item)
    centres = [(x + w // 2, y + h // 2) for x, y, w, h in occupied]
    unknown = [(cx, cy) for cx, cy in centres
               if not any(abs(it["cx"] - cx) < icon_z / 2 and abs(it["cy"] - cy) < icon_z / 2 for it in items)]
    return items, len(cells), icon_z, unknown


def short_name(names: list[str]) -> str:
    if len(names) == 1:
        return names[0]
    if len(names) > 3 and " (Level " in names[0]:
        return names[0].split(" (Level ")[0] + " (Level ?)"
    return " / ".join(names[:3]) + (f" (+{len(names) - 3})" if len(names) > 3 else "")


def summarize(items: list[dict]) -> dict[str, dict[str, int]]:
    """{group: {name: total count}}"""
    out: dict[str, Counter] = {}
    for it in items:
        out.setdefault(it["group"], Counter())[it["name"]] += it["count"]
    return {g: dict(sorted(c.items())) for g, c in sorted(out.items())}


def identify(path: str, groups: list[str] | None, as_json: bool) -> int:
    items, n_cells, icon_z, blank = detect(path, groups)
    if as_json:
        print(json.dumps({"icon_size": icon_z, "items": [
            {k: it[k] for k in ("group", "name", "count", "tier", "score", "cx", "cy", "runner_up", "runner_up_score")}
            for it in items], "unknown": blank}, ensure_ascii=False, indent=1))
        return 0 if items else 1
    if not items:
        print(f"No items matched (score >= {MIN_SCORE:.2f}, cells checked: {n_cells}, icon size: {icon_z}px)")
        return 1
    print(f"Matched {len(items)} items (cells checked: {n_cells}, icon size: {icon_z}px):")
    for n, it in enumerate(items, 1):
        cnt = f" x{it['count']}" if it["count_text"] else ""
        print(f"{n:2d}. [{it['group']}] {it['name']}{cnt}  score {it['score']:.3f}  at ({it['cx']},{it['cy']})"
              f"  | runner-up: {it['runner_up']} {it['runner_up_score']:.3f}")
    for x, y in blank:
        print(f"UNKNOWN: occupied cell at ({x},{y}), nothing recognized")
    print("Totals:")
    for g, names in summarize(items).items():
        print(f"  {g}: " + ", ".join(f"{n} {c}" for n, c in names.items()))
    return 0


# ---------- stash.json ----------

def write_stash(path: str, part: str, force: bool = False) -> int:
    if part not in ("currency", "stash"):
        sys.exit("--write needs 'currency' (Currency tab screenshot) or 'stash' (stash tab screenshot)")
    items, _, _, blank = detect(path)
    if not items:
        print("Nothing matched: stash.json not changed")
        return 1
    unknown = [it for it in items if "(Level ?)" in it["name"] or it["name"].startswith("UNSURE ") or it["count_text"].count("?")
               or (not it["count_text"] and it["group"] not in NO_COUNT_GROUPS
                   and "Wombgift" not in it["name"])]  # a Wombgift shows its level (bottom-left), not a count
    if unknown:
        for it in unknown:
            print(f"UNREADABLE: {it['name']} count '{it['count_text']}' tier '{it['tier_text']}' at ({it['cx']},{it['cy']})")
        print("stash.json not changed")
        return 1
    if blank:
        for x, y in blank:
            print(f"UNKNOWN: occupied cell at ({x},{y}), nothing recognized")
        if not force:
            print("stash.json not changed; look at these cells: a misread -> fix the script, "
                  "gear or another item the catalog lacks -> rerun with --force")
            return 1
    totals = summarize(items)
    data = json.loads(STASH_JSON.read_text(encoding="utf-8")) if STASH_JSON.exists() else {}
    # a digit hidden by the icon behind it reads 25 as 2: refuse a stack that lost a digit against the cache
    if part == "currency" and not force:
        old = data.get("currency", {}).get("items", {})
        new = {n: c for names in totals.values() for n, c in names.items()}
        lost = [(n, old[n], c) for n, c in new.items() if old.get(n, 0) >= 10 and c * 10 <= old[n]]
        if lost:
            for n, o, c in lost:
                print(f"SUSPECT: {n} {o} -> {c} (lost a digit?)")
            print("stash.json not changed; rerun with --force if these counts are real")
            return 1
    now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    if part == "currency":
        # everything on the Currency tab, incl. league items it holds (e.g. Forgemarks)
        data["currency"] = {"updated_at": now, "items": {n: c for names in totals.values() for n, c in names.items()}}
        ignored = []
    else:
        stash = {"updated_at": now}
        for g, names in totals.items():
            if g != "Currency":
                stash[STASH_SECTIONS.get(g, g.lower())] = names
        data["stash"] = stash
        ignored = ["Currency"] if "Currency" in totals else []
    STASH_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"stash.json: {part} replaced from {Path(path).name}")
    for g, names in totals.items():
        mark = " (ignored)" if g in ignored else ""
        print(f"  {g}{mark}: " + ", ".join(f"{n} {c}" for n, c in names.items()))
    if part == "stash":  # uncut gems decide which gem upgrades PoB measures
        pob_calc.warm()
    return 0


# ---------- fixtures ----------

def fixture_pairs() -> list[tuple[Path, dict]]:
    return [(p, json.loads(p.with_suffix(".json").read_text(encoding="utf-8")))
            for p in sorted(FIXTURES.glob("*.png")) if p.with_suffix(".json").exists()]


def run_tests() -> int:
    glyphs = load_glyphs()
    failed = 0
    pairs = fixture_pairs()
    keys = [tuple(exp.get("groups") or DEFAULT_GROUPS) for _, exp in pairs]
    refs = {key: load_refs(list(key)) for key in set(keys)}
    with ThreadPoolExecutor(pob_calc.CORES) as pool:
        results = list(pool.map(lambda png, key: detect(png, list(key), refs[key], glyphs), [p for p, _ in pairs], keys))
    for (png, exp), (items, _, _, blank) in zip(pairs, results):
        got = Counter((it["name"], it["count"]) for it in items)
        want = Counter((RENAMES.get(e["name"], e["name"]), e.get("count", 1)) for e in exp["items"])
        if got == want and len(blank) == exp.get("unknown", 0):
            print(f"PASS {png.name} ({sum(want.values())} items)")
            continue
        failed += 1
        print(f"FAIL {png.name}")
        if len(blank) != exp.get("unknown", 0):
            print(f"   unknown cells: {blank}, expected {exp.get('unknown', 0)}")
        for (n, c), k in sorted((want - got).items()):
            print(f"   missing: {n} x{c}" + (f" (x{k} items)" if k > 1 else ""))
        for (n, c), k in sorted((got - want).items()):
            print(f"   extra:   {n} x{c}" + (f" (x{k} items)" if k > 1 else ""))
    print(f"{len(pairs) - failed}/{len(pairs)} fixtures pass")
    return 1 if failed or not pairs else 0


def harvest_glyphs() -> int:
    """Rebuild glyphs.json from fixtures: every expected item with 'at' and a count_text / tier_text label
    gives glyph samples; each character's template is the mean of its samples."""
    samples: dict[str, dict[str, list[np.ndarray]]] = {k: {} for k in TEXT_KINDS}
    ratios: dict[str, list[float]] = {k: [] for k in TEXT_KINDS}
    for png, exp in fixture_pairs():
        shot = imread(png, cv2.IMREAD_COLOR)
        shot = cv2.copyMakeBorder(shot, PAD, PAD, PAD, PAD, cv2.BORDER_CONSTANT, value=(0, 0, 0))
        tmask = text_mask(shot)
        v = shot.min(axis=2)  # text channel: white text stays bright, coloured icons go dark
        z = exp["icon_size"]
        for e in exp["items"]:
            if "at" not in e:
                continue
            boxes = text_boxes(e["at"][0] + PAD, e["at"][1] + PAD, z)
            for kind in TEXT_KINDS:
                text = e.get(f"{kind}_text", "")
                if not text:
                    continue
                segs = segment_glyphs(tmask, boxes[kind], z)
                if len(segs) != len(text):
                    continue
                for ch, (x, y, w, h) in zip(text, segs):
                    ratios[kind].append(h / z)
                    k = GLYPH_H / h
                    patch = v[y - 2 : y + h + 2, x - 2 : x + w + 2]
                    samples[kind].setdefault(ch, []).append(
                        cv2.resize(patch, (max(3, round((w + 4) * k)), GLYPH_H + round(4 * k)), interpolation=cv2.INTER_AREA))
    out = {}
    for kind, chars in samples.items():
        if not chars:
            continue
        tmpl = {}
        for ch, ps in chars.items():
            w = int(np.median([p.shape[1] for p in ps]))
            h = int(np.median([p.shape[0] for p in ps]))
            mean = np.mean([cv2.resize(p, (w, h)).astype(np.float32) for p in ps], axis=0)
            tmpl[ch] = np.round(mean).astype(int).tolist()
        out[kind] = {"ratio": round(float(np.median(ratios[kind])), 4), "chars": dict(sorted(tmpl.items()))}
        print(f"{kind}: glyph height {out[kind]['ratio']} x icon; "
              + ", ".join(f"{ch} {len(ps)}" for ch, ps in sorted(chars.items())))
    missing = [ch for kind, abc in TEXT_KINDS.items() for ch in abc if ch not in out.get(kind, {}).get("chars", {})]
    GLYPHS_JSON.write_text(json.dumps(out, separators=(",", ":")) + "\n", encoding="utf-8")
    if missing:
        print("no samples for: " + " ".join(missing))
        return 1
    return 0


def cut_icons(path: str, names: list[str]) -> int:
    """Save icons for items whose official icon is not out yet: the screenshot is one row of len(names)
    stash cells, left to right. Alpha = item pixels (same foreground rule as detect_blobs)."""
    shot = imread(path, cv2.IMREAD_COLOR)
    if shot is None:
        sys.exit(f"cannot read {path}")
    h, w = shot.shape[:2]
    cell = w // len(names)
    (DIR / "local").mkdir(exist_ok=True)
    for i, name in enumerate(names):
        side = min(cell, h) - 6  # square, centred in the cell, without cell borders (non-square shifts the match)
        x0, y0 = i * cell + (cell - side) // 2, (h - side) // 2
        crop = shot[y0 : y0 + side, x0 : x0 + side]
        hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
        fg = (((hsv[:, :, 2] > 88) | ((hsv[:, :, 1] > 75) & (hsv[:, :, 2] > 60))) * 255).astype(np.uint8)
        fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        rel = f"local/{name.lower().replace(' ', '-')}.png"
        cv2.imencode(".png", np.dstack([crop, fg]))[1].tofile(DIR / rel)
        LOCAL_ICONS[name] = rel
        print(f"{name}: {rel} ({crop.shape[1]}x{crop.shape[0]})")
    _renames["icons"] = LOCAL_ICONS
    RENAMES_JSON.write_text(json.dumps(_renames, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


def main() -> int:
    pob_calc.limit_load()
    cv2.setNumThreads(pob_calc.CORES)
    args = sys.argv[1:]
    groups = None
    if "--groups" in args:
        idx = args.index("--groups")
        groups = [g.strip() for g in args[idx + 1].split(",") if g.strip()]
        args = args[:idx] + args[idx + 2 :]
    if not args:
        sys.exit(__doc__)
    if args[0] == "--fetch":
        return fetch(groups)
    if args[0] == "--test":
        cv2.setNumThreads(1)  # run_tests has its own threads
        return run_tests()
    if args[0] == "--harvest-glyphs":
        return harvest_glyphs()
    if args[0] == "--cut-icons":
        return cut_icons(args[1], [n.strip() for n in args[2].split(",")])
    if "--write" in args:
        idx = args.index("--write")
        part = args[idx + 1] if idx + 1 < len(args) else ""
        return write_stash(args[0], part, "--force" in args)
    return identify(args[0], groups, "--json" in args)


if __name__ == "__main__":
    sys.exit(main())
