"""Identify PoE 2 Conquerors of Wraeclast troop portraits and unit counts on screenshots
using official portraits in .agents/skills/conquerors/icons/ (with local overrides in icons/local/).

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
                 Refuses (exit 1) if any recognized slot has an unreadable count unless --force is passed.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

SKILL_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = SKILL_DIR.parent.parent.parent
DATA_DIR = SKILL_DIR / "data"
ICON_DIR = SKILL_DIR / "icons"
LOCAL_ICON_DIR = ICON_DIR / "local"
FIXTURES_DIR = SKILL_DIR / "fixtures"
TROOPS_JSON = DATA_DIR / "troops.json"
DIGITS_JSON = DATA_DIR / "digits.json"
BADGE_RANK1_PNG = DATA_DIR / "badge_rank1.png"
BADGE_PLACED_PNG = DATA_DIR / "badge_placed.png"
SIEGE_FRAME_PNG = DATA_DIR / "siege_frame.png"
ARMY_JSON = REPO_ROOT / "user" / "character" / "army.json"

# Official 259x339 .webp portraits are matched in two geometries:
# 1) Zoomed-out (card shows full portrait with border): cropped portrait slid inside card ROI.
# 2) Zoomed-in (card crops top/middle/bottom of portrait, e.g. Royal Knight): card ROI slid inside full portrait.
ICON_Y0, ICON_Y1 = 0.06, 0.70
ICON_X0, ICON_X1 = 0.06, 0.94
MIN_CELL_STD = 14.0  # empty dark slots have std ~4-9; occupied portraits have std 25+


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


def load_templates(use_local: bool = True) -> list[tuple[dict, np.ndarray, np.ndarray, np.ndarray | None, np.ndarray | None, bool]]:
    raw = json.loads(TROOPS_JSON.read_text(encoding="utf-8"))
    out: list[tuple[dict, np.ndarray, np.ndarray, np.ndarray | None, np.ndarray | None, bool]] = []
    for t in raw["troops"]:
        if use_local:
            local_path = LOCAL_ICON_DIR / f"{t['id']}.png"
            if local_path.exists():
                im = imread(local_path)
                if im is not None:
                    out.append((t, im, cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), None, None, True))
                    continue
        icon_path = ICON_DIR / t["icon_file"]
        if not icon_path.exists():
            continue
        im = imread(icon_path)
        if im is None:
            continue
        h, w = im.shape[:2]
        crop = im[int(h * ICON_Y0):int(h * ICON_Y1), int(w * ICON_X0):int(w * ICON_X1)]
        out.append((t, crop, cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY), im, cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), False))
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


def detect_rank(cell_bgr: np.ndarray, badge_tmpl: np.ndarray | None, grid_name: str, ui_scale: float) -> int:
    """Detect top-left gold rank/tier chevron badge on a troop card (1 = badged, 0 = standard)."""
    if badge_tmpl is None:
        return 0
    h, w = cell_bgr.shape[:2]
    roi = cell_bgr[0:int(h * 0.30), 0:int(w * 0.30)]
    scale = ui_scale * (0.80 if grid_name == "mission" else 1.0)
    tw = max(6, int(round(badge_tmpl.shape[1] * scale)))
    th = max(6, int(round(badge_tmpl.shape[0] * scale)))
    if roi.shape[0] < th or roi.shape[1] < tw:
        return 0
    rt = cv2.resize(badge_tmpl, (tw, th), interpolation=cv2.INTER_AREA)
    sc = float(cv2.matchTemplate(roi, rt, cv2.TM_CCOEFF_NORMED).max())
    if sc < 0.78:
        return 0
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    gold = int(((hsv[:, :, 2] > 185) & (hsv[:, :, 1] > 35) & (hsv[:, :, 0] >= 10) & (hsv[:, :, 0] <= 35)).sum() / (scale * scale))
    return 1 if gold >= 15 else 0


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

    strip = cv2.cvtColor(cell_bgr[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY).astype(np.float32)
    cols = np.where(strip[1:-1, :].max(axis=0) > 155)[0]
    if len(cols) == 0:
        return None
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
        return None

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
        return None

    # 3. Contiguous horizontal cluster containing the best-scoring digit (drops distant border noise)
    kept.sort(key=lambda z: z[1])
    max_gap = max(4.0, 5.0 * d_scale)
    clusters: list[list[tuple[float, int, float, int, str]]] = [[kept[0]]]
    for item in kept[1:]:
        prev = clusters[-1][-1]
        if item[1] - (prev[1] + prev[3]) <= max_gap:
            clusters[-1].append(item)
        else:
            clusters.append([item])
    best_cluster = max(clusters, key=lambda cl: max(z[0] for z in cl))
    try:
        return int("".join(z[4] for z in best_cluster))
    except ValueError:
        return None


def locate_mission_grid(img: np.ndarray) -> tuple[float, float, float, float, float, float] | None:
    """Dynamically locate the floating Mission 2x4 Enemy grid using the right-hand II/I tab anchor."""
    tab_path = LOCAL_ICON_DIR / "_mission_tab.png"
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
    tab_path = LOCAL_ICON_DIR / "_army_tab.png"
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
            gx0, gy0, cw, ch, gapx, gapy = cx - 332 * s, 635 * s, 80 * s, 70 * s, 6 * s, 6 * s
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


def match_cell(
    cell_bgr: np.ndarray,
    templates: list[tuple[dict, np.ndarray, np.ndarray, np.ndarray | None, np.ndarray | None, bool]],
    mask_top_left: bool = False,
    mask_top_right: bool = False,
) -> tuple[dict | None, float]:
    h, w = cell_bgr.shape[:2]
    full_roi = cell_bgr[0:int(h * 0.78), :]
    full_gray = cv2.cvtColor(full_roi, cv2.COLOR_BGR2GRAY)
    if float(np.std(full_gray)) < MIN_CELL_STD:
        return None, 0.0

    inner_roi = cell_bgr[2:int(h * 0.72), 2:-2]
    inner_gray = cv2.cvtColor(inner_roi, cv2.COLOR_BGR2GRAY)
    rh, rw = inner_roi.shape[:2]

    use_mask = mask_top_left or mask_top_right
    inner_mask = None
    if use_mask:
        inner_mask = np.ones((rh, rw), dtype=np.uint8)
        if mask_top_left:
            inner_mask[0:int(rh * 0.34), 0:int(rw * 0.28)] = 0
        if mask_top_right:
            inner_mask[0:int(rh * 0.50), int(rw * 0.60):rw] = 0

    best_troop = None
    best_score = -1.0

    for troop, tbgr, tgray, full_tbgr, full_tgray, is_local in templates:
        aspect = tbgr.shape[0] / tbgr.shape[1]
        fracs = (0.86, 0.92) if is_local else (0.64, 0.74, 0.82)
        for frac in fracs:
            tw = max(22, int(round(w * frac)))
            th = max(18, int(round(tw * aspect)))
            if tw >= full_roi.shape[1] or th >= full_roi.shape[0]:
                th = full_roi.shape[0] - 2
                tw = max(18, int(round(th / aspect)))
                if tw >= full_roi.shape[1] or th < 16:
                    continue
            rbgr = cv2.resize(tbgr, (tw, th), interpolation=cv2.INTER_AREA)
            rgray = cv2.resize(tgray, (tw, th), interpolation=cv2.INTER_AREA)
            if use_mask:
                m = np.ones((th, tw), dtype=np.uint8)
                if mask_top_left:
                    m[0:int(th * 0.30), 0:int(tw * 0.26)] = 0
                if mask_top_right:
                    m[0:int(th * 0.48), int(tw * 0.60):tw] = 0
                sbgr = float(cv2.matchTemplate(full_roi, rbgr, cv2.TM_CCOEFF_NORMED, mask=m).max())
                sgray = float(cv2.matchTemplate(full_gray, rgray, cv2.TM_CCOEFF_NORMED, mask=m).max())
            else:
                sbgr = float(cv2.matchTemplate(full_roi, rbgr, cv2.TM_CCOEFF_NORMED).max())
                sgray = float(cv2.matchTemplate(full_gray, rgray, cv2.TM_CCOEFF_NORMED).max())
            s = 0.60 * sbgr + 0.40 * sgray
            if s > best_score:
                best_score = s
                best_troop = troop

        if not is_local and full_tbgr is not None and full_tgray is not None:
            # Zoomed-in geometry: slide inner card ROI inside scaled full official portrait
            full_aspect = full_tbgr.shape[0] / full_tbgr.shape[1]
            for scale in (1.05, 1.22):
                tw = max(rw + 2, int(round(rw * scale)))
                th = max(rh + 2, int(round(tw * full_aspect)))
                rbgr = cv2.resize(full_tbgr, (tw, th), interpolation=cv2.INTER_AREA)
                rgray = cv2.resize(full_tgray, (tw, th), interpolation=cv2.INTER_AREA)
                if inner_mask is not None:
                    sbgr = float(cv2.matchTemplate(rbgr, inner_roi, cv2.TM_CCOEFF_NORMED, mask=inner_mask).max())
                    sgray = float(cv2.matchTemplate(rgray, inner_gray, cv2.TM_CCOEFF_NORMED, mask=inner_mask).max())
                else:
                    sbgr = float(cv2.matchTemplate(rbgr, inner_roi, cv2.TM_CCOEFF_NORMED).max())
                    sgray = float(cv2.matchTemplate(rgray, inner_gray, cv2.TM_CCOEFF_NORMED).max())
                s = 0.60 * sbgr + 0.40 * sgray
                if s > best_score:
                    best_score = s
                    best_troop = troop
    return best_troop, round(best_score, 4)


def identify_grid(
    img_path: Path,
    grid_name: str,
    templates: list[tuple[dict, np.ndarray, np.ndarray, np.ndarray | None, np.ndarray | None, bool]],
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
            troop, score = match_cell(cell, templates, mask_top_left=(rank > 0), mask_top_right=placed)
            if troop is None or score < 0.45:
                continue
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
            }
            if grid_name == "battlefield":
                entry["placed"] = placed
            results.append(entry)
    return results


COMMANDER_NAMES = ("Althea", "Vandros", "Castrian")


def identify_commanders(
    img_path: Path,
    templates: list[tuple[dict, np.ndarray, np.ndarray, np.ndarray | None, np.ndarray | None, bool]],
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
    force: bool = False,
    commanders: list[dict] | None = None,
) -> tuple[Path | None, list[str]]:
    cmd_items = [s for c in (commanders or ()) for s in c["slots"]]
    all_items = (*army, *reserve, *cmd_items)
    missing = [f"{x['grid']}[{x['row']}-{x['col']}] {x['name']}" for x in all_items if x["count"] is None]
    if missing and not force:
        return None, missing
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
    return ARMY_JSON, missing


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


def run_tests() -> int:
    if not FIXTURES_DIR.exists():
        print("FAIL: fixtures/ directory not found.", file=sys.stderr)
        return 1
    fixtures = sorted(FIXTURES_DIR.glob("*.json"))
    if not fixtures:
        print("FAIL: no fixture JSON files found in fixtures/.", file=sys.stderr)
        return 1
    templates = load_templates()
    digits = load_digits()
    badge_tmpl = load_badge(BADGE_RANK1_PNG)
    placed_tmpl = load_badge(BADGE_PLACED_PNG)
    siege_tmpl = load_badge(SIEGE_FRAME_PNG)
    failed = 0
    for jf in fixtures:
        spec = json.loads(jf.read_text(encoding="utf-8"))
        mode = spec.get("mode", "mission")
        if mode == "merge":
            imgs = [FIXTURES_DIR / fn for fn in spec["images"]]
            army = identify_grid(imgs[0], "army", templates, digits, badge_tmpl, placed_tmpl)
            commander = identify_grid(imgs[0], "commander", templates, digits, badge_tmpl, placed_tmpl)
            reserve = merge_reserve_pages([identify_grid(p, "reserve", templates, digits, badge_tmpl, placed_tmpl) for p in imgs])
            got_a = [(x["name"], x["count"]) for x in army]
            want_a = [tuple(x) for x in spec["expected_army"]]
            got_r = [(x["name"], x["count"]) for x in reserve]
            want_r = [tuple(x) for x in spec["expected_reserve"]]
            cmd_ok = True
            if "expected_commander" in spec:
                got_c = [(x["name"], x["count"]) for x in commander]
                want_c = [tuple(x) for x in spec["expected_commander"]]
                cmd_ok = got_c == want_c
            ok = (got_a == want_a) and (got_r == want_r) and cmd_ok
            extra = f", commander {len(commander)}/{len(spec['expected_commander'])}" if "expected_commander" in spec else ""
            print(f"[{'PASS' if ok else 'FAIL'}] {jf.name} (merge): army {len(got_a)}/{len(want_a)}, reserve {len(got_r)}/{len(want_r)}{extra}")
            if not ok:
                if got_a != want_a:
                    print("  ARMY DIFF:", [(g, w) for g, w in zip(got_a, want_a) if g != w])
                if got_r != want_r:
                    print("  RES  DIFF:", [(g, w) for g, w in zip(got_r, want_r) if g != w])
                if not cmd_ok:
                    print("  CMD  DIFF:", [(g, w) for g, w in zip(got_c, want_c) if g != w])
                failed += 1
        else:
            img = jf.with_suffix(".png")
            items = identify_grid(img, mode, templates, digits, badge_tmpl, placed_tmpl)
            want = [tuple(x) for x in spec["expected"]]
            check_rank = bool(want and len(want[0]) == 3)
            got = [(x["name"], x["count"], x.get("rank", 0)) if check_rank else (x["name"], x["count"]) for x in items]
            ok = got == want
            siege_ok = True
            if mode == "battlefield" and "expected_siege" in spec:
                im_s = imread(img)
                got_siege = detect_siege_weapon(im_s, siege_tmpl, placed_tmpl)["present"]
                siege_ok = (got_siege == bool(spec["expected_siege"]))
                ok = ok and siege_ok
            print(f"[{'PASS' if ok else 'FAIL'}] {jf.name} ({mode}): {len(got)}/{len(want)}")
            if not ok:
                if not siege_ok:
                    print(f"  SIEGE DIFF: got={got_siege}, want={spec['expected_siege']}")
                print("  DIFF:", [(g, w) for g, w in zip(got, want) if g != w])
                if len(got) != len(want):
                    print("  GOT :", got)
                    print("  WANT:", want)
                failed += 1
    return 1 if failed else 0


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
    badge_tmpl = load_badge(BADGE_RANK1_PNG)
    placed_tmpl = load_badge(BADGE_PLACED_PNG)
    siege_tmpl = load_badge(SIEGE_FRAME_PNG)

    if args[0] == "--merge":
        imgs = [Path(a) for a in args[1:] if not a.startswith("--")]
        if not imgs:
            print("Provide at least one image after --merge.")
            return 1
        army = identify_grid(imgs[0], "army", templates, digits, badge_tmpl, placed_tmpl)
        commanders = identify_commanders(imgs[0], templates, digits, badge_tmpl, placed_tmpl)
        reserve = merge_reserve_pages([identify_grid(p, "reserve", templates, digits, badge_tmpl, placed_tmpl) for p in imgs])
        if do_write:
            out, missing = write_army_cache(army, reserve, force=force, commanders=commanders)
            if out is None:
                print(f"ERROR: refused to write army.json — unreadable counts in {len(missing)} slot(s): {', '.join(missing)}. Pass --force to override.", file=sys.stderr)
                return 1
            extra = "".join(f", {c['name']}={len(c['slots'])} (power={c['power']})" for c in commanders)
            print(f"Wrote {out} (active={len(army)}, reserve={len(reserve)}, active_power={sum(x['stack_power'] or 0 for x in army)}{extra})")
        if as_json:
            out_d: dict = {"army": army, "reserve": reserve}
            if commanders:
                out_d["commanders"] = commanders
            print(json.dumps(out_d, indent=2, ensure_ascii=False))
        else:
            print_grid("Your Army", army)
            for c in commanders:
                print_grid(f"{c['name']}'s Army", c["slots"])
            print_grid(f"Reserve Troops (merged {len(imgs)} pages)", reserve)
        return 0

    img_path = Path(args[0])
    mode = "mission"
    if "--mode" in args:
        idx = args.index("--mode")
        if idx + 1 < len(args):
            mode = args[idx + 1]

    if mode == "army+reserve":
        army = identify_grid(img_path, "army", templates, digits, badge_tmpl, placed_tmpl)
        commanders = identify_commanders(img_path, templates, digits, badge_tmpl, placed_tmpl)
        reserve = identify_grid(img_path, "reserve", templates, digits, badge_tmpl, placed_tmpl)
        if do_write:
            out, missing = write_army_cache(army, reserve, force=force, commanders=commanders)
            if out is None:
                print(f"ERROR: refused to write army.json — unreadable counts in {len(missing)} slot(s): {', '.join(missing)}. Pass --force to override.", file=sys.stderr)
                return 1
            extra = "".join(f", {c['name']}={len(c['slots'])} (power={c['power']})" for c in commanders)
            print(f"Wrote {out} (active={len(army)}, reserve={len(reserve)}{extra})")
        if as_json:
            out_d = {"army": army, "reserve": reserve}
            if commanders:
                out_d["commanders"] = commanders
            print(json.dumps(out_d, indent=2, ensure_ascii=False))
        else:
            print_grid("Your Army", army)
            for c in commanders:
                print_grid(f"{c['name']}'s Army", c["slots"])
            print_grid("Reserve Troops", reserve)
        return 0

    if mode in ("mission", "army", "commander", "reserve", "battlefield"):
        items = identify_grid(img_path, mode, templates, digits, badge_tmpl, placed_tmpl)
        siege_info = None
        if mode == "battlefield":
            im_s = imread(img_path)
            if im_s is not None:
                siege_info = detect_siege_weapon(im_s, siege_tmpl, placed_tmpl)
        if as_json:
            out_obj: dict = {"mode": mode, "count": len(items), "troops": items}
            if siege_info is not None:
                out_obj["siege_weapon"] = siege_info
            print(json.dumps(out_obj, indent=2, ensure_ascii=False))
        else:
            print_grid(f"{mode.capitalize()} ({img_path.name})", items)
            if siege_info and siege_info["present"]:
                print(f"  [!] Siege Weapon: PRESENT (occupies 1 fixed Row II slot -> 7/8 troop slots on field; placed={siege_info['placed']})")
        return 0

    print(f"Unknown mode '{mode}'. Use mission, army, reserve, army+reserve, battlefield, or --merge.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
