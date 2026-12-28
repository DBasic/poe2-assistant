"""Build crafting/anoints-all.md: every amulet anoint (3 Liquid Emotions -> notable) from the poe2brain database.

Usage:
  py scripts/build_anoints.py      # run after a poe2brain update; rules and exclusives are in the manual crafting/anoints.md
"""

from __future__ import annotations

import json
import sqlite3
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "soft" / "poe2brain" / "data" / "poe2.sqlite"
OUT = ROOT / "crafting" / "anoints-all.md"


def main() -> None:
    con = sqlite3.connect(f"{DB.as_uri()}?mode=ro", uri=True)
    rows = con.execute(
        "SELECT a.name, a.emotion_1, a.emotion_2, a.emotion_3, a.stats_json, p.connections_json "
        "FROM anoints a JOIN passive_nodes p USING (node_id) ORDER BY a.name, a.node_id"
    ).fetchall()
    lines = [
        "---",
        'title: "Анойнти амулета — усі рецепти"',
        "tags: [poe2, crafting, amulet, anoint, auto-generated]",
        "patch: 1.0",
        f'updated: "{date.today()}"',
        "---",
        "",
        "# Анойнти амулета — усі рецепти",
        "",
        f"Рецептів: {len(rows)}. Правила, назви емоцій і де робити: [[anoints|Анойнт амулета]]. Файл створює `scripts/build_anoints.py` з бази `poe2brain`.",
        "",
        "**Порядок емоцій важливий.** ★ — пасивки немає на дереві, її дає лише анойнт. Пошук: `Ctrl+F` за ефектом (`Bleeding`, `Rage`, `Armour`) або назвою.",
        "",
        "| Пасивка | Емоції (по порядку) | Ефект |",
        "|---|---|---|",
    ]
    for name, e1, e2, e3, stats, links in rows:
        effect = "; ".join(json.loads(stats)).replace("\n", " ").replace("|", "\\|")
        star = " ★" if json.loads(links) == [] else ""
        lines.append(f"| **{name}**{star} | {e1} → {e2} → {e3} | {effect} |")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)} ({len(rows)} recipes)")


if __name__ == "__main__":
    main()
