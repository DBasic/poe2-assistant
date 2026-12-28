---
title: "Базові механіки PoE 2 (1.0) для новачка"
tags: [poe2, mechanics, beginner]
patch: 1.0
updated: "2026-12-28"
---

# Базові механіки Path of Exile 2 (1.0) для новачка

Короткий довідник без води — тільки те, що реально потрібно знати під час проходження.

---

## 1. Геми: Skill, Support та Spirit
У PoE 2 геми вставляються **не в спорядження**, а в окреме вікно скілів (`G`).
- **Uncut Skill Gem** — створює новий активний скіл або підвищує рівень існуючого: одразу до рівня uncut-гема, а не на +1 ([poe2db](https://poe2db.tw/us/Uncut_Skill_Gem)). Гем рівня 11 / 12 / 13 вимагає рівня персонажа 41 / 46 / 52 ([poe2db: Perforate](https://poe2db.tw/us/Perforate)).
- **Слотів під скіл-геми 9.** Скіли від предметів і Ascendancy їх **не займають**, хоч і видно їх у тій самій панелі ([poe2wiki: Skill](https://www.poe2wiki.net/wiki/Skill)). Ще один слот дає **Unset Ring** або пасивка Augmented Flesh, яку беруть лише через Instill ([poe2wiki: Gem](https://www.poe2wiki.net/wiki/Meta_Skill_Gem)).
- **Uncut Support Gem** — підсилює активний скіл. Кожен скіл має від 2 до 5 слотів під сапорти; нові слоти відкриваються через **Jeweller's Orb** (Lesser → Greater → Perfect).
- **Дефолтні атаки зброї** (`Sword Slash`, `Parry` тощо) дає сама зброя: гем вирізати не треба, а слотів під сапорти одразу 5 (підтверджено гравцем у грі, 1.0). Сапорти в них рахуються для `Gem Enthusiast`: з 10 зеленими швидкість бігу зросла з 33% до 38% (скрін у грі, 29.12.2026). У кожного типу зброї своя дефолтна атака: на іншому Weapon Set цей бонус зникав; імовірно, бо сапорти лежать у скілі іншої зброї (не перевірено).
- **Помилився з вибором гема?** Можна переробити: **The Hooded One → Reshape Gems** за золото поверне Uncut-гем того ж рівня (якість обнуляється). Деталі: [[1.0|Патч 1.0]].
- **Uncut Spirit Gem** — створює постійні аури/бафи (наприклад: **Herald of Blood**, **Combat Frenzy**, **Berserk**).
  - Сапорт на Spirit-гемі зазвичай **підвищує його резерв Spirit** (множник вартості сапорта). Сапорти для постійних баффів (Precision, Vitality, Deadly Herald) додають власний фіксований Spirit. Дані з до-1.0 вікі ([Spirit Gem](https://www.poe2wiki.net/wiki/Spirit_Gem)). **Перевірено в грі, 1.0:** Magnified Area II на Herald of Blood і Charge Profusion I на Combat Frenzy не змінили їхні 30 Spirit. А **Deadly Herald** має «Additional Reservation: 20 Spirit» (видно в підказці гема). Інші сапорти постійних баффів (Vitality, Precision) дивись так само в підказці. Перш ніж радити сапорт на Spirit-гем, звір вільний Spirit.
  - **Важливо:** після вставки Spirit-гема його треба **увімкнути ПКМ** у меню `G`, інакше він не працює!
  - У вікні скілів можна вибрати, для якого саме Weapon Set активний конкретний Spirit-баф.

## 2. Weapon Sets (Комплекти зброї)
У PoE 2 є 2 комплекти зброї (у **Master at Arms** після **Manifold Master** — аж **3**).
- Кожен активний скіл можна прив'язати до конкретного сету (стрілка біля скіла в меню `G`). Гра сама миттєво перемикає зброю, коли ти тиснеш кнопку скіла.
- **Weapon Set Passive Points** — не додаткові очки, а дозвіл витратити звичайне очко по-різному для кожного сету. Перший вузол для сету знімає 1 звичайне очко; інший сет, де таких вузлів менше, наздоганяє без нових звичайних очок. Скільки знято всього = кількість вузлів у сеті, де їх найбільше. Keystone і Jewel Socket так брати не можна ([poe2wiki](https://www.poe2wiki.net/wiki/Weapon_set), [Questing.wiki](https://questing.wiki/path-of-exile-2/guides/weapon-set-passive-points/), [Gamers.Wiki для 1.0](https://gamers.wiki/en/games/path-of-exile-2/guides/poe-2-weapon-set-passive-points-allocation-and-refunds)). Спільний вузол не може триматися на вузлі одного сету (на старті просто вкладай їх як звичайні очки, до 65+ рівня розділення можна не робити).

## 3. Захисти та що таке «кап резистів»
- **Elemental Resistances (Fire / Cold / Lightning):** стандартний кап — **75%**. Якщо в тебе 0% резисту замість 75%, ти отримуєш **у 4 рази більше** стихійної шкоди!
  - Що вищий рівень локації, то нижчі резисти (пороги нижче), тому регулярно оновлюй кільця/пояс/броню й вставляй **Runes** на резисти в сокети.
  - Штраф у 1.0 залежить від **рівня локації** (Area Level), де ти стоїш, а не від номера акту: 16+ −10%, 33+ −20%, 45+ −30%, 54+ −40%, 60+ −50%, 65+ −60% ([poe2wiki: Maximum Resistances](https://www.poe2wiki.net/wiki/Maximum_Resistances), [conquestcapped](https://conquestcapped.com/guides/path-of-exile-2/resistances/)). Міста теж мають свій рівень. **У хайдауті штрафу немає** (аркуш показує суму всіх джерел; перевірено в грі, 1.0). У локації рівня 54 резисти на 10% вищі, ніж у місті рівня 60 (перевірено в грі, 1.0). Рівень кожної локації пишеться в `Client.txt` («Generating level N area»).
  - **Запас понад 75%** рятує від прокляття й Exposure (Elemental Weakness і Exposure — типово −30%, тобто треба 105%), але не від модів Waystone `−3…−8% maximum Player Resistances` і `Monster Damage Penetrates 6–14%`: вони діють уже після ліміту ([poe2db: Waystones](https://poe2db.tw/us/Waystones), ігрові підказки Elemental Weakness, Exposure, Penetration).
  - У вікні персонажа число в дужках — резист без капу (наприклад `75% (79%)`): від нього, а не від 75, віднімай різницю до штрафу наступного порога рівня локації.
- **Chaos Resistance:** менш критичний у ранній кампанії, але важливий на картах.
- **Armour:** зменшує фізичну шкоду від ударів (ефективніший проти дрібних/середніх ударів). Нода **Tempered Defences** змушує частину Armour працювати також проти стихійної шкоди.
- **Life & Leech:** мілі-білди часто живуть за рахунок високого `Maximum Life` і вампіризму (Life Leech).

## 4. Сокети, Руни та Salvaging Bench
- Предмети з білими кружечками (сокетами) можна покращувати **Рунами** (наприклад, `+Physical Damage` у зброю, `+Elemental Resistance` або `+Life` у броню).
- **Artificer's Orb** додає сокет у предмет.
- **Salvaging Bench** (відкривається в Акті 1 у Renly) розбирає непотрібні речі з сокетами на **Artificer's Shards**, а речі з якістю (`Quality`) — на камені заточки (**Blacksmith's Whetstone** для зброї, **Armourer's Scrap** для броні).
- **Атакуючий білд з фізичним уроном:** точи нову зброю до 20% Quality через Whetstones і вставляй руни на `% increased Physical Damage` — це великий приріст DPS.

## 5. Базовий крафт зброї для атакуючого білда
В атакуючого фізичного білда майже весь урон залежить від фізичного DPS зброї. Для кастерів і мініонів важать інші моди: [[modifiers|модифікатори по слотах]].
1. Шукай у торговців (через Vendor Regex) або на землі **зброю свого типу** з високим рівнем бази та високим `% increased Physical Damage`.
2. **Акт 1–3:** використовуй `Orb of Transmutation` (білий → синій) → `Orb of Augmentation` (2-й мод) → `Regal Orb` (синій → жовтий) → `Exalted Orb` (додати моди), якщо база хороша.
3. **Акт 4 (Essence of Abrasion) та Акт 5–6 (Greater Essence of Abrasion):**
   - Купи **Essence of Abrasion** на вбудованій біржі **Currency Exchange** (у NPC в місті, у PoE 2 біржа доступна прямо в грі).
   - Знайди синю (Magic) зброю з високим `% increased Physical Damage` і використай на неї Essence of Abrasion → гарантовано отримаєш плоский фізичний урон (`Adds X to Y Physical Damage`), що миттєво дає 300+ (Акт 4) або ~500 DPS (Акт 5–6) на дворучній зброї.

## 6. Торгівля: Currency Exchange vs Trade Site
- **Currency Exchange (вбудована біржа в грі):** миттєвий обмін валюти, рун, есенцій, фрагментів без спілкування з гравцями (коштує трохи золота).
- **Офіційний Trade-сайт (`pathofexile.com/trade2`):** для купівлі конкретного спорядження (мечів, амулетів, кілець, уніків).
- **Золото (Gold):** не торгується між гравцями; витрачається на респек пасивок у The Hooded One (після кампанії його послуги в хайдауті надає Doryani: [games.gg, 1.0](https://games.gg/path-of-exile-2/guides/path-of-exile-2-respec-reset-passives-change-ascendancy/)), гемблінг у торговців та комісію Currency Exchange.
