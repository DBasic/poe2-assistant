---
title: "Як влаштовано проєкт"
tags: [poe2, meta]
patch: 1.0
updated: "2027-01-01"
---

# Як влаштовано проєкт

Технічна сторінка для агента й тих, хто змінює проєкт. Для гравця все в `README.md`.

## Файли

```
PoE2/
├─ AGENTS.md                        інструкція для AI-агентів (карта бази та правила відповідей)
├─ README.md                        для людини: можливості, перший запуск, профіль, проблеми
├─ docs/                            structure.md — цей файл; api.md — офіційне API Path of Exile для PoE 2; trade-filters.md — фільтри, бал і сортування Trade2; img/ — скриншоти для README.md
├─ .obsidian/app.json               ховає теки без нотаток із пошуку та графа Obsidian (snippets/ — зі списку файлів)
├─ setup.ps1                        готує проєкт на новому ПК: програми, poe2brain, pob4agents, user/, скіли; повторний запуск безпечний
├─ templates/                       user/ — порожні особисті файли для setup.ps1; build/ — приклад build.json і документа етапу
├─ .claude/settings.json, .codex/hooks.json, .agents/hooks.json   хуки: перевірка свіжості snapshot на старті й щоходу
├─ .agents/skills/advice/          скіл advice: картка порад після оновлення (Codex, Antigravity;
│  │                                для Claude — посилання .claude/skills → .agents/skills, створює setup.ps1, у .gitignore)
│  ├─ SKILL.md                      кроки скіла і що класти в кожну вкладку
│  ├─ advice_template.html          дизайн картки: render_advice.py бере з нього стилі, тіло — зразок
│  ├─ icons/                        ігрові іконки Атласу для вкладки Atlas ([icon:boss], [icon:nexus], [icon:waystone] тощо)
│  └─ scripts/                      скрипти скіла advice (відносні шляхи, не прив'язані до розташування теки)
│     ├─ advice_facts.py            усі факти для картки порад за один запуск (геми, слоти, пасивки, Атлас, стеш)
│     ├─ xp_pace.py                 на скільки очок пасивок наперед радити: XP рівня і темп персонажа з Client.txt
│     └─ render_advice.py           user/character/advice.json → advice.html (картка для html_render)
├─ .agents/skills/conquerors/      скіл conquerors: фортеця, розстановка військ, контри й облоги (1.0)
│  ├─ SKILL.md                      режими (Stronghold / Battle / Commanders / War), правила та пастки
│  ├─ conquerors_template.html      дизайн картки Conquerors: render_conquerors.py бере з нього стилі, тіло — зразок
│  ├─ data/, icons/, fixtures/      локальна база 77 загонів, будівель 3 фракцій, офіційні портрети, зразки інтерфейсу (data/ui/) та фікстури
│  └─ scripts/                      fetch_conquerors.py, identify_troops.py (--merge, --write), counter_pick.py, stronghold.py (ланцюжки й ціни будівель), render_conquerors.py
├─ .agents/skills/craft/           скіл craft: безпечний покроковий крафт, Well of Souls, анойнти, фінішери
│  ├─ SKILL.md                      пастки 1.0, режими, перевірка в poe2brain і гейт перед незворотним кліком
│  └─ scripts/craft_odds.py         шанси модів для однієї сфери: pob2 з вагами модів із бази poe2brain
├─ .agents/skills/market/          скіл market: пошук і оцінка апгрейдів на трейді
│  ├─ SKILL.md                      правила пошуку, порівняння й гейти перед відповіддю
│  ├─ comparison.md                 що писати в порівняння лота: головні числа, втрати, «Крім покупки», межі, приклад
│  ├─ market_template.html          дизайн картки маркету: render_market.py бере з нього стилі
│  ├─ fixtures/                     вигадані картки всіх видів для render_market.py --test
│  └─ scripts/                      скрипти скіла market (відносні шляхи, не прив'язані до розташування теки)
│     ├─ render_market.py           user/character/market.json → market.html (картка для html_render); --app → cards/app/<id>.json (картка для застосунку PoE2 Market); --test — перевірка
│     ├─ market_budget.py           ліквідний бюджет зі stash.json за живим курсом + валюти пошуку
│     ├─ sell_check.py              ціна швидкого продажу вставлених предметів; довгу перевірку пропонує браузеру з входом
│     ├─ sell_search.js             пошуки довгої перевірки у вкладці трейду з входом → sell-search.json (sell_check.py вписує в нього пошуки)
│     ├─ sell_search_test.js        вигаданий трейд для перевірки sell_search.js у node, його запускає sell_check.py --test
│     ├─ exchange_price.py          погодинні ціни Currency Exchange (руни, Alloy, валюта)
│     └─ my_lots.js                 власні лоти, старші за 2 дні, з трейду в браузері → my-lots.txt для sell_check.py
├─ .agents/skills/setup/SKILL.md   скіл setup: профіль, перший снепшот, білд, новий персонаж
├─ user/                            особисте: не в цьому репо (.gitignore), власна історія git лише на цьому ПК
│  ├─ config.json                   профіль poe.ninja, акаунт для трейду, тека гри, досвід гравця, активний і наступний білд (поля: `scripts/config.py`)
│  ├─ my-build.md                   сторінка білда для Obsidian: усі файли білдів, фільтри, Vendor Regex, дати оновлень
│  ├─ character/                    snapshot, stash, прогрес, чекліст кампанії, останні картки скілів
│  ├─ builds/<білд>/                build.json (етапи, головні скіли, правила; поля: `scripts/build_info.py`), гайд, етапи, planner/, filters/, peers/ (профілі гравців цього білда з poe.ninja, не в git)
│  └─ hideouts/                     власні експорти хайдауту
├─ mechanics/
│  ├─ core-concepts.md              базові механіки PoE 2 для новачка
│  ├─ bleed-and-master-at-arms.md   Bleed, Blood Loss, Rage → Frenzy, Manifold Master
│  ├─ ascension-trials.md           тріали Ascendancy: ключі за очки, ризик кімнат, афлікцій, модифікаторів, Boons
│  ├─ conquerors-league.md          ліга Conquerors: армія Varric'а, бої, фортеця, фракції
│  ├─ genesis-tree.md              Genesis Tree (Breach): Wombgifts, Hiveblood, вузли, очки
│  ├─ map-encounters.md            усі події на мапах: Breach, Abyss, Ritual, Expedition, Temple, Strongbox, Shrine тощо
│  ├─ delirium.md                  Delirium: хід події в мапі, смуга, осколки, боси, Grand Mirror
│  ├─ temple-of-atziri.md          Temple of Atziri: кристали, консоль Xipocado, Restricted Rooms і медальйони
│  ├─ runes-and-verisium.md         звідки руни (тири за рівнем локації), Verisium Remnants, Runeforging
│  ├─ runeshapes.md                 [auto] усі Runeshape Combinations за категоріями з орієнтовною ціною (build_runeshapes.py)
│  └─ atlas-and-maps.md             Атлас 1.0 (Generic + 6 піддерев), Waystones, Precursor Fortress, орієнтири T1–T15
├─ user/character/
│  ├─ snapshot.json                 [auto] живий персонаж із poe.ninja (update_snapshot.py)
│  ├─ stash.json                    кеш золота, валюти, рун, есенцій тощо зі скриншотів
│  ├─ army.json                     кеш активної армії й резерву Conquerors (identify_troops.py --write)
│  ├─ conquerors.json               остання картка бою / командирів / фортеці (скіл conquerors); cards/conquerors.html — рендер, не в git
│  ├─ advice.json                   остання картка порад (скіл advice); cards/advice.html — її рендер, не в git
│  ├─ cards/lots/                   тексти лотів від застосунку PoE2 Market для sell_check.py, не в git
│  ├─ market.json                   остання картка апгрейдів (скіл market); cards/market.html — її рендер, не в git
│  └─ progress.md                   цілі, нотатки й рішення (без живого стану)
├─ crafting/
│  ├─ crafting-guide.md             крафт 1.0: ресурси, якість, salvage, корапт, що берегти
│  ├─ valuable-bases.md             [ручний] дорогі бази (1.0): ціни, Exceptional, бази під Orb of Chance
│  ├─ anoints.md                    [ручний] анойнт амулета: правила, емоції, де робити
│  ├─ anoints-all.md                [auto] усі рецепти анойнтів (build_anoints.py)
│  ├─ modifiers.md                  індекс модифікаторів по слотах (з poe2db)
│  └─ modifiers/                    модифікатори по групах (fetch_modifiers.py): swords.md, maces.md, melee-other.md,
│                                   ranged.md, caster.md, offhand.md, body-armours.md, helmets.md, gloves.md,
│                                   boots.md, jewellery.md, jewels.md, flasks-and-charms.md
├─ guides/
│  ├─ acts-1-6-checklist.md         чекліст перманентних бонусів кампанії (новий персонаж)
│  ├─ atlas-fubgun.md               Атлас за Fubgun: порядок прогресії, крафт Waystones, вибори дерева, страти
│  ├─ farm-strategies.md            стратегії фарму (1.0): дохід, вузли Атласу по порядку, таблети, як бігати
│  ├─ tablet-combos.md              комбінації Precursor Tablets (1.0): валюта, XP, золото, боси, уніки, моди
│  ├─ ecosystem.md                  лут-фільтр, Vendor Regex, оверлеї, сайти
│  ├─ pc-settings.md                налаштування ПК, графіки, рендерера та ini-лайфхаки
│  └─ ui-and-hotkeys.md             інтерфейс, хоткеї вікон і NPC, пошук і афініті скрині, відеогайди
├─ hideouts/*.hideout               розстановки хайдауту Shoreline (Import у грі): Compact Shoreline + trees, no pebbles , Compact Shoreline 9168 (її основа),
│                                   Nearly Default Shoreline 7980
├─ patches/
│  └─ 1.0.md                        зміни 1.0 і хотфіксів, важливі для білда
├─ data/                            файли, які читають скрипти
│  ├─ passive-nodes.json            назви й тексти пасивок за кодами Mobalytics (extract_build.py)
│  └─ stash-icons/                  офіційні іконки валюти, рун, есенцій, чармів (identify_stash.py);
│                                   glyphs.json — шаблони цифр, fixtures/ — розмічені скріни для --test;
│                                   renames.json + local/ — нові назви та іконки, яких ще нема в static.json
├─ scripts/
│  ├─ config.py                     шляхи з user/config.json; теку гри знаходить через Steam, якщо не вказана
│  ├─ build_info.py                 активний білд із user/builds/<build>/build.json: етапи, планери, головні скіли
│  ├─ extract_build.py              raw/mobalytics/*.json → user/builds/<build>/*.md (аргумент — тека білда; без нього активний)
│  ├─ fetch_modifiers.py            poe2db.tw → crafting/modifiers.md + crafting/modifiers/*.md
│  ├─ build_anoints.py              база poe2brain → crafting/anoints-all.md
│  ├─ build_runeshapes.py           poe2db.tw + ціни Currency Exchange → mechanics/runeshapes.md
│  ├─ pob2.py                       єдине місце запуску pob2 (pob4agents): тека стану, обмеження навантаження, помилки
│  ├─ pob_calc.py                   розрахунки PoB із кешем (стартує у фоні після снепшота й стеша)
│  ├─ fetch_gems.py                 poe2db.tw → raw/gem-levels.json (сам оновлюється з advice_facts.py)
│  ├─ ninja_fetch.js                знімає персонажа з poe.ninja у браузері → ninja-*.json
│  ├─ mobalytics_fetch.js           знімає дані гайду зі сторінки Mobalytics → mobalytics-*.json
│  ├─ update_snapshot.py            ninja-*.json → user/character/snapshot.json
│  ├─ poe2_status.py                стан із Client.txt і свіжість snapshot (для хуків)
│  ├─ check_setup.py                що ще не заповнено чи не встановлено; --codex перевіряє дозволи, --enable-codex налаштовує їх за згодою
│  ├─ check_docs.py                 перевірка узгодженості документації (і на старті сесії)
│  ├─ link_game_files.py            фільтри й планери з теки білда → тека гри (symlink / копія)
│  ├─ passives.py                   взяті пасивки vs порядок гайду, наступні вузли
│  ├─ identify_stash.py             скриншот сташу → предмети, кількість, рівні → stash.json
│  └─ build_atlas_page.py           artifacts/atlas/index.src.html + іконки → index.html
├─ artifacts/atlas/                 веб-сторінка Атласу (claude-artifacts)
│  ├─ index.src.html                шаблон сторінки з плейсхолдерами іконок (редагувати тут)
│  ├─ index.html                    [auto, не в git] зібрана сторінка з вбудованими іконками
│  └─ icons/                        іконки Waystones і Tablets з poe2db (webp)
└─ raw/mobalytics/                  сирі JSON із Mobalytics (не редагувати руками)
   └─ <білд>.json                 сторінка білда (ім'я — `guide.raw` у build.json)
```

## Як оновити білд (коли автор публікує апдейт)
1. Відкрити сторінку білда на Mobalytics у вбудованому браузері й виконати там `scripts/mobalytics_fetch.js`: він завантажить дані сторінки.
2. Покласти файл у `raw/mobalytics/<guide.raw з build.json>`.
3. Запустити `py scripts/extract_build.py` — перегенерує гайд та етапи, записані в `guide` файлу `build.json`, і не чіпає ручні файли.
4. Порівняти старі й нові файли і вручну оновити ручні документи та чисті `.build` (позначені в `user/my-build.md`), таблиці «| Слот |» в обох документах етапів і дати. Переносити лише справді вдалі зміни, без помилок і залишків гайду; скриптом ручні файли не перезаписувати.
5. На сторінці білда натиснути **Download Build File**, розпакувати `.build` у `user/builds/<білд>/planner/` і запустити `py scripts/link_game_files.py`: він перенесе їх у планувальник гри. Експорт Mobalytics може втратити вузли Weapon Set 3 (так у файлах Cyclone від 28.12.2026: немає жодного `weapon_set: 3`): дерево Set 3 звіряти зі сторінкою, а не з `.build`.

**Підказки у власному планері** (`additional_text`): гра показує їх лише на ще не взятих вузлах, тому порад «зняти» на вузлах не писати. Вузол окремого сету починається з `SET 1.` або `SET 3.`: гра погано підсвічує сети. Не повторювати опис вузла чи гема і не називати речей конкретного персонажа, лише уніки, на яких тримається білд.

## Обслуговування
| Команда | Що робить |
|---|---|
| `py scripts/fetch_modifiers.py` | перебудовує `crafting/modifiers.md` і `crafting/modifiers/` з poe2db.tw |
| `py scripts/build_anoints.py` | перебудовує `crafting/anoints-all.md` з бази poe2brain |
| `py scripts/build_runeshapes.py` | перебудовує `mechanics/runeshapes.md`: комбінації з poe2db.tw, ціни з Currency Exchange за добу |
| `py scripts/fetch_gems.py` | перебудовує `raw/gem-levels.json`; `advice_facts.py` запускає його сам для нового скіла або після `last_patch` у `patches/1.0.md` |
| `py scripts/build_atlas_page.py` | `artifacts/atlas/index.src.html` → `index.html` (не в git). Правити лише `index.src.html`: іконки — плейсхолдери, білди Genesis Tree — масив `builds`, граф — `genesis.json`. Після збірки оновити опубліковану копію, якщо вона є в `user/my-build.md` |
| `py scripts/identify_stash.py --test` | перевіряє розпізнавання на `data/stash-icons/fixtures/` |
| `py .agents/skills/market/scripts/render_market.py --test [тека]` | перевіряє картку маркету на `fixtures/` і прикладі з `comparison.md`; з текою ще й записує туди картки, щоб подивитися |
| `py .agents/skills/market/scripts/sell_check.py --test` | перевіряє темп і результат `sell_check.py` без входу та через браузер (`sell_search.js`, потрібен node) на вигаданому сайті, без мережі |
| `py scripts/identify_stash.py --fetch` | завантажує іконки зі списку `data/stash-icons/static.json` |
| `py scripts/identify_stash.py --harvest-glyphs` | перебудовує шаблони цифр (`glyphs.json`) зі скриншотів у `fixtures/` |
| `py scripts/identify_stash.py --cut-icons "<ряд.png>" "A,B"` | річ перейменували або змінили їй іконку, а `static.json` ще старий: додати назву в `renames.json` і вирізати іконки зі скриншота одного ряду (зліва направо) |
| `py .agents/skills/market/scripts/sell_check.py --test-live` | один справжній пошук: показує, що сайт або `pob2` змінилися; `--test` цього не бачить |

## Як оновити poe2brain і pob4agents
poe2brain (`soft/poe2brain/`) дає базу гри й курси валют, pob4agents (`soft/pob4agents/`) — PoB без вікна, торгівлю й крафт. Версії закріплено в `setup.ps1`, самі вони не оновлюються. Перевіряти після кожного патчу гри, разом із хотфіксами для `patches/1.0.md`:

1. `py scripts/pob2.py update --check --cli` і `git -C soft/poe2brain fetch` показують, чи є нове.
2. Записати в `setup.ps1` нові `$BrainCommit`, `$Pob2Version` і SHA-256 трьох архівів зі сторінки випуску, запустити `setup.ps1`. Якщо в `soft/poe2brain` стоїть гілка, скрипт її не чіпає: `git -C soft/poe2brain merge --ff-only origin/main`, далі `uv sync` з `UV_NO_CACHE=1`.
3. Лише рушій PoB, без самої програми: `py scripts/pob2.py update`.
4. Перевірити: `poe2_status.py`, `passives.py`, `advice_facts.py`, `build_anoints.py`, `market_budget.py`, `exchange_price.py`, `sell_check.py --test` і `--test-live` завершуються без помилок; Life і Armour у `pob2 summary` збігаються з poe.ninja; перший рядок `craft_odds.py` (`x1.00` = шанси `pob2` уже правильні).
5. Погано → повернути попередні значення в `setup.ps1`.
