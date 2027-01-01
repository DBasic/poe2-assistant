---
title: "Genesis Tree (Breach): як працює"
tags: [poe2, mechanics, breach, endgame]
patch: 1.0
updated: "2027-01-01"
---

# Genesis Tree (Breach): як працює

Навігація: [[atlas-and-maps|Атлас і мапи]] · [[crafting-guide|Крафт]]

Дерево в Monastery of the Keepers: перетворює **Wombgift** (плід із Breach) + **Hiveblood** (ресурс із Breach, максимум 100 000) на предмет ([poe2wiki](https://www.poe2wiki.net/wiki/The_Genesis_Tree), сторінка з 0.5; текст вузлів — [poe2db](https://poe2db.tw/us/The_Genesis_Tree)).

| Wombgift | Гілка (womb) | Що дає |
|---|---|---|
| Lavish | Currency | валюта, Catalysts |
| Signet | Ring | персні |
| Ornate | Amulet | амулети |
| Banded | Belt | пояси |
| Revelatory (300 Breach Splinters) | без пасивок | Breachstone |

## Breach Splinters → Breachstone
- 300 Splinters складаються в Revelatory Wombgift лише в інвентарі; у вкладці стешу стос росте понад 300 ([Game Rant](https://gamerant.com/path-of-exile-2-how-to-combine-breach-splinters-poe2/), 0.5; [Exile Codex, 24.12.2026](https://exile.codex-wiki.com/learn/breach-farming/)).
- Ціна вирощування залежить від рівня: 80-й ≈ 3 000–3 400 Hiveblood, 65-й ≈ 400. Щоб отримати 65-й: виставити 300 Splinters на Currency Exchange за ціною, якої ніхто не дасть, скасувати й забрати (Exile Codex, там само; підтверджено в грі 29.12.2026, 1.0).
- Один Breachstone відкриває на Атласі весь Breach Stronghold (групу мап); на самі мапи він не потрібен ([poe2wiki](https://www.poe2wiki.net/wiki/Breach)), вхід — звичайний Waystone ([Exile Codex](https://exile.codex-wiki.com/learn/breach-farming/)). Перший, для Stronghold біля Monastery, дає Ailith після 5 Breach ([PoE Source](https://poe2source.com/learn/poe2/endgame/breach-monastery-genesis)).
- **Як використати:** Breachstone тримають в інвентарі персонажа, не в скрині — тоді Атлас показує, де його застосувати ([PoExile, 17.12](https://poexile.com/news/2026-12-15-ronarray-boss-rush-farm/)). Прихований Stronghold має межувати з відкритими мапами Атласу або бути з'єднаним із ними; тоді на ньому з'являється іконка, клік витрачає камінь і відкриває мапи ([Game8, 29.12](https://game8.co/games/Path-of-Exile-2/archives/495937); [форум, 0.5.x](https://www.pathofexile.com/forum/view-thread/3946272/page/1): навести курсор на ділянку й клікнути). Strongholds сидять у великих порожніх ділянках Атласу; більше Атласу відкривають пройдені вежі ([Exile Codex, 23.12](https://exile.codex-wiki.com/guides/dont-sleep-on-breach-farming-in-poe-2-1-0-full-breach-guide/)).
- Камінь відкриває новий Stronghold (Breach Domain), а не додає мап у вже відкритий ([poe2wiki: Breachstone](https://www.poe2wiki.net/wiki/Breachstone)).
- Другий Breachstone необов'язковий: вузол Атласу Tear Open the Rift (відкривається після Xesht) витрачає його, якщо є, і додає модифікатори на відкриті мапи ([poe2wiki](https://www.poe2wiki.net/wiki/Breach), Exile Codex).

## Вузли й очки
- **Вузли відкриває вирощування:** кожне відкриває 3–5 вузлів своєї гілки, вся гілка ≈ 10 вирощувань. Рівень Wombgift для цього не важить, а низький коштує значно менше Hiveblood ([poe2wiki](https://www.poe2wiki.net/wiki/The_Genesis_Tree), [гайд 1.0](https://conquestcapped.com/guides/path-of-exile-2/genesis-tree/)).
- **Перерозподіл безкоштовний** (ті самі джерела).
- **Рівень Wombgift = рівень мапи:** від нього залежать item level предмета й ціна в Hiveblood ([гайд 1.0](https://conquestcapped.com/guides/path-of-exile-2/genesis-tree/)).

Очки окремі для кожної гілки; вирощування їх не дає. Квест Keepers of the Flame дає по 8 на гілку, решту — дерево Breach в Атласі ([poe2wiki](https://www.poe2wiki.net/wiki/The_Genesis_Tree), [гайд 1.0](https://conquestcapped.com/guides/path-of-exile-2/genesis-tree/)). Ліміт: Ring і Belt — 10, Currency і Amulet — 15.

У `Client.txt` кожне очко видно як `You have received a Genesis Tree ... Skill Point` **[гра]**. Перші 2 на гілку можуть приходити частинами за кілька мап, а не одразу «2 за вхід у Hive», як у таблиці (перевірено в грі, 1.0; причину не підтверджено).

| Джерело | Очок |
|---|---|
| Зайти на мапу з Breach Hive | 2 |
| Перший пройдений Breach Hive | 1 |
| Hive Fortress | 1 |
| It That Was Esh і It That Was Tul | 2 |
| Xesht, We That Are One | 2 |
| Атлас, Breach: Diverse Control (2 очки Атласу від старту) | 2 |
| Атлас, Breach: Growing Wealth (4 від старту, через Diverse Control) | 5, лише Currency |
| Атлас, Breach: Exquisite Design (4 від старту, через Diverse Control) | 5, лише Amulet |

Шлях в Атласі — з `poe2 wiki atlas --subtree Breach`.

## Currency: вузли для Catalysts
Текст вузлів — [poe2db](https://poe2db.tw/us/The_Genesis_Tree).

- **Complete Refinement:** лише Catalysts.
- **Catalyst Chance:** 15% шанс, що валюта буде Catalyst.
- **Additional Duplicate / Different Catalyst Chance:** 30% на ще один Catalyst того самого / іншого типу.
- **Jewel Catalyst Chance** 4%, **Enhanced Creation** 10%: шанс на Refined Catalyst (для самоцвітів).
- **Forgo the Flesh:** прибирає Flesh, Neural, Adaptive, Carapace.
- **Rejection of One:** прибирає Xoph's, Tul's, Esh's, Uul-Netol's, Chayula's.
- **Ignorant to Power:** прибирає Skittering, Reaver, Sibilant.
- **Overgrown Greed:** усе стає золотом.

Імовірності окремих типів Catalysts у джерелах не знайдено.

## Варіанти прокачки
Сім варіантів із картами вузлів і порядком очок — розділ «Genesis Tree» на веб-сторінці Атласу (джерело: `artifacts/atlas/index.src.html`, масив `builds`; граф дерева з файлів гри 1.0.0c: `artifacts/atlas/genesis.json`, взято з [planner Metaroad](https://metaroad.gg/poe2/genesis-tree)).

- **Мінімум очок від початку гілки:** Complete Refinement — 6, Forms Beyond Understanding — 6, Nurture Divinity — 10 (від першого вузла Divine — 9), Buried Alive і Wrapped in Dread — 6.
- **Особливі амулети (Forms Beyond Understanding, 10%):** Lament випадає найчастіше, Portent рідше, Absent найрідше; рідкість предмета будь-яка ([гайд 1.0](https://conquestcapped.com/guides/path-of-exile-2/genesis-tree/), [Metaroad, 1.0.1](https://metaroad.gg/poe2/walkthroughs/poe2-genesis-tree-breach)). Ціну Absent визначає вбудований скіл, а не моди ([Exile Codex, 24.12.2026](https://exile.codex-wiki.com/learn/breach-farming/)).
- **Surpassing chance** складається: 150% = завжди +1 предмет і ще один у половині випадків ([Spud the King, 23.12.2026](https://www.youtube.com/watch?v=zPvKvlkFPAs)).
