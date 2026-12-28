"""Fetch PoE 2 1.0 item modifiers from poe2db.tw and generate crafting/modifiers.md + crafting/modifiers/*.md.

Usage:
  py scripts/fetch_modifiers.py
"""

from __future__ import annotations

import html as html_lib
import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_INDEX = ROOT / "crafting" / "modifiers.md"
OUT_DIR = ROOT / "crafting" / "modifiers"

# (filename_stem, title_uk, shared_sections, items)
# items: list of (poe2db_slug, heading_title)
# shared_sections: list of (json_key, section_title_uk) printed ONCE per file if identical across all items in file
GROUPS: list[tuple[str, str, list[tuple[str, str]], list[tuple[str, str]]]] = [
    (
        "swords",
        "Мечі (Swords)",
        [("destruction", "Thrud's Might (спільне для зброї)")],
        [
            ("Two_Hand_Swords", "Two Hand Swords (дворучні мечі)"),
            ("One_Hand_Swords", "One Hand Swords (одноручні мечі)"),
        ],
    ),
    (
        "maces",
        "Булави (Maces)",
        [("destruction", "Thrud's Might (спільне для зброї)")],
        [
            ("Two_Hand_Maces", "Two Hand Maces (дворучні булави)"),
            ("One_Hand_Maces", "One Hand Maces (одноручні булави)"),
        ],
    ),
    (
        "melee-other",
        "Інша зброя ближнього бою",
        [("destruction", "Thrud's Might (спільне для зброї)")],
        [
            ("Quarterstaves", "Quarterstaves (бойові палиці)"),
            ("Spears", "Spears (списи)"),
            ("Daggers", "Daggers (кинджали)"),
            ("Talismans", "Talismans (талісмани)"),
        ],
    ),
    (
        "ranged",
        "Зброя дальнього бою й пастки",
        [("destruction", "Thrud's Might (спільне для зброї)")],
        [
            ("Bows", "Bows (луки)"),
            ("Crossbows", "Crossbows (арбалети)"),
            ("Traps", "Traps (пастки)"),
        ],
    ),
    (
        "caster",
        "Кастерська зброя",
        [("destruction", "Thrud's Might (спільне для зброї)")],
        [
            ("Wands", "Wands (жезли)"),
            ("Sceptres", "Sceptres (скіпетри)"),
            ("Staves", "Staves (посохи)"),
        ],
    ),
    (
        "offhand",
        "Офхенд (щити, фокуси, сагайдаки)",
        [],
        [
            ("Tower_Shields", "Tower Shields (баштові щити)"),
            ("Targes", "Targes (тарчі)"),
            ("Bucklers", "Bucklers (баклери)"),
            ("Crest_Shields", "Crest Shields (гербові щити)"),
            ("Foci", "Foci (фокуси)"),
            ("Quivers", "Quivers (сагайдаки)"),
        ],
    ),
    (
        "body-armours",
        "Нагрудники (Body Armours)",
        [("soul", "Medved's Tending (спільне для нагрудників)")],
        [
            ("Body_Armours_str", "Body Armours — Str"),
            ("Body_Armours_dex", "Body Armours — Dex"),
            ("Body_Armours_int", "Body Armours — Int"),
            ("Body_Armours_str_dex", "Body Armours — Str/Dex"),
            ("Body_Armours_str_int", "Body Armours — Str/Int"),
            ("Body_Armours_dex_int", "Body Armours — Dex/Int"),
            ("Body_Armours_str_dex_int", "Body Armours — Str/Dex/Int"),
        ],
    ),
    (
        "helmets",
        "Шоломи (Helmets)",
        [("berserking", "Vorana's Carnage (спільне для шоломів)")],
        [
            ("Helmets_str", "Helmets — Str"),
            ("Helmets_dex", "Helmets — Dex"),
            ("Helmets_int", "Helmets — Int"),
            ("Helmets_str_dex", "Helmets — Str/Dex"),
            ("Helmets_str_int", "Helmets — Str/Int"),
            ("Helmets_dex_int", "Helmets — Dex/Int"),
        ],
    ),
    (
        "gloves",
        "Рукавиці (Gloves)",
        [
            ("marksman", "Kolr's Hunt (спільне для рукавиць)"),
            ("decay", "Katla's Gloom (спільне для рукавиць)"),
        ],
        [
            ("Gloves_str", "Gloves — Str"),
            ("Gloves_dex", "Gloves — Dex"),
            ("Gloves_int", "Gloves — Int"),
            ("Gloves_str_dex", "Gloves — Str/Dex"),
            ("Gloves_str_int", "Gloves — Str/Int"),
            ("Gloves_dex_int", "Gloves — Dex/Int"),
        ],
    ),
    (
        "boots",
        "Чоботи (Boots)",
        [("chronomancy", "Uhtred's Sidereus (спільне для чобіт)")],
        [
            ("Boots_str", "Boots — Str"),
            ("Boots_dex", "Boots — Dex"),
            ("Boots_int", "Boots — Int"),
            ("Boots_str_dex", "Boots — Str/Dex"),
            ("Boots_str_int", "Boots — Str/Int"),
            ("Boots_dex_int", "Boots — Dex/Int"),
        ],
    ),
    (
        "jewellery",
        "Біжутерія (Amulets, Rings, Belts)",
        [],
        [
            ("Amulets", "Amulets (амулети)"),
            ("Rings", "Rings (кільця)"),
            ("Belts", "Belts (пояси)"),
        ],
    ),
    (
        "jewels",
        "Джевели (Jewels)",
        [],
        [
            ("Ruby", "Ruby"),
            ("Emerald", "Emerald"),
            ("Sapphire", "Sapphire"),
            ("Diamond", "Diamond"),
            ("Time-Lost_Ruby", "Time-Lost Ruby"),
            ("Time-Lost_Emerald", "Time-Lost Emerald"),
            ("Time-Lost_Sapphire", "Time-Lost Sapphire"),
            ("Time-Lost_Diamond", "Time-Lost Diamond"),
        ],
    ),
    (
        "flasks-and-charms",
        "Фласки й чарми (Flasks & Charms)",
        [],
        [
            ("Life_Flasks", "Life Flasks (фласки здоров'я)"),
            ("Mana_Flasks", "Mana Flasks (фласки мани)"),
            ("Charms", "Charms (чарми)"),
        ],
    ),
]


def fetch_mods_view(slug: str) -> tuple[str, dict]:
    url = f"https://poe2db.tw/us/{slug}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    raw = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", errors="replace")
    marker = "new ModsView("
    idx = raw.find(marker)
    if idx == -1:
        raise ValueError(f"ModsView not found on {url}")
    data, _ = json.JSONDecoder().raw_decode(raw, idx + len(marker))
    return slug, data


def clean_html_text(s: str) -> str:
    if not s:
        return ""
    s = html_lib.unescape(s)
    # Hybrid stat lines on poe2db are separated by <br> or block tags
    s = re.sub(r"<br\s*/?>", " / ", s, flags=re.I)
    s = re.sub(r"</(?:div|p|li)>\s*<(?:div|p|li)[^>]*>", " / ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    # Normalize ranges and spacing: "( 34 — 51 ) %" -> "(34—51)%"
    s = re.sub(r"\(\s*", "(", s)
    s = re.sub(r"\s*\)", ")", s)
    s = re.sub(r"\s*[—–]\s*", "—", s)
    s = re.sub(r"\s+%", "%", s)
    s = re.sub(r"\s+,", ",", s)
    s = re.sub(r"\s+/", " /", s)
    s = re.sub(r"/\s+", "/ ", s)
    # Remove leading/trailing slash artifacts
    s = re.sub(r"^(?:/\s*)+|(?:\s*/)+$", "", s).strip()
    return s


def clean_name(s: str) -> str:
    if not s:
        return ""
    s = html_lib.unescape(s)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def mod_template(text: str) -> str:
    """Normalize numeric values/ranges so tiers of the same mod collapse, while distinct mods stay separate."""
    return re.sub(r"\([\d.]+—[\d.]+\)|\b\d+(?:\.\d+)?\b", "#", text)


def parse_weight(val) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return 0.0


def format_weighted_section(items: list[dict], gen_id: str | None = None) -> list[str]:
    filtered = [it for it in items if gen_id is None or str(it.get("ModGenerationTypeID")) == gen_id]
    if not filtered:
        return []

    total_weight = sum(parse_weight(it.get("DropChance")) for it in filtered)

    # Group by (ModFamilyList, stat_template) preserving first-seen order
    groups: dict[tuple, list[dict]] = {}
    for it in filtered:
        txt = clean_html_text(it.get("str", ""))
        fam = tuple(it.get("ModFamilyList") or ())
        key = (fam, mod_template(txt))
        groups.setdefault(key, []).append(it)

    lines: list[str] = []
    for _, tiers in groups.items():
        # Pick highest-level tier (on tie, last entry in poe2db order is typically highest tier)
        top = max(enumerate(tiers), key=lambda x: (int(x[1].get("Level") or 0), x[0]))[1]
        txt = clean_html_text(top.get("str", ""))
        lvl = int(top.get("Level") or 0)
        n_tiers = len(tiers)
        w = sum(parse_weight(t.get("DropChance")) for t in tiers)
        if total_weight > 0 and w > 0:
            pct = f", {100.0 * w / total_weight:.3f}%"
        else:
            pct = ""
        lines.append(f"- {txt} — {n_tiers}T, ilvl {lvl}{pct}")
    return lines


def format_named_section(items: list[dict], gen_id: str | None = None) -> list[str]:
    """For Perfect Essence / Alloy and Liquid Emotions: show currency/item source name."""
    filtered = [it for it in items if gen_id is None or str(it.get("ModGenerationTypeID")) == gen_id]
    if not filtered:
        return []
    lines: list[str] = []
    seen: set[tuple[str, str, int]] = set()
    for it in filtered:
        src = clean_name(it.get("Name", ""))
        txt = clean_html_text(it.get("str", ""))
        lvl = int(it.get("Level") or 0)
        key = (src, txt, lvl)
        if key in seen:
            continue
        seen.add(key)
        lvl_part = f", ilvl {lvl}" if lvl > 1 else ""
        if src:
            lines.append(f"- **{src}:** {txt}{lvl_part}")
        else:
            lines.append(f"- {txt}{lvl_part}")
    return lines


def format_flat_section(items: list[dict]) -> list[str]:
    """For Corrupted implicits and Orb of Sacrifice (corruption_upgrade)."""
    if not items:
        return []
    lines: list[str] = []
    for it in items:
        txt = clean_html_text(it.get("str", ""))
        lvl = int(it.get("Level") or 0)
        lvl_part = f" (ilvl {lvl})" if lvl > 1 else ""
        lines.append(f"- {txt}{lvl_part}")
    return lines


def render_shared_block(title: str, items: list[dict]) -> list[str]:
    out = [f"## {title}"]
    pref = format_weighted_section(items, "1")
    suff = format_weighted_section(items, "2")
    if pref:
        out.append("#### Префікси")
        out.extend(pref)
    if suff:
        out.append("#### Суфікси")
        out.extend(suff)
    if not pref and not suff:
        out.extend(format_weighted_section(items, None))
    out.append("")
    return out


def render_item_section(heading: str, data: dict, skip_keys: set[str]) -> list[str]:
    out = [f"## {heading}"]

    # 1. Base prefixes & suffixes
    pref = format_weighted_section(data.get("normal", []), "1")
    if pref:
        out.append("#### Префікси (звичайні)")
        out.extend(pref)
    suff = format_weighted_section(data.get("normal", []), "2")
    if suff:
        out.append("#### Суфікси (звичайні)")
        out.extend(suff)

    # 2. Bloodmarks
    bm = format_weighted_section(data.get("bloodmark", []), None)
    if bm:
        out.append("#### Bloodmarks-суфікси (Bloodvial)")
        out.extend(bm)

    # 3. Perfect Essence / Alloy
    pe = data.get("perfect_essence", [])
    if pe:
        pe_p = format_named_section(pe, "1")
        pe_s = format_named_section(pe, "2")
        if pe_p:
            out.append("#### Perfect Essence / Alloy — префікси")
            out.extend(pe_p)
        if pe_s:
            out.append("#### Perfect Essence / Alloy — суфікси")
            out.extend(pe_s)

    # 4. Liquid Emotions (Jewels)
    liq = data.get("liquid", [])
    if liq:
        liq_p = format_named_section(liq, "1")
        liq_s = format_named_section(liq, "2")
        if liq_p:
            out.append("#### Liquid Emotions — префікси")
            out.extend(liq_p)
        if liq_s:
            out.append("#### Liquid Emotions — суфікси")
            out.extend(liq_s)

    # 5. Desecrated
    des = data.get("desecrated", [])
    if des:
        des_p = format_weighted_section(des, "1")
        des_s = format_weighted_section(des, "2")
        if des_p:
            out.append("#### Desecrated-префікси (кістки Абісу)")
            out.extend(des_p)
        if des_s:
            out.append("#### Desecrated-суфікси (кістки Абісу)")
            out.extend(des_s)

    # 6. Otherworldly / Genesis Tree
    for key, label in [
        ("breach_otherworldly", "Otherworldly (Altered Collarbone)"),
        ("breach_minion", "The Genesis Tree — Minion"),
        ("breach_caster", "The Genesis Tree — Caster"),
    ]:
        arr = data.get(key, [])
        if arr:
            p = format_weighted_section(arr, "1")
            s = format_weighted_section(arr, "2")
            if p:
                out.append(f"#### {label} — префікси")
                out.extend(p)
            if s:
                out.append(f"#### {label} — суфікси")
                out.extend(s)

    # 7. Any non-shared special sections (if ever non-identical across file)
    for key, label in [
        ("destruction", "Thrud's Might"),
        ("soul", "Medved's Tending"),
        ("berserking", "Vorana's Carnage"),
        ("marksman", "Kolr's Hunt"),
        ("decay", "Katla's Gloom"),
        ("chronomancy", "Uhtred's Sidereus"),
    ]:
        if key in skip_keys:
            continue
        arr = data.get(key, [])
        if arr:
            p = format_weighted_section(arr, "1")
            s = format_weighted_section(arr, "2")
            if p:
                out.append(f"#### {label} — префікси")
                out.extend(p)
            if s:
                out.append(f"#### {label} — суфікси")
                out.extend(s)

    # 8. Corrupted & Orb of Sacrifice
    corr = format_flat_section(data.get("corrupted", []))
    if corr:
        out.append("#### Corrupted (імплісіти Vaal Orb)")
        out.extend(corr)
    sac = format_flat_section(data.get("corruption_upgrade", []))
    if sac:
        out.append("#### Orb of Sacrifice (посилений корапт)")
        out.extend(sac)

    out.append("")
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Cyrillic paths and names, the pipe is ANSI
    today = date.today().isoformat()
    all_slugs = [slug for _, _, _, items in GROUPS for slug, _ in items]
    print(f"Fetching {len(all_slugs)} pages from poe2db.tw...", flush=True)

    fetched: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=10) as ex:
        for slug, data in ex.map(fetch_mods_view, all_slugs):
            fetched[slug] = data

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # Write per-group markdown files
    summary_rows: list[tuple[str, str, int, int]] = []
    for stem, title_uk, shared_specs, items in GROUPS:
        # Verify shared sections are identical across all items in this group
        verified_shared: list[tuple[str, str, list[dict]]] = []
        skip_keys: set[str] = set()
        for key, sec_title in shared_specs:
            sigs = []
            for slug, _ in items:
                arr = fetched[slug].get(key, [])
                sig = sorted(
                    (str(i.get("ModGenerationTypeID")), int(i.get("Level") or 0), clean_html_text(i.get("str", "")))
                    for i in arr
                )
                sigs.append((slug, sig, arr))
            if sigs and sigs[0][1] and all(s[1] == sigs[0][1] for s in sigs):
                verified_shared.append((key, sec_title, sigs[0][2]))
                skip_keys.add(key)

        lines = [
            "---",
            f'title: "Модифікатори: {title_uk} (PoE 2 1.0)"',
            "tags: [poe2, crafting, modifiers, reference]",
            "patch: 1.0",
            f'updated: "{today}"',
            f'source: "poe2db.tw (Modifiers Calc), зібрано {today}"',
            "---",
            "",
            f"# Модифікатори: {title_uk}",
            "",
            "Індекс і пояснення формату: [[modifiers|Модифікатори по слотах]]. Гайд із крафту: [[crafting-guide|Крафт у PoE 2]].",
            "",
        ]

        # Quick table of contents for files with >2 classes
        if len(items) > 1 or verified_shared:
            for slug, heading in items:
                lines.append(f"- [[#{heading}|{heading}]]")
            for _, sec_title, _ in verified_shared:
                lines.append(f"- [[#{sec_title}|{sec_title}]]")
            lines.append("")

        for _, sec_title, arr in verified_shared:
            lines.extend(render_shared_block(sec_title, arr))

        for slug, heading in items:
            lines.extend(render_item_section(heading, fetched[slug], skip_keys))

        content = "\n".join(lines).rstrip() + "\n"
        out_path = OUT_DIR / f"{stem}.md"
        out_path.write_text(content, encoding="utf-8")
        summary_rows.append((stem, title_uk, len(content.splitlines()), len(content.encode("utf-8"))))

    # Write index crafting/modifiers.md
    index_lines = [
        "---",
        'title: "Модифікатори по слотах (PoE 2 1.0)"',
        "tags: [poe2, crafting, modifiers, reference]",
        "patch: 1.0",
        f'updated: "{today}"',
        f'source: "poe2db.tw (Modifiers Calc), зібрано {today}"',
        "---",
        "",
        "# Модифікатори (префікси й суфікси) по типах спорядження",
        "",
        "Довідник до [[crafting-guide|Крафт у PoE 2]]. Модифікатори розкладені по файлах у підтеці `crafting/modifiers/` (оновлення: `py scripts/fetch_modifiers.py`).",
        "",
        "> Пріоритети модів під свій білд — у документі його поточного етапу.",
        "",
        "## Розділи",
        "",
        "### Зброя та офхенд",
        "- [[swords|Мечі (Swords)]] — Two Hand Swords, One Hand Swords *(+ Thrud's Might)*",
        "- [[maces|Булави (Maces)]] — Two Hand Maces, One Hand Maces *(+ Thrud's Might)*",
        "- [[melee-other|Інша зброя ближнього бою]] — Quarterstaves, Spears, Daggers, Talismans *(+ Thrud's Might)*",
        "- [[ranged|Зброя дальнього бою й пастки]] — Bows, Crossbows, Traps *(+ Thrud's Might)*",
        "- [[caster|Кастерська зброя]] — Wands, Sceptres, Staves *(+ Thrud's Might)*",
        "- [[offhand|Офхенд]] — Tower Shields, Targes, Bucklers, Crest Shields, Foci, Quivers",
        "",
        "### Броня",
        "- [[body-armours|Нагрудники (Body Armours)]] — Str, Dex, Int, Str/Dex, Str/Int, Dex/Int, Str/Dex/Int *(+ Medved's Tending)*",
        "- [[helmets|Шоломи (Helmets)]] — Str, Dex, Int, Str/Dex, Str/Int, Dex/Int *(+ Vorana's Carnage)*",
        "- [[gloves|Рукавиці (Gloves)]] — Str, Dex, Int, Str/Dex, Str/Int, Dex/Int *(+ Kolr's Hunt, Katla's Gloom)*",
        "- [[boots|Чоботи (Boots)]] — Str, Dex, Int, Str/Dex, Str/Int, Dex/Int *(+ Uhtred's Sidereus)*",
        "",
        "### Біжутерія, джевели, фласки",
        "- [[jewellery|Біжутерія]] — Amulets, Rings, Belts *(+ Otherworldly, Genesis Tree Minion/Caster)*",
        "- [[jewels|Джевели]] — Ruby, Emerald, Sapphire, Diamond + Time-Lost *(+ Liquid Emotions)*",
        "- [[flasks-and-charms|Фласки й чарми]] — Life Flasks, Mana Flasks, Charms",
        "",
        "## Як читати рядок",
        "",
        "`- <текст мода> — <N>T, ilvl <X>, <вага %>`",
        "",
        "- **Текст** показує значення **найкращого тиру** (T1). Через « / » записано гібридний мод (дві властивості в одному слоті).",
        "- **NT** — скільки тирів має цей мод (від слабкого до T1). Взаємовиключні моди з однієї групи записані **окремими рядками**.",
        "- **ilvl X** — мінімальний item level предмета для **топ-тиру**. Нижчі тири доступні раніше.",
        "- **Вага %** — приблизний шанс випадіння серед модів тієї ж секції. ⚠️ Це оцінка poe2db: GGG не публікує ваги.",
        "",
        "## Типи секцій",
        "",
        "| Секція | Звідки береться |",
        "|---|---|",
        "| Префікси / Суфікси (звичайні) | Звичайний крафт і дроп (Transmutation, Exalt, Chaos, звичайні есенції…) |",
        "| Bloodmarks | **Bloodvial** (Komaki / Eldra / Rithva / Sevira). Тільки суфікс, мін. ilvl 65, один на предмет |",
        "| Perfect Essence / Alloy | **Perfect Essences** та **Alloys** — ексклюзивні моди, що не падають звичайно |",
        "| Desecrated | **Кістки Абісу** (Jawbone / Rib / Collarbone), розкриваються у Well of Souls |",
        "| Otherworldly / Genesis Tree | **Altered Collarbone** та **The Genesis Tree** (Minion / Caster) на біжутерії |",
        "| Thrud's Might / Medved's Tending / Vorana's Carnage / Kolr's Hunt / Katla's Gloom / Uhtred's Sidereus | Спецмоди Експедиції (ilvl 65), спільні для відповідного слота |",
        "| Liquid Emotions | Аноінт/емоції на джевелах |",
        "| Corrupted / Orb of Sacrifice | Корапт-імплісіти (Vaal Orb) та посилений корапт (**Orb of Sacrifice**) |",
        "",
        "## Чого тут немає",
        "",
        "- **Augment (руни/soul cores)** і **Bonded Modifiers (Runeforging)**: див. [[runes-and-verisium]] або `poe2brain` (`wiki augment`).",
        "- **Звичайні Essence**: фіксовані тири тих самих базових модів (див. [[crafting-guide]]).",
        "- **Relics / Tablets**: ендгейм-предмети Trial of the Sekhemas / Atlas — дивись на [poe2db: Modifiers](https://poe2db.tw/us/Modifiers).",
        "",
    ]
    OUT_INDEX.write_text("\n".join(index_lines), encoding="utf-8")

    print(f"\nGenerated {OUT_INDEX.relative_to(ROOT)} + {len(summary_rows)} files in {OUT_DIR.relative_to(ROOT)}:")
    total_lines = 0
    total_bytes = 0
    for stem, title_uk, n_lines, n_bytes in summary_rows:
        total_lines += n_lines
        total_bytes += n_bytes
        print(f"  {stem + '.md':24s} {n_lines:4d} lines  {n_bytes / 1024:5.1f} KB  ({title_uk})")
    print(f"Total in crafting/modifiers/: {total_lines} lines, {total_bytes / 1024:.1f} KB")


if __name__ == "__main__":
    main()
