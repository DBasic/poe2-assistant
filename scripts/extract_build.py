"""Extract Mobalytics PoE 2 build JSON into Obsidian-friendly Markdown.

Usage:
  py scripts/extract_build.py             # the active build (user/config.json)
  py scripts/extract_build.py <build>     # another folder of user/builds/

Settings: `guide` in the build's build.json; `raw` = file in raw/mobalytics/, `variants` = {variant title: output file}.

Writes only the guide and variant files; refuses to replace a file whose frontmatter has no `auto-generated` tag (a manual one).
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from config import BUILD

ROOT = Path(__file__).resolve().parent.parent
TREE_NODES = ROOT / "data" / "passive-nodes.json"  # Mobalytics node slug -> name and text

EQUIP_SLOTS = [
    ("mainHand", "Main Hand"),
    ("offHand", "Off Hand"),
    ("helmet", "Helmet"),
    ("body", "Body Armour"),
    ("gloves", "Gloves"),
    ("boots", "Boots"),
    ("amulet", "Amulet"),
    ("leftRing", "Left Ring"),
    ("rightRing", "Right Ring"),
    ("extraRing", "Extra Ring"),
    ("belt", "Belt"),
    ("flask1", "Flask 1"),
    ("flask2", "Flask 2"),
    ("charm1", "Charm 1"),
    ("charm2", "Charm 2"),
    ("charm3", "Charm 3"),
]


def slug_to_title(slug: str) -> str:
    if not slug:
        return ""
    parts = slug.split("-")
    roman = {"i": "I", "ii": "II", "iii": "III", "iv": "IV", "v": "V"}
    out = []
    for p in parts:
        if p.lower() in roman:
            out.append(roman[p.lower()])
        else:
            out.append(p.capitalize())
    return " ".join(out)


def lexical_to_md(node: Any, indent: int = 0) -> str:
    """Convert Mobalytics Lexical rich-text JSON to clean Markdown."""
    if not node:
        return ""
    if isinstance(node, dict) and "type" not in node and "value" in node:
        return lexical_to_md(node["value"], indent)
    if isinstance(node, dict) and "type" not in node and "root" in node:
        return lexical_to_md(node["root"], indent)
    if not isinstance(node, dict):
        return str(node)

    ntype = node.get("type", "")
    children = node.get("children", [])

    if ntype == "root":
        blocks = [lexical_to_md(c, indent).rstrip() for c in children]
        text = "\n\n".join(b for b in blocks if b)
        return re.sub(r"\n{3,}", "\n\n", text).strip()

    if ntype == "paragraph":
        inner = "".join(lexical_to_md(c, indent) for c in children).strip()
        return inner

    if ntype == "heading":
        tag = node.get("tag", "h3")
        level = int(tag[1]) if len(tag) == 2 and tag[1].isdigit() else 3
        level = min(max(level + 1, 2), 6)
        inner = "".join(lexical_to_md(c, indent) for c in children).strip()
        return f"{'#' * level} {inner}" if inner else ""

    if ntype == "list":
        ordered = node.get("listType") == "number"
        lines = []
        idx = 1
        for c in children:
            item_txt = lexical_to_md(c, indent + 1).strip()
            if not item_txt:
                continue
            prefix = f"{idx}. " if ordered else "- "
            lines.append("  " * indent + prefix + item_txt)
            idx += 1
        return "\n".join(lines)

    if ntype == "listitem":
        parts = []
        for c in children:
            t = lexical_to_md(c, indent)
            if t:
                parts.append(t)
        return "".join(parts).strip()

    if ntype == "horizontalrule":
        return "---"

    if ntype == "linebreak":
        return "\n"

    if ntype == "link":
        url = node.get("url", "")
        inner = "".join(lexical_to_md(c, indent) for c in children).strip() or url
        return f"[{inner}]({url})" if url else inner

    if ntype == "text":
        txt = node.get("text", "")
        if not txt:
            return ""
        fmt = node.get("format", 0) or 0
        if fmt & 16:  # code
            return f"`{txt}`"
        if (fmt & 1) and txt.strip():  # bold
            return f"**{txt.strip()}**" if txt == txt.strip() else f" **{txt.strip()}** "
        if (fmt & 2) and txt.strip():  # italic
            return f"*{txt.strip()}*"
        return txt

    # Entity mentions (skills, items, passives, etc.)
    for key in ("name", "title", "text", "label"):
        if isinstance(node.get(key), str) and node[key].strip():
            return f"**{node[key].strip()}**"
    if isinstance(node.get("slug"), str) and node["slug"].strip():
        return f"**{slug_to_title(node['slug'])}**"
    if children:
        return "".join(lexical_to_md(c, indent) for c in children)
    return ""


def load_doc(raw_path: Path) -> dict[str, Any]:
    raw = json.loads(raw_path.read_text(encoding="utf-8"))
    if "poe2State" in raw and "apollo" in raw["poe2State"]:
        raw = raw["poe2State"]["apollo"]
    docs = raw["graphqlV2"]["queries"][1]["state"]["data"][0]["game"]["documents"]
    for key in ("userGeneratedDocumentBySlugifiedName", "userGeneratedDocumentBySlug"):
        if key in docs and docs[key] and docs[key].get("data"):
            return docs[key]["data"]
    raise KeyError(f"Unsupported Mobalytics document keys: {list(docs.keys())}")


def load_tree_lookup() -> dict[str, Any]:
    return json.loads(TREE_NODES.read_text(encoding="utf-8"))


def anoint_name(slug: str) -> str:
    """Mobalytics gives only `anointment-<passive id>`; poe.ninja downloads hold `Allocates [<passive id>|<name>]`."""
    pid = slug.removeprefix("anointment-")
    for path in sorted([*(ROOT / "raw" / "poeninja").glob("*.json"), *(ROOT / "user" / "builds").glob("*/peers/*.json")]):
        if m := re.search(rf"Allocates \[{re.escape(pid)}\|([^\]]+)\]", path.read_text(encoding="utf-8")):
            return m[1]
    return f"{pid} (назву не знайдено)"


def _format_item_entry(label: str, slot: dict[str, Any], lines: list[str]) -> None:
    item = slot.get("commonItem") or slot.get("uniqueItem") or slot.get("item")
    if not item:
        return
    name = item.get("name") or slug_to_title(item.get("slug", ""))
    is_unique = item.get("isUnique", False)
    badge = " *(Unique)*" if is_unique else ""
    lines.append(f"### {label}: {name}{badge}")

    # Item requirements / stats
    reqs = [f"{r['name']} {r['value']}" for r in (item.get("requirements") or []) if r.get("name")]
    if reqs:
        lines.append(f"- **Вимоги:** {', '.join(reqs)}")

    # Explicit descriptions
    explicits = item.get("explicitDescriptions") or []
    if explicits:
        lines.append("- **Моди:**")
        for mod in explicits:
            desc = mod.get("description", "").strip()
            if not desc:
                continue
            must = " **(обов'язково)**" if mod.get("mustHave") else ""
            lines.append(f"  - {desc}{must}")

    # Runes / sockets / enchant / anointment
    runes = slot.get("runes") or item.get("runes") or []
    if runes:
        rune_names = [r.get("name") or slug_to_title(r.get("slug", "")) for r in runes if isinstance(r, dict)]
        if rune_names:
            lines.append(f"- **Руни:** {', '.join(rune_names)}")

    anoint = slot.get("anointment")
    if anoint:
        aname = (anoint.get("name") or anoint_name(anoint.get("slug", ""))) if isinstance(anoint, dict) else str(anoint)
        lines.append(f"- **Anointment:** {aname}")

    lines.append("")


def format_equipment(eq: dict[str, Any] | None) -> str:
    if not eq:
        return "_Немає даних про екіпірування для цього етапу._\n"
    lines: list[str] = []
    for key, label in EQUIP_SLOTS:
        slot = eq.get(key)
        if not slot or not isinstance(slot, dict):
            continue
        if any(k in slot for k in ("set1", "set2", "set3")):
            for skey, slabel in (("set1", "Set 1"), ("set2", "Set 2"), ("set3", "Set 3")):
                sub = slot.get(skey)
                if isinstance(sub, dict):
                    _format_item_entry(f"{label} ({slabel})", sub, lines)
        else:
            _format_item_entry(label, slot, lines)

    prio = [p for p in (eq.get("priorityList") or []) if isinstance(p, dict) and not p.get("isExcluded")]
    if prio:
        lines.append("### Equipment Priority")
        lines.append("")
        for idx, p in enumerate(prio, 1):
            pname = p.get("name") or slug_to_title(p.get("slug", ""))
            ptype = p.get("type") or ""
            notes = (p.get("notes") or "").strip()
            extra = f" ({ptype})" if ptype else ""
            if notes:
                extra += f" — {notes}"
            lines.append(f"{idx}. **{pname}**{extra}")
        lines.append("")

    return "\n".join(lines) if lines else "_Слоти екіпірування порожні._\n"


def format_skill_gems(sg: dict[str, Any] | None) -> str:
    if not sg:
        return "_Немає даних про скіл-геми._\n"
    lines: list[str] = []
    reqs = sg.get("gemRequirements")
    if isinstance(reqs, dict):
        req_str = ", ".join(f"{k.upper()}: {v}" for k, v in reqs.items() if v)
        if req_str:
            lines.append(f"**Вимоги до атрибутів (геми):** {req_str}\n")

    gems = sg.get("gems") or []
    active_by_slug: dict[str, str] = {}
    for idx, g in enumerate(gems, 1):
        active = g.get("activeSkill") or {}
        name = active.get("name") or slug_to_title(active.get("gemSlug", ""))
        if not name:
            continue
        if active.get("gemSlug"):
            active_by_slug[active["gemSlug"]] = name
        wset = g.get("grantedByWeaponSet")
        wset_str = f" *(Weapon Set {wset})*" if wset else ""
        subs = g.get("subSkills") or []
        sub_names = [
            s.get("name") or slug_to_title(s.get("gemSlug", ""))
            for s in subs
            if isinstance(s, dict) and (s.get("name") or s.get("gemSlug"))
        ]
        if sub_names:
            lines.append(f"{idx}. **{name}**{wset_str} — {' + '.join(sub_names)}")
        else:
            lines.append(f"{idx}. **{name}**{wset_str}")
    lines.append("")

    prio = sg.get("priorityGems") or []
    if prio:
        lines.append("### Gem Priority (порядок сапорт-гемів)")
        lines.append("")
        for idx, pg in enumerate(prio, 1):
            if not isinstance(pg, dict):
                continue
            pname = pg.get("name") or slug_to_title(pg.get("gemSlug", ""))
            if not pname:
                continue
            pslug = pg.get("parentActiveSkillGemSlug")
            parent = active_by_slug.get(pslug) or (slug_to_title(pslug) if pslug else "")
            if parent:
                lines.append(f"{idx}. **{pname}** → {parent}")
            else:
                lines.append(f"{idx}. **{pname}**")
        lines.append("")

    return "\n".join(lines)


def format_passive_tree(
    pt: dict[str, Any] | None,
    tree_lookup: dict[str, Any],
    prev_slugs: set[str] | None,
    ascendancy: str,
) -> tuple[str, set[str]]:
    if not pt:
        return "_Немає даних про дерево пасивок._\n", set()

    nodes_db = tree_lookup.get("nodes", {})
    main_slugs = (pt.get("mainTree") or {}).get("selectedSlugs") or []
    asc_slugs = (pt.get("ascendancyTree") or {}).get("selectedSlugs") or []
    set1_slugs = (pt.get("set1Tree") or {}).get("selectedSlugs") or []
    set2_slugs = (pt.get("set2Tree") or {}).get("selectedSlugs") or []
    set3_slugs = (pt.get("set3Tree") or {}).get("selectedSlugs") or []
    attr_nodes = pt.get("attributeNodes") or []
    choice_nodes = pt.get("choiceNodes") or []

    all_main = set(main_slugs) | set(asc_slugs)
    lines: list[str] = []
    set3_part = f" · Weapon Set 3 `{len(set3_slugs)}`" if set3_slugs else ""
    lines.append(
        f"**Всього вузлів:** Main `{len(main_slugs)}` · Ascendancy `{len(asc_slugs)}` · "
        f"Weapon Set 1 `{len(set1_slugs)}` · Weapon Set 2 `{len(set2_slugs)}`{set3_part}"
    )

    if attr_nodes:
        attr_counts = Counter(
            a.get("attribute") or a.get("stat") or a.get("value") or str(a)
            for a in attr_nodes
            if isinstance(a, dict)
        )
        if attr_counts:
            summary = ", ".join(f"{k}: {v}" for k, v in sorted(attr_counts.items()))
            lines.append(f"**Travel-атрибути ({len(attr_nodes)}):** {summary}")

    if choice_nodes:
        formatted_choices = []
        for ch in choice_nodes:
            if isinstance(ch, dict):
                ns = ch.get("nodeSlug", "")
                os_ = ch.get("optionSlug", "")
                nname = nodes_db.get(ns, {}).get("name") or ns
                oname = nodes_db.get(os_, {}).get("name") or os_
                formatted_choices.append(f"{nname} → {oname}")
            else:
                formatted_choices.append(str(ch))
        lines.append(f"**Choice-вузли:** {'; '.join(formatted_choices)}")

    lines.append("")

    # Ascendancy nodes
    if asc_slugs:
        lines.append(f"### Ascendancy ({ascendancy})")
        for s in asc_slugs:
            info = nodes_db.get(s, {})
            name = info.get("name") or s
            descs = info.get("descriptions") or []
            marker = " *(NEW)*" if prev_slugs is not None and s not in prev_slugs else ""
            if descs:
                lines.append(f"- **{name}**{marker}: {'; '.join(descs)}")
            else:
                lines.append(f"- **{name}**{marker}")
        lines.append("")

    # Classify main tree nodes
    keystones = []
    notables = []
    jewels = []
    small_stats: Counter[str] = Counter()

    for s in main_slugs:
        info = nodes_db.get(s, {})
        name = info.get("name") or s
        descs = info.get("descriptions") or []
        is_new = prev_slugs is not None and s not in prev_slugs
        if info.get("keystone") or info.get("nodeType") == "KEYSTONE":
            keystones.append((name, descs, is_new))
        elif info.get("notable") or info.get("nodeType") == "NOTABLE":
            notables.append((name, descs, is_new))
        elif info.get("jewelSocket"):
            jewels.append((name, is_new))
        else:
            label = name if not descs else f"{name} ({'; '.join(descs)})"
            small_stats[label] += 1

    if keystones:
        lines.append("### Keystones")
        for name, descs, is_new in keystones:
            m = " *(NEW)*" if is_new else ""
            lines.append(f"- **{name}**{m}: {'; '.join(descs)}")
        lines.append("")

    if notables:
        lines.append(f"### Notables ({len(notables)})")
        for name, descs, is_new in notables:
            m = " *(NEW)*" if is_new else ""
            desc_str = f": {'; '.join(descs)}" if descs else ""
            lines.append(f"- **{name}**{m}{desc_str}")
        lines.append("")

    pt_jewels = pt.get("jewels") or []
    if jewels or pt_jewels:
        lines.append(f"### Jewel Sockets ({len(jewels)})")
        if jewels:
            lines.append(f"- Взято сокетів: {len(jewels)}")
        for j in pt_jewels:
            if not isinstance(j, dict):
                continue
            jname = slug_to_title(j.get("jewelSlug", "")) or "Jewel"
            badge = " *(Unique)*" if j.get("isUnique") else ""
            mods = [m for m in (j.get("prefixSlugs") or []) + (j.get("suffixSlugs") or []) if m]
            mod_str = f" — {', '.join(mods)}" if mods else ""
            lines.append(f"- **{jname}**{badge} (`{j.get('nodeSlug', '')}`){mod_str}")
        lines.append("")

    if set1_slugs or set2_slugs or set3_slugs:
        lines.append("### Weapon Set Passives")
        for label, slugs in (("Set 1", set1_slugs), ("Set 2", set2_slugs), ("Set 3", set3_slugs)):
            if not slugs:
                continue
            names = [nodes_db.get(s, {}).get("name") or s for s in slugs]
            lines.append(f"- **{label} ({len(slugs)}):** {', '.join(names)}")
        lines.append("")

    if small_stats:
        lines.append(f"### Малі вузли (зведення, {sum(small_stats.values())} шт.)")
        for label, cnt in small_stats.most_common(25):
            lines.append(f"- {cnt}× {label}")
        lines.append("")

    return "\n".join(lines), all_main


def build_guide_md(doc: dict[str, Any], cfg: dict[str, Any]) -> str:
    data = doc.get("data") or {}
    title = data.get("name", "PoE 2 Build")
    author = (doc.get("author") or {}).get("name") or cfg["default_author"]
    updated = doc.get("updatedAt", "")

    lines = [
        "---",
        f'title: "{title} — Guide"',
        f"tags: [{cfg['guide_tags']}]",
        "patch: 1.0",
        f'updated: "{updated}"',
        "---",
        "",
        f"# {title} — Загальний гайд",
        "",
        f"- **Автор:** {author}",
        f"- **Оновлено на Mobalytics:** `{updated}`",
        f"- **Джерело:** {cfg['source_url']}",
        cfg["guide_nav"],
        "",
    ]

    # Rich text sections in document order
    for c in doc.get("content", []):
        t = c.get("__typename")
        cdata = c.get("data") or {}
        if t == "NgfDocumentCmWidgetRichTextSimplifiedV2":
            sec_title = cdata.get("title") or "Section"
            body = lexical_to_md(cdata.get("simplifiedContent"))
            if body:
                lines.append(f"## {sec_title}")
                lines.append("")
                lines.append(body)
                lines.append("")
        elif t == "NgfDocumentCmWidgetStrengthsAndWeaknessesV1":
            strengths = lexical_to_md(cdata.get("strengths"))
            weaknesses = lexical_to_md(cdata.get("weaknesses"))
            if strengths or weaknesses:
                lines.append("## Strengths & Weaknesses")
                lines.append("")
                if strengths:
                    lines.append("### Сильні сторони")
                    lines.append(strengths)
                    lines.append("")
                if weaknesses:
                    lines.append("### Слабкі сторони")
                    lines.append(weaknesses)
                    lines.append("")

    # Quest rewards from build
    qrewards = (data.get("questRewards") or {}).get("quests") or []
    if qrewards:
        lines.append("## Quest Rewards (вибір автора білда)")
        lines.append("")
        lines.append("| Акт | Локація | Квест | Нагорода |")
        lines.append("|---|---|---|---|")
        for q in qrewards:
            qi = q.get("quest") or {}
            ri = q.get("reward") or {}
            act = qi.get("act", "")
            area = qi.get("area", "")
            qname = qi.get("name", "")
            rdesc = ri.get("bakedDescription") or ", ".join(ri.get("modifiers") or [])
            lines.append(f"| {act} | {area} | {qname} | {rdesc} |")
        lines.append("")

    pob = data.get("pobCode")
    if pob:
        lines.append("## PoB2 Code")
        lines.append("")
        lines.append(f"```\n{pob}\n```")
        lines.append("")

    return add_toc("\n".join(lines).strip() + "\n")


def add_toc(md: str) -> str:
    """Insert an Obsidian table of contents (## / ### headings) before the first ## heading."""
    heads, in_code = [], False
    for line in md.splitlines():
        if line.startswith("```"):
            in_code = not in_code
        m = None if in_code else re.match(r"^(##|###) (.+)$", line)
        if m:
            heads.append(("  " if m.group(1) == "###" else "") + f"- [[#{m.group(2)}|{m.group(2)}]]")
    pos = md.find("\n## ")
    if not heads or pos < 0:
        return md
    return md[: pos + 1] + "## Зміст\n\n" + "\n".join(heads) + "\n\n" + md[pos + 1 :]


def main() -> None:
    build = ROOT / "user" / "builds" / sys.argv[1] if len(sys.argv) > 1 else BUILD
    info_path = build / "build.json"
    info = json.loads(info_path.read_text(encoding="utf-8")) if info_path.exists() else {}
    if "guide" not in info:
        sys.exit(f"ERROR: {info_path}: no `guide` section")
    cfg = info["guide"]
    if not cfg.get("raw"):
        sys.exit(f"ERROR: {info_path}: `guide` has no `raw`: only a Mobalytics guide can be extracted, write the documents by hand")
    if not (ROOT / "raw" / "mobalytics" / cfg["raw"]).exists():
        sys.exit(f"ERROR: no raw/mobalytics/{cfg['raw']}: run scripts/mobalytics_fetch.js on the guide page and put the download there")
    for name in (cfg["guide_file"], *cfg["variants"].values()):
        old = build / name
        if old.exists() and "auto-generated" not in old.read_text(encoding="utf-8").split("\n---", 1)[0]:
            sys.exit(f"ERROR: {old} is a manual file (no tag auto-generated): give the generated one another name in build.json")
    out_dir = build
    out_dir.mkdir(parents=True, exist_ok=True)
    doc = load_doc(ROOT / "raw" / "mobalytics" / cfg["raw"])
    tree_lookup = load_tree_lookup()

    # 1. Write guide file
    guide_path = out_dir / cfg["guide_file"]
    guide_path.write_text(build_guide_md(doc, cfg), encoding="utf-8")
    print(f"Wrote {guide_path.relative_to(ROOT)}")

    # 2. Map variant IDs to titles
    cv = next(
        c for c in doc["content"] if c["__typename"] == "NgfDocumentCmWidgetContentVariantsV1"
    )
    id_to_title = {x["id"]: x.get("title", x["id"]) for x in cv["data"]["childrenVariants"]}
    id_to_cv = {x["id"]: x for x in cv["data"]["childrenVariants"]}
    widgets = {c.get("id"): c.get("data") or {} for c in doc["content"]}
    variants = doc["data"]["buildVariants"]["values"]
    updated = doc.get("updatedAt", "")

    variant_files: dict[str, str] = cfg["variants"]
    order = {t: i for i, t in enumerate(variant_files)}
    if cfg.get("only_listed_variants"):
        variants = [v for v in variants if id_to_title.get(v["id"], v["id"]) in variant_files]
    variants = sorted(variants, key=lambda v: order.get(id_to_title.get(v["id"], v["id"]), 999))

    prev_slugs: set[str] | None = None
    for v in variants:
        vtitle = id_to_title.get(v["id"], v["id"])
        fname = variant_files.get(vtitle, f"variant-{v['id']}.md")
        pt_md, cur_slugs = format_passive_tree(v.get("passiveTree"), tree_lookup, prev_slugs, info["ascendancy"])
        if cur_slugs:
            prev_slugs = cur_slugs

        # Author's notes: the variant summary and the text under each widget of this variant
        cvar = id_to_cv.get(v["id"]) or {}
        notes: dict[str, str] = {}
        for wid in cvar.get("childrenIds") or []:
            for key, val in widgets.get(wid, {}).items():
                if key.startswith("description") and isinstance(val, dict):
                    text = lexical_to_md(val).strip()
                    if text:
                        notes[key] = text
        def note(key: str) -> str:
            return f"> [!note] Нотатки автора\n> " + notes[key].replace("\n", "\n> ") + "\n" if key in notes else ""
        summary = lexical_to_md(cvar.get("description")).strip()
        atlas = notes.get("descriptionPoe2AtlasTree")

        content = "\n".join(
            [
                "---",
                f'title: "{cfg["short_title"]} — {vtitle}"',
                f"tags: [{cfg['variant_tags']}]",
                f'variant: "{vtitle}"',
                "patch: 1.0",
                f'updated: "{updated}"',
                "---",
                "",
                f"# {cfg['h1_prefix']} — {vtitle}",
                "",
                cfg["variant_nav"],
                "",
                *(["## Опис етапу (автор)", "", summary, ""] if summary else []),
                "## Skill Gems",
                "",
                note("descriptionPoeSkillGems"),
                format_skill_gems(v.get("skillGems")),
                "## Passive Tree",
                "",
                note("descriptionPoe2PassiveTree"),
                pt_md,
                "## Equipment (референс із проходження автора)",
                "",
                note("descriptionPoeEquipment"),
                format_equipment(v.get("equipment")),
                *(["## Atlas Tree (автор)", "", atlas] if atlas else []),
            ]
        )
        out_path = out_dir / fname
        out_path.write_text(content.strip() + "\n", encoding="utf-8")
        print(f"Wrote {out_path.relative_to(ROOT)} ({len(content)} chars)")


if __name__ == "__main__":
    main()
