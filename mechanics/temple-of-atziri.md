---
title: "Temple of Atziri: кімнати, консоль Xipocado і медальйони"
tags: [poe2, mechanics, temple, endgame]
patch: 1.0
updated: "2027-01-01"
---

# Temple of Atziri: кімнати, консоль Xipocado і медальйони

Навігація: [[atlas-and-maps|Атлас і мапи]] · [[map-encounters|Події на мапах]]

> [!summary] Зміст
> 1. [[#1. Запуск, базовий цикл і Destabilisation|Запуск, базовий цикл і Destabilisation]]
> 2. [[#2. Консоль Xipocado і Restricted Rooms|Консоль Xipocado і Restricted Rooms]]
> 3. [[#3. Шлях до Atziri і квест Fate of the Vaal|Шлях до Atziri і квест Fate of the Vaal]]
> 4. [[#4. Звичайні кімнати, апгрейди й обмеження|Звичайні кімнати, апгрейди й обмеження]]
> 5. [[#5. Медальйони (Medallions)|Медальйони (Medallions)]]
> 6. [[#6. Дерево Атласу храму (Incursion)|Дерево Атласу храму (Incursion)]]

Джерела: [1] [poe2wiki](https://www.poe2wiki.net/wiki/Temple_of_Atziri); [2] [poe2db: Atziri's Temple](https://poe2db.tw/us/Atziris_Temple); [3] [Fextralife: Medallions / Rooms](https://pathofexile2.wiki.fextralife.com/Atziri's+Temple); [4] [Mobalytics: Vaal Temple](https://mobalytics.gg/poe-2/guides/vaal-temple); [5] [poe2temple.blog](https://poe2temple.blog/); [6] [Fubgun: The Snake Temple Guide (25.12.2026)](https://www.youtube.com/watch?v=8alzbHmejF0) та [письмовий гайд](https://docs.google.com/document/d/e/2PACX-1vTYeJK9R82UbHkMOjNj_J5xdP4KfgzohI6MuC17fPCozKKtuyn4h8_uGTCot9XhCgxoQ6qQV9I3tSg6/pub); [7] `poe2brain` (дані дерева Атласу 1.0); [8] [Output Lag: Room Connections (1.0.1, 29.12.2026)](https://outputlag.com/guides/path-of-exile-2-temple-of-atziri/); **[гра]** — підказки та інтерфейс гри 1.0.

---

## 1. Запуск, базовий цикл і Destabilisation
- На мапах: убити монстрів біля **Vaal Beacon** і підійти до нього = **1 Energised Crystal** і скриня [1].
- **6 кристалів** = 1 запуск храму **[гра]**; ліміт накопичення розширюється до **60** (через `Xopec's Medallion`) [1][3].
- У **Vaal Ruins** консоль видає **6 звичайних карток кімнат** [1]. Кімнати ставлять поруч із наявними шляхами; яскраво-зелений контур означає, що сусідні кімнати покращують одна одну [1]. Дороги (**Path**) завжди мають бути з'єднані з іншою дорогою; кімнату чи дорогу не можна видалити, якщо це залишить іншу дорогу «висіти» без зв'язку [6].
- **Destabilisation (1.0):**
  - Після кожного заходу дестабілізується приблизно **13% загальної кількості кімнат** (із пропорційним шансом округлення вгору) [6]; після перемоги над **Architect** чи **Atziri** руйнується значно більше **[гра]** [6].
  - Пріоритет дестабілізації — «висячі» кімнати (**fodder / hanging rooms**), що не підтримують зв'язність ланцюга до Architect; якщо їх недостатньо або в ланцюгу є петля (loop), дестабілізуються випадкові кімнати всередині ланцюга [6].
  - Якщо кімната *повинна* дестабілізуватись, але має інші з'єднання (не висяча), у 1.0 вона перетворюється на звичайну дорогу (**Path**) [2][6].
  - Кінцеві пристрої кімнат **Tier 3–4** (`Alchemy Lab` — Soul Core Infuser, `Thaumaturge` — Gem Corrupter, `Corruption Chamber` — Corruption Altar, `Sacrificial Chamber` — Morphology Mechanism) і центральна скриня `Treasure Vault` мають властивість `Room Destabilises once device is used` — після використання пристрою кімната гарантовано дестабілізується (у ланцюгу стає дорогою) [2][6].
- **Скидання храму:** кнопки повного скидання (hard reset) немає; найшвидший спосіб знести стару сітку — убити **Atziri** [6].
- **Вихід із храму:** завершивши потрібні кімнати, виходити звичайним порталом. Закриття пройденого забігу робиться на консолі в Vaal Ruins перед розміщенням нової партії кімнат (не тиснути «Close Temple» посеред незавершеного забігу).

---

## 2. Консоль Xipocado і Restricted Rooms
- Мета першого етапу — прокласти шлях до **Architect's Chamber** і перемогти **Xipocado, the Royal Architect** [1][4].
- **Позиціонування Architect:** після вбивства Architect намагається заспавнитися у вільній клітинці, що не примикає до інших плиток, і максимум на **4 клітинки вниз** від **Atziri's Chamber** [6].
- Після бою відкриваються скрині й **Temple Console** (консоль Xipocado) з набором **Restricted Room Cards** (зазвичай 6 карток зліва), які ставляться у підсвічені зелені слоти на краях сітки (зазвичай по 2 слоти за перемогу; +1 слот за кожну **Terraforming Research Room** з 1.0.1 [тимчасово вимкнено](https://pathofexile2.com/community/post/26966) хотфіксом 25.12) **[гра]** [4].
- **Непоставлені картки згоряють** після закриття консолі / завершення забігу — в інвентарі вони не зберігаються [4].
- **Поставлені Restricted Rooms не руйнуються (імунні до Destabilisation)**, доки до них не прокласти шлях; щойно Restricted Room стає досяжною (accessible), вона дестабілізується при виході з храму [2][4][7].

| Кімната (Restricted Room) | Що дає |
|---|---|
| **Royal Access Chamber** *(ключ)* | Відкриває шлях до **Atziri's Chamber** (фінального боса). З'являється з **area level 75+**; обов'язкова для доступу до Atziri [1][2] |
| **Vault of Reverence** *(кристал)* | Скриня **Historic Chest** із випадковим **Lineage Support Gem** (стабільно найцінніший слот після Royal Access) [2] |
| **Extraction Chamber** | **Extraction Workbench** (знищує предмет, щоб повернути вставлені руни/аугменти) та дроп **Orb of Extraction** [2][3] |
| **Kishara's Vault** | Скрині **Rare Treasury Chests** із валютою [2] |
| **Jiquani's Vault** | **Rune Cache** з ендгейм-рунами [2][4] |
| **Ancient Reliquary Vault** | Скриня з унікальними предметами [2] |
| **Tablet Research Vault** | **Corrupted Precursor Machine** — корупція Precursor Tablets (може додати моди/заряди або зіпсувати таблетку) [4] |

---

## 3. Шлях до Atziri і квест Fate of the Vaal
1. У храмі з **area level 75+** перемогти **Xipocado** і на його консолі поставити **Royal Access Chamber** [1][4].
2. Ставити **Royal Access Chamber** ближче до **Atziri's Chamber** (верхній правий край сітки), але з порожньою клітинкою довкола: вона з'єднується з будь-яким сусідом, а досяжна зникає після закриття храму, навіть якщо ритуал не виконано [1][8].
3. Одразу після розміщення квест **Fate of the Vaal** оновлюється на **«Use the Royal Access Chamber to reach Atziri's Chamber»** **[гра]** — іконка квесту лишається активною, доки кімнату не буде пройдено; після цього можна спокійно виходити з храму.
4. В **одному** забігу з'єднати зі входом і **Royal Access Chamber**, і **Atziri's Chamber**. Інакше ритуал неактивний: «To use the Access Chamber, Atziri's Chamber must be connected to the rest of the temple» **[гра]** [1]. Спершу довести дорогу майже до Atziri і лише тоді під'єднувати Access Chamber [8]. Після ритуалу відкриваються двері до Atziri [1][4].

---

## 4. Звичайні кімнати, апгрейди й обмеження
- Базово кімнати покращуються до **Tier 3**; з нотаблем Атласу `Transcendent Progress` — до **Tier 4** [2][7].
- **Однакові кімнати:** починаючи з 4-ї, кожна наступна підсилює слабше. За словами гравців, 24–25.12 це зменшення різко посилили (множник 0.9 → 0.5); GGG цього не оголошувала, числа не підтверджено ([коментарі](https://pathofexile2.com/community/post/26966)).

| Кімната | Ефект (T1→T4) | Апгрейд / особливості |
|---|---|---|
| **Sacrificial Chamber** *(Altar of Sacrifice → Empyrean of Blood)* | +15–50% Rare Chests, унік; T3–T4: Morphology Mechanism (дестабілізує кімнату після використання) | **Макс. 1 на храм**, без кімнатного медальйона (`Uromoti's`). Видає картки **Sacrifice Room** («кинджал» / dagger), якими можна знищити будь-яку висячу кімнату/дорогу й підняти тір Sacrificial Chamber [2][6] |
| **Spymaster** *(Spymaster's Study → Espionage Core)* | Підсилює ефект кімнат (8–25%); T3–T4: +1 Unchained Beasts | **Макс. 1 на храм** [6]. Перетворює суміжну `Garrison` на **Legion Barracks** [2][6] |
| **Legion Barracks** *(Viper's Loyals → Unmatched Legionnaires)* | T2–T4: **+25% / +35% / +40% Rare-паків** | Формується з `Garrison`, з'єднаної зі `Spymaster` (взаємовиключно з `Transcendent Barracks` від `Synthflesh Lab`, яка дає Magic-паки) [2][6] |
| **Golem Works** *(Workshop → Precision of Science)* | Підсилює ефект кімнат (8–25%); T3–T4: +1 Royal Sentinels | Потребує **2 Generator**; покращує **Smithy** [2] |
| **Smithy** *(Bronzeworks → Immaculate Forge)* | +15–50% more Item Rarity зі скринь; верстаки якості/сокетів | Потребує **1 Generator**; покращується від **Golem Works** [2] |
| **Alchemy Lab** *(Chamber of Souls → Decorous Phylactory)* | +10–40% Item Rarity з монстрів; T3–T4: +50–60% Gold і **Soul Core Infuser** | Покращується від `Thaumaturge ×2`. **T3–T4 дестабілізується після використання пристрою** (у ланцюгу стає дорогою) [2][6] |
| **Thaumaturge** *(Laboratory → Culmination)* | Підсилює ефект кімнат (8–25%); T2: якість гема; T3–T4: Gem Corrupter (дестабілізує після використання) | Покращується від `Sacrificial Chamber`; сам покращує `Generator`, `Alchemy Lab`, `Corruption Chamber` [2] |
| **Corruption Chamber** *(Crimson Hall → Rapture of Corruption)* | +10–40% шанс модифікаторів Rare-монстрів; T3–T4: Corruption Altar (дестабілізує після використання) | Покращується від `Thaumaturge` або `Sacrificial Chamber` [2] |
| **Commander** *(Chamber → Station)* | +10–40% Rare Monster Effectiveness | Покращується від `Garrison ×3` / `Transcendent Barracks ×3` [2] |
| **Armoury** *(Depot → Royal Reserves)* | +10–40% Humanoid Monster Effectiveness; спорядження | Покращується від `Smithy` або `Alchemy Lab` [2] |
| **Generator** *(Dynamo → Infinite Horizon)* | +10–40% Construct Effectiveness; живить сусідні кімнати (радіус росте з тіром) | Покращується від `Thaumaturge` або `Sacrificial Chamber` [2] |

---

## 5. Медальйони (Medallions)
- Падають із кімнат храму й босів; зберігаються між забігами у панелі `Medallions` праворуч (ліміт розширюється до **6**) **[гра]** [3].
- **З яких кімнат падають:** затиснути **`Alt`** на кімнаті в інтерфейсі храму — гра покаже, чи може вона дропнути медальйон [6]. Медальйони падають зі `Smithy`, `Golem Works`, `Commander`, `Spymaster`, `Legion Barracks`, `Alchemy Lab`, `Thaumaturge`, `Sacrificial Chamber`, `Architect's Chamber`; звичайні `Garrison` і `Armoury` медальйонів не дропають [2][6].
- Більшість медальйонів працюють **лише на неактивному храмі** (`can only be used on an inactive temple`) — тобто на консолі в Vaal Ruins *перед* запуском наступного забігу **[гра]**.
- Кнопка **`X`** на медальйоні в панелі **видаляє його без повернення** (для звільнення слота) **[гра]**.

| Медальйон | Ефект |
|---|---|
| **Juatalotli's Medallion** *(замок)* | Захищає 1 обрану кімнату від наступної **Destabilisation** — найкраще ставити на ключовий місток шляху або цінну кімнату **[гра]** [2] |
| **Quipolatl's Medallion** *(стрілка вгору)* | Піднімає **Tier** обраної кімнати на +1 (до T3, або T4 з `Transcendent Progress`; на одній кімнаті не стакається) **[гра]** [2][7] |
| **Puhuarte's Medallion** | Перекидає (reroll) доступні звичайні картки кімнат; на **Restricted Room Cards** не діє **[гра]** [2] |
| **Uromoti's Medallion** | Додає в руку картку конкретної кімнати (напр. `Golem Works`, `Smithy`, `Armoury` тощо; для **Sacrificial Chamber** не існує) **[гра]** [2][6] |
| **Hayoxi's Medallion** | Перекидає **Restricted Room Cards** на консолі Xipocado [3] |
| **Xopec's Medallion** | +6 до максимуму **Energised Crystals** (до 60) [3] |
| **Azcapa's Medallion** | +1 слот медальйонів (до 6) [3] |
| **Estazunti's Medallion** | Додаткова опція Restricted Room після перемоги над Architect [3] |
| **Zantipi's Medallion** | Додає випадкові модифікатори мапи на весь храм; падає з Unique-монстрів у храмі за наявності вузла Атласу `The Lost Architect` [2][7] |

---

## 6. Дерево Атласу храму (Incursion)
Очки піддерева відкриваються за прогресію в храмі (у т.ч. вбивство Atziri) [6][7]. Усі малі прохідні вузли дають `1% reduced Temple Destabilisation` [7].

| Нотабль | Ефект (1.0) |
|---|---|
| **Training and Preparation** | `+1 Area Level` у Atziri's Temple [7] |
| **Transcendent Progress** | Дозволяє покращувати кімнати до **Tier 4** [2][7] |
| **The Lost Architect** | `Zantipi's Medallion` може падати з Unique-монстрів у храмі [7] |
| **Stolen Authority** | `35% increased Medallions found` [7] |
| **Power Relays** | `10% increased effect of Room Temple Modifiers` [7] |
| **Efficient Arteries** | `15% increased effect of Room Temple Modifiers` для кімнат із 4 сусідніми кімнатами [7] |
| **Xipocado's Machinations** | `+1% increased effect of Room Temple Modifiers` за кожен різний тип кімнати в храмі [7] |
| **Riches of the Empire** | `15% chance` дублювати Temple Currency всередині храму [7] |
| **Secrets of the Ancients** | Додає Restricted Rooms типу **Terraforming Research** (бонуси біомів). Додаткова Restricted Room за вбивство Architect (нове в 1.0.1) [тимчасово вимкнена](https://pathofexile2.com/community/post/26966) з 25.12 [7] |
