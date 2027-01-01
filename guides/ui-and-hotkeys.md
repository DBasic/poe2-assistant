---
title: "Інтерфейс, хоткеї та скриня PoE 2"
tags: [poe2, guides, ui, hotkeys]
patch: 1.0
updated: "2026-12-23"
---

# Інтерфейс, хоткеї та скриня PoE 2

Практична шпаргалка з керування вікнами, NPC, інвентарем і скринею. Налаштування графіки, рендерера та ПК — у [[pc-settings|Налаштування ПК і графіки]].

## Інтерфейс і геймплей

- **Окрема клавіша «Move Only»** — щоб клік по мобу під курсором не запускав атаку замість руху.
- **Shift + атака** — бити з місця (зручно для мілі-скілів).
- **Always Highlight: On**; **Alt** — тимчасово, **Z** — перемкнути постійний показ підписів луту (якщо лут раптом «зник» із землі — ти натиснув `Z`).
- **Курсор → High Contrast** (і збільшений розмір) — не губиться в густих пачках.
- **Show Life & Mana Levels** + **Show Mini Life Bar above you / Enemies only** — постійні цифри на сферах і смужка HP над головою.
- **Currency Quick UI: On** — дозволяє кидати валюту прямо на сундуки (Strongboxes) та Есенції без відкриття інвентаря.
- **Always Show Sockets: On** і **Show Full Descriptions: On** — одразу видно сокети й повний опис модів.
- **Screen Shake: Off** — менше візуального шуму в бою.
- **Прозорість карти (*Interface → Map*):** *Landscape Transparency* до середини, *Map Transparency* вище — контури проходів чіткі й не заважають у бою під `Tab`.
- **Лут-фільтр:** *Options → Game* (деталі — [[ecosystem|Тулзи, оверлеї та сайти]]).

## Клавіші та шорткати

### Вікна й NPC

| Дія | Як |
|---|---|
| Головна функція NPC (ідентифікація в Hooded One, обмін в Ange) | `Ctrl + ЛКМ` по NPC |
| Друга функція NPC (продаж за золото в Ange) | `Alt + ЛКМ` по NPC |
| Третя функція NPC (Merchant's Tab в Ange) | `Ctrl + Alt + ЛКМ` по NPC |
| Закрити відкриті вікна | `Esc` або повторна клавіша вікна (`Space` зайнятий під Dodge Roll) |
| Зняти непотрібний баф / шрайн | `ПКМ` по іконці бафа зверху екрана |
| Відкрити Gemcutting | Окремого хоткея немає — `ПКМ` по будь-якому Uncut Gem у скрині чи інвентарі |

- **Зручні перебінди (*Options → Input*):** Інвентар `I` → `C` або `B` (ближче до лівої руки), Маркет → `` ` `` (тильда).

### NPC у хайдауті: хто що робить

Джерела: [гайд NPC 1.0](https://ninthskygames.com/en/poe2/guides/poe2-npc-guide), wiki ([Vendor](https://www.poe2wiki.net/wiki/Vendor), [Farrow](https://www.poe2wiki.net/wiki/Farrow)).

| NPC | Послуги |
|---|---|
| **Ange** | Currency Exchange, гемблінг (до ilvl 82), власний магазин, вибір хайдауту |
| **Doryani** | Waystones, біжутерія, Disenchant (wiki згадує лише Waystones) |
| **Varric** | Армія ліги, бої, фортеця ([[conquerors-league|ліга Conquerors]]) |
| **Farrow** | Випадкові руни за Verisium |
| **Alva** | Гемблінг, вибір хайдауту; Currency Exchange — за гайдом 1.0 (wiki: з 0.3.0 обмін лише в Ange) |
| **Sebastian Carroway** | Торговець магічною зброєю й біжутерією, Disenchant |
| **Oswald** | Торговець зброєю й бронею (у вендорів хайдауту речі рівня 65) |
| **Hilda** | Гемблінг, Currency Exchange, квести Атласу |
| **Jado** | Квести Атласу (Anomaly) |

### Інвентар, скриня, карта й чат

| Дія | Як |
|---|---|
| Інвентар ↔ скриня / торговець | `Ctrl + ЛКМ` |
| Усі стаки валюти одного типу | `Ctrl + ПКМ` |
| У поточну вкладку (ігнорувати афініті) / купити повний стак у торговця | `Ctrl + Shift + ЛКМ` |
| Розділити стак (або розкладати по 1 шт. зі стаком на курсорі) | `Shift + ЛКМ` |
| Гортати вкладки скрині без кліків | `Ctrl + колесо миші` (навівши на вкладки) |
| Порівняти з вдягнутим | тримати `Alt` |
| Нова копія локації | `Ctrl + ЛКМ` по переходу / вейпоінту |
| Менеджер копій | `Ctrl + ЛКМ` по вейпоінту на карті світу |
| Предмет у чат | `Ctrl + Alt + ЛКМ` |
| Торговий / глобальний чат | `$` / `#` перед повідомленням |
| Команди чату | `/help` |

- Порожня копія локації зникає через 8–15 хв разом із порталами.
- Скриня спільна для всіх персонажів ліги.
- *Не перевірено:* `Alt + Shift + ЛКМ` — пошук схожого предмета на трейді.

## Пошук у скрині

Поле пошуку підтримує фільтри й регулярні вирази:
- За рідкістю: `Normal`, `Magic`, `Rare`
- За типом: `Sword`, `Flask`, `Body Armour`
- За рівнем / тиром: `Level: 14` (для Uncut Gems), `Tier: 15` (для Waystones), `Item Level 60`
- Regex (у лапках, як у Vendor Regex у [[ecosystem]]).

## Афініті скрині

`Ctrl + ЛКМ` кладе предмет у таб з його афініті (`ПКМ` по назві табу → Affinities); **`Ctrl + Shift + ЛКМ`** — ігнорує афініті й кладе у відкритий таб. Одну афініті може мати лише один таб. У 1.0 афініті не змінювали.

| Афініті | Що туди йде |
|---|---|
| Currency | Стакова валюта без власної афініті (орби, шарди). Forgemark-матеріали — клас Stackable Currency, тож теж сюди (*не перевірено в грі*) |
| Essence | Есенції |
| Gem | Скіл-, саппорт- і spirit-геми, **uncut-геми** (перевірено в грі) |
| Augment | Руни (звичайні й Kalguuran), soul core, ідоли |
| Abyss | Abyss-предмети (Gnawed-кістки) |
| Fragments | Фрагменти (ключі до босів), Tablets, Trial Keys; у саму Fragment Stash Tab також Breach Splinters і Simulacrums ([0.5.0](https://www.poe2wiki.net/wiki/Version_0.5.0)). `Twilight Reliquary Key` у Fragment Stash Tab не кладеться (перевірено в грі, 01.01.2027) |
| Flask | Фласки й чарми |
| Map | Waystones |
| Delirium | Liquid Emotions, Simulacrum (+ Splinters) |
| Ritual | Omens (крім Expedition) |
| Breach | Каталізатори, Breach Splinters, Breachstones |
| Expedition | Runeforging-валюта, Logbooks, Expedition-омени |
| Unique | Унікальні предмети |

## Відеогайди (під 1.0)

- [Fubgun — Best Settings Guide for Path of Exile 2 (1.0)](https://www.youtube.com/watch?v=nqzLdyqsi5g) — 22 хв (`05:08` HUD/UI, `09:47` карта, `13:52` хоткеї, `19:52` NPC, `20:41` афініті)
- [Nova Gaming — Path of Exile 2 BEST Settings Guide (1.0)](https://www.youtube.com/watch?v=7stsA-bUJo0) — 9 хв, стислий прохід по всіх меню
- [Palsteron — 100 PoE 2 Tips and Tricks (1.0)](https://www.youtube.com/watch?v=v_U4k9koKrc) — 37 хв, від базових до просунутих порад

## Джерела

- [poe2wiki: Stash — Affinities](https://www.poe2wiki.net/wiki/Stash); [poe2db: Crimson Iron](https://poe2db.tw/us/Crimson_Iron) (клас Stackable Currency)
- [poedb: Helpful Tips](https://poedb.tw/us/HelpfulTips)
- [Mobalytics: User Interface](https://mobalytics.gg/poe-2/guides/user-interface)
