---
title: "Bleed, Blood Loss і Master at Arms"
tags: [poe2, mechanics, bleed, blood-loss, master-at-arms, duelist]
patch: 1.0
updated: "2026-12-29"
---

# Bleed, Blood Loss та Master at Arms

Для білдів на кровотечу й для Duelist → Master at Arms: ключові терміни та як вони пов'язані.

---

## 1. Bleed (Кровотеча) vs Blood Loss (Втрата крові)
Новачки часто плутають ці два поняття — у PoE 2 1.0 це **різні, але пов'язані** механіки:
- **Bleed (Кровотеча):** фізичний урон з часом (DoT), сила якого масштабується від **фізичного удару**, що його наклав, а також від `Magnitude of Bleeding` і `Bleeding deals damage faster`.
- **Blood Loss (Втрата крові):** темна частина на смужці ХП ворога — скільки здоров'я ворог втратив від кровотечі (або від **Blood of the Arena**).
  - **Сам по собі Blood Loss нічого не робить**, поки його не **поглинути**!
  - **Rending Dash** поглинає накопичений Blood Loss і перетворює його на потужний вибуховий DoT (чим більше Blood Loss на ворогу — тим сильніший вибух).
  - **Herald of Blood** підриває ворогів, які помирають із Blood Loss, наносячи фізичну шкоду навколо (а завдяки Blood of the Arena ця шкода накладає Blood Loss на сусідніх мобів → ланцюгові вибухи).
- **Sable Edge** (унік, 2H меч Covetous Blade, рівень 65, 84 STR / 59 DEX до знижок): 250–350% increased Physical Damage, +2–3 to Level of all Melee Skills, +20–30 STR і DEX, `Bleeding you inflict deals damage 100% faster`, Leech 15–20% Physical Damage as Life, 25% increased Attack Speed while Leeching ([poe2db](https://poe2db.tw/us/Sable_Edge)).
  - Його скіл **Feasting Blade** — постійний баф, який **не вимикається кнопкою** (перевірено в грі, 1.0), але вимикається нестачею Spirit (див. сапорти нижче): бафи від предметів активні автоматично, ПКМ у Skills Panel вимикає лише бафи від гемів ([mobalytics](https://mobalytics.gg/poe-2/guides/persistent-buffs)). Leech **не лікує**, а копить Blood Tithe (8200 на рівні 18); тоді на 10 с дає **Blood Harvest** ([poe2db](https://poe2db.tw/us/Feasting_Blade)): Blood-Soaked і Vampiric Boost для Strike-скілів — 30% more Physical і Leech 30% Physical Damage as Life ([poe2db](https://poe2db.tw/us/Vampirically_Boosted)). Судячи з назви стата (`..._instead_of_recovering_life_from_leech_if_no_blood_harvest`), під час Blood Harvest Leech лікує. Перевірено в грі, 1.0: поки копиться Blood Tithe, HP від ударів не росте; щойно Tithe зникає, Leech різко піднімає HP (з Abundance і вище максимуму).
  - **Що набирає Blood Tithe** (перевірено в грі, 1.0, відео 29.12 покадрово): Tithe росте зі швидкістю лише одного ефекту Leech, кожен діє секунду (`wiki search Leech`, keyword), тож важить найсильніший удар, а не їх кількість. Cyclone по босу 130–680/с, вибух при вбивстві рідкісного до ~8000/с, смерть боса — решта порогу за 0,05 с. Джерело стрибків (висновок зі збігу в часі й текстів): [Herald of Blood](https://poe2db.tw/us/Herald_of_Blood) б'є на 15% Blood Loss убитого (19% з якістю 20%), а [Life Leech III](https://poe2db.tw/us/Life_Leech_III) у ньому дає 16% Leech. Між паками Tithe не спадає. Останнє число на іконці може бути менше порогу: стрибок не встигає показатися. `Cyclone` має тип Strike ([poe2db](https://poe2db.tw/us/Cyclone)), тож Vampiric Boost має діяти й на нього.
  - **Blood-Soaked** ([poe2db](https://poe2db.tw/us/Blood-Soaked)): скіли з бонусом за Blood Stance діють так, ніби ти в ній, навіть без неї; зазвичай бонус витрачає Blood-Soaked. У грі (1.0) іконка називається «Permanently Blood-Soaked», і про витрату в тексті не йдеться; джерело — Blood Harvest ([poe2db](https://poe2db.tw/us/Blood_Harvest)). Чи потрібна для Perforate ще й Ready Stance — не перевірено.
  - **Сапорти Feasting Blade** ([список poe2db](https://poe2db.tw/us/Feasting_Blade)): **вимкнути баф** можна сапортом, що резервує більше Spirit, ніж вільно: тоді не вмикається весь скіл, а не лише сапорт. Джерело для 1.0: [Bloodzorg, r/pathofexile2builds, 15.12.2026](https://www.reddit.com/r/pathofexile2builds/comments/1yln0q6/bleed_life_stacking_master_at_arms/); у нього 0 Spirit через Kaom's Heart, тож підходить будь-який такий сапорт. **Якщо Spirit є**, скіл може сам вмикатися при вході в нову зону, витісняючи інший Spirit-гем (коментар Vroumish там само). Надійніше, коли сапорти разом просять більше за весь Spirit. Перевірено в грі, 1.0: скіл вимикається, щойно сапортам бракує вільного Spirit, і лишається вимкненим на мапі, якщо вони разом просять більше за весь Spirit. Разом зі скілом зникає і Blood Harvest. Набір Blood Tithe пришвидшують лише рівні скіла, −100 з порога за рівень: [Physical Mastery](https://poe2db.tw/us/Physical_Mastery) +1, [Uhtred's Exodus](https://poe2db.tw/us/Uhtreds_Exodus) +3 (якщо інших сапортів немає). [Prolonged Duration II](https://poe2db.tw/us/Prolonged_Duration_II): 35% more тривалості (Blood Harvest 10 → 13,5 с за розрахунком; у грі, 1.0, іконка бафа показує 15 с, підказка скіла й далі пише базові 10), без Spirit. Сапорти на лікування коштують Spirit: Cannibalism I 15, Cannibalism II і Herbalism II 30, Vitality II 40.
  - **Скільки Spirit просить Feasting Blade:** своєї ціни скіл не має, тож резерв = сума `Additional Reservation` сапортів (сторінки сапортів на [poe2db](https://poe2db.tw/us/Feasting_Blade)). По 40: [Thornskin II](https://poe2db.tw/us/Thornskin_II), [Vitality II](https://poe2db.tw/us/Vitality_II), [Direstrike II](https://poe2db.tw/us/Direstrike_II); 45: [Seraph's Heart](https://poe2db.tw/us/Seraphs_Heart); по 30: [Cannibalism II](https://poe2db.tw/us/Cannibalism_II), [Herbalism II](https://poe2db.tw/us/Herbalism_II), Mysticism II, Puppet Master II, Atmospheric Mana, Arbiter's Reach, Her Declaration. Два сапорти однієї категорії (I і II) в один скіл не стають. **Сапорт, що резервує Spirit, — одна копія кожного рангу на всі скіли:** Vitality II у Berserk не дає поставити Vitality II сюди, але Vitality I можна ([Timothy_GGG, 31.08.2025](https://www.pathofexile.com/forum/view-thread/3834300), [poe2wiki](https://www.poe2wiki.net/wiki/Vitality_II); 1.0 не змінював). Найбільше, якщо жоден ранг не зайнято: 4 сокети — 150, 5 сокетів — 180, із Seraph's Heart 165 і 195; коли Vitality II в іншому скілі — 140 і 170, із Seraph's Heart 155 і 185. Reservation Efficiency ділить резерв (`wiki search Efficiency`, keyword): 150 при 4% — уже 144.
    - Після зміни зони скіл повертається сам: про це пишуть [More_Piccolo_9573](https://www.reddit.com/r/PathOfExile2/comments/1yl3700/comment/19ujfv5ok47l1/) (23.12.2026, перевставляє сапорти в кожній зоні) і [Limp_Statistician761](https://www.reddit.com/r/PathOfExile2/comments/1yqd4nu/comment/19ugw87kduk4h/) (21.12.2026). Схожий баг із бафами амулетів описано ще в [0.5.4](https://www.pathofexile.com/forum/view-thread/3975864). У [нотах 1.0.0](https://pathofexile2.com/community/post/683) його виправлення немає; там виправлено інше: скіли більше не вмикаються, коли Spirit бракує. Звідси висновок: повернутися може лише набір сапортів, що вміщається в максимум Spirit.
    - Сокети скіла від предмета додають Jeweller's Orb (з 0.5.0, [нотатки патчів на vaal.tools](https://vaal.tools/currency/perfect_jeweller_s_orb/)); на зіпсований (Corrupted) предмет не діють ([2UpSkill, 1.0](https://2upskill.com/how-to-get-six-link-skills-with-jewellers-orbs-in-path-of-exile-2-version-1-0-2026-guide/)).
    - Чи можна прив'язати Feasting Blade до іншого Weapon Set галочками в панелі `G` і чи тримається це після зміни зони — не перевірено для 1.0.

## 2. Ascendancy: Master at Arms (Duelist)

### Перший тріал (Act 2 — Trial of the Sekhemas)
1. **Armour and Evasion** (малий вузол): `+15% increased Armour and Evasion Rating`.
2. **Formative Years → Blood of the Arena:**
   - **20% твоєї фізичної шкоди від ударів** автоматично спричиняє **Blood Loss** (навіть без кровотечі).
   - Поглинання Blood Loss або вбивство ворогів із Blood Loss **лікує (Life Leech)**.

### Другий тріал (Act 3 — Trial of Chaos)
3. **Passive Points** (малий вузол) → **Manifold Master:**
   - Додає **3-й Weapon Set**.
   - Перетворює **6 звичайних очок пасивок на Weapon Set очки** (до 24 з квестів). Weapon Set очко не дає нового очка: воно дозволяє одне звичайне очко поставити в різні вузли для кожного сету. Keystone і Jewel Socket так брати не можна ([poe2wiki](https://www.poe2wiki.net/wiki/Weapon_set)).
   - Дає **1 безкоштовну Weapon Mastery** на кожен із 3 сетів зброї.
   - Зменшує вимоги атрибутів для Martial Weapons на **20%**.
   - **Приклади Weapon Masteries:**
     - **Ruin**: удари наносять Splash-шкоду по площі + 1 Glory за вбивство.
     - **Conviction**: фінальний удар комбо б'є двічі + Lucky Physical Damage.
     - **Determination**: Vampirically Boosted раз на 6 с + Intimidate ворогів поруч при вбивстві.

### Defensive Styles і Traditions of Combat
Кожна гілка коштує 2 очки: малий вузол + вибір одного варіанта ([poe2db](https://poe2db.tw/us/Master_at_Arms), дерево 1.0 у PoB2).

- **Defensive Styles** (малий вузол: 15% increased Armour and Evasion):
  - **Abundance:** Life Leech переливається понад max Life; 80% less Leech на повному Life. Межа — близько 1,5 × max Life ([Definitiv](https://www.youtube.com/watch?v=ioi-Mf0GPaw), до релізу); у грі, 1.0: до ~5000 при 3355 max Life (зі слів гравця).
  - **Restraint:** 0,5% Life Loss від ударів за кожну одиницю Rage (до 50%) втрачається не одразу, а за 4 с; 30% less effects of Rage.
  - **Bait and Switch:** Deflect удару (−40% шкоди), якщо нещодавно не було Deflect; такий Deflect дає Frenzy Charge.
- **Traditions of Combat** (малий вузол: 15% increased Attack Damage):
  - **Vaal Artefacts:** 10% шанс Aggravate Bleeding, −30% вимог атрибутів Martial Weapons, Life Leech також від Fire.
    - Відмінність від **Beetlebite**: чоботи діють у момент, коли ворог входить у Presence (базово 4 м), тож за текстом мода не чіпають кровотечу, накладену пізніше впритул; Vaal перевіряє шанс на кожному ударі. Кожна кровотеча посилюється окремо й лишається посиленою до кінця. Aggravate = ціль завжди «рухається» (+100%), тож по ворогу, який справді рухається, додаткової шкоди немає ([poe2db](https://poe2db.tw/us/Aggravated_Bleeding), [wiki](https://www.poe2wiki.net/wiki/Bleeding)).
  - **Karui Artefacts:** +200 max Life; фіз. шкода = 15% Life Cost атаки; Mana Flask дає Guard.
  - **Maraketh Artefacts:** Wind Blades від Sand Disk, 15% increased Strength.
- **Із Sable Edge** ([poe.ninja](https://poe.ninja/poe2/builds/conquerorsofwraeclast?class=Master+at+Arms&skills=Perforate&items=Sable+Edge), 21.12.2026, 584 персонажі з Perforate): Defensive Styles 98%, Abundance 91%, Vaal 65%, Karui 34%; Giant's Blood 93%, два дворучні мечі 72%. Поза Blood Harvest Leech не лікує, тож перелив має йти саме під ним. Перелив із Sable Edge перевірено в грі, 1.0. Межа Overflow — 1,5 × максимум (`wiki search Overflow`, keyword).

## 3. Weakness (Слабкість від Skewer)
- **Skewer** створює підсвічену зону (**Weakness**) на смужці здоров'я ворога.
- Поки ворог стікає кров'ю, ця зона **росте**.
- Щойно ХП ворога доходить до цієї зони — він отримує значно більше шкоди. Тому проти боса Skewer вигідно вдарити першим.

## 4. Rage → Frenzy Charges
У Bleed-білда на Perforate два ресурси можуть живити один одного:
1. **Rage (Лють):** набирається ударами **Perforate** (через пасивки `Rage on Hit` + сапорт `Rage I/II`). Кожен стак Rage збільшує мілі-шкоду, а аура **Berserk** підсилює ефект Rage на **53%**.
2. **Frenzy Charges (Заряди люті):**
   - **На паках:** генеруються вбивствами **Rending Dash** та через **Pin** + ауру **Combat Frenzy**.
   - **На босах:** генеруються скілом **Blood Rage** (спалює весь Rage → дає 2–3 Frenzy з **Charge Profusion I**).
   - **Куди витрачаються:** **Bloodied Blade** (1 заряд для входу в Blood Stance) + **Echoing Strikes** (решта зарядів → створює до 5 копій-післяобразів, що повторюють удари).

## 5. Сапорти на силу Bleed: Deep Cuts I vs Swift Affliction II
Значення з [poe2db](https://poe2db.tw/us/Deep_Cuts_I) і [poe2db](https://poe2db.tw/us/Swift_Affliction_II) (1.0; бафф Swift Affliction II — [патчноут 1.0.0](https://pathofexile2.com/community/post/683)). Обидва з Uncut Support Gem 3 рівня.
- **Deep Cuts I** (STR): 75% more Magnitude of Bleeding, але 25% less Damage with Hits. Bleed рахується від шкоди удару, тож разом ×0,75 × 1,75 = **×1,31 до Bleed** і **×0,75 до ударів**.
- **Swift Affliction II** (DEX): 30% more Magnitude of Damaging Ailments (Bleed — damaging ailment), 30% more non-Ailment DoT, 10% less тривалості скіла і його ailments. Разом **×1,30 до Bleed**, удари без штрафу.
- Тобто Bleed майже однаковий, а Swift Affliction II не ріже удари (×1,33 відносно Deep Cuts I): від ударів залежать і Bleed, і 20% Blood Loss від **Blood of the Arena**. Ціна — Bleed і ефекти скіла тривають на 10% коротше.

## 6. Ancestrally Boosted
Сапорт **Ancestral Crescendo** робить кожен фінальний (3-й) удар **Perforate** *Ancestrally Boosted* — з'являються **два духи предків**, які дублюють цей удар. У зв'язці з **Conviction** (фінальний удар б'є двічі) та копіями від **Echoing Strikes** це перетворює третій удар Perforate на головний нюк по босах.
- **Boosted = Empowered:** будь-який Boost (Ancestrally, Vampirically, Holyflame, Lunaris, Runically) робить скіл **Empowered**, тож бонуси `Empowered Attacks …` діють на фінальний удар Perforate з Ancestral Crescendo і на удар з Vampiric Boost від **Determination** (ключове слово `Boosted`, GGG KeywordPopups 1.0.0 через `poe2brain`).

## 7. Sandblast: Glory і тривалість диска
Джерело: [poe2db](https://poe2db.tw/us/Sandblast) (1.0).
- **Glory:** потрібно 100; кожен удар атакою дає стільки, скільки Monster Power у цілі, з Unique (боси) удвічі менше.
- **Тривалість:** 10 с, +3 с на 20% якості; далі множаться `increased Skill Effect Duration` і `Prolonged Duration II` (35% more).
- **Подовження:** Sand Disks, створені, поки диск крутиться, додають 10% more тривалості за кожен 1 м свого радіуса, до 100% more. Їх пускають **Gladiator's Prowess** із Frenzy Charge (лише з двома мечами) і **Perforate** із Ready Stance у Sand Stance ([poe2db](https://poe2db.tw/us/Perforate)); у Blood Stance Perforate пускає Blood Nova.
- Диск б'є раз на 0,15 с.

## 8. Fully Broken Armour: що дає і чи допомагає Bleed
- **Ефект:** броня цілі = 0, і вона отримує на 25% більше фізичної шкоди **від ударів**; на монстрах тримається 15 с (keyword `ArmourBreak` 1.0.0 і `mechanics_facts` у `poe2brain`; [poe2db](https://poe2db.tw/us/Fully_Broken_Armour)).
- **На Bleed не діє:** сила Bleed береться зі шкоди удару до захисту цілі, а модифікатори лише для ударів, «such as Armour Break», на Bleed не впливають ([poe2db](https://poe2db.tw/us/Bleeding)).
- **Pile On** (30% increased effect): 25% → 32,5%, тобто удари по зламаній броні ×1,06 (так рахує PoB2, `CalcPerform.lua`).
- **Eroding Sands:** рівень 19 ламає 687 броні за удар диска, рівень 21 — 874 (дані PoB2). Звичайний монстр 80 рівня має базово ~4800 броні (`monsterArmourTable`), а диск б'є раз на 0,15 с. Скільки броні в конкретного боса — не перевірено.
- **Не перевірено для 1.0:** чи діє Pile On із Set 3 на удари з іншого Weapon Set; чи більше Blood Loss дають удари по зламаній броні.

## 9. Cyclone: Satiated, Parried, дальність і швидкість
- **Satiated** ([poe2db](https://poe2db.tw/us/Satiated)): до 10 зарядів по 8 с; кожен дає 2% шкоди як додаткову фізичну й 1% max Life. **Sanguine Rite** дає 1 заряд за секунду на Blood Ground, **Vampiric Embrace** — Onslaught на максимумі зарядів.
- **Bat Idol** у чоботях ([poe2db](https://poe2db.tw/us/Bat_Idol)) лишає Blood Ground під час руху, тож живить Satiated постійно.
- **Onslaught:** +20% Skill Speed і +10% Movement Speed (poe2brain, keyword `Onslaught`).
- **Parried** ([poe2db](https://poe2db.tw/us/Parried)): ціль отримує на 50% більше шкоди від атак, базово 2 с. `Parried Debuff Magnitude` підсилює ці 50%. Накладає [Engage](https://poe2db.tw/us/Engage) з [Greentusk](https://poe2db.tw/us/Greentusk) у лівій руці.
- **Engage → Gladiator's Prowess → Cyclone:** Engage мусить влучити: Parried і Frenzy Charge він дає лише «on Hit» ([poe2db](https://poe2db.tw/us/Engage)). З Greentusk у лівій руці перше ж влучання Engage 16+ рівня дає 3 заряди ([Definitiv, 27.12](https://mobalytics.gg/poe-2/builds/definitiv-master-at-arms-eviscerate)). Prowess витрачає 1 заряд і ставить в обидві стійки навіть без влучання; без заряду Blood Stance потребує вибуху крові, Sand Stance — Heavy Stun ([poe2db](https://poe2db.tw/us/Gladiators_Prowess)). Стійка триває, поки тримаєш кнопку ([poe2db](https://poe2db.tw/us/Ready_Stance)); хвилі й диски Cyclone — 6 с.
- **Дальність:** за словами Ronarray, метри до Melee Strike Range дають Cyclone більше площі, ніж increased Area of Effect ([відео, 1:02](https://youtu.be/vYW7vV-wVnc?t=62)).
- **Швидкість під час обертання:** [Cyclone](https://poe2db.tw/us/Cyclone) має −40% швидкості бігу; 20% якості зменшують штраф на 20%, [Mobility](https://poe2db.tw/us/Mobility) — ще на 25%.
- **Cyclone з Blood Magic і Berserk може вбити сам** (у журналі `has committed suicide`): Cyclone безперервно бере Life, і Attack Speed збільшує ціну (`poe2brain`, `wiki gem Cyclone`); Berserk забирає 0,1% max Life за секунду за кожну одиницю Rage, поки Rage не спадає (`wiki gem Berserk`). Перевірено в грі, 1.0 (відео): 44 Rage і 3355 Life — −148/с; коли Rage спадає, втрати немає. Guard цих втрат не зупиняє.
- **[Medved's Felling](https://poe2db.tw/us/Medveds_Felling)** дає 20% max Rage за влучання і 5% increased Attack Speed за кожні 5 Rage, якщо вистачає Life на плату: 1% max Life за кожні 5 Rage (на 44 Rage — 8%). Як часто Cyclone її стягує (раз на старт чи щосекунди), джерела не кажуть: не перевірено для 1.0. Attack Speed ще й піднімає власну ціну Cyclone ([poe2db](https://poe2db.tw/us/Cyclone)). PoB не враховує ні плату гема, ні його Attack Speed. Замір у грі, 1.0 (відео): Cyclone з цим гемом, Berserk, 44 Rage і 16% Leech на мечі по одному босу — чистий приріст ~210 Life/с, рівномірно.
- **Хвилі й диски:** у Blood-Enhanced Cyclone базово одна хвиля раз на 0,62 с, у Sand-Enhanced один диск раз на 0,33 с; [модифікатори Attack Speed прискорюють і їх](https://poe2db.tw/us/Cyclone). Хвиля на 27 рівні б'є в ~3,1 раза сильніше за удар самого Cyclone: якщо кожна влучає, вони дають трохи більше половини шкоди. Blood Ground під ногами теж робить Cyclone Blood-Enhanced. PoB хвиль у DPS не додає, тож повільний меч із більшою шкодою за удар виходить у нього гіршим, ніж є.
- **`Rageforged II` на Cyclone не працює:** разом із `Medved's Felling` не списує Rage і не дає 35% ([Ronarray, 22.12](https://www.youtube.com/watch?v=ngUU41iHWmc); перевірено ним знову [після 1.0.1](https://www.youtube.com/watch?v=D5r2CEqPzaQ)). `Momentum`: автор вважає неробочим, дехто з гравців пише, що бонусу просто не видно в підказці. Не перевірено для 1.0.
- **[Close Combat II](https://poe2db.tw/us/Close_Combat_II):** +30% шкоди до 1 м, з 3,5 м бонусу немає.
