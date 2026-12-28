---
title: "Офіційне API Path of Exile — що доступно для PoE 2"
tags: [poe2, api, tools]
patch: 1.0
updated: "2026-12-26"
---

# Офіційне API Path of Exile — що доступно для PoE 2

Джерела: [Developer Docs](https://www.pathofexile.com/developer/docs) · [Reference](https://www.pathofexile.com/developer/docs/reference) · [Authorization](https://www.pathofexile.com/developer/docs/authorization) · [Changelog](https://www.pathofexile.com/developer/docs/changelog)

## Головне
- База: `https://api.pathofexile.com`, авторизація — OAuth 2.1.
- Доки прямо кажуть: *«There are currently limited APIs that return PoE2 game information.»*
- **Реєстрацію нових програм закрито** — розділ «Registering your Application»: *«We are currently unable to process new applications.»* Без зареєстрованої програми OAuth-токен не отримати. Перевірено 26.12.2026: досі закрито, дати відновлення немає.
- **Відповіді GGG про доступ:** 31.08.2026 — [писати на support@grindinggear.com](https://www.pathofexile.com/forum/view-thread/4000480) «за додатковою інформацією»; 27.09.2026 — [відповіли автору теми приватно](https://www.pathofexile.com/forum/view-thread/4008347), публічної відповіді немає, пізніші запитання (листопад) без відповіді.
- **Стеш PoE 2:** GGG не анонсувала. Автор PoeStash ([changelog 2.18.0, 06.12.2026](https://www.poestash.com/changelog)): *«GGG told me stash endpoints for PoE 2 aren't planned on their API for now»* — переказ, не публічна заява GGG.

## Ендпоінти і підтримка PoE 2

| Що | Ендпоінт | Scope | PoE 2 |
|---|---|---|---|
| Список персонажів | `GET /character/poe2` | `account:characters` | ✅ |
| Персонаж (екіп, пасивки, геми; інвентар — лише PoE 1) | `GET /character/poe2/<name>` | `account:characters` | ✅ (поля `skills`, `specialisations`, `quest_stats`) |
| Ліги акаунта | `GET /account/leagues/poe2` | `account:leagues` | ✅ (з 12.11.2026) |
| Профіль | `GET /profile` | `account:profile` | спільний для акаунта |
| Лут-фільтри (запис) | `POST /item-filter` (`realm=poe2`) | `account:item_filter` | ✅ |
| Ліги / ладер (топ-1000) | `GET /league/<league>/ladder?realm=poe2` | `service:leagues:ladder` | ✅, лише confidential-клієнти |
| Історія Currency Exchange | `GET https://web.poecdn.com/api/currency-exchange/poe2` | **без авторизації** | ✅ погодинні зведення, без поточної години |
| Замки ендгейму (хто володіє, сила, фракція) | `GET https://web.poecdn.com/api/endgame-castles/<league>` | **без авторизації** | ✅ лише PoE 2 (з 1.0) |
| Стеш, публічні стеші, гільдія, атлас, PvP | — | — | ❌ тільки PoE 1 |

## Перевірено без авторизації (12.12.2026)
- `api.pathofexile.com/character/poe2` → **401** (потрібен токен).
- `web.poecdn.com/api/currency-exchange/poe2` → **200** (працює).
- `web.poecdn.com/api/endgame-castles/Conquerors%20of%20Wraeclast` → **200** (26.12.2026).

## Типи клієнтів
- **Confidential** (сайт із HTTPS-доменом): усі гранти, `service:*` scopes, токен 28 днів, refresh 90 днів.
- **Public** (десктоп): лише Authorization Code + PKCE, redirect на `http://127.0.0.1:…`, без `service:*`, токен 10 год, refresh 7 днів, спільний rate limit.

## Правила (коротко)
- Неофіційні ендпоінти (`character-window/...`, cookie `POESESSID`) — заборонені. `POESESSID` нікому не давати: це доступ до акаунта.
- Чужий client_id (напр., від PoB2) використовувати не можна — одна програма = один продукт.
- Програми, що взаємодіють із грою чи її файлами, — суворо заборонені.

## Хронологія PoE 2 в API (changelog)
- 28.03.2025 — EA 0.1.1g: realm `poe2` для Character, PoE2-поля в Item/Character, GemTab/GemPage.
- 26.05.2026 — EA 0.5.0: ладер PoE 2 (топ-1000), Passive Tree URL v7.
- 21.07.2026 — 3.29.0: Currency Exchange став публічним.
- 12.11.2026 — 3.30.0: Account Leagues для PoE 2 задокументовано як увімкнений.
- 18.12.2026 — PoE2 1.0.0: публічний Endgame Castles, поля `forgemarked`, `squire`, пасивки з квестів у `passives.hashes`. Про стеш нічого.

## Context7
- Бібліотека `/websites/pathofexile_developer` (офіційні доки). Станом на 12.12.2026 останній запис changelog там — 3.29.3b (05.09.2026); 3.30.0 відсутній → відставання ~1 міс. Для свіжих змін перевіряти сайт напряму.

## Як ШІ-помічнику читати персонажа (без власного API)
1. **poe.ninja** — основний шлях проєкту: гравець входить акаунтом PoE і робить профіль публічним (кроки в `README.md`), місце в ладері не важливе.
2. **Path of Building 2** — імпортує персонажа через свою зареєстровану програму; помічник читає збережений `.xml` білда.
3. **`Ctrl+C` на предметі в грі** → вставити текст у чат.
4. **Скріншоти** дерева, гемів, екіпу.
