---
title: "Модифікатори по слотах (PoE 2 1.0)"
tags: [poe2, crafting, modifiers, reference]
patch: 1.0
updated: "2026-12-20"
source: "poe2db.tw (Modifiers Calc), зібрано 2026-12-20"
---

# Модифікатори (префікси й суфікси) по типах спорядження

Довідник до [[crafting-guide|Крафт у PoE 2]]. Модифікатори розкладені по файлах у підтеці `crafting/modifiers/` (оновлення: `py scripts/fetch_modifiers.py`).

> Пріоритети модів під свій білд — у документі його поточного етапу.

## Розділи

### Зброя та офхенд
- [[swords|Мечі (Swords)]] — Two Hand Swords, One Hand Swords *(+ Thrud's Might)*
- [[maces|Булави (Maces)]] — Two Hand Maces, One Hand Maces *(+ Thrud's Might)*
- [[melee-other|Інша зброя ближнього бою]] — Quarterstaves, Spears, Daggers, Talismans *(+ Thrud's Might)*
- [[ranged|Зброя дальнього бою й пастки]] — Bows, Crossbows, Traps *(+ Thrud's Might)*
- [[caster|Кастерська зброя]] — Wands, Sceptres, Staves *(+ Thrud's Might)*
- [[offhand|Офхенд]] — Tower Shields, Targes, Bucklers, Crest Shields, Foci, Quivers

### Броня
- [[body-armours|Нагрудники (Body Armours)]] — Str, Dex, Int, Str/Dex, Str/Int, Dex/Int, Str/Dex/Int *(+ Medved's Tending)*
- [[helmets|Шоломи (Helmets)]] — Str, Dex, Int, Str/Dex, Str/Int, Dex/Int *(+ Vorana's Carnage)*
- [[gloves|Рукавиці (Gloves)]] — Str, Dex, Int, Str/Dex, Str/Int, Dex/Int *(+ Kolr's Hunt, Katla's Gloom)*
- [[boots|Чоботи (Boots)]] — Str, Dex, Int, Str/Dex, Str/Int, Dex/Int *(+ Uhtred's Sidereus)*

### Біжутерія, джевели, фласки
- [[jewellery|Біжутерія]] — Amulets, Rings, Belts *(+ Otherworldly, Genesis Tree Minion/Caster)*
- [[jewels|Джевели]] — Ruby, Emerald, Sapphire, Diamond + Time-Lost *(+ Liquid Emotions)*
- [[flasks-and-charms|Фласки й чарми]] — Life Flasks, Mana Flasks, Charms

## Як читати рядок

`- <текст мода> — <N>T, ilvl <X>, <вага %>`

- **Текст** показує значення **найкращого тиру** (T1). Через « / » записано гібридний мод (дві властивості в одному слоті).
- **NT** — скільки тирів має цей мод (від слабкого до T1). Взаємовиключні моди з однієї групи записані **окремими рядками**.
- **ilvl X** — мінімальний item level предмета для **топ-тиру**. Нижчі тири доступні раніше.
- **Вага %** — приблизний шанс випадіння серед модів тієї ж секції. ⚠️ Це оцінка poe2db: GGG не публікує ваги.

## Типи секцій

| Секція | Звідки береться |
|---|---|
| Префікси / Суфікси (звичайні) | Звичайний крафт і дроп (Transmutation, Exalt, Chaos, звичайні есенції…) |
| Bloodmarks | **Bloodvial** (Komaki / Eldra / Rithva / Sevira). Тільки суфікс, мін. ilvl 65, один на предмет |
| Perfect Essence / Alloy | **Perfect Essences** та **Alloys** — ексклюзивні моди, що не падають звичайно |
| Desecrated | **Кістки Абісу** (Jawbone / Rib / Collarbone), розкриваються у Well of Souls |
| Otherworldly / Genesis Tree | **Altered Collarbone** та **The Genesis Tree** (Minion / Caster) на біжутерії |
| Thrud's Might / Medved's Tending / Vorana's Carnage / Kolr's Hunt / Katla's Gloom / Uhtred's Sidereus | Спецмоди Експедиції (ilvl 65), спільні для відповідного слота |
| Liquid Emotions | Аноінт/емоції на джевелах |
| Corrupted / Orb of Sacrifice | Корапт-імплісіти (Vaal Orb) та посилений корапт (**Orb of Sacrifice**) |

## Чого тут немає

- **Augment (руни/soul cores)** і **Bonded Modifiers (Runeforging)**: див. [[runes-and-verisium]] або `poe2brain` (`wiki augment`).
- **Звичайні Essence**: фіксовані тири тих самих базових модів (див. [[crafting-guide]]).
- **Relics / Tablets**: ендгейм-предмети Trial of the Sekhemas / Atlas — дивись на [poe2db: Modifiers](https://poe2db.tw/us/Modifiers).
