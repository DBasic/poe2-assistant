---
title: "Trade2: фільтри, зважений бал, сортування"
tags: [poe2, trade, api]
patch: 1.0
updated: "2027-01-01"
---

# Trade2: фільтри, зважений бал, сортування

Навігація: [[api|Офіційне API]] · [[structure|Як влаштовано проєкт]] · [[crafting-guide|Крафт]]

> [!summary] Зміст
> 1. [[#1. Головні пастки|Головні пастки]]
> 2. [[#2. Запит, посилання, ліміти|Запит, посилання, ліміти]]
> 3. [[#3. Групи stats|Групи stats]]
> 4. [[#4. Зважений бал|Зважений бал]]
> 5. [[#5. Домени статів і псевдостати|Домени статів і псевдостати]]
> 6. [[#6. Фільтри filters|Фільтри filters]]
> 7. [[#7. Сортування і ціна|Сортування і ціна]]
> 8. [[#8. Рецепти|Рецепти]]
> 9. [[#9. Не перевірено|Не перевірено]]

Джерела: **[З]** — перевірено живими запитами 30.12.2026 (ліга Conquerors of Wraeclast, з входом в акаунт); **[К]** — код і підказки сторінки трейду, 30.12.2026; **[Д]** — `GET /api/trade2/data/filters` і `/data/stats`, 30.12.2026; [1] [Novynn (GGG) про Weighted Sum v1 і v2](https://www.pathofexile.com/forum/view-thread/3665545), 02.2025; [2] [almost.trade](https://almost.trade/articles/poe2-trade-filters-explained), 17.12.2026; [3] [Mobalytics](https://mobalytics.gg/poe-2/guides/poe2-trade-site). Кількості лотів — лише для порівняння запитів між собою.

## 1. Головні пастки
- **Широкий пошук сортується неправильно.** Якщо у відповіді `inexact: true` (`total` 100000, а з балом 10000), «перший» лот не найкращий. Усі рідкісні дворучні мечі за `pdps` дали зверху 1163, а з `pdps ≥ 700` і Attack Speed — 1656; бал без порога дав 283, з `min: 300` — 510 **[З]**. Спершу звузити (`pdps`, `min` балу, ціна), доки `inexact` зникне, потім сортувати.
- **`result` містить щонайбільше 50 id**, навіть коли `total` більший **[З]**. Далі — вужчий фільтр або інше сортування.
- **Невірний id стату не дає помилки, лише 0 лотів.** Схожі моди мають різні id: Leech на зброї `stat_55876295`, у формулюванні «Physical Attack Damage» (кільця) `stat_2557965901` **[Д]**.
- **`max: 0` на псевдостаті завжди дає 0 лотів:** нульове значення не зберігається. Замість нього — група `not` з `min: 1` **[З]**.
- **Посилання не зберігає сортування** (розділ 2).

## 2. Запит, посилання, ліміти
`POST /api/trade2/search/poe2/<league>`, тіло **[З]**:

```json
{"query": {"status": {"option": "securable"}, "stats": [{"type": "and", "filters": []}], "filters": {}}, "sort": {"price": "asc"}}
```

- Поруч зі `stats` можна вказати базу: `"type": "Greatsword"` **[З]**; для уніка — `"name"` (так робить `poe2brain`).
- Відповідь: `id`, `total`, `result`, `inexact`, `complexity`. Лоти: `GET /api/trade2/fetch/<до 10 id через кому>?query=<id>&realm=poe2`.
- `status` **[Д]**: `securable` — Instant Buyout; `available` — Instant Buyout і In Person; `online`, `onlineleague` — лише In Person; `any` — усі.
- Вимкнений рядок: `"disabled": true` біля `id`; він ігнорується **[З]**.

**Посилання:** `https://www.pathofexile.com/trade2/search/poe2/Conquerors%20of%20Wraeclast/<id>`.
- `id` = base64url без `=` від gzip від **внутрішнього** об'єкта (`{"status":…,"stats":…,"filters":…}`), **без** обгортки `query` і без `sort`. З обгорткою сторінка мовчки відкриває порожній пошук **[З]**.
- Простіше: `…/Conquerors%20of%20Wraeclast?q=<url-encoded JSON>`, тут обгортка `query` **потрібна**. Сторінка сама перетворює адресу на `H4sI…` **[З]**.
- `sort` не передається: `?q=` з `price: desc` відкрився від найдешевших **[З]**. Щоб упорядкувати, треба клацнути значення на лоті (Sum, Physical DPS, ціна) **[К]**.
- Прочитати чуже посилання або зібрати своє (JSON у файлі):

```powershell
py -c "import sys,gzip,base64;s=sys.argv[1];print(gzip.decompress(base64.urlsafe_b64decode(s+'='*(-len(s)%4))).decode())" "<id>"
py -c "import sys,gzip,base64;print(base64.urlsafe_b64encode(gzip.compress(open(sys.argv[1],'rb').read())).decode().rstrip('='))" "query.json"
```

**Ліміти** (заголовки `X-Rate-Limit-*`, формат `запитів:секунд:блок у секундах`) **[З]**:

| | На IP | На акаунт |
|---|---|---|
| Пошук | 8:10:60, 15:60:120, 60:300:1800, 600:21600:3600 | 3:5:60 |
| Fetch | 12:4:60, 16:12:60, 100:300:300, 1000:10800:1800 | 6:4:10 |

Таблиця — для запитів із входом. Без входу (`poe2brain`, `sell_check.py`) ліміти на IP суворіші **[З]**: пошук 5 за 10 с, 15 за 60 с, 30 за 300 с, 300 за 21600 с; Fetch 12 за 4 с, 16 за 12 с, 50 за 300 с, 1000 за 21600 с. Є ще ліміт, якого в заголовках немає: 26-й пошук поспіль дає 429 лише з `Retry-After: 600`, коли заголовки показують 25 із 30 за 300 с **[З]**; його вікно не перевірено для 1.0, скрипт рахує 600 с. `sell_check.py` тримає темп сам за заголовками.

**Лічильник на IP один для запитів із входом і без нього**, різні лише межі **[З]**: сторінка з входом показала 191 пошук за 21600 с, два пошуки без входу після неї — 192 і 193, далі сторінка — 194; Fetch за 300 с так само. Тому 30 пошуків за 5 хв на сторінці з входом забирають увесь ліміт без входу. `sell_search.js` (довга перевірка через браузер) разом з усіма іншими запитами цього IP тримається 40% меж із входом: це 24 пошуки за 300 с і 240 за 21600 с, тобто 80% меж без входу. Чи рахує ліміт «26-й пошук» запити з входом, не перевірено для 1.0; скрипт вважає, що так. Вхід видно з `X-Rate-Limit-Rules`: `Account,Ip` — є, лише `Ip` — немає **[З]**.

IP спільний для всіх вкладок і агентів. Тримати 5–6 с між пошуками і читати `X-Rate-Limit-Ip-State` (перше число — уже використано): біля 50 за 300 с сповільнитися. Перевищення 60 за 5 хв = блок на 30 хв.

**Складність:** `complexity` звичайного `and` 9–12, `count` або `if` додає ~10, одна зважена група ~65, дві ~117; усе це пройшло з входом **[З]**. Без входу зважений пошук часто відхиляється як «too complex» [2], тоді відкрити посилання в браузері з акаунтом.

## 3. Групи stats
`stats` — масив груп; лот має пройти **всі**. Рядок: `{"id": "...", "value": {"min": 20, "max": 30}}`; без `value` — «мод просто є».

| `type` | Лот проходить, якщо |
|---|---|
| `and` | є всі моди, кожен у своїх межах |
| `not` | немає **жодного** з модів групи (два моди в одній `not` виключають лоти з будь-яким із них) **[З]** |
| `if` | мод або відсутній, або в межах **[К]** |
| `count` | кількість відповідних модів у межах `value.min` / `value.max` групи |
| `weight` | сума `значення × вага` у межах групи; межі рядків діють як `if` [1] |
| `weight2` | те саме, але рядок поза своїми межами просто дає 0 балів; має підійти хоча б один [1] |

У коді сайту є ще `crucible` і `mercenary` (позначені незмінюваними, `mutable: false`) **[К]**; для речей PoE 2 вони не потрібні.

Перевірка на 6190 мечах (Phys % ≥ 200, Attack Speed ≥ 20): `and` 1341, `if` 3153, `weight` 3155, `weight2` 5259, `count ≥ 1` 5261 **[З]**. Тобто `weight` поводиться як `if`, `weight2` — як `count ≥ 1`. Без меж у рядках різниці немає [2].

## 4. Зважений бал

```json
{"type": "weight", "filters": [{"id": "explicit.stat_1509134228", "value": {"weight": 1}}], "value": {"min": 300}}
```

- Мод з двома числами («Adds 50 to 98») рахується **за середнім**: 317% Phys × 1 + 74 × 1.6 + 31% Attack Speed × 2.4 = 509.8, рівно як `Sum` на сайті **[З]**.
- Однакові моди (explicit, crafted, desecrated, fractured) сумуються самі. `rune.` і `enchant.` у бал входять, лише якщо додати їх окремими рядками **[З]**.
- Від'ємна вага працює: Phys × 1, Attack Speed × −5 підняла нагору мечі без Attack Speed **[З]**.
- Псевдостати можна зважувати: сума стихійних резистів × 1 + Life × 0.5 = 295.5 **[З]**.
- Поєднується з `and`, `not`, `count` в одному запиті **[З]**.
- Сортування `{"statgroup.N": "desc"}`: N — номер **серед зважених груп**, з 0, а не місце в `stats`. `and` + `weight` → `statgroup.0`; `statgroup.1` дає HTTP 400 **[З]**.
- Бал лота: `item.pseudoMods` → `Sum: …`.

**Ваги для зброї.** `DPS = (B + F) × (1 + P/100) × (1 + q/100) × APS × (1 + S/100)`, де B — середній базовий урон, F — середній flat Phys, P — сума % Phys **разом із рунами**, q — якість, S — Attack Speed. Формула збігається з лотами: Greatsword (B 135.5, APS 1.0) **[З]**. Ваги біля типового лота (P₀, F₀, S₀):

- % Phys = 1
- flat Phys = (100 + P₀) / (B + F₀)
- Attack Speed = (100 + P₀) / (100 + S₀)

Greatsword, P₀ 160, F₀ 27, S₀ 8 → 1 / 1.6 / 2.4. B і APS іншої бази: `poe2 wiki base "<база>"`. Ваги точні лише біля P₀ і для однієї бази: у категорії бал не бачить різниці в B та APS. Тому бал відбирає кандидатів, а остаточно порівнювати за формулою.

## 5. Домени статів і псевдостати
Id = `<домен>.stat_<число>`; число спільне для доменів. Пошук id: `poe2 trade link --search-stats "<текст>"` або `/api/trade2/data/stats`. Домени: `pseudo`, `explicit`, `implicit`, `fractured`, `crafted`, `enchant`, `rune` (Augment), `desecrated`, `sanctum`, `skill` **[Д]**.

**Що знаходить `explicit.`** (лоти з модом у домені, яких `explicit.` не бачить) **[З]**:

| Домен | Усього | Не бачить | Висновок |
|---|---|---|---|
| `fractured` | 19247 | 0 | входить |
| `crafted` | 88282 | 0 | входить |
| `desecrated` | 60365 | 39 | входить (винятки < 0.1%, причина невідома) |
| `rune` | 3685 | 796 | **окремий рядок** |
| `enchant` | 3706 | 2498 | **окремий рядок** |
| `implicit` | понад 100000 | понад 100000 | **окремий рядок** |

Attack Speed на зброї; `implicit` — Fire Resistance на кільцях. Лоти, що збіглися в `rune` та `enchant`, мають ще й свій explicit. Рядок `crafted.`, `fractured.` або `desecrated.` потрібен, лише коли важливе саме походження мода.

**Id з `|`** (`+# to Level of all Cyclone Skills` = `explicit.stat_448592698|252`) передавати цілим, з `value.min`. `poe2 trade link` розбиває його на id й `option`: сторінка показує «Unavailable Stat» і хибні 0 лотів. Такий запит складати вручну **[З]**.

**Псевдостати**, усі з префіксом `pseudo.pseudo_`:
- `total_elemental_resistance` (сума трьох, «to all» рахується тричі), `total_resistance`, `total_{fire,cold,lightning,chaos}_resistance`: explicit + implicit + **руни** **[З]**. Резист із руни зникне, якщо її замінити.
- `total_life`: Life разом із Life від Strength [3]; кільця зі Strength без моду Life проходять **[З]**.
- `number_of_empty_prefix_mods`, `number_of_empty_suffix_mods`, `number_of_empty_affix_mods`: **працюють** із `min: 1` **[З]**. Нуль означає, що під решту умов нічого немає: серед 6190 мечів із `pdps ≥ 700` вільний префікс мали 17, суфікс 53. Пом'якшити решту фільтрів.
- `number_of_{prefix,suffix,affix,crafted,desecrated,fractured,unrevealed,enchant,implicit}_mods` **[Д]**. `prefix ≤ 2` дав ті самі 17 лотів, що й `empty_prefix ≥ 1` **[З]**.

**Часті id** **[Д]**: % Phys `stat_1509134228`; Adds Phys `stat_1940865751`; Attack Speed зброї `stat_210067635`, не зброї `stat_681332047`; Attack Skills `stat_3035140377`; Melee Skills `stat_9187492`; Life `stat_3299347043`; Fire Resistance `stat_3372524247`; all Elemental Resistances `stat_2901986750`; Strength `stat_4080418644`; Bejewelled `implicit.stat_3776010149`; Astrid's Creativity `rune.stat_1963398329`; Farrul's Rune of the Hunt `rune.stat_2077615515`.

## 6. Фільтри filters
Кожна група має вкладений `filters`; межі — `{"min": , "max": }`, вибір — `{"option": "…"}`, так/ні — рядки `"true"` / `"false"` **[Д]**.

| Група | Ключі |
|---|---|
| `type_filters` | `category`, `rarity` (`normal`, `magic`, `rare`, `unique`, `uniquefoil`, `nonunique`), `ilvl`, `quality` |
| `equipment_filters` | `damage`, `aps`, `crit`, `dps`, `pdps`, `edps`, `reload_time`, `ar`, `ev`, `es`, `ward`, `block`, `spirit`, `rune_sockets`, `total_augment_sockets` |
| `req_filters` | `lvl`, `str`, `dex`, `int` |
| `map_filters` | `map_tier`, `map_packsize`, `map_magic_monsters`, `map_iir`, `map_rare_monsters`, `map_revives`, `map_bonus` |
| `misc_filters` | `gem_level`, `gem_sockets`, `area_level`, `stack_size`, `identified`, `corrupted`, `twice_corrupted`, `sanctified`, `mirrored`, `fractured_item`, `crafted`, `desecrated`, `veiled`, `unidentified_tier` та інші |
| `trade_filters` | `price`, `fee`, `indexed` (`1hour` … `1day`, `3days`, `1week` … `2months`), `collapse` (`"true"` — один лот на продавця), `sale_type`, `account` |

`category`: `weapon`, `weapon.onemelee`, `weapon.twomelee`, `weapon.twosword`, `weapon.twoaxe`, `weapon.twomace`, `weapon.warstaff` (Quarterstaff), `weapon.bow`, `armour.chest`, `armour.helmet`, `armour.gloves`, `armour.boots`, `accessory.ring`, `accessory.amulet`, `accessory.belt`, `jewel`, `flask.charm`, `map.waystone`, `map.tablet` **[Д]**; решта — у `/data/filters`.

- **`pdps` і `extended.pdps`: якість нижче 20% рахується як 20%, вища — як є.** Лот із 10% якості: 644.5 на вигляд, 703.1 у `pdps`; лоти з 21% і 30% пораховані зі своєю якістю **[З]**. `ar`, `ev`, `es`, `ward`, `spirit` — теж «maximum quality» **[Д]**.
- `pdps` враховує вставлені руни: меч зі сторонньою руною показано слабшим, ніж після заміни на Iron Rune.
- `rune_sockets` рахує сокети **разом із зайнятими**, крім зайнятих Socket-Bound рунами; `total_augment_sockets` — разом і з ними (783 проти 1274 лотів із трьома) **[Д]** **[З]**. Фільтра «порожній сокет» немає: дивитися `item.sockets` і `item.socketedItems`.

## 7. Сортування і ціна
Лише **один** ключ, `asc` або `desc`; два ключі або невідомий — HTTP 400 **[З]**.

| Ключ | Стан |
|---|---|
| `price`, `pdps`, `aps`, `crit`, `es`, `ilvl`, `quality`, `lvl`, `indexed` (`desc` — нові), `fee` | працюють **[З]** |
| `stat.<повний id>`, напр. `stat.explicit.stat_210067635` | працює: за значенням одного мода **[З]** |
| `statgroup.N` | бал зваженої групи **[З]** |
| `rune_sockets` | приймається, порядок не звірено **[З]** |
| `dps`, `edps`, `ar`, `ev`, `ward` | є на сторінці **[К]**, запитом не перевірено |

Назва групи в ключі не потрібна: `pdps`, а не `equipment_filters.pdps`.

**Ціна:** `"price": {"option": "divine", "min": 1, "max": 5}`. Одна валюта на фільтр: `exalted`, `chaos`, `divine`, `mirror`, `annul`, `regal`, `vaal`, `alch`, `aug`, `transmute`; `exalted_divine` — Exalted або Divine; без `option` — будь-яка валюта в еквіваленті Exalted **[Д]**.
- **Змішана валюта сортується за внутрішнім курсом сайту, а він може відставати від ринку.** 30.12: 100 Exalted стояли між 6 і 7 Chaos (≈ 14–17 ex за Chaos) при ринкових 25.7 **[З]**. Тож лоти в Chaos здаються дешевшими, ніж є. Для точного бюджету — окремий пошук на кожну валюту.

## 8. Рецепти
Це внутрішній об'єкт (для `id` посилання). Для POST і `?q=` загорнути: `{"query": <об'єкт>, "sort": {…}}`. Усі перевірено **[З]**; у рецепті меча рядки `enchant.` і група `not` — двома окремими запитами.

**Меч за справжнім уроном, руна не важлива.** Сортування `statgroup.0`. Рядків `rune.` немає, тому бал не залежить від вставленої руни; поріг `pdps` тримати нижчим за ціль, щоб не втратити мечі з чужою руною. Рядки `enchant.` — бонуси від корапту.

```json
{"status": {"option": "securable"},
 "stats": [
  {"type": "weight", "value": {"min": 270}, "filters": [
   {"id": "explicit.stat_1509134228", "value": {"weight": 1}},
   {"id": "explicit.stat_1940865751", "value": {"weight": 1.6}},
   {"id": "explicit.stat_210067635", "value": {"weight": 2.4}},
   {"id": "enchant.stat_1509134228", "value": {"weight": 1}},
   {"id": "enchant.stat_210067635", "value": {"weight": 2.4}}]},
  {"type": "not", "filters": [{"id": "implicit.stat_3776010149"}]}],
 "filters": {
  "type_filters": {"filters": {"category": {"option": "weapon.twosword"}, "rarity": {"option": "rare"}}},
  "equipment_filters": {"filters": {"pdps": {"min": 600}}},
  "trade_filters": {"filters": {"price": {"option": "divine", "max": 40}}}}}
```

**Кільце: сума резистів, Life і вільний суфікс.** Вільний префікс — `number_of_empty_prefix_mods`; без вимоги до афікса прибрати останній рядок. Корапт виключено, бо таку річ не докрафтити.

```json
{"status": {"option": "securable"},
 "stats": [{"type": "and", "filters": [
  {"id": "pseudo.pseudo_total_elemental_resistance", "value": {"min": 60}},
  {"id": "pseudo.pseudo_total_life", "value": {"min": 80}},
  {"id": "pseudo.pseudo_number_of_empty_suffix_mods", "value": {"min": 1}}]}],
 "filters": {
  "type_filters": {"filters": {"category": {"option": "accessory.ring"}, "rarity": {"option": "rare"}}},
  "misc_filters": {"filters": {"corrupted": {"option": "false"}}},
  "trade_filters": {"filters": {"price": {"option": "exalted", "max": 30}}}}}
```

**Окремі групи**, які додаються до `stats`:

```json
[
 {"type": "count", "value": {"min": 1}, "filters": [
  {"id": "explicit.stat_9187492", "value": {"min": 3}},
  {"id": "explicit.stat_3035140377", "value": {"min": 3}},
  {"id": "explicit.stat_55876295"}]},
 {"type": "not", "filters": [{"id": "rune.stat_2077615515"}]},
 {"type": "not", "filters": [{"id": "pseudo.pseudo_number_of_crafted_mods", "value": {"min": 1}}]}
]
```

1. «Хоча б N із M»: `min` групи = N. Якщо порожньо, спершу знизити межі модів, потім N.
2. Без конкретної руни (тут Farrul's Rune of the Hunt). Виключати варто рідко: руну зазвичай можна замінити.
3. Без crafted модів (місце під власний).

## 9. Не перевірено
- Точна межа `complexity` і скільки зважених рядків приймає сайт.
- Кілька рядків `account`, `sale_type`, `collapse` у запиті; домени `sanctum` і `skill`.
- Чи рахує `empty_*` додатковий слот від рун на кшталт Serle's Triumph («+1 Suffix Modifier allowed»).
- Поведінка без входу в акаунт (лише за [2] і кодом `poe2brain`).
