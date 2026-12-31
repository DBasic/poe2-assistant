---
name: conquerors
description: "Use when the user asks about Conquerors of Wraeclast league mechanics — factions (Ezomyte, Maraketh, Karui), Stronghold / Bastion / River Keep buildings and Supplies spending, troops, counters, castle sieges, battle deployment (розстановка військ), reserve, or Atlas Commanders — or sends a screenshot of a Stronghold, mission prep, army panel, or battle deployment screen. Do not use for item crafting with Forgemarks/Bloodvials (use craft) or trade pricing (use market)."
---

# conquerors

Practical, data-backed advisor for **PoE 2 (1.0) Conquerors of Wraeclast**: Stronghold building order, troop portrait & count recognition, counter-picking, battle deployment, and faction castle war.

## Gotchas

- ⛔ **Hard rule (no reading portraits by eye):** Army, Reserve, Mission, and Battlefield screens show small dark portraits without text labels. Always run `scripts/identify_troops.py` on every troop screenshot before naming units or advising swaps.
- ⛔ **Hard rule (Supplies are irreversible and shared):** Never recommend spending Supplies on Tier II–III buildings or Cathedral without checking the user's current Supplies balance and goal (storyline 3 castles + vampire boss vs active siege farming) — Supplies are also required to launch war maps and sieges.
- ⛔ **Hard rule (Stronghold tab updates only from a Bastion screenshot):** Update the `stronghold` («Фортеця») tab in `user/character/conquerors.json` **only when the user sends a screenshot of their Stronghold/Bastion upgrades**. When updating `battle` or `commanders` without a Bastion screenshot, leave the existing `stronghold` block (including its `supplies` and `updated_at`) untouched so the header always shows the last known Supplies balance.
- ⛔ **Hard rule (cache integrity):** The script checks itself: every card must clearly match one official portrait and every army must add up to the Power printed above it. It prints `Verified` or `PROBLEM` / `UNKNOWN` and then refuses `--write`. Never pass `--force` and never name such a card by guess.
- **Adjacency & aura geometry:** `Adjacent` buffs/heals work orthogonally only (**no diagonals**). `Aligned` (`Inspired` / `Siphoned`) applies along the **same column/lane only** (directly in front/behind in the same sector `1..4`, **NOT** across the row — confirmed in-game where `Ancestral Hornbearer` in Row II sector 2 buffed only Row I sector 2 and not Row II sector 1); `in front` (`Invigorated` / `Intangible`) applies to the ally directly ahead.
- **Exact status multipliers (1.0):** `Invigorated` = ×2 damage, `Inspired` = ×1.5 damage, `Endurance` = ×1.5 Life, `Siphoned` = ×0.5 Life, elemental vulnerability/resistance = ×2 / ×0.5.
- **Losses & big stacks:** surviving troops always return after battle (only dead troops disappear on victory); defeat refunds all troops, Supplies, and gold, so stronger stacks finish faster with fewer losses on fixed-Power missions.
- **Player spawn & card stack splitting:** the player **always spawns in the center** (never advise starting on a flank — advise which enemy backline to rush from the center). **Before entering the battle** (in the Army/Reserve panel), you can split/merge and adjust unit counts in cards — including putting the same troop type into multiple active slots (e.g. splitting one huge stack of Gargoyle Demons across 2–4 front-row cards). **Stacking limit:** stacks with a rank/tier chevron badge in the top-left corner cannot be merged with unbadged (or different-tier) stacks of the same troop type — only stacks of the same tier can be merged/split together. **On the Battlefield screen**, card stack counts are fixed; refer to duplicate cards by their printed number solely to map them into sectors `1→4` (top-left to bottom-right).
- **Siege battles (Catapult) consume Row II slot(s):** whenever a mission requires a **Siege Weapon** (`Required: Siege Weapon` on Mission popup, or `[!] Siege Weapon: PRESENT` from `identify_troops.py --mode battlefield`), each Siege Weapon occupies **1 fixed Row II slot** opposite the gate (typically **`II-2` or `II-3`** depending on the map layout — the exact slot is not shown on the Mission popup and only appears on the Battlefield screen; when planning from a Mission popup, default to `II-2` or `II-3` and note that Row II cards shift if the gate is in the other center lane). On a standard 2×4 field (8 slots), 1 Catapult leaves **7 troop slots (4 Row I + 3 Row II)** — never assume 8 deployed troops; explicitly state which Row II card(s) stay benched. All 8 enemy squads (both Row I and Row II) fight on the open battlefield in front of the gate, and the Catapult breaks the gate after the battlefield army is cleared (whether enemies can damage/destroy the Catapult if Row I collapses is unverified — don't waste the strongest tank+buffer combo solely to babysit it when Row I already holds). *(Whether late-endgame/Sanguar castles ever have >8 field slots or >1 siege weapon is unverified — check the actual field boxes on Battlefield screenshots.)*
- **Battlefield arrows:** `v`/`vv` = 1 or 2 negative matchups/penalties (e.g. Ranged into enemy Shields); `^`/`^^` = active buffs (e.g. `Inspired`).
- **Scrollable Reserve overlap:** when merging multiple scrolled Reserve screenshots, require ≥1 overlapping row so deduplication matches cleanly.
- **Faction & Rarity bonus:** league-wide choice. Completing the 3 storyline castles + vampire boss unlocks permanent passive `+1% Map Item Rarity` per castle held by the faction globally (persists even if you stop playing the mechanic). Not verified for 1.0, have the user read the in-game text first: a castle held personally adds `+25%` while held; *Betray Faction* keeps troops but wipes all Stronghold buildings.
- **Commander's Army = Power pool only (no positioning/synergy):** Commander map losses scale with map difficulty (Waystone tier + Waystone Drop Chance % + 1 tablet; ~2.2–2.7k Power per T15 + tablet) and deduct roughly evenly across all 8 slots regardless of troop type, row placement, or synergies (officially unverified by GGG; confirmed by community reports and 5-map in-game tracking). Optimize **total Power** and **replacement cost**: feed Reserve trash and abundant Stronghold stacks first, and keep non-Stronghold or slow/expensive units (e.g. `Gargoyle Demon`, `Seraph of Blind Devotion`) for `Your Army`.
- **Boundary with `craft` / `market`:** Forgemarks and Bloodvials used on gear belong to `craft`; selling or price-checking them belongs to `market`.

## Modes

| Mode | When | Steps |
|---|---|---|
| **Stronghold / Buildings** | Screenshot of Bastion/Stronghold or question on what to build/upgrade with Supplies | 1 → 3 (`--stronghold`) → 4 |
| **Battle / Deployment** | Screenshot of Mission prep, Army/Reserve, or Battlefield deployment, or asking how to place/recruit troops | 1 → 2 (`identify_troops.py`) → 3 (`counter_pick.py`, plus `--commander` if Commander's Army is visible) → 4 |
| **Commander's Army** | Question on Commander's Army (`Althea` / `Vandros` / `Castrian`) or Army/Reserve screenshot showing a Commander panel | 1 → 2 (`identify_troops.py`) → 3 (`--commander`) → 4 |
| **Faction / War / Commanders** | Faction choice, castle war Rarity bonus, switching faction, or Atlas Commander mechanics | 1 → 4 |

## Process

1. **Read project context first:**
   - Read `mechanics/conquerors-league.md`, `user/character/army.json` (check `updated_at`, if present), and `user/character/progress.md`.
   - Ensure `data/troops.json`, `data/buildings.json`, `data/digits.json`, and `icons/` exist; if missing, run `py .agents/skills/conquerors/scripts/fetch_conquerors.py`.
   - **Done when:** local data files exist, current goal/Supplies are known, and `user/character/army.json` freshness is checked.

2. **Recognize troops on screenshots & update cache:**
   - Mission popup (auto-locates floating 2×4 Enemy grid): `py .agents/skills/conquerors/scripts/identify_troops.py "<mission.png>" --mode mission`
   - Battlefield deployment bar (bottom-left 2×4 Your Army): `py .agents/skills/conquerors/scripts/identify_troops.py "<bf.png>" --mode battlefield`
   - Your Army + scrolled Reserve (deduplicates overlapping rows and writes `user/character/army.json`): `py .agents/skills/conquerors/scripts/identify_troops.py --merge "<army1.png>" "<army2.png>" --write`
   - `PROBLEM: Reserve goes on ...` → ask the user for one more screenshot scrolled that way, then `--merge` all of them.
   - Other `PROBLEM` / `UNKNOWN` → first a cursor or tooltip over the card, or a screenshot below 1080p: ask for a clean one. A troop added by a patch → rerun `fetch_conquerors.py`. Otherwise add the screenshot to `fixtures/` (`<name>.png` + `<name>.json`), find the general cause, and keep `--test` at exit 0. Never add an icon cut from a screenshot or a threshold for one troop.
   - **Supplies caching:** whenever any screenshot (Stronghold/Bastion, War Map, or Mission) shows the user's current **Supplies** balance, save `"supplies": <int>` and `"supplies_updated_at": "<ISO>"` (plus `"faction"` if shown) into `user/character/army.json` (`identify_troops.py --write` preserves these fields automatically).
   - **Built buildings:** a Stronghold screenshot or a purchase the user reports → save `"built": ["<building>", ...]` in `user/character/army.json` (top level of each chain is enough). `counter_pick.py` then counts only what is left to pay. Take every chain and total from its output, never add costs by hand.
   - **Recruit rate** (single source, [topmeta](https://topmeta.gg/en/poe2/factions/)): Cathedral 5 Seraphs per hour, Tavern I 10 Cleavers per hour; other buildings are listed there.
   - **Done when:** all enemy/army/reserve slots are recognized with verified counts (and `user/character/army.json` is written cleanly if Army/Reserve screenshots were provided, with `supplies` cached whenever visible).

3. **Compute exact costs, unlocks, and counters:**
   - Stronghold: `py .agents/skills/conquerors/scripts/counter_pick.py --stronghold <ezomyte|maraketh|karui> [--supplies N]`
   - Battle counter-pick: `py .agents/skills/conquerors/scripts/counter_pick.py --enemy "<E1,E2,...>" --from-cache [--faction ezomyte] [--supplies N]` (use `--have "..."` only if `user/character/army.json` does not exist yet).
   - Commander's Army audit (whenever Commander's Army is shown on screenshots or asked about): `py .agents/skills/conquerors/scripts/counter_pick.py --commander`
   - Single troop lookup: `py .agents/skills/conquerors/scripts/counter_pick.py --troop "<name>"`
   - **Done when:** `counter_pick.py` output is read for the exact enemy composition or stronghold faction and Supplies budget.

4. **Render HTML card (`user/character/conquerors.json` → `user/character/cards/conquerors.html`) & reply concisely in Ukrainian:**
   - For **Battle / Deployment**, **Commander's Army**, and **Stronghold** modes, output a compact tabbed HTML card (never duplicate the full 2×4 grid or commander rosters as long markdown tables in chat). For pure lore/faction Q&A without grids or build plans, plain concise Ukrainian text is fine.
   - Write `user/character/conquerors.json` per the schema in `scripts/render_conquerors.py` docstring:
     - **Tab `battle` («Бій / Моя армія»):** `2×4` grid across sectors `1→4` (enemy Row II/I facing your Row I/II), exact printed counts & stack Power, Catapult (`"siege": true` in Row II + `benched` naming the 1 Row II card left out during siege), `"focus": 1..N` on priority enemy cards the player should kill first (renders crosshair target badge + border highlight), aura/matchup badges (`↑ Inspired ×1.5`, `▲ Invigorated ×2`, `✚ Endurance ×1.5`, `✚ Heal сусіди`, `🛡 -75% Ranged`), **1-line `why` per sector (`sector_why`)**, optional `swaps` from Reserve (each with 1-line `why`), and `player_plan` from center spawn (with 1-line `why`).
     - **Tab `commanders` («Командири»):** target 2×4 commander armies (`Althea` / `Vandros` / `Castrian`) with Power and status. Put every slot change directly on the 2×4 `slots` (`delta`: `"+351"` or `"Заміна"`, `delta_kind`: `"up"|"swap"`, `source`: `"← Your Army"` / `"← Резерв R4-2"`, `replaces`: `"було 34"` / `"замість Quadrilla ×3"`) so the user can scan slot-by-slot without reading prose; never cram multiple troop top-ups into one text action. Reserve `actions` only for 1–2 standalone notes if needed. Optimize total Power and replacement cost, not synergy/row placement.
     - **Tab `stronghold` («Фортеця»):** dedicated tab for Bastion / Stronghold buildings & Supplies — faction, Supplies balance, `updated_at`, and prioritized `steps` (`do` / `wait` / `no`, Supplies cost, unlocked `troop_id`, 1-line `why`). **Update this tab ONLY when the user sends a screenshot of their Bastion/Stronghold upgrades**; on other turns keep the previous `stronghold` block unchanged (or omit it if no Bastion screenshot was ever provided).
   - Run `py .agents/skills/conquerors/scripts/render_conquerors.py`; exit 1 → fix every listed error and rerun.
   - Show the card with T3 Code MCP tools: `html_preview` of line 2 (`conquerors_measure.html`) for `contentHeight` (= tallest tab), `html_preview` of line 1 (`user/character/cards/conquerors.html`) to inspect the rendered card, then `html_render` of line 1 with that `height` and title `Conquerors · <short context>`.
   - In chat, reply briefly in Ukrainian with only what the card lacks (questions, choices, or a 1–2 line summary).
   - **Done when:** `render_conquerors.py` exited 0, every recommendation traces directly to script output and respects all `⛔ Hard rule` gates, and `html_render` displayed `user/character/cards/conquerors.html`.
