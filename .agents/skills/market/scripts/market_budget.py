"""Liquid market budget from user/character/stash.json and live poe2 econ rates (skill `market`, Upgrade search)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import sell_check  # sets the league of the character for the poe2 commands

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "AGENTS.md").exists())
STASH = ROOT / "user" / "character" / "stash.json"
BRAIN = ROOT / "soft" / "poe2brain"
SOFT_SHARE = 0.70


def fetch_rates() -> dict[str, float]:
    run = subprocess.run(
        ["uv", "--directory", str(BRAIN), "run", "poe2", "econ", "rates", "--json"],
        capture_output=True, text=True, encoding="utf-8",
    )
    first_json = next((ln for ln in run.stdout.splitlines() if ln.strip().startswith("{")), "")
    try:
        r = json.loads(first_json)["rates"]
        return {
            "div_ex": float(r["divine_exalted"]),
            "c_ex": float(r["chaos_exalted"]),
            "c_per_div": float(r["chaos_per_divine"]),
        }
    except (ValueError, KeyError, TypeError):
        sys.exit(f"ERROR: failed to read poe2 econ rates: {(run.stdout + run.stderr).strip()[-300:]}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    stash = json.loads(STASH.read_text(encoding="utf-8"))
    cur = (stash.get("currency") or {}).get("items") or {}
    div = int(cur.get("Divine Orb") or 0)
    chaos = int(cur.get("Chaos Orb") or 0)
    ex = int(cur.get("Exalted Orb") or 0)
    gold = stash.get("gold")
    upd = ((stash.get("currency") or {}).get("updated_at") or "?")[:16]

    r = fetch_rates()
    total_ex = div * r["div_ex"] + chaos * r["c_ex"] + ex
    total_c = total_ex / r["c_ex"]
    total_div = total_ex / r["div_ex"]
    soft_c = total_c * SOFT_SHARE
    soft_div = total_div * SOFT_SHARE

    if total_c < 20:
        search_hint = f"Exalted (up to {ex} ex)" + (f" + Chaos (up to {chaos} c)" if chaos else "")
    elif total_div < 2:
        search_hint = f"Chaos (up to ~{soft_c:.0f} c, exchangeable) + Exalted (cheap slots/bases)"
    else:
        search_hint = (
            f"Chaos (up to ~{soft_c:.0f} c, exchangeable from Div) and Divine (up to ~{soft_div:.1f} div); "
            "Exalted only for cheap crafting bases or fallback"
        )

    print(f"Rates: 1 div = {r['c_per_div']:.1f} c = {r['div_ex']:.0f} ex | 1 c = {r['c_ex']:.1f} ex")
    print(
        f"Liquid (stash {upd}): {div} div + {chaos} c (~{chaos / r['c_per_div']:.1f} div) + "
        f"{ex} ex (~{ex / r['c_ex']:.0f} c) = ~{total_div:.1f} div (~{total_c:.0f} c)"
        + (f" | {gold:,} gold" if gold is not None else "")
    )
    print(f"Soft ceiling (~70% liquid, flexible): ~{soft_div:.1f} div / ~{soft_c:.0f} c (currencies are exchangeable)")
    print(f"Search currencies: {search_hint}")


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError as e:  # a new player: say which file is not there yet instead of a traceback
        sys.exit(f"ERROR: {e}. What is not filled in yet: py scripts/check_setup.py")
