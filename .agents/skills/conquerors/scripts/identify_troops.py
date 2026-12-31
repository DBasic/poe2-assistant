"""Identify PoE 2 Conquerors of Wraeclast troop portraits and unit counts on screenshots
using the official portraits in .agents/skills/conquerors/icons/. A card that fits no portrait clearly is UNKNOWN.

Usage:
  py .agents/skills/conquerors/scripts/identify_troops.py <img.png> --mode mission|army|reserve|army+reserve|battlefield [--json] [--write] [--force]
  py .agents/skills/conquerors/scripts/identify_troops.py --merge <army1.png> <army2.png> [...] [--json] [--write] [--force]
  py .agents/skills/conquerors/scripts/identify_troops.py --test

Modes:
  mission      - Mission prep popup (auto-locates floating 2x4 Enemy grid anywhere on the Atlas)
  army         - Your Army panel (2x4 grid: Row I top, Row II bottom)
  reserve      - Reserve Troops panel (4x4 grid)
  army+reserve - Both Your Army (2x4) and Reserve Troops (4x4) on one screenshot
  battlefield  - Battlefield deployment screen (bottom-left 2x4 Your Army bar with fixed stack counts)
  --merge      - Reads Your Army from the first image and merges scrolled Reserve Troops across all images,
                 automatically deduplicating overlapping rows.
  --write      - Saves recognized Your Army + Reserve Troops to user/character/army.json.
                 Refuses (exit 1) on any UNKNOWN card, unread count, Power sum that differs from the screen or cut Reserve list,
                 unless --force is passed.
"""

from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

SKILL_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = SKILL_DIR.parent.parent.parent
DATA_DIR = SKILL_DIR / "data"
ICON_DIR = SKILL_DIR / "icons"
UI_DIR = DATA_DIR / "ui"
FIXTURES_DIR = SKILL_DIR / "fixtures"
TROOPS_JSON = DATA_DIR / "troops.json"
DIGITS_JSON = DATA_DIR / "digits.json"
BADGE_RANK1_PNG = DATA_DIR / "badge_rank1.png"
BADGE_RANK2_PNG = DATA_DIR / "badge_rank2.png"
BADGE_PLACED_PNG = DATA_DIR / "badge_placed.png"
SIEGE_FRAME_PNG = DATA_DIR / "siege_frame.png"
ARMY_JSON = REPO_ROOT / "user" / "character" / "army.json"

# A card shows the official portrait itself, zoomed and cropped by the game: the zoom is fixed per troop (0.77-1.17 of
# the card width in all fixtures, the same on every screen). So the portrait is searched at every zoom for the middle of
# the card, which has no border, count box, rank badge or placed tick.
CARD_W = 64  # cards and portraits are compared at this card width...
COARSE_W = 32  # ...after a cheap pass at this one picks the candidates
ZOOMS = [round(0.60 * 1.03**i, 4) for i in range(25)]
COARSE_KEEP = 8
# Measured on every labelled card: the right troop scores >= 0.79 and leads by >= 0.148; when its portrait is missing,
# the best wrong one leads by <= 0.103. Anything between is reported as UNKNOWN, never guessed.
MIN_SCORE = 0.74
MIN_LEAD = 0.125
POWER_DIGIT_SCALES = (1.15, 1.2, 1.25, 1.3, 1.35, 1.4, 1.45, 1.5)  # army Power font / count font: smaller from 5 digits up
EMPTY_V50 = 30  # median brightness of a slot: empty (dark weapon drawing) <= 19, with a card >= 40


def limit_load() -> None:
    root_scripts = REPO_ROOT / "scripts"
    if str(root_scripts) not in sys.path:
        sys.path.insert(0, str(root_scripts))
    try:
        import pob_calc
        pob_calc.limit_load()
    except Exception:
        pass


def imread(path: Path) -> np.ndarray | None:
    """cv2.imread that opens any path: on Windows OpenCV itself fails on a non-ASCII one (Cyrillic user name)."""
    try:
        data = np.fromfile(path, np.uint8)
    except OSError:
        return None
    return cv2.imdecode(data, cv2.IMREAD_COLOR) if data.size else None


class Portrait:
    """Official portrait of one troop, resized on demand to a card width and zoom."""

    def __init__(self, troop: dict, image: np.ndarray) -> None:
        self.troop, self.image = troop, image
        self.sizes: dict[tuple[int, int], np.ndarray] = {}

    def at(self, width: int, dims: int) -> np.ndarray:
        if (width, dims) not in self.sizes:
            height = round(width * self.image.shape[0] / self.image.shape[1])
            im = cv2.resize(self.image, (width, height), interpolation=cv2.INTER_AREA)
            self.sizes[width, dims] = im if dims == 3 else cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        return self.sizes[width, dims]

    def score(self, roi: np.ndarray, width: int) -> float:
        im = self.at(width, roi.ndim)
        if im.shape[0] < roi.shape[0] or im.shape[1] < roi.shape[1]:
            return -1.0
        return float(cv2.minMaxLoc(cv2.matchTemplate(im, roi, cv2.TM_CCOEFF_NORMED))[1])


def load_templates() -> list[Portrait]:
    out = []
    for t in json.loads(TROOPS_JSON.read_text(encoding="utf-8"))["troops"]:
        im = imread(ICON_DIR / t["icon_file"])
        if im is None:
            sys.exit(f"missing portrait {t['icon_file']}: run fetch_conquerors.py")
        out.append(Portrait(t, im))
    return out


def load_digits() -> dict[str, np.ndarray]:
    if not DIGITS_JSON.exists():
        return {}
    raw = json.loads(DIGITS_JSON.read_text(encoding="utf-8"))
    return {k: np.array(v, dtype=np.float32) for k, v in raw.items()}


def load_badge(path: Path) -> np.ndarray | None:
    if not path.exists():
        return None
    return imread(path)


def load_rank_badges() -> list[tuple[int, np.ndarray]]:
    out = []
    for rank, path in ((2, BADGE_RANK2_PNG), (1, BADGE_RANK1_PNG)):
        im = load_badge(path)
        if im is not None:
            out.append((rank, im))
    return out


def _gold_mask(bgr: np.ndarray, min_v: int = 140) -> np.ndarray:
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    return ((hsv[:, :, 2] > min_v) & (hsv[:, :, 1] > 35) & (hsv[:, :, 0] >= 10) & (hsv[:, :, 0] <= 35)).astype(np.uint8) * 255


def detect_rank(cell_bgr: np.ndarray, badge_tmpl: list[tuple[int, np.ndarray]] | np.ndarray | None, grid_name: str, ui_scale: float) -> int:
    """Detect top-left gold rank/tier chevron badge on a troop card (1 or 2 = badged, 0 = standard)."""
    if badge_tmpl is None:
        return 0
    badges = [(1, badge_tmpl)] if isinstance(badge_tmpl, np.ndarray) else badge_tmpl
    if not badges:
        return 0
    h, w = cell_bgr.shape[:2]
    roi = cell_bgr[0:int(h * 0.35), 0:int(w * 0.32)]
    scale = ui_scale * (0.80 if grid_name == "mission" else 1.0)
    for rank, tmpl in badges:
        tw = max(6, int(round(tmpl.shape[1] * scale)))
        th = max(6, int(round(tmpl.shape[0] * scale)))
        if roi.shape[0] < th or roi.shape[1] < tw:
            continue
        rt = cv2.resize(tmpl, (tw, th), interpolation=cv2.INTER_AREA)
        mask = _gold_mask(rt, min_v=140)
        mask_px = int((mask > 0).sum())
        if mask_px < 10:
            continue
        res = cv2.matchTemplate(roi, rt, cv2.TM_CCOEFF_NORMED, mask=mask)
        res = np.where(np.isfinite(res), res, 0.0)
        _, sc, _, loc = cv2.minMaxLoc(res)
        if sc < 0.72:
            continue
        mx, my = loc
        patch_gold = _gold_mask(roi[my:my + th, mx:mx + tw], min_v=160)
        if int(((patch_gold > 0) & (mask > 0)).sum()) >= mask_px * 0.55:
            return rank
    return 0


def detect_placed(cell_bgr: np.ndarray, placed_tmpl: np.ndarray | None, grid_name: str, ui_scale: float) -> bool:
    """Detect top-right gold checkmark overlay on already-placed Battlefield cards."""
    if placed_tmpl is None or grid_name != "battlefield":
        return False
    h, w = cell_bgr.shape[:2]
    roi = cell_bgr[0:int(h * 0.40), int(w * 0.60):]
    tw = max(6, int(round(placed_tmpl.shape[1] * ui_scale)))
    th = max(6, int(round(placed_tmpl.shape[0] * ui_scale)))
    if roi.shape[0] < th or roi.shape[1] < tw:
        return False
    rt = cv2.resize(placed_tmpl, (tw, th), interpolation=cv2.INTER_AREA)
    return float(cv2.matchTemplate(roi, rt, cv2.TM_CCOEFF_NORMED).max()) >= 0.75


def detect_siege_weapon(img: np.ndarray, siege_tmpl: np.ndarray | None, placed_tmpl: np.ndarray | None) -> dict:
    """Detect the dedicated Siege Weapon UI box above the bottom-left 2x4 Battlefield bar."""
    if siege_tmpl is None:
        return {"present": False, "placed": False}
    H = img.shape[0]
    s = H / 1125.0
    roi = img[max(0, int(H - 304 * s)):int(H - 270 * s), 0:int(120 * s)]
    tw = max(12, int(round(siege_tmpl.shape[1] * s)))
    th = max(6, int(round(siege_tmpl.shape[0] * s)))
    if roi.shape[0] < th or roi.shape[1] < tw:
        return {"present": False, "placed": False}
    rf = cv2.resize(siege_tmpl, (tw, th), interpolation=cv2.INTER_AREA)
    present = float(cv2.matchTemplate(roi, rf, cv2.TM_CCOEFF_NORMED).max()) >= 0.70
    if not present:
        return {"present": False, "placed": False}
    box = img[max(0, int(H - 288 * s)):int(H - 196 * s), int(5 * s):int(104 * s)]
    placed = detect_placed(box, placed_tmpl, "battlefield", s)
    return {"present": True, "placed": placed}


def read_count(cell_bgr: np.ndarray, digits: dict[str, np.ndarray], grid_name: str, ui_scale: float) -> int | None:
    if not digits:
        return None
    h, w = cell_bgr.shape[:2]
    if grid_name == "mission":
        y0, y1 = int(h * 0.72), int(h * 0.94)
        x0, x1 = int(w * 0.30), int(w * 0.65)
        d_scale = 0.84 * ui_scale
        base_thr = 0.66
    elif grid_name == "battlefield":
        y0, y1 = int(h * 0.78), int(h * 0.99)
        x0, x1 = int(w * 0.30), int(w * 0.70)
        d_scale = 0.95 * ui_scale
        base_thr = 0.66
    else:
        y0, y1 = int(h * 0.74), int(h * 0.91)
        x0, x1 = int(w * 0.30), int(w * 0.70)
        d_scale = 1.0 * ui_scale
        base_thr = 0.66

    return read_digits(cv2.cvtColor(cell_bgr[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY), digits, d_scale, base_thr)[0]


def read_digits(strip: np.ndarray, digits: dict[str, np.ndarray], d_scale: float, base_thr: float, gap: float = 5.0) -> tuple[int | None, float]:
    """(number, mean glyph score) of one line of light digits; gap = widest space inside the number."""
    strip = strip.astype(np.float32)
    cols = np.where(strip[1:-1, :].max(axis=0) > 155)[0]
    if len(cols) == 0:
        return None, 0.0
    sx0 = max(0, int(cols[0]) - 2)
    sx1 = min(strip.shape[1], int(cols[-1]) + 3)
    sub = cv2.copyMakeBorder(strip[:, sx0:sx1], 1, 1, 2, 2, cv2.BORDER_CONSTANT, value=0)

    cands: list[tuple[float, int, float, int, str]] = []
    for ch, tmpl in digits.items():
        tw = max(4, int(round(tmpl.shape[1] * d_scale)))
        th = max(8, int(round(tmpl.shape[0] * d_scale)))
        if sub.shape[0] < th or sub.shape[1] < tw:
            continue
        rt = cv2.resize(tmpl, (tw, th), interpolation=cv2.INTER_AREA)
        res = cv2.matchTemplate(sub, rt, cv2.TM_CCOEFF_NORMED)
        thr = 0.76 if ch == "1" else base_thr
        ys, xs = np.where(res >= thr)
        for y, x in zip(ys, xs):
            patch = sub[y:y + th, x:x + tw]
            if patch[2:-2, 1:-1].max() < 155:
                continue
            cy = y + th * 0.5
            cands.append((float(res[y, x]), int(x), cy, tw, ch))

    if not cands:
        return None, 0.0

    # 1. Vertical baseline alignment anchored on the highest-confidence glyph
    cands.sort(reverse=True)
    y_base = cands[0][2]
    max_dy = max(2.5, 2.5 * d_scale)
    aligned = [c for c in cands if abs(c[2] - y_base) <= max_dy]

    # 2. Width-aware 1D overlap NMS; slight priority penalty on narrow '1' so it doesn't steal the left stem of '6'/'4'/'8'
    aligned.sort(key=lambda c: c[0] - (0.06 if c[4] == "1" else 0.0), reverse=True)
    kept: list[tuple[float, int, float, int, str]] = []
    for sc, x, cy, tw, ch in aligned:
        x2 = x + tw
        conflict = False
        for _, kx, _, ktw, _ in kept:
            ov = min(x2, kx + ktw) - max(x, kx)
            if ov > 0.35 * min(tw, ktw):
                conflict = True
                break
        if not conflict:
            kept.append((sc, x, cy, tw, ch))

    if not kept:
        return None, 0.0

    # 3. Contiguous horizontal cluster containing the best-scoring digit (drops distant border noise)
    kept.sort(key=lambda z: z[1])
    max_gap = max(4.0, gap * d_scale)
    clusters: list[list[tuple[float, int, float, int, str]]] = [[kept[0]]]
    for item in kept[1:]:
        prev = clusters[-1][-1]
        if item[1] - (prev[1] + prev[3]) <= max_gap:
            clusters[-1].append(item)
        else:
            clusters.append([item])
    best_cluster = max(clusters, key=lambda cl: max(z[0] for z in cl))
    try:
        return int("".join(z[4] for z in best_cluster)), float(np.mean([z[0] for z in best_cluster]))
    except ValueError:
        return None, 0.0


def locate_mission_grid(img: np.ndarray) -> tuple[float, float, float, float, float, float] | None:
    """Dynamically locate the floating Mission 2x4 Enemy grid using the right-hand II/I tab anchor."""
    tab_path = UI_DIR / "mission_tab.png"
    if not tab_path.exists():
        return None
    tab = imread(tab_path)
    if tab is None:
        return None
    H = img.shape[0]
    scale = H / 1125.0
    tw = max(8, int(round(tab.shape[1] * scale)))
    th = max(40, int(round(tab.shape[0] * scale)))
    rtab = cv2.resize(tab, (tw, th), interpolation=cv2.INTER_AREA)
    res = cv2.matchTemplate(img, rtab, cv2.TM_CCOEFF_NORMED)
    _, mx, _, loc = cv2.minMaxLoc(res)
    if mx < 0.70:
        return None
    return loc[0] - 338 * scale, float(loc[1]), 80 * scale, 70 * scale, 6 * scale, 6 * scale


def locate_army_tabs(img: np.ndarray) -> list[tuple[float, float]]:
    """Dynamically locate the I/II tab(s) on the right edge of Your Army (and Commander's Army if shown)."""
    tab_path = UI_DIR / "army_tab.png"
    if not tab_path.exists():
        return []
    tab = imread(tab_path)
    if tab is None:
        return []
    H = img.shape[0]
    scale = H / 1125.0
    tw = max(8, int(round(tab.shape[1] * scale)))
    th = max(40, int(round(tab.shape[0] * scale)))
    rtab = cv2.resize(tab, (tw, th), interpolation=cv2.INTER_AREA)
    res = cv2.matchTemplate(img, rtab, cv2.TM_CCOEFF_NORMED)
    ys, xs = np.where(res >= 0.72)
    pts = sorted(((float(res[y, x]), int(x), int(y)) for y, x in zip(ys, xs)), reverse=True)
    kept: list[tuple[float, int, int]] = []
    min_d = int(round(20 * scale))
    for sc, x, y in pts:
        if all(abs(x - kx) > min_d or abs(y - ky) > min_d for _, kx, ky in kept):
            kept.append((sc, x, y))
    if not kept:
        return []
    # Keep tabs aligned horizontally with the top-scoring tab (excludes bottom HUD mini-bar)
    anchor_x = kept[0][1]
    aligned = [(float(x), float(y)) for _, x, y in kept if abs(x - anchor_x) <= int(round(12 * scale))]
    aligned.sort(key=lambda p: p[1])
    return aligned


def read_shown_power(img: np.ndarray, tab: tuple[float, float], digits: dict[str, np.ndarray]) -> int | None:
    """Army Power printed by the game above an army grid: the checksum of everything read from that grid."""
    s = img.shape[0] / 1125.0
    tx, ty = tab
    box = img[max(0, int(ty - 28 * s)):int(ty - 5 * s), int(tx - 72 * s):int(tx - 11 * s)]
    if not box.size:
        return None
    gray = cv2.cvtColor(box, cv2.COLOR_BGR2GRAY)
    reads = [read_digits(gray, digits, k * s, 0.60, gap=9.0) for k in POWER_DIGIT_SCALES]
    return max(reads, key=lambda r: max(0.0, r[1] - 0.60) * len(str(r[0])) if r[0] is not None else 0.0)[0]  # excess above threshold × digits: blocks low-score extra digits


def reserve_row_offset(img: np.ndarray, rx0: float, ty: float, s: float) -> float:
    """Offset of the first full Reserve row from the top of the list, for any scroll position: the row period
    phase with the sharpest step from the dark gap to the top edge of the cards."""
    period = 91.4 * s
    top = max(0, int(round(ty - 8 * s)))
    strip = img[top:int(round(ty + 4 * period)), max(0, int(round(rx0))):int(round(rx0 + 417 * s))]
    prof = cv2.cvtColor(strip, cv2.COLOR_BGR2GRAY).mean(axis=1)
    edge, gap, body = max(2, round(3 * s)), max(2, round(5 * s)), round(40 * s)
    best_step, best_off = 0.0, 0.0
    for off in range(round(-4 * s), round(87 * s)):
        steps = []
        for k in range(4):
            y = int(round(ty - top + off + k * period))
            if y - gap - 1 < 0 or y + body > len(prof) or prof[y + edge:y + body].mean() < 30:
                continue  # outside the list or an empty row
            steps.append(prof[y + 1:y + 1 + edge].mean() - prof[y - gap - 1:y - 1].mean())
        if steps and np.mean(steps) > best_step:
            best_step, best_off = float(np.mean(steps)), float(off)
    return best_off


def grid_geometry(img: np.ndarray, grid_name: str) -> tuple[float, float, float, float, float, float, int, int, list[str]] | None:
    """Compute pixel geometry scaled by H/1125.0 (aspect-ratio / ultrawide safe)."""
    H, W = img.shape[:2]
    s = H / 1125.0
    cx = W / 2.0

    if grid_name == "mission":
        located = locate_mission_grid(img)
        if located is not None:
            gx0, gy0, cw, ch, gapx, gapy = located
        else:
            return None
        return gx0, gy0, cw, ch, gapx, gapy, 2, 4, ["II", "I"]

    if grid_name == "army":
        tabs = locate_army_tabs(img)
        if tabs:
            tx, ty = tabs[0]
            return tx - 424 * s, ty, 99 * s, 85 * s, 7 * s, 7 * s, 2, 4, ["I", "II"]
        # Fallback: centered modal without Inventory
        return cx - 362 * s, 394 * s, 99 * s, 85 * s, 7 * s, 7 * s, 2, 4, ["I", "II"]

    if grid_name == "commander" or grid_name.startswith("commander_"):
        tabs = locate_army_tabs(img)
        idx = 1 if grid_name == "commander" else int(grid_name.split("_", 1)[1])
        if len(tabs) <= idx:
            return None
        tx, ty = tabs[idx]
        return tx - 424 * s, ty, 99 * s, 85 * s, 7 * s, 7 * s, 2, 4, ["I", "II"]

    if grid_name == "reserve":
        tabs = locate_army_tabs(img)
        if tabs:
            tx, ty = tabs[0]
            rx0 = tx + 54 * s
            ry0 = ty + reserve_row_offset(img, rx0, ty, s)
            y_bottom = min(float(H), tabs[-1][1] + (2 * 85 + 7) * s)
            n_rows = max(4, int((y_bottom - ry0 + 13 * s) // (91.4 * s)))
            return rx0, ry0, 99 * s, 84.5 * s, 7 * s, 6.9 * s, n_rows, 4, [f"R{i}" for i in range(1, n_rows + 1)]
        # Fallback: centered modal without Inventory
        return cx + 116 * s, 394 * s, 99 * s, 85 * s, 7 * s, 7 * s, 4, 4, ["R1", "R2", "R3", "R4"]

    if grid_name == "battlefield":
        # Bottom-left anchored 2x4 Your Army bar on Battlefield screen (measured on 2000x1125)
        return 67 * s, H - 186 * s, 99 * s, 85 * s, 7 * s, 8 * s, 2, 4, ["I", "II"]

    raise ValueError(f"Unknown grid: {grid_name}")


def is_occupied(cell_bgr: np.ndarray) -> bool:
    h, w = cell_bgr.shape[:2]
    middle = cell_bgr[int(h * 0.07):int(h * 0.70), int(w * 0.08):int(w * 0.92)]
    return middle.size > 0 and float(np.median(middle.max(axis=2))) >= EMPTY_V50


def match_cell(cell_bgr: np.ndarray, templates: list[Portrait], badge: bool = False, tick: bool = False) -> tuple[dict | None, float, float]:
    """(troop, score, lead over the runner-up); troop is None when no portrait fits clearly."""
    x0, x1 = (0.30 if badge else 0.20), (0.60 if tick else 0.80)

    def middle(width: int) -> np.ndarray:
        card = cv2.resize(cell_bgr, (width, round(cell_bgr.shape[0] * width / cell_bgr.shape[1])), interpolation=cv2.INTER_AREA)
        return card[round(card.shape[0] * 0.08):round(card.shape[0] * 0.70), round(width * x0):round(width * x1)]

    roi = cv2.cvtColor(middle(COARSE_W), cv2.COLOR_BGR2GRAY)
    coarse = []
    for p in templates:
        score, zoom = max((p.score(roi, round(COARSE_W * z)), z) for z in ZOOMS)
        coarse.append((score, zoom, p))
    coarse.sort(key=lambda c: c[0], reverse=True)

    roi = middle(CARD_W)
    fine = []
    for _, zoom, p in coarse[:COARSE_KEEP]:
        widths = range(round(CARD_W * zoom * 0.95), round(CARD_W * zoom * 1.05) + 1)
        fine.append((max(p.score(roi, w) for w in widths), p.troop))
    fine.sort(key=lambda f: f[0], reverse=True)
    score, lead = fine[0][0], fine[0][0] - fine[1][0]
    sure = score >= MIN_SCORE and lead >= MIN_LEAD
    return (fine[0][1] if sure else None), round(score, 3), round(lead, 3)


WORKERS = 2  # the user plays on this PC
UNKNOWN = {"id": None, "name": "UNKNOWN", "power": None, "faction": None, "tags": [], "effect": None}


def identify_grid(
    img_path: Path,
    grid_name: str,
    templates: list[Portrait],
    digits: dict[str, np.ndarray],
    badge_tmpl: np.ndarray | None = None,
    placed_tmpl: np.ndarray | None = None,
) -> list[dict]:
    img = imread(img_path)
    if img is None:
        raise FileNotFoundError(f"Cannot read image: {img_path}")
    H, W = img.shape[:2]
    ui_scale = H / 1125.0
    geom = grid_geometry(img, grid_name)
    if geom is None:
        return []
    gx0, gy0, cw, ch, gapx, gapy, rows, cols, row_labels = geom

    results: list[dict] = []
    for r in range(rows):
        for c in range(cols):
            x0 = max(0, int(round(gx0 + c * (cw + gapx))))
            y0 = max(0, int(round(gy0 + r * (ch + gapy))))
            x1 = min(W, int(round(x0 + cw)))
            y1 = min(H, int(round(y0 + ch)))
            cell = img[y0:y1, x0:x1]
            rank = detect_rank(cell, badge_tmpl, grid_name, ui_scale)
            placed = detect_placed(cell, placed_tmpl, grid_name, ui_scale)
            if not is_occupied(cell):
                continue
            troop, score, lead = match_cell(cell, templates, badge=rank > 0, tick=placed)
            troop = troop or UNKNOWN
            count = read_count(cell, digits, grid_name, ui_scale)
            stack_power = (count * troop["power"]) if (count is not None and troop["power"]) else None
            entry = {
                "grid": grid_name,
                "row": row_labels[r],
                "col": c + 1,
                "id": troop["id"],
                "name": troop["name"],
                "count": count,
                "rank": rank,
                "power": troop["power"],
                "stack_power": stack_power,
                "faction": troop["faction"],
                "tags": troop["tags"],
                "effect": troop["effect"],
                "score": score,
                "lead": lead,
                "cell": cell,
            }
            if grid_name == "battlefield":
                entry["placed"] = placed
            results.append(entry)
    return results


RESERVE_CUT = "Reserve goes on"


def verify(army: list[dict], commanders: list[dict], reserve: list[dict], imgs: list[Path], digits: dict[str, np.ndarray]) -> list[str]:
    """Everything that makes the reading unsafe to save: unknown cards, unread counts, and an army whose Power differs
    from the number the game prints above it, or a Reserve list that does not fit the screenshots."""
    img = imread(imgs[0])
    grids = [("Your Army", army)] + [(f"{c['name']}'s Army", c["slots"]) for c in commanders]
    problems = [f"{title} {x['row']}-{x['col']}: {x['name']} x{x['count']} (score {x['score']}, lead {x['lead']})"
                for title, items in (*grids, ("Reserve", reserve)) for x in items if x["id"] is None or x["count"] is None]
    for tab, (title, items) in zip(locate_army_tabs(img), grids):
        shown, got = read_shown_power(img, tab, digits), sum(x["stack_power"] or 0 for x in items)
        if shown != got:
            problems.append(f"{title}: the game shows {shown} Power, the cards add up to {got}")
    if reserve_hidden(imgs[0])[0]:
        problems.append(f"{RESERVE_CUT} above the first screenshot: scroll up, take one more")
    if reserve_hidden(imgs[-1])[1]:
        problems.append(f"{RESERVE_CUT} below the last screenshot: scroll down, take one more")
    return problems


COMMANDER_NAMES = ("Althea", "Vandros", "Castrian")


def identify_commanders(
    img_path: Path,
    templates: list[Portrait],
    digits: dict[str, np.ndarray],
    badge_tmpl: np.ndarray | None = None,
    placed_tmpl: np.ndarray | None = None,
) -> list[dict]:
    """Identify all visible Commander army grids (1..3: Althea, Vandros, Castrian)."""
    img = imread(img_path)
    if img is None:
        return []
    tabs = locate_army_tabs(img)
    out: list[dict] = []
    for idx in range(1, len(tabs)):
        slots = identify_grid(img_path, f"commander_{idx}", templates, digits, badge_tmpl, placed_tmpl)
        name = COMMANDER_NAMES[idx - 1] if idx - 1 < len(COMMANDER_NAMES) else f"Commander #{idx}"
        out.append({"name": name, "power": sum(x["stack_power"] or 0 for x in slots), "slots": slots})
    return out


def reserve_hidden(img_path: Path) -> tuple[bool, bool]:
    """Whether the Reserve list goes on (above, below) the rows that are fully visible."""
    img = imread(img_path)
    geom = grid_geometry(img, "reserve")
    if geom is None:
        return False, False
    x0, y0, w, h, _, gap, rows, _, _ = geom
    s = img.shape[0] / 1125.0
    bottom = y0 + rows * (h + gap) - gap

    def lit(y: float) -> bool:  # a strip of the next card: hidden rows >= 38, panel background <= 29
        strip = img[max(0, int(y)):int(y + 5 * s), int(x0 + 8 * s):int(x0 + w - 8 * s)]
        return strip.size > 0 and float(np.median(strip.max(axis=2))) >= 33

    return lit(y0 - 17 * s), lit(bottom + 11 * s)


def merge_reserve_pages(pages: list[list[dict]]) -> list[dict]:
    """Merge multiple scrolled Reserve pages, deduplicating overlapping rows by (id, count)."""
    if not pages:
        return []
    merged_rows: list[list[dict]] = []

    def to_rows(items: list[dict]) -> list[list[dict]]:
        by_row: dict[str, list[dict]] = {}
        for it in items:
            by_row.setdefault(it["row"], []).append(it)
        keys = sorted(by_row.keys(), key=lambda k: int(k[1:]) if k.startswith("R") and k[1:].isdigit() else 999)
        return [by_row[k] for k in keys]

    def row_sig(row: list[dict]) -> list[tuple[str, int | None, int]]:
        return [(x["id"], x["count"], x.get("rank", 0)) for x in row]

    for page in pages:
        rows = to_rows(page)
        if not merged_rows:
            merged_rows.extend(rows)
            continue
        overlap = 0
        max_k = min(len(merged_rows), len(rows))
        for k in range(max_k, 0, -1):
            if [row_sig(r) for r in merged_rows[-k:]] == [row_sig(r) for r in rows[:k]]:
                overlap = k
                break
        if overlap == 0:
            for k in range(max_k, 0, -1):
                if [[x["id"] for x in r] for r in merged_rows[-k:]] == [[x["id"] for x in r] for r in rows[:k]]:
                    overlap = k
                    break
        merged_rows.extend(rows[overlap:])

    flat: list[dict] = []
    for r_idx, row in enumerate(merged_rows, 1):
        for item in row:
            copy = dict(item)
            copy["row"] = f"R{r_idx}"
            flat.append(copy)
    return flat


def write_army_cache(
    army: list[dict],
    reserve: list[dict],
    commanders: list[dict] | None = None,
) -> Path:
    if not army and not reserve:  # a wrong screenshot: never replace the saved army by nothing
        sys.exit("ERROR: no troops recognized on the screenshot, army.json not changed")

    ARMY_JSON.parent.mkdir(parents=True, exist_ok=True)
    active_power = sum(x["stack_power"] or 0 for x in army)

    def fmt_slot(x: dict, with_pos: bool = True) -> dict:
        d: dict = {}
        if with_pos:
            d["row"] = x["row"]
            d["col"] = x["col"]
        d.update({
            "id": x["id"],
            "name": x["name"],
            "count": x["count"],
            "rank": x.get("rank", 0),
            "power": x["power"],
            "stack_power": x["stack_power"],
        })
        return d

    prev: dict = {}
    if ARMY_JSON.is_file():
        try:
            prev = json.loads(ARMY_JSON.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            prev = {}

    payload: dict = {
        "updated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "active_power": active_power,
    }
    for key in ("faction", "supplies", "supplies_updated_at", "built"):
        if key in prev:
            payload[key] = prev[key]
    payload["active"] = [fmt_slot(x, True) for x in army]
    payload["reserve"] = [fmt_slot(x, False) for x in reserve]
    if commanders:
        payload["commander_power"] = commanders[0]["power"]
        payload["commander"] = [fmt_slot(x, True) for x in commanders[0]["slots"]]
        payload["commanders"] = [
            {"name": c["name"], "power": c["power"], "slots": [fmt_slot(x, True) for x in c["slots"]]}
            for c in commanders
        ]
    ARMY_JSON.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return ARMY_JSON


def to_json(data: dict) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False, default=lambda pixels: None)  # "cell" is the card image


def print_grid(title: str, items: list[dict]) -> None:
    tot_p = sum(x["stack_power"] or 0 for x in items)
    print(f"=== {title} ({len(items)} slots, sum Power={tot_p}) ===")
    for it in items:
        tags = ", ".join(it["tags"])
        cnt = f"x{it['count']}" if it["count"] is not None else "x?"
        rk = f" [R{it['rank']}]" if it.get("rank") else ""
        sp = f"={it['stack_power']}" if it["stack_power"] is not None else ""
        fx = f" | {it['effect']}" if it["effect"] else ""
        print(f"  [{it['row']}-{it['col']}] ({it['score']:.3f}) {cnt:<5} {it['name'] + rk:<24} (P{it['power']}{sp}, {tags}){fx}")


def check_fixture(jf: Path, templates: list[Portrait], digits: dict, badge: np.ndarray, tick: np.ndarray, siege: np.ndarray) -> list[str]:
    """Differences between a labelled screenshot and what is read from it."""
    spec = json.loads(jf.read_text(encoding="utf-8"))
    read = lambda img, grid: identify_grid(img, grid, templates, digits, badge, tick)
    diffs = []

    def compare(title: str, items: list[dict], want: list[list]) -> None:
        got = [[x["name"], x["count"], x["rank"]][:len(want[0])] for x in items]
        if len(got) != len(want):
            diffs.append(f"{title}: {len(got)} cards, expected {len(want)}")
        diffs.extend(f"{title}: {g}, expected {w}" for g, w in zip(got, want) if g != w)

    if spec["mode"] != "merge":
        img = jf.with_suffix(".png")
        compare(spec["mode"], read(img, spec["mode"]), spec["expected"])
        if "expected_siege" in spec and detect_siege_weapon(imread(img), siege, tick)["present"] != bool(spec["expected_siege"]):
            diffs.append(f"siege weapon: expected {spec['expected_siege']}")
        return diffs
    imgs = [FIXTURES_DIR / name for name in spec["images"]]
    army, commanders = read(imgs[0], "army"), identify_commanders(imgs[0], templates, digits, badge, tick)
    reserve = merge_reserve_pages([read(p, "reserve") for p in imgs])
    compare("army", army, spec["expected_army"])
    compare("reserve", reserve, spec["expected_reserve"])
    if "expected_commander" in spec:
        compare("commander", commanders[0]["slots"] if commanders else [], spec["expected_commander"])
    problems = verify(army, commanders, reserve, imgs, digits)
    if any(p.startswith(RESERVE_CUT) for p in problems) != spec.get("reserve_cut", False):
        diffs.append(f"reserve_cut: expected {spec.get('reserve_cut', False)}")
    return diffs + [p for p in problems if not p.startswith(RESERVE_CUT)]


def check_missing_portrait(templates: list[Portrait], digits: dict) -> list[str]:
    """A troop the catalog lacks must come out as UNKNOWN: hide each portrait in turn and read its own card."""
    diffs = []
    for grid in ("army", "commander_1", "reserve"):
        img = FIXTURES_DIR / "army_3commanders.png"
        for x in identify_grid(img, grid, templates, digits, load_rank_badges()):
            rest = [p for p in templates if p.troop["id"] != x["id"]]
            wrong, score, lead = match_cell(x["cell"], rest, badge=x["rank"] > 0)
            if wrong:
                diffs.append(f"{x['name']} without its portrait is read as {wrong['name']} ({score}, lead {lead})")
    return diffs


def run_tests() -> int:
    templates, digits = load_templates(), load_digits()
    marks = [load_rank_badges(), load_badge(BADGE_PLACED_PNG), load_badge(SIEGE_FRAME_PNG)]
    fixtures = sorted(FIXTURES_DIR.glob("*.json"))
    jobs = [(jf.name, lambda jf=jf: check_fixture(jf, templates, digits, *marks)) for jf in fixtures]
    jobs.append(("missing portrait -> UNKNOWN", lambda: check_missing_portrait(templates, digits)))
    failed = 0
    cv2.setNumThreads(1)  # the pool below is the parallelism
    with ThreadPoolExecutor(WORKERS) as pool:
        for (name, _), diffs in zip(jobs, pool.map(lambda job: job[1](), jobs)):
            print(f"[{'FAIL' if diffs else 'PASS'}] {name}")
            for d in diffs:
                print(f"  {d}")
            failed += bool(diffs)
    print(f"{len(jobs) - failed}/{len(jobs)} pass")
    return 1 if failed or not fixtures else 0


def main() -> int:
    limit_load()
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if args[0] == "--test":
        return run_tests()

    as_json = "--json" in args
    do_write = "--write" in args
    force = "--force" in args
    templates = load_templates()
    digits = load_digits()
    badge_tmpl = load_rank_badges()
    placed_tmpl = load_badge(BADGE_PLACED_PNG)
    siege_tmpl = load_badge(SIEGE_FRAME_PNG)

    imgs = [Path(a) for i, a in enumerate(args) if not a.startswith("--") and args[i - 1] != "--mode"]
    if not imgs:
        print("Provide at least one image.")
        return 1
    mode = args[args.index("--mode") + 1] if "--mode" in args[:-1] else None
    if mode is None:  # tell the screen by its own marks
        first = imread(imgs[0])
        if first is None:
            sys.exit(f"cannot read {imgs[0]}")
        tabs = locate_army_tabs(first)
        if not tabs:
            mode = "mission"
        else:  # the same army bar sits at the bottom of the Battlefield and of the keep
            mode = "battlefield" if tabs[0][1] > first.shape[0] * 0.75 else "army+reserve"

    if mode == "army+reserve":
        army = identify_grid(imgs[0], "army", templates, digits, badge_tmpl, placed_tmpl)
        commanders = identify_commanders(imgs[0], templates, digits, badge_tmpl, placed_tmpl)
        reserve = merge_reserve_pages([identify_grid(p, "reserve", templates, digits, badge_tmpl, placed_tmpl) for p in imgs])
        problems = verify(army, commanders, reserve, imgs, digits)
        if as_json:
            print(to_json({"army": army, "reserve": reserve, "commanders": commanders, "problems": problems}))
        else:
            print_grid("Your Army", army)
            for c in commanders:
                print_grid(f"{c['name']}'s Army", c["slots"])
            print_grid(f"Reserve Troops (merged {len(imgs)} pages)", reserve)
        for p in problems:
            print(f"PROBLEM: {p}", file=sys.stderr)
        if not problems:
            print("Verified: every card is known and each army adds up to the Power on the screen", file=sys.stderr)
        if do_write:
            if problems and not force:
                print("army.json not changed", file=sys.stderr)
                return 1
            out = write_army_cache(army, reserve, commanders=commanders)
            print(f"Wrote {out} (active={len(army)}, reserve={len(reserve)}, commanders={len(commanders)})", file=sys.stderr)
        return 1 if problems else 0

    img_path = imgs[0]
    if mode in ("mission", "army", "commander", "reserve", "battlefield"):
        items = identify_grid(img_path, mode, templates, digits, badge_tmpl, placed_tmpl)
        if not items:
            sys.exit(f"no {mode} grid found on {img_path.name}")
        siege_info = None
        if mode == "battlefield":
            im_s = imread(img_path)
            if im_s is not None:
                siege_info = detect_siege_weapon(im_s, siege_tmpl, placed_tmpl)
        if as_json:
            out_obj: dict = {"mode": mode, "count": len(items), "troops": items}
            if siege_info is not None:
                out_obj["siege_weapon"] = siege_info
            print(to_json(out_obj))
        else:
            print_grid(f"{mode.capitalize()} ({img_path.name})", items)
            if siege_info and siege_info["present"]:
                print(f"  [!] Siege Weapon: PRESENT (occupies 1 fixed Row II slot -> 7/8 troop slots on field; placed={siege_info['placed']})")
        return 1 if any(x["id"] is None for x in items) else 0

    print(f"Unknown mode '{mode}'. Use mission, army, reserve, army+reserve, battlefield, or --merge.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
