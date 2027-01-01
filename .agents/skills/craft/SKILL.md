---
name: craft
description: "Use when the user asks how to craft, finish, or improve an item (покрафтити, докрафтити, що зробити з базою/річчю), asks whether to spend orbs, omens, abyssal bones, essences, alloys, forgemarks, bloodvials, runes, sockets, quality, Vaal Orb, or anoints on a pasted item or equipped slot, or pastes crafting choices (Well of Souls / Desecration reveals)."
---

# craft

Safe, step-by-step crafting advice for PoE 2 (1.0). Never give an unverified irreversible click or a blind orb chain.

## Gotchas

- **Quality scales with `ilvl`, NOT rarity** — Whetstone / Scrap / Etcher / Bauble give less quality at higher `ilvl` (`crafting/crafting-guide.md` §5: ilvl 34 ≈ 7, endgame ≈ 10–20; only Gemcutter's Prism is fixed +5%). Never advise applying them "while Normal/Magic" or assume 4–5 = 20%.
- **Anoint → Vaal Orb, never reverse**: `Corrupted` permanently blocks anointing and further crafting.
- **Vaal Orb on a skill or spirit gem** (optional way to +1 level, up to 21): read `crafting/crafting-guide.md` §7 «Vaal Orb на гем» first. 20% quality and sockets go in before the Vaal; the ±1 level is permanent and stacks with later Uncut gems, which still work on a Corrupted gem. So corrupt a spare copy cut from a cheap Uncut gem and spend the Uncut L20 only after a +1.
- **Mod group blocking:** an Essence fails if the item already has a mod from that group; a Resistance Flux fails if the target resistance is already on the item.
- **Runes & Soul Cores:** overwriting a socketed rune or Salvaging the item destroys the rune permanently; some Soul Cores have a limit of 1 per character (e.g. `Soul Core of Opiloti`), while others do not (`Soul Core of Tacati`).
- **`stash.json` is a cache** (check `updated_at`) — never guess live currency/omen/bone prices from memory; check via `poe2 econ price` or Currency Exchange API.
- **Failed desecration ≠ Omen of Light by default:** first compare the cheaper repeats in `crafting/crafting-guide.md` §3.9 at live prices: Sanguine Iron on the failed mod (needs a free slot on that side), the Alloy / Perfect Essence cycle, the Essence of the Abyss cycle. Count free slots, fractured and crafted mods first: each repeat has conditions that otherwise cost a good mod.
- **Boundary with `market`:** searching/ranking trade listings or building an HTML upgrade card belongs to `market`. `craft` owns crafting plans, Well of Souls reveals, anoints, finishers, and exact clicks (use `pob2 trade search` / `poe2 econ price` only to benchmark finished-item cost, without generating a market card unless the user asked for an upgrade search).

## Modes

| Mode | When | Steps |
|---|---|---|
| **Craft / Finish base** | Pasted item or equipped slot to craft/improve with orbs, omens, bones, essences, alloys, forgemarks | 1 → 2 → 3 → 4 |
| **Reveal choice** | User pasted 3 Well of Souls / Desecration reveal choices | 1 → 2 (PoB/ceiling compare of the 3 options; skip market buy check) → 4 (pick 1; skip map test) |
| **Anoint** | Amulet anoint choice or emotion cost | 1 (incl. `crafting/anoints.md`, `crafting/anoints-all.md`) → 2 (`poe2 econ price` + PoB) → 3 → 4 (skip map test) |
| **Finishers** | Sockets, runes/Soul Cores, quality, or Vaal Orb on a settled item | 1 → 2 (Salvage/cost check) → 3 → 4 (skip map test if already equipped & tested) |

## Process

1. **Read project context first:**
   - `user/character/snapshot.json` (equipped slot, stats, resists, attributes), `user/character/stash.json` (available orbs, omens, bones, essences, runes, gold + `updated_at`), and `user/character/progress.md` («Рішення»).
   - `crafting/crafting-guide.md` (§3 currency rules, §5 quality, §6 salvage, §9 craft order and recipes, §11 player tricks) and `crafting/modifiers.md` → the matching slot file (`swords.md`, `gloves.md`, `jewellery.md`, `body-armours.md`, etc.).
   - The active build's docs in `user/builds/<build>/` (list: `user/my-build.md`): its crafting plan, if there is one, and the current stage doc (`doc` in `build.json`), to see how long the item stays; the next build's docs when crafting for it. In **Anoint** mode, also read `crafting/anoints.md` and `crafting/anoints-all.md`.
   - **Done when:** current slot, stash inventory (`updated_at`), mod pool file, active build decisions, and item lifespan are all read.

2. **Check ceiling, PoB gain & economics before spending:**
   - Compute the best realistic finished item (`poe2 wiki base "<base>" --ilvl N` + open prefix/suffix slots) at `Next stage` numbers (no `Next stage` line = `-60%` already applies) against what is equipped. Estimate DPS/EHP gain with `scripts/pob_calc.py` or `pob2 what-if equip` (strip what the build does not scale before ranking damage: session-start `Build` line; check STR/DEX/INT and `Support req`). No clear win → don't craft.
   - Never guess odds (`pob2` = `py scripts/pob2.py`):
     - Chances of one orb: `py .agents/skills/craft/scripts/craft_odds.py --base "<base>" --ilvl N [--lever "<orb>"] [--omen "<omen>"] [--file <item.txt>] [--find "<text>"]`; compare omens by running it with and without each. What an orb is worth = these chances × the PoB gain of the mods (`pob_calc.py`) against its price.
     - `pob2 craft next-v2 --file <item.txt> --want "<mod>" --buy-price <ex> --json` (next step, continue or buy), `pob2 craft plan-v2` / `sweetspot` (route for a base), `pob2 craft omens` (omens with prices).
     - ⛔ pob2 lacks some mods and keeps old weights, so its own chances and route costs are too good on most bases. The first line of `craft_odds.py` prints the factor for that base (`its chances x0.63`): multiply every `pob2 craft` chance by it, use the route to compare steps, never as an exact price. All weights are community estimates: say «приблизно».
   - ⛔ **Hard rule (craft vs buy):** in **Craft / Finish base** mode, never recommend spending crafting currency without comparing live resource cost (`poe2 econ price`, `pob2 craft`) against buying a finished comparable item (`pob2 trade search`). If buying finished is cheaper or safer, state that first.
   - State what returns on replacement (`crafting/crafting-guide.md` §6: Salvage returns quality currency; runes do not return; 1 Artificer's Shard per socket). Item replaced soon → spend only cheap or returning resources; keep the rest for its successor.
   - A resource missing from `stash.json` can still drop or be bought: name its source/price (`poe2 econ price`) and compute with and without it.
   - **Done when:** finished ceiling, PoB/stat delta, hit odds / EV (`craft_odds.py`, `pob2 craft` for **Craft / Finish base**), Salvage return, and craft cost vs finished market price are computed.

3. **Verify exact in-game mechanics (`poe2brain`):**
   - Check what each named orb/essence/bone/alloy does on the item's rarity (`crafting/crafting-guide.md` §3).
   - ⛔ **Hard rule (irreversible steps):** before recommending **any** irreversible step (omens, abyssal bones, essences, alloys, forgemarks/bloodvials, Vaal/corrupt, anoint, rune overwrite), verify the exact item text and activation/timing rules via `poe2 wiki search "<item>" --json` — **never rely on a doc summary alone**.
   - **STOP on unverified 1.0 mechanics:** if `poe2brain` does not confirm the exact rule/timing, verify via 1.0 sources per `AGENTS.md`; if still unverified, write «не перевірено для 1.0» and **do not recommend executing that click**.
   - Prefer a guaranteed mod (essence from `stash.json`, or filling the opposite affix side first so Desecration hits the target side) over a random orb.
   - **Done when:** every irreversible resource in the plan is verified in `poe2brain` (or blocked with «не перевірено для 1.0»).

4. **Output format & safe execution loop:**
   - **Order by reversibility** (**Craft / Finish base** mode): equip the item and test it on a map first; irreplaceable resources (the only copy in `stash.json`, runes, Soul Cores, quality/sockets on an unfinished base) go in only after the mods are settled and confirmed.
   - ⛔ **Hard rule (one orb = one step):** give **exactly one** crafting step at a time with an explicit **stop condition** (which prefix/suffix slots remain open, which outcome ends or pivots the craft) — **never** a multi-orb blind chain («кинь усе підряд»). Stop and wait for the user to paste the updated item / screenshot before giving the next step, then recalculate open prefixes/suffixes.
   - **Exact clicks + visual check** for every active/irreversible step (e.g. *ПКМ по омену в інвентарі → переконайся, що навколо іконки червона рамка → тільки тоді клік орбом*).
   - ⛔ **Gate before replying** (any FAIL → fix before sending):
     1. Every irreversible resource's mechanics & clicks were verified via `poe2brain` (or blocked as «не перевірено для 1.0»).
     2. Finished ceiling, PoB/stat impact, and craft cost vs finished trade price (for Craft/Finish base) were computed.
     3. Active/irreversible steps state exact clicks and visual confirmation before applying.
     4. When crafting, exactly one step with a stop condition and wait-for-result prompt is given (no multi-orb chain).
   - **Done when:** all 4 Gate checks PASS and the user has one clear, safe action (or a clear «don't craft / sell / buy finished» verdict).
