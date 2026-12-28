---
title: "Інструменти, оверлеї та сайти для PoE 2 (1.0)"
tags: [poe2, tools, overlays, filter]
patch: 1.0
updated: "2026-12-28"
---

# Інструменти, оверлеї та сайти для PoE 2 (1.0)

## 1. Лут-фільтр і Vendor Regex
- **Універсальні фільтри:** [FilterBlade (NeverSink)](https://www.filterblade.xyz/?game=Poe2) або [офіційний ладдер фільтрів](https://pathofexile2.com/item-filter/ladder).
- **Фільтр автора свого білда:** посилання зазвичай є в гайді. Залогінься на FilterBlade через PoE-акаунт → Sync → вибери фільтр у налаштуваннях гри. Файл `.filter` можна покласти в `user/builds/<білд>/filters/`.
- **Vendor Regex** — рядок для пошуку в торговця, що підсвічує потрібний лут. Приклад для фізичного мілі-білда:
  ```
  "\d+% i.+mov|all melee|to attacks$|d physical dam|um life|spirit"
  ```
  *(Копіюй **разом із лапками**: без них гра ділить рядок по пробілах на окремі умови, і нічого не підсвічується. Якщо рядок обрізається — прибери `|spirit`.)*
  - Що підсвічує: Movement Speed на чоботах, `+all melee skills` на амулеті, плоский фізичний урон на кільцях/рукавицях, `% increased physical damage` на зброї, Maximum Life, Spirit.

## 2. Оверлеї для перевірки цін (обирай один)
> **Важливо:** у грі має бути виставлено **Windowed Fullscreen**. Ніколи не вводь логін/пароль PoE у сторонні оверлеї.

- **[Exiled Exchange 2](https://github.com/Kvan7/Exiled-Exchange-2/releases)** — найпопулярніший open-source price-checker (`Ctrl + D`). Качай **тільки** з офіційного GitHub (`Kvan7/Exiled-Exchange-2`).
- **[Sidekick](https://github.com/Sidekick-Poe/Sidekick/releases)** — легкий open-source аналог (`Ctrl + D`), плюс перевірка небезпечних модів на картах/вейстоунах.
- **[PoE Overlay II](https://www.overwolf.com/)** — візуальний комбайн через Overwolf (важчий, є реклама).

## 3. Сайти та бази знань
- **[Офіційний Trade PoE 2](https://www.pathofexile.com/trade2)** — пошук спорядження.
- **[poe.ninja (PoE 2)](https://poe.ninja/poe2/builds)** — економіка (курси валют/уніків) та мета ладдера.
- **[PoE2DB](https://poe2db.tw/)** — повна база гемів, модів, баз предметів, пасивок і босів.
- **[Path of Building 2 (PoB2)](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/releases)** — точний калькулятор DPS та дерева пасивок.
- **[Craft of Exile (PoE 2)](https://beta.craftofexile.com/?game=poe2)** — симулятор крафту.
- **[Maxroll PoE 2](https://maxroll.gg/poe2/build-guides)** / **[Mobalytics PoE 2](https://mobalytics.gg/poe-2/builds)** — гайди та білди.
