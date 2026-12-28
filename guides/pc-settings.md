---
title: "Налаштування ПК і графіки PoE 2"
tags: [poe2, tools, settings, performance]
patch: 1.0
updated: "2026-12-20"
---

# Налаштування ПК і графіки PoE 2

Зібрано 12–13.12.2026 з Reddit (r/PathOfExile2), форуму PoE, Steam і гайдів. Контрольованих бенчмарків немає — переважно досвід гравців. Хоткеї, інтерфейс і скриня — у [[ui-and-hotkeys|Інтерфейс, хоткеї та скриня]].

DLSS, G-Sync, Reflex і поради про панель та драйвер стосуються лише відеокарт NVIDIA. На AMD чи Intel узяти FSR / XeSS і відповідні опції свого драйвера.

## Renderer: Vulkan чи DX12

- **Старт — Vulkan.** На NVIDIA в DX12 відомі довгі фризи (NVIDIA підтвердила й обіцяла фікс); власники 9800X3D масово пишуть, що Vulkan плавніший. DLSS у Vulkan працює.
- **DX12** у деяких дає трохи більше FPS і чіткішу картинку, але частіше фризить.
- **Перевірка:** щільна мапа, **F1** (графік кадрів), 15–20 хв на кожному. Дивись на провали й фризи, не на середній FPS. Перші години після патча/драйвера — компіляція шейдерів, не суди одразу.
- Драйвер 610.88 нібито вже містить фікс фризів. Тест на Reddit: старий 556.12 швидше компілює шейдери — відкочуватись не варто.

## Графіка і звук

| Опція | Значення |
|---|---|
| Display Mode | Windowed Fullscreen (потрібен для оверлеїв на кшталт Exiled Exchange 2) |
| Engine Multithreading | On |
| Dynamic Culling | Off |
| Upscaling | DLSS Quality (є запас FPS → DLAA) |
| Dynamic Resolution | Off |
| Lighting | Shadows + Global Illumination |
| Фризи в густих пачках | Lighting → Shadows, Shadow Quality → Low |
| Синхронізація | G-Sync + V-Sync у панелі NVIDIA + ліміт FPS приблизно на 5–10% нижче частоти монітора (144 Гц → ~135) |
| Background FPS cap | 30 |
| NVIDIA Reflex | On; якщо фризи — Off |
| Звук | Channels → Low, Reverb → Off, Mute in Background → On (звук може спричиняти фризи в пачках) |

- Гра має стояти на NVMe SSD, не на HDD.
- Ліміт FPS трохи нижче рівня, який гра тримає у важкому бою, дає плавніше відчуття.

## Лайфхаки (Windows / NVIDIA / ini)

1. **Панель NVIDIA → Shader Cache Size → Unlimited** (або ≥100 ГБ).
2. Дивні фризи після патча → видалити `ShaderCacheD3D12` / `ShaderCacheVulkan` у `%APPDATA%\Path of Exile 2`. Перший запуск після чистки підвисатиме.
3. Профіль гри в панелі NVIDIA — `PathOfExile_KG.exe` (не x64); Power Management → Prefer Maximum Performance.
4. Скаче пінг у новій мапі → вийти на вибір персонажа й зайти знову.
5. Лише при високому пінгу: `networking_type=predictive` у `Documents\My Games\Path of Exile 2\poe2_production_Config.ini` (спершу копія файлу). Мінус — можливі розсинхронізації.
6. Там само в `poe2_production_Config.ini`: `reduce_user_interface_animations=true` — прибирає зайві анімації вікон.
7. Параметр запуску `--nologo` — без заставки. Інші параметри службові, не для FPS.

## Джерела

- [Reddit: NVIDIA reproduced the DX12 issue](https://www.reddit.com/r/PathOfExile2/comments/1us7zkd/)
- [Reddit: драйвери 556.12 vs 610.88](https://www.reddit.com/r/PathOfExile2/comments/1vc29f5/)
- [Reddit: фризи в пачках — тіні / звук](https://www.reddit.com/r/PathOfExile2/comments/1yi5ih5/)
- [Reddit: PC Optimization Guide](https://www.reddit.com/r/PathOfExile2/comments/1nf0y9u/)
- [Reddit: Essential PC Performance Guide](https://www.reddit.com/r/PathOfExile2/comments/1u3cjte/)
- [Reddit: 42 параметри запуску](https://www.reddit.com/r/PathOfExile2/comments/1y0mfri/)
- [PoE forum: CPU spikes only in DX12](https://www.pathofexile.com/forum/view-thread/3774475)
- [BoostMatch: Secret Settings](https://boostmatch.gg/blog/poe-2/articles/poe2-secret-settings-guide)
