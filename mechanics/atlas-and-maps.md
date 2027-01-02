---
title: "Атлас і мапи (Waystones, 1.0)"
tags: [poe2, mechanics, atlas, maps, waystones, endgame]
patch: 1.0
updated: "2026-12-25"
---

# Атлас і мапи (PoE 2 v1.0 — Conquerors of Wraeclast)

Довідник механік ендгейму 1.0: Waystones, дерево Атласу (`Ctrl + U`), Precursor Fortress, Precursor Tablets та орієнтири захисту по тірах мап. Джерела: дані `poe2brain` (1.0: `wiki atlas`, `wiki milestones`, `wiki tablet`), гайди 1.0 (Maxroll, Mobalytics), список внизу. Пов'язана механіка ліги (фортеця Varric'а, фракції) — [[conquerors-league]]. Порядок прогресії та вибір вузлів за Fubgun — [[atlas-fubgun|Атлас за Fubgun]].

---

## 1. Waystones і прогресія тірів (`T1 → T15`)

- **Waystones** — одноразові предмети для відкриття мап на Атласі (стартує з area level **65**, T1, штраф до елементальних резистів **−60%**).
- **Як стабільно піднімати тіри (Waystone sustain):**
  - **Powerful Map Bosses** — такий бос **часто, але не завжди** дає Waystone на 1 тір вище вставленого (T5 → T6): текст гри — «frequently drop Waystones one Tier higher» (`wiki search`, keyword `Powerful Map Boss`). Перевірено в грі, 1.0: може не впасти жодного вищого. Базовий шанс спадає на високих тірах і росте від Waystone Drop Chance ([poe2wiki: Map boss](https://www.poe2wiki.net/wiki/Map_boss)). **Deadly Map Boss** — різновид Powerful (keyword `Deadly Map Boss`). Зі звичайних мап Waystone вищого тіру не падає, тому найвищий Waystone варто вставляти саме в мапи з Powerful Map Boss. Такі боси мають кілька мільйонів HP ([Fubgun, 15.12](https://www.youtube.com/watch?v=bWgTECplAQQ)).
  - **Рецепт 3-до-1 на Forgemaster's Bench** *(не в торговця!)*: 3 некорапчених Waystones одного тіру → 1 Waystone наступного тіру (рідкість на виході = найнижча з трьох: 3 білих → 1 білий, 3 жовтих → 1 жовтий із новими модами). Верстат відкриває квест Акту 3 «Treasures of Utzaal» ([[crafting-guide#2. Де крафтити (станції)|крафт, §2]]). Гайди й відео часто звуть його «Reforging Bench» за старою назвою; у лізі 1.0 Reforging Bench — це верстат Varric'а для Forgemarks.
  - **Doryani** продає Waystones на **1 тір нижче за найвищий пройдений** (T16 не рахується, тож максимум T14), ціна в золоті росте з рівнем. Асортимент оновлюється при кожному левел-апі персонажа ([Fubgun](https://www.youtube.com/watch?v=GahO1wpslg8)).
- **Навігація по Атласу:** не блукати випадково — обирати лінійний напрямок до цілі (**Precursor Towers / Precursor Fortress**, босів із іконками, далі після Arbiter — *Matriarch / Patriarch Halls*).
- `Monster Effectiveness`: кожні 2% дають монстрам +2% Toughness, +1% досвіду і +1% кількості предметів (ключове слово гри 1.0, `poe2brain` `wiki search "Monster Effectiveness"`).
- Кожна мапа на Атласі має власний implicit-бонус (Item Rarity, Pack Size, шанс Waystone, Monster Effectiveness, кількість Rare-монстрів) ([Fubgun](https://www.youtube.com/watch?v=GahO1wpslg8), **не перевірено** за іншими джерелами).
- Невдалу мапу можна зайти знову, але без додаткового контенту, без таблеток і з −50% досвіду. Атлас персональний: у пати не спільний ([poe2wiki: Atlas](https://www.poe2wiki.net/wiki/Atlas)).

### Ревайви (портали) і моди Waystone
- Кількість ревайвів у мапі залежить від числа explicit-модів на Waystone (одна смерть при 0 ревайвів = мапа втрачена). Портал закривається лише коли витрачено ревайв; входити й виходити можна скільки завгодно. Смерть від боса мапи прибирає всіх інших монстрів і механіки мапи ([poe2wiki: Atlas](https://www.poe2wiki.net/wiki/Atlas)).

  | Модів | 0–1 | 2 | 3 | 4 | 5 | 6+ |
  |---|---|---|---|---|---|---|
  | Ревайвів | 5 | 4 | 3 *(за тим самим кроком, не перевірено)* | 2 | 1 | 0 |

  Джерела: `poe2brain` (0 → 5, 2 → 4, 4 → 2, 6 → 0), [poe2wiki: Atlas](https://www.poe2wiki.net/wiki/Atlas) (5 при 0–1 моді, 0 при 6+), Fubgun (5 модів → 1). Сторінка [poe2wiki: Waystone](https://www.poe2wiki.net/wiki/Waystone) пише «6 без модів»; це суперечить трьом іншим джерелам.
- Doryani `Stitch the Flesh` додає ревайв, максимум 6 ([патч 1.0.0](https://pathofexile2.com/community/post/683)).
- **T16** (area level 80) сам не падає: його дає лише Vaal Orb на T15, і то з шансом, бо корапт може й знизити тір або змінити моди. Або готовий із трейду ([poe2db](https://poe2db.tw/us/Waystones), [гайд 1.0](https://guides.craftman.dev/poe2/1.0/knowledge/waystone-and-tablet-crafting/)). Точні шанси для 1.0 не перевірено.
- Корапчений Waystone може мати до **8 модів**: один із наслідків корапту додає 0–4 моди, «up to 8 modifiers» ([poe2wiki: Waystone](https://www.poe2wiki.net/wiki/Waystone)). Для Corrupted Nexus потрібен Waystone з **4+ модами** ([poe2db: Corrupted Nexus](https://poe2db.tw/us/Corrupted_Nexus)).
- **Кожен мод Waystone має свою нагороду** (T11–T15, [exiledb, 1.0.1](https://exiledb.com/mods/waystones), збігається з `poe2brain`); на лоті видно лише суму:
  - Monster Rarity: Monster Damage 25%, Monster Life 23%, Break Armour 19%, Armoured і reduced Extra Damage from Critical Hits по 18%.
  - Monster Effectiveness: Extra Fire і Enfeeble по 16%, Ignited Ground 15%, Bleeding, Stun Buildup, Stun/Ailment Threshold по 13%.
  - Item Rarity: Penetration 16%, less Recovery Rate і Extra Chaos по 15%, Extra Cold і Monster Elemental Resistances по 14%. Pack Size: −max Resistances 10%, Critical Hit Chance і Speed по 9%, Extra Lightning 8%.
  - `less Recovery Rate` сповільнює і Life Leech ([craftman, 1.0](https://guides.craftman.dev/poe2/1.0/knowledge/waystone-and-tablet-crafting/)). Моду «cannot be Leeched» у списку 1.0.1 немає.
- Нові мапи, які в 1.0 можна провалити (повтору після смерті нема): The Jade Isles, Sacred Reservoir, Derelict Mansion, Sealed Vault, The Patriarch Halls, The Matriarch Halls ([патч 1.0.0](https://pathofexile2.com/community/post/683)).

### Precursor Tablets (1.0)
- **Призначення:** багаторазові «підсилювачі» для мап — додають у мапу ліг-механіку (Abyss, Breach, Ritual, Delirium, Expedition, Irradiated `+1 Area Level`, Overseer Boss) та бонусні моди (Pack Size, Rare Monsters, Quantity of Waystones, Item Rarity).
- **Як працюють у 1.0:** вставляються **прямо в Map Device** поруч із Waystone (у старіших патчах їх вставляли у вежі на Атласі — цю систему прибрано; тепер Precursor Towers лише відкривають туман і дропають таблети).
- **Кількість слотів у Map Device** залежить від числа модів на Waystone (`0–2` моди → **1 слот**, `3–5` модів → **2 слоти**, `6+` модів → **3 слоти**) ([dving.net, 1.0, 16.12](https://dving.net/guides/poe-2-precursor-towers-guide)). Irradiated і Overseer не блокують випадкові механіки в мапі, як і порожній слот (там само).
- **4-й таблет:** варіант keystone `History of the Precursors` (дерево Generic, діє в мапах area level 75+, потрібен пройдений Burning Monolith): «An additional Tablet may be used», але explicit-моди таблеток на 25% слабші; лише в містах (City) ([poe2db](https://poe2db.tw/us/History_of_the_Precursors)).
- **Заряди (Uses Remaining):** число на іконці (напр. `10`) — скільки мап таблет витримає; кожен запуск мапи витрачає 1 заряд, після 0 таблет зникає. Джерела: `poe2brain` (`wiki tablet`, 1.0), [poe2db: Precursor Tablet](https://poe2db.tw/us/Precursor_Tablet).

### Summoning Circle (кам'яне коло)

- Активація кола (3 моноліти навколо) викликає випадкового боса мап. На мапі лише одне коло; кожне додаткове замінює **Reactivation Rune** (`Activate Rune`): +1 використання кола.
- Руну можна активувати й до самого кола: заряд додається (виправлено в 0.5.1; 1.0 не змінював).
- Біля кола є чекпойнт. Далека від кола руна створює свій чекпойнт, лише якщо чекпойнт кола вже активовано (1.0).
- Вузол **Blood on the Stones** дає вибір: боси кола Powerful або руни охороняють 2 паки монстрів.
- Джерела: [poe2wiki](https://www.poe2wiki.net/wiki/Summoning_circle), [poe2db](https://poe2db.tw/us/Summoning_Circle), [патч 1.0.0](https://pathofexile2.com/community/post/683).

---

## 2. Дерево пасивок Атласу (`Ctrl + U`)

У PoE 2 1.0 дерево Атласу складається з **7 піддерев** (`poe2brain` `wiki atlas`):
1. **`Generic`** (основне ядро, 81 вузол / 75 очок) — Waystone sustain, Rare/Magic монстри, Tablets, Shrines, Strongboxes, Essences, Rogue Exiles, Azmeri Spirits, біоми.
2. **6 окремих міні-дерев ліг-механік** (по 25–37 вузлів): **`Abyss`**, **`Breach`**, **`Delirium`**, **`Expedition`**, **`Incursion`**, **`Ritual`**.

**Ключові правила основного дерева (`Generic`):**
- У 1.0 дерево перероблено: менше вузлів, а частина вузлів, що ускладнювали мапи, стала choice-вузлами (ускладнення за бажанням). Повне дерево = **75 очок**; задум — що більшість гравців заповнить його приблизно тоді ж, коли вб'є пінакл-боса фортеці ([патч 1.0.0](https://pathofexile2.com/community/post/683)).
- Очки основного дерева **не падають** зі звичайних мап — вони видаються лише за **іконкові мапи у Precursor Fortress** та квестові цілі (див. §3).
- 1.0.0c: `Desert Adept` більше не дає подвійної Effectiveness Rare-монстрам у пустелі; тепер +15% шансу на додаткового Rare у паку і +20% шансу на моди Rare ([1.0.0c](https://pathofexile2.com/community/post/12865)).
- Частина вузлів відкривається за прогресійними воротами (Gateways, Enigma Chambers, Burning Monolith, Halls).
  - **Eastern або Western Gateway** (діють з area level 70): `Adaptive Biology`, `Nemesis Rising`, `Mutating Monsters`, `The Journey Ahead`, `Evolving Throngs`, `Curious Spirits`, `Viridi's Sacrifice` та інші, разом 16.
  - **Enigma Chamber:** Eastern — `Overlord's Influence`, `Dressed in Fineries`; Western — `Overlord's Domain`, `Light of the Draíocht`; будь-яка — `The Chosen Path`.
  - **Burning Monolith, тобто вбити Arbiter of Ash** (25 вузлів, діють з area level 75): `Healing the Land` і все за ним, майстерності біомів, вузли міст, Corruption і Precursor.
  - **Halls:** `Patriarch's Power`, `Matriarch's Power`. Решта відкрита від старту. Джерела: [ConquestCapped, 1.0](https://conquestcapped.com/guides/path-of-exile-2/atlas-tree/), порядок воріт збігається з [GamerBlurb, 1.0](https://gamerblurb.com/articles/poe-2-10-best-atlas-tree-guide).
- Варіанти `Nemesis Rising` для Rare-монстрів: +25% Effectiveness, +50% шансу на моди, 75% шансу на додаткового Rare у паку або +15% Rarity. `The Journey Ahead`: +10% Pack Size, +25% Effectiveness або +15% Rarity (ConquestCapped).
- Варіанти `History of the Precursors` (лише міста): (1) +1 Tablet, але explicit-моди всіх Tablets на 25% слабші: 2 → 3 слоти дають 2,25 замість 2, а 3 → 4 дають ті самі 3; (2) 5 убитих Powerful Map Bosses доводять Citadel Boss до **Pinnacle of Power**: подвійна Effectiveness, подвійні Crisis Fragments і додатковий Lineage Support; (3) кожна друга мапа міста додає Fragment of Precursor Power, а після боса Citadel кожен фрагмент дає мод сусідній мапі поза містом ([poe2db](https://poe2db.tw/us/Citadel), [гайд 1.0](https://raiddex.com/en/path-of-exile-2/guides/citadels)).
- Варіанти `Fabled Showdown` (ворота: будь-який Gateway): 25% шанс, що баф святині повториться на тобі при вході на арену боса, або 25%, що він дістанеться босу за додаткову нагороду ([poe2db](https://poe2db.tw/us/Fabled_Showdown)). `Overlord's Domain` (Western Enigma Chamber), на мапах із Powerful Map Boss: +1 Essence, руна повтору Summoning Circle або +1 Rogue Exile ([poe2db](https://poe2db.tw/us/Overlords_Domain)).
- Варіанти гілки Rogue Exiles: `Legendary Duels` (ворота: будь-який Gateway) — +200% шансу на унікальну зброю, броню або біжутерію ([poe2db](https://poe2db.tw/us/Legendary_Duels)); Jewellery — це лише амулети й кільця, без поясів ([визначення гри](https://poe2db.tw/us/Jewellery)); чи діє `Legendary Duels` на пояси, не перевірено для 1.0; `Well-equipped Opponents` — удвічі частіше речі на Strength, Dexterity або Intelligence і +20% Rarity з таких Rogue Exiles ([poe2db](https://poe2db.tw/us/Well-equipped_Opponents)). `The Chosen Path` (будь-яка Enigma Chamber): +300% шансу Strongboxes, Shrines, Azmeri Spirits, Rogue Exiles, Essences або Summoning Circles ([poe2db](https://poe2db.tw/us/The_Chosen_Path)).
- Варіанти `Heart of Corruption` (у Corruption Areas, скрін із гри 1.0): (1) +100% шанс Rogue Exiles, вони Corrupted; (2) +100% шанс Essences, +1 Essence; (3) +100% шанс Strongboxes, вони Rare, Corrupted, з максимумом модів і +2% Item Quantity за мод (Shrines тут немає). Варіанти `Grass Mastery` (area level 75+, скрін із гри 1.0): (1) 12% шанс Basic → Greater Currencies; (2) 6% шанс Greater → Perfect Currencies; (3) +20% Effectiveness of Monsters. Інші майстерності біомів, один варіант на вибір (area level 75+): [Forest](https://poe2db.tw/us/Forest_Mastery): +60% Uncut Gems, +60% Lineage Supports або +18% Rare Monsters; [Water](https://poe2db.tw/us/Water_Mastery): +20% Currency зі скринь, +20% Jewellery зі скринь або +60% Gold; [Desert](https://poe2db.tw/us/Desert_Mastery): 20% Regal → Alchemy, 20% Alchemy → Regal або +10% Effectiveness; [Mountain](https://poe2db.tw/us/Mountain_Mastery): +60% Tablets, +60% Runes або +8% Rarity; [Swamp](https://poe2db.tw/us/Swamp_Mastery): 30% Chaos → Exalted, 15% Exalted → Chaos або +8% Pack Size. Другий біом міста: [Vaal](https://poe2db.tw/us/History_of_the_Vaal) — Forest або Water, [Faridun](https://poe2db.tw/us/History_of_the_Faridun) — Desert або Mountain, [Ezomytes](https://poe2db.tw/us/History_of_the_Ezomytes) — Grass або Swamp.
- **Вкладені очки основного дерева не можна респекнути** (можна лише перемикати варіанти всередині choice-кістоунів), тому маршрут планують наперед.
- Очки міні-дерев ліг-механік теж не респекаються, але їх кількість необмежена, тож дерево можна заповнити повністю ([poe2wiki: Atlas Passive Tree](https://www.poe2wiki.net/wiki/Atlas_Passive_Tree)). Варіанти `Shape the Chains` (Breach): +30% Effectiveness Rare Breach-монстрів; −20% Pack Size і +20% Effectiveness Breach-монстрів; або +15% Pack Size ([poe2db](https://poe2db.tw/us/Shape_the_Chains)).
- Міні-дерева ліг-механік отримують очки за мапи біля хабу механіки та квестову лінію; **пінакл-бос ліг-механіки дає 3 очки** свого піддерева (раніше 6; Expedition — без змін) ([патч 1.0.0](https://pathofexile2.com/community/post/683), [poe2wiki](https://www.poe2wiki.net/wiki/Atlas)).

---

## 3. Precursor Fortress і очки основного дерева

**Маршрут (квест «Legacy of the Precursors»):**
1. Старт у **Ziggurat Refuge** → пройти найближчу **Precursor Tower** → з'являється фортеця на півночі.
2. **Ancient Gateway** → **Burning Monolith** (квест) → **Western Gateway** і **Western Enigma Chamber** → **Eastern Gateway** і **Eastern Enigma Chamber** (там ключі; боси — відтворені Count Geonor і Doryani).
3. **Burning Monolith → Arbiter of Ash.**
4. **Origin Tower** → **Patriarch Halls** (Phyx, Origin Spark) і **Matriarch Halls** (Phya, Origin Cradle) → Spark + Cradle = Origin Core → **Arbiter of Divinity**.
5. Сюжетні Arbiter of Ash і Arbiter of Divinity мають необмежені спроби ([Fubgun](https://www.youtube.com/watch?v=GahO1wpslg8), [poe2wiki](https://www.poe2wiki.net/wiki/Atlas)).

**Звідки очки (1.0):**
- Лише **мапи з іконками у фортеці** та квестові цілі. Очок доступно значно більше, ніж треба, тож більшість таких мап необов'язкові. Механіку, коли повторне вбивство Arbiter of Divinity автоматично завершувало всю фортецю, у 1.0 **прибрано** ([патч 1.0.0](https://pathofexile2.com/community/post/683)). Wiki й старі гайди (Mobalytics, 0.5.x) ще описують стару систему.
- Fubgun після старту ліги ([15.12](https://www.youtube.com/watch?v=bWgTECplAQQ)): особлива мапа у фортеці (напр. з Ancient-модом Spirit Migration) = **1 очко**, Precursor Tower = **2 очки**, повторне вбивство Arbiter of Divinity = **3 очки** (ключі — з Patriarch/Matriarch Halls на Атласі, зазвичай парою поруч, або Currency Exchange). Добивати дерево довго; основний шлях — мапи фортеці. Те, що Arbiter of Ash і Arbiter of Divinity дають очки за **кожне** вбивство, підтверджує хотфікс 1.0.0b №2 (виправлено баг, коли не давали) ([трекер хотфіксів](https://www.poe-vault.com/poe2/news/path-of-exile-2-1-0-hotfix-tracker)). Якщо пропустив очко за катсцену Doryani після Arbiter of Ash — з 1.0.0c вона повторюється після наступних вбивств ([1.0.0c](https://pathofexile2.com/community/post/12865)). «Tower = 4 очки» (сторінка [poe2wiki: Atlas](https://www.poe2wiki.net/wiki/Atlas), Mobalytics) — число з 0.5.1, коли вежам додали очок; патч 1.0.0 і оновлена під 1.0 сторінка [poe2wiki: Atlas Passive Tree](https://www.poe2wiki.net/wiki/Atlas_Passive_Tree) чисел за вежу не дають. Тож 2 очки від Fubgun — єдине джерело після старту 1.0. Скільки очок дає Arbiter of Ash, жодне джерело не каже.
- **Мінімальний тір Waystone для мап фортеці** ([poe2db](https://poe2db.tw/us/Western_Gateway)): Western і Eastern Gateway — **T5+**, Western і Eastern Enigma Chamber — **T10+**, The Patriarch Halls і The Matriarch Halls — **T15+**. Ancient Gateway — area level 65 без вимоги тіру; The Burning Monolith (Arbiter of Ash) — area level 74; The Origin Tower (Arbiter of Divinity) — 79.
- **Eastern Gateway**, бос **Precursor Refiner** ([poe2db](https://poe2db.tw/us/Precursor_Refiner)): шкода скілів **cold**, найсильніший удар Cascade Slam 1257–1885 до резистів (area level 65); резисти боса: cold 90%, fire −15%, lightning і chaos 0%.
- **Western Enigma Chamber**, бос **Count Geonor** (area level 75): шкода physical і cold, швидко накопичує Freeze; резист cold 45%. На 50% HP лікується до повного й стає Putrid Wolf ([гайд 1.0](https://conquestcapped.com/guides/path-of-exile-2/count-geonor/), [дані 1.0](https://www.parttimeexile.com/bosses/count-geonor)).
- **Enigma Chambers після боса:** портал `Return to the Ancient Enigma` веде до квестового фрагмента: Eastern (Doryani) — Weathered Crisis Fragment, Western (Count Geonor) — Ancient Crisis Fragment. Обидва → `Sealed Passageway` у Burning Monolith → Arbiter of Ash ([кроки квесту, 1.0](https://raiddex.com/en/path-of-exile-2/quests/legacy-of-the-precursors)). Підняти фрагмент може лише той, хто був присутній при смерті боса (0.5.5c); якщо його не забрано, квест просить відкрити Chamber новим Waystone ([vaal.tools](https://vaal.tools/mechanics/the_burning_monolith/), кроки квесту).
- **Arbiter of Ash** (квестова версія: area level 74, спроби необмежені, досвід не втрачається). Шкода fire і physical ([гайд 1.0](https://conquestcapped.com/guides/path-of-exile-2/arbiter-of-ash/), фрази — [poe2wiki](https://www.poe2wiki.net/wiki/The_Arbiter_of_Ash), числа — [poe2db](https://poe2db.tw/us/The_Arbiter_of_Ash)):
  - «Rapture of flame» — одне коло, «Fields of Ash... and chasms of Flame» — до шести поспіль: вибухає все **поза** колом (18 307–27 461 fire до резистів, перекат не рятує). Стояти всередині, після вибуху переходити в наступне за порядком появи.
  - «Foul belligerent gods» / «A plague-born» / «Corruption plagues» — туман по арені, безпечна лише чиста смуга, напрямок змінюється кілька разів. «Behold... The Burning Horizon» / «Accept your finality» — промінь, найкраще вікно для шкоди збоку.
  - Фаза 2 (нижче 50% життя, лікується до повного): коло з променем — чекати зовні, зайти перед вибухом. Біла (Chilled Ground) і фіолетова (Blackflame: без відновлення Life та ES) кулі — торкнутися обох, це знімає ефекти з підлоги.
- **Фрагмент після порталу не з'явився** (баг, звіти за 0.5.x; буває і в 1.0, перевірено в грі; фрагмент може з'явитися із запізненням, тож не поспішай виходити з мапи): (1) знову зайти в зону боса й вийти тим самим порталом, лут з'являвся з другого разу ([форум](https://www.pathofexile.com/forum/view-thread/3945498), [форум](https://www.pathofexile.com/forum/view-thread/3953027)); (2) якщо Chamber на Атласі зарахований — Doryani біля зачинених воріт у Burning Monolith віддає пропущений фрагмент ([форум](https://www.pathofexile.com/forum/view-thread/3949153), [форум](https://www.pathofexile.com/forum/view-thread/3973765)).
- Мапа з Ancient-модифікатором дає 1 очко основного дерева. Ancient-моди можна додати на сусідні мапи через `Spires of the Precursors`, `Precursor Influence` і Jado `Ancient Activations`; у містах (City) їх у 1.0 немає ([poe2wiki](https://www.poe2wiki.net/wiki/Atlas), [патч 1.0.0](https://pathofexile2.com/community/post/683)).
- Ключі для повтору Arbiter of Ash — з трьох Citadel (міста на Атласі) ([poe2wiki](https://www.poe2wiki.net/wiki/Atlas)).

---

## 4. Пріоритети вкладення очок Атласу (старт → T15)

1. **Перші 20–30 очок (`T1–T5`, `Generic`)** — цільові вузли; у якому порядку й через які вузли до них іти — [[atlas-fubgun#3. Дерево основного Атласу: його вибори|шлях за Fubgun]] (найкоротший шлях до `Eons of Domination` іде через Rogue Exiles, які він бере пізніше):
   - **Waystone Sustain + Tablets:** `Eons of Domination` (+10% Waystones із босів, дроп Overseer Precursor Tablets), `Spires of the Precursors` (радіус веж і Ancient Modifiers), `Divine Power` (шанс не витрачати заряди Tablet, Rare Tablets).
   - **Щільність і Rarity без зайвої небезпеки:** `The Journey Ahead` (вибір між Pack Size / Effectiveness / Rarity), `Eons of Contamination` (+110% Magic Monsters, Irradiated Tablets), `Eons of Escalation` (+75% Rare Monsters).
   - **Вузли, що посилюють Rare-монстрів:** `Mutating Monsters` і `Adaptive Biology` дають Rare-монстрам +1 до максимуму модів і +65% шансу на моди, а натомість кожен мод монстра дає щонайменше +100% Rarity з нього, +10% Tablets і +10% Waystones з босів мап. `Cataclysm's Wake` посилює Rare-монстрів у Corruption-зонах і Corrupted Nexus (`poe2brain` `wiki atlas`). Fubgun і варіант Starter з Mobalytics беруть усі три вже на старті ([[atlas-fubgun#3. Дерево основного Атласу: його вибори|його вибори]]). Відкласти їх варто лише якщо Rare-монстри з додатковим модом тебе вбивають.
2. **Міні-дерева ліг-механік (`Abyss` / `Breach` / `Delirium` / `Expedition` / `Incursion` / `Ritual`):**
   - Очки дають квестова лінія механіки, мапи біля її хабу та пінакл-бос (§2). Fubgun проходить квестову лінію 1–2 механік одразу після сюжету Атласу ([[atlas-fubgun#1. Порядок прогресії|порядок]]); фарм-страти з таблетками — на T15 ([[atlas-fubgun#4. Страти для фарму (Mobalytics)|страти]]).

---

## 5. Квестові лінії ліг-механік і майстри Атласу

- **Як відкрити ліг-механіку:** пройди її один раз у звичайній мапі й поговори з NPC — з'явиться квест і можливість телепортуватися одразу до хабу механіки ([Fubgun, 15.12](https://www.youtube.com/watch?v=bWgTECplAQQ)). Виняток — **Expedition**: NPC Expedition у Ziggurat Refuge (Акт 6) показує місця й телепортує до них (Fubgun).

| Механіка | Хаб | Квест | Напрям від старту |
|---|---|---|---|
| Precursor Fortress | — | Legacy of the Precursors | північ |
| Delirium | The Withered Willow | Strange Reflection | південний захід |
| Ritual | Caer Tarth | Legacy of the Maji | захід |
| Breach | Monastery of the Keepers | Keepers of the Flame | південь |
| Expedition | Ruins of Kingsmarch | The Grand Expedition | південний схід |
| Abyss | The Well of Souls | Abyssal Power | схід |
| Temple of Atziri | Vaal Ruins | Fate of the Vaal | північний схід |

**Ritual — Tribute і An Audience with the King:**
- Tribute (валюта вівтарів) витрачають на Favours після всіх вівтарів мапи. Відкласти предмет (defer) — 15% ціни, далі він з'являється на 10% дешевше ([poe2wiki: Ritual](https://www.poe2wiki.net/wiki/Ritual)).
- Кнопка `Offer Tribute to the King` віддає весь залишок Tribute у шкалу; повна шкала дає **An Audience with the King**. У мапах Rite of the Nameless кнопки немає (там само).
- Предмет відкриває на Атласі **Crux of Nothingness** (бос The King in the Mists), вхід через Realmgate; його можна продати через Currency Exchange ([poe2db](https://poe2db.tw/us/An_Audience_with_the_King)).

**Майстри Атласу** (окремі гілки бонусів до всіх мап; [poe2wiki](https://www.poe2wiki.net/wiki/Atlas), Fubgun):

| Майстер | Гілка | Як відкрити й прокачати |
|---|---|---|
| **Doryani** | Doryani's Science | Пройти Corrupted Nexus (+1 очко за кожен, перші 3 зазвичай поруч зі стартом); 4-те очко — вбити **The Immured Fury** в Cleansed-мапі |
| **Hilda** | Hilda's Hunting | Hilda's Campsite біля старту → вбити 4 Great Beast на мапах, які вона позначить (вибори — нижче) |
| **Jado** | Jado's Spycraft | Anomaly-мапа **Sealed Vault** біля Ancient Gateway → далі він веде до решти Anomaly-мап; усі 4 боси Anomaly = повна гілка |

**Hilda's Hunting, вибори** ([poe2db](https://poe2db.tw/us/Hildas_Hunting)). Очко дає кожен із 4 Great Beast: 1-й без вимог, далі Waystone T5+, T10+, T15+ ([poe2wiki](https://www.poe2wiki.net/wiki/Hilda)). Очко відкриває наступний ряд, але його можна витратити й у вже відкритому; активний лише один майстер, вибори кожного зберігаються, міняти майстра та вибори можна безкоштовно перед кожною мапою ([ConquestCapped, 27.12](https://conquestcapped.com/guides/path-of-exile-2/atlas-masters/)).

| Ряд | Вибори (порядок іконок у грі інший: у 2-му ряду ліва — `Soul Eaters`; шукати за назвою) |
|---|---|
| 1 | `Breeding Season`: +15% Rare Monsters, +25% шанс модів на них · `Mighty Prey`: 25%, що Map Boss стане Powerful · `Contagious Carrion`: 25%, що Essence перейде на Unique Monster |
| 2 | `Dangerous Game`: Rogue Exile з шансом 20% тікає на сусідню мапу й покращує спорядження · `Soul Eaters`: +2% Effectiveness боса за 100 Power убитих монстрів · `Will of the Draíocht`: Azmeri Spirits не вселяються в Rare |
| 3 | `Call of the Spirits`: Possessed Unique 0,5% за empowerment випускає духів · `Ancient Inscriptions`: +8% ефекту explicit-модів Tablets за кожен різний тип · `Lethal Adaptation`: +40% Effectiveness Unique Monsters з модами |
| 4 | `Patient Battue`: 25%, що 1 Rare стане Map Boss, 5% — ще 3 · `Gutting and Skinning`: 5% на додатковий Unique з Pinnacle Boss, 1% з Unique Monsters · `Claimed Territories`: 45%, що `Overlord's Influence` і `Overlord's Domain` додадуть удвічі більше контенту |

- `Claimed Territories` діє лише через вузли `Overlord's Influence` (+1 Strongbox, Shrine або Azmeri Spirit) і `Overlord's Domain`, а вони працюють тільки на мапах із Powerful Map Boss, area level 70+ ([poe2db](https://poe2db.tw/us/Overlords_Influence)).
- Баг, через який шанс `Mighty Prey` і `Patient Battue` не спрацьовував, виправлено в 0.5.4b ([патчноут](https://patchbot.io/games/path-of-exile-2/articles/726-054b-patch-notes), 02.07.2026).

---

## 6. Орієнтири виживаності та DPS по етапах (`poe2brain` `wiki milestones`, 1.0)

| Етап | Area / Char lvl | Елем. резисти | Chaos Res | Life (Armour-білд) | Armour | MS (чоботи) | Ключовий фокус |
|---|---|---|---|---|---|---|---|
| **Early Maps (`T1–T5`)** | 65–69 / 65–78 | **75/75/75** *(ідеально +10% overcap)* | ≥ 0% *(бажано 25%+)* | 2 000–2 600+ | 6 000+ *(+ `Armour applies to Ele`)* | 25–30% | Закрити капи, 3-й Ascendancy, 4–5L на основний скіл |
| **Juiced Maps (`T15–T16`)** | 79–82 / 85–95 | **75%+** *(+30% overcap проти Exposure/Curse)* | ≥ 50% | 2 800–3 500+ | 15 000+ *(+ `Armour applies to Ele`)* | 30–35% | 4-й Ascendancy, 5L L19–20, Anoint, 20% Catalysts, ilvl 81–82 |
| **Пінакл-боси (складність 4)** | 82+ / 90–100 | **75%+** *(+30% overcap)* | **75%** | 3 200–4 500+ | 20 000+ | 30–35% | запас резистів +30%, стійкий leech/regen |

Для T6–T14 у `wiki milestones` окремого рядка немає: це перехід між рядками Early Maps і Juiced Maps.

---

## 7. Команди `poe2brain` для порад по Атласу та мапах

- `poe2 wiki atlas [--subtree Generic|Breach|...] [--mechanic <kw>] [--target "<node>"] [--points N] --json` — пошук вузлів Атласу та прокладання маршруту під бюджет очок.
- `poe2 wiki milestones --json` — орієнтири по статах для поточного етапу мап.
- `poe2 wiki tablet` — планування Precursor Tablets і regex під стеш.
- `poe2 wiki regex --domain waystone --avoid-hazards` — regex для відсіювання небезпечних модів на Waystones.

---

## Джерела
- [Патч 1.0.0 — Endgame Changes](https://pathofexile2.com/community/post/683) (офіційно; дерево на 75 очок, джерела очок, майстри), [1.0.0c](https://pathofexile2.com/community/post/12865), [трекер хотфіксів 1.0](https://www.poe-vault.com/poe2/news/path-of-exile-2-1-0-hotfix-tracker).
- [poe2wiki: Atlas](https://www.poe2wiki.net/wiki/Atlas) (ревайви, хаби, майстри, Ancient-моди; частина про фортецю — ще 0.5.5), [Atlas Passive Tree](https://www.poe2wiki.net/wiki/Atlas_Passive_Tree) (оновлено під 1.0), [Waystone](https://www.poe2wiki.net/wiki/Waystone) (корапт до 8 модів).
- poe2db (дані гри): тіри мап фортеці ([Western Gateway](https://poe2db.tw/us/Western_Gateway), [Western Enigma Chamber](https://poe2db.tw/us/Western_Enigma_Chamber), [The Patriarch Halls](https://poe2db.tw/us/The_Patriarch_Halls)), [Corrupted Nexus](https://poe2db.tw/us/Corrupted_Nexus), [History of the Precursors](https://poe2db.tw/us/History_of_the_Precursors).
- [dving.net: Precursor Towers and Tablets (1.0)](https://dving.net/guides/poe-2-precursor-towers-guide) (слоти таблеток; оновлено 16.12.2026).
- Fubgun: [Atlas Progression Guide for 1.0](https://www.youtube.com/watch?v=GahO1wpslg8) (11.12), [Updated Atlas & Tree Guide for 1.0](https://www.youtube.com/watch?v=bWgTECplAQQ) (15.12).
- [Mobalytics: Endgame Fortress](https://mobalytics.gg/poe-2/guides/endgame-fortress) (структура фортеці; цифри очок — до 1.0).
