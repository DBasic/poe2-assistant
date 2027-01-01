---
name: market
description: "Use when the user asks about the trade market (маркет, трейд): an upgrade or price check, a search link to watch lots themselves (дай фільтр), a pasted trade link or listing, an item they just bought on trade, their own trade listings (мої лоти, старі лоти, що не продається), dropped items pasted to check for sale (продати, скільки вартує), or a choice between rewards by price (Runeshape Combinations screenshot)."
---

# market

> All `scripts/*` paths below are relative to this skill's directory.

## Gotchas

- **Trade weapon DPS assumes 20% quality** — compare at matching quality.
- **DEX/Accuracy inflates PoB campaign DPS** — Dexterity gives only +6 Accuracy (no damage), evaluated by PoB against a level 82 enemy. Remove what the build does not scale (session-start `Build` line) before ranking damage, DEX/Accuracy too unless the build turns them into damage; list hit chance separately.
- **Currency Exchange items return 0 on `--securable`** — use `--status available` or exchange rates; never recommend a craft route with an unpriced essence without flagging it.
- **Trade2 `price_asc` without `--currency` can sort 1 Chaos ahead of 1 Exalted** (stale internal ratios) — whenever default `price_asc` starts in Chaos, also check `--currency exalted`.
- **Currency Exchange average ≠ what the user gets:** never price a sale or a reward choice from `econ price` or poe.ninja (daily average). Run `py scripts/exchange_price.py "<name>" "6x <name>" ...`: hourly trades per currency. Always name the currency to sell for and the order (`SELL` line), say if the price is falling, and call it an average: an instant sale pays less. An in-game «Market Ratio» from the user outranks any site: ask for it before advising to list or hold a lot. Few or no sales = price uncertain: give an own-order price in whole orbs and say it may wait.
- ⛔ **Hard rule (`--fetch-sample`):** never build a card solely from `--fetch-sample` JSON — it omits live gold fees and real sockets/weapon props (read them via `preview_evaluate` in step 4).
- ⛔ **Hard rule (buying & user tabs):** never buy (the user clicks; «Travel to Hideout» is a session-token button, not a link), and never touch a browser tab the user controls.
- ⛔ **Hard rule (rate limit):** on a GGG rate limit, stop and report immediately; never retry in a loop.
- **Waystone search:** first read the saved map filter in `user/my-build.md` and put every mod it hides into the `not` group; a mod the user rejects later goes into both.
- **Waystones are priced by Item Rarity, not only Waystone Drop Chance** (example, T6 in the second league week: 5 ex without a rarity filter, 1 Chaos at 41–44%, 5 Chaos to 1 Divine at 50%+). Search with every printed property near the item's value: `map_iir`, `map_rare_monsters`, `map_magic_monsters` (= Monster Effectiveness), `map_packsize`, `map_bonus`, `map_tier` under `map_filters`. `trade link` has no flags for the first two: send the query through poe2brain `Trade2Client().search()` / `.fetch()`. `Query is too complex` (HTTP 400) is the limit without a login: never drop filters, POST the same query from a T3 browser tab on the trade site (the user is logged in there; `preview_evaluate` stops at 15 s: start it, read the result in a second call).
- **Never filter by attributes** (no `--max-str/--max-dex/--max-int`) — lots above current STR/DEX/INT go to the `attr_switch` tab with their `Attribute` node switch plan (`passive_overrides` in snapshot; `passives.py`) and every remaining requirement (gear, weapons, supports).
- **Resistances are movable between slots.** Never drop a resistance from the search because it is capped: an elemental roll frees a rune in another slot (swap it, or put `Soul Core of Tacati`, +13% Chaos, in the socket). Chaos far below 75% → also run a search that requires Chaos Resistance alone, and compare full setups.
- **INACTIVE mods (e.g. `Bonded:`):** show ALL mods printed on the item in `market.json` tooltips (`rune_mods`, `footer`), but exclude snapshot-marked INACTIVE mods from the comparison and stat calculations.

## Modes

| Mode | When | Steps | Output |
|---|---|---|---|
| **Upgrade search** | Slot upgrade, pasted listing, or follow-up filter (e.g. Attack Speed) | 1 → 2 → 3 → 4 → 5 → 6 | HTML card |
| **Filter link** | «дай фільтр на …»: the user watches and picks lots themselves | Mods to want (author's docs, `user/my-build.md`; own ideas marked `find`) → 3 | Link(s) in plain text: required mods, lots found, lowest price, what not to overpay for |
| **Sell check** | Item(s) pasted to learn the sale value («на продаж», «скільки вартує», or several items without words) | Only the «Sell check» section | Table with one verdict per item |
| **My lots** | «перевір мої лоти», «що зі старими лотами», what to reprice or take down | Only the «My lots» section | Table with one verdict per lot older than 2 days (app mode: also per younger lot the user asks about) |
| **Resources** | Buy/compare essences, runes, orbs, omens, uncut gems, catalysts | 1 → 3 (Resources) | Concise plain text (all tiers + alternatives) |
| **Reward choice** | Runeshape Combinations screenshot, or which reward / rune to take and sell | Fast mode: one `scripts/exchange_price.py` run on the rewards shown that are on the Currency Exchange. Skills, supports, Verisium Pile: just «не на біржі» — no Trade2, no web, no mechanics lookup (a rune's effect only if asked: `poe2 wiki augment`) | Short: one pick per remnant, a price per exchange reward, the currency to sell it for and the order in whole orbs (rank by the `SELL` lines). Prices are not written to any note: `mechanics/runeshapes.md` is generated |
| **Post-purchase** | User just bought or equipped an item | 1 (refresh snapshot) → 7 | Reconcile numbers before next advice |

## Sell check

Market value only. Never mention the user's gear, resistances, attributes or build damage, and do not read the snapshot.

1. Write the pasted items unchanged to one file in the scratchpad and run `py scripts/sell_check.py <file>` once, in the background for more than 3 items. It keeps the pace of the site's limits by itself: a long check prints its time in the second line (tell the user; give the background run a longer timeout than that) and may pause for minutes, so do not stop or restart it. Never run two trade searches at the same time: the site limits requests per IP. Exit 1 (rate limit) → report the priced items, name the rest and the wait; go on with `--from=N` after it. Price every distinct item/level/tier with its own search — never infer one item's price from another (higher level or tier does not always mean pricier).
   App mode (the chat has the `[PoE2 Market app]` mark) with an attached `lot` that has a `file`: run the script on that `file` instead of a pasted item. The lot is for sale by someone else: reply with its realistic price against the asked `price`, not with a sell or vendor verdict.
2. Check each suggested verdict against the printed lots: a lot with clearly better mods than the item does not support its price, one with equal or better mods at a lower price caps it. `UNCLEAR` or `NO PRICE` → decide from the lots, else one manual `trade link` with looser filters (same rarity), then say «ціна непевна».
3. Verdict by the realistic quick-sale price, not the starting one:
   - **ПРОДАТИ**: `sell_min_ex` or more (Exalted, `user/config.json`, 5 by default; the script prints it in every verdict). Give both the starting price and the price to drop to as **whole numbers in the best currency to list in for faster sale** (using the rates on the script's first line and the currency comparable lots use: Exalted below ~1 Chaos, Chaos from ~1 Chaos up to ~1 Divine and for fractional Divine values like 1.4 div, Divine from ~1 whole Divine).
   - **ВЕНДОР**: below `sell_min_ex`, even with a buyer at that price.
   - **ПРИБЕРЕГТИ**: overrides both, only for a `KEEP candidate` whose base and top mods the user's build wants (gear-priority table «| Слот |» in the current stage doc, the build's crafting plan). Say what to craft on it later. A strong base for other builds is sold, not kept.
4. Reply: one table (item, verdict, price, reason in a few words), then the lot links of the items to sell. Say once that these are asking prices.

**Done when:** every pasted item has exactly one verdict.

## My lots

The user's own lots listed more than 2 days ago: a new price or the vendor. Advice only: the user changes prices and takes items out.

- **`Listed` is the time since the last change, not since the first listing.** Checked in game (1.0): the API field `listing.indexed` (UTC) is what the site shows as «listed … ago»; a new price or a move to another cell resets it within minutes, untouched lots in the same tab keep theirs, and some lots reset with neither price nor cell changed (cause unknown). So a lot can be older than shown: say so when the user has just rearranged the tab.
- **App mode** (the chat has the `[PoE2 Market app]` mark): the app reads the lots, never open a tab for them. `ownLots` in the attached data → skip steps 1–2 and run step 3 on its `file` (the lots older than 2 days; nothing to copy or close); name `youngerThan2Days` and `notRead` in the reply when they are not 0. No `file` → say that no lot is older than 2 days and offer to check the younger ones. The user asks about all or other lots → take the younger ones from `youngerFile` the same way, in the same table; do not price a lot twice. The user excludes some → copy the other item texts unchanged to one file in the scratchpad and run step 3 on that. No `youngerFile` → only the number of the younger ones is known: say so. No `ownLots` → ask the user to press `My lots` in the app, and stop. The user gives an account name → save it as `trade_account` in `user/config.json` first.

1. `py scripts/sell_check.py --my-lots-link` prints the link (`trade_account` in `user/config.json`; empty → ask the user for the account name with its #number). `preview_open` it with `reuseExistingTab=false`, `open=false` (allowed on the GGG trade site only: the link holds the account name).
   Title «Just a moment...» → wait a few seconds; still there → ask the user to pass the check.
2. `preview_evaluate` with the full text of `scripts/my_lots.js`. It returns `total`, `younger_skipped` and the old lots, and downloads them as `my-lots.txt` (path in `preview_status` → `downloads`). `old: 0` → report that and stop. `HTTP 429` → rate limit rule in Gotchas.
3. `py scripts/sell_check.py "<path>"`, with the same rules as step 1 of «Sell check». Copy the file to the scratchpad first: closing the tab deletes it. Then close the tab.
4. Check each verdict against the printed lots as in step 2 of «Sell check»: the third cheapest price can be far too high. Two days unsold is evidence too (not for a younger lot): keep the current price only if no equal or better lot is cheaper; otherwise the new price is below the current one.
5. Verdict, by the realistic quick-sale price:
   - **ВЕНДОР**: below `sell_min_ex`.
   - **НОВА ЦІНА**: one whole number (rates in the script's first line): Exalted below ~1 Chaos, Chaos from there, Divine from ~1 Divine. A value between two whole Divine (1.4) → in Chaos.
   - **ЛИШИТИ**: the current price is already right.
   - `NO PRICE: not gear` (Soul Cores, Fates and the like) → price on the Currency Exchange (Gotchas).
6. Reply: one table (item, current price, listed for, verdict, new price, short reason), the number of younger lots skipped, lot links of the items to reprice. Say once that these are asking prices.

**Done when:** every lot older than 2 days, and every younger one the user asked about, has exactly one verdict, except those the user excluded; the skipped lots are counted.

## Process

1. **Read the current state first:** `user/character/snapshot.json`, `user/character/stash.json` (gold, Exalted), `user/character/progress.md` → «Рішення», the author's `Equipment` notes for the slot in the build's docs (`user/my-build.md`) (compare his route and augments, Soul Cores from `stash.json` included, with every lot; for a named unique also compare rares at the same budget), and the session-start `Gear`, `Support req` and `Next stage` (if printed) lines. **Post-purchase:** refresh the snapshot (AGENTS.md `онови` procedure) and confirm which slot or ring was replaced before computing any number.
   **Done when:** `snapshot.json`, `stash.json`, and `progress.md` are read (plus snapshot refreshed and replaced slot confirmed if post-purchase).
2. **Budget and limits (Upgrade search).** Run `py scripts/market_budget.py` to get live exchange rates, total liquid balance (Div + Chaos + Ex converted), the ~70% soft ceiling, and which currencies fit the current budget. No budget named → use that ~70% total liquid ceiling as a **soft guide** (currencies are exchangeable, so a Chaos lot can exceed Chaos on hand if Divine covers it; a clearly better upgrade slightly above 70% can still be shown as an option with the exchange note). Rank by build value per price and state which price tier is worth buying vs overpaying so the user decides whether to tighten or raise the cap. User names caps (e.g. «до 10 ex або 2 chaos», «до 2 div») → override the defaults with one search per named currency up to its cap; load and read every lot in the browser; rank by value for the build within the cap, never by price alone. Every stat the user names (e.g. attack speed) is a required filter. Count gold fee apart from price and compare total cost (currency + gold fee vs `stash.json`).
   **Done when:** `market_budget.py` ran (or user-named currency caps are set), required stat filters, and currency/gold balance from `stash.json` are fixed.
3. **Search** with `poe2 trade link` (poe2brain).
   - **Upgrade search, Filter link:** before the first search read `docs/trade-filters.md` in full, not by grep: a wrong stat id gives 0 lots with no error, the CLI breaks ids with `|`, and the search limits are there.
   - **0 lots** proves nothing until each required stat, searched alone, returns lots.
   - **Stat syntax (all modes):** `flat phys`, `#% total to Cold Resistance >= N` (pseudo totals include implicits); unknown name → `--search-stats "<text>"`.
   - **Flags (Upgrade search):** `--max-level <char level>` (+1 if the user says next level is near), `--securable`, `--currency <each active currency>`, `--max-price N` (from step 2 caps), `--sort price_asc` (or `price_desc` / stat sort for top upgrades), `--fetch-sample 10`.
   - **Implicit traps (Upgrade search):** before searching, check whether the slot relies on Augment (Rune) sockets (e.g. Iron Runes on a physical weapon) → pass `--exclude "Bejewelled"` (Jewel socket blocks rune sockets); do not exclude if the build wants a Jewel socket. Own `Trade2Client()` queries skip this flag: add `{"type":"not","filters":[{"id":"implicit.stat_3776010149"}]}` to `stats` in every query, card tabs included.
   - **Upgrade search — two routes:** search both finished rares and magic/rare crafting bases with wanted mods + an open prefix/suffix for a guaranteed essence (from `stash.json` or exchange; `--rarity magic` for the second route).
   - **Upgrade search — plus one weighted search per slot**, to catch lots that lack one wanted mod but are stronger overall:
     1. Weights: `poe2 pob weights --equip-slot "<slot>" --objective balanced --json` on the loaded snapshot (`dps_per_unit`, `ehp_per_unit`); physical weapon → the formula in `docs/trade-filters.md` §4 instead. Drop every stat the build does not scale (`Build` line). The command does not weigh everything (Life Leech, Movement Speed): empty `weights` or a missing stat is not «worth nothing».
     2. Query by hand (§3–4, §8), not the command's `trade_url` (no build requirements, sorted by price): one `weight` group; the build's hard requirements for this slot (`Build` rules) in `and`; the Bejewelled `not` as above; `price.max` in Exalted without `option` (any currency).
     3. Open it as a `?q=` link in the browser (step 4). The link drops the sort: to read the best scores first, POST the query with sort `{"statgroup.0": "desc"}` from that logged-in page (`preview_evaluate`; pause between requests, §2). Weapons: the score does not see the base, so also read one search sorted by `pdps`. Never run it through `trade link --weight` or `Trade2Client().search()`: without a login they silently replace the weights with «has at least one of these mods».
     4. The score only picks candidates: judge them in step 5 like all others.
   - **Resources (essence, rune, orb, omen, uncut gem, catalyst):** price every tier/level (Lesser / normal / Greater / Perfect, gem level) and every alternative doing the same job (e.g. rune vs essence for a resistance) with its level requirement, then name the best value; never quote one option alone.
   **Done when:** `poe2 trade link` returned URLs for every required currency/route/tier with no attribute filters and implicit traps checked; the weighted query is built (Upgrade search); every link given to the user returned lots, or its 0 was proved as above.
4. **Browser (Upgrade search).** **Tabs:** one tab per active currency (the price filter takes one currency). Within a currency, use one search broad enough for all its card lots; add a tab only for a lot that search cannot show. Run helper searches and checks in an already open tab (`preview_navigate`). Before replying, leave open only tabs with card lots, each on its own search, and close the rest you opened. Claim a tab is open only after `preview_status` shows `visible:true`; verify each search rendered results (not 0 rows) in the same sort order as `tab`/`row`. Read every lot's gold fee, real sockets, weapon damage/APS, and row number via `preview_evaluate`.
   **Done when:** `preview_status` shows `visible:true` only for card-referenced tabs, each has >0 rows in matching sort order, and `preview_evaluate` captured fee, sockets, weapon props, and row for every candidate.
5. **Judge every candidate (Upgrade search)** against what is equipped now and against the items it replaced:
   - `pob what-if --equip-slot <slot> --item-text <text>` in the slot it replaces (JSON keys: `baseline_stats`, `after_stats`, `effective_dps_pct`). If a refreshed snapshot warns of an empty core gear slot, ask before judging mana/resists from it.
   - Compare one item to the one it replaces: every number changes only this slot. A planned item in another slot (e.g. a belt) never enters these numbers; put its effect in `plan`.
   - Compare every stat of the replaced item (implicits, runes in its sockets, mana/regen, Rage, attributes) as old → new per candidate; call a stat lost only if the candidate has none of it or less. A rune leaves with its item.
   - Items planned as a pair: once one is sold or dropped, recompute the other alone before recommending it.
   - Resistances: sum sources per item for the `Next stage` penalty and quest rewards (no `Next stage` line = −60% already applies: use current numbers). Before suggesting a purchase to fix a resistance, check overcap and free swaps with items the user owns (including the item just replaced), listing every resistance after each swap.
   - Mana: PoB leaves out mana leech — judge leech directly from the item mod; never clutter the card with «PoB не рахує» notes.
   - Tooltips in `market.json` (`current` and every lot): include all bottom 20%-quality stats in `footer`; never put character totals in `current` (`render_market.py` renders character attributes/HP/Armour on the right from `snapshot.json`).
   - Apply `AGENTS.md` gear-swap rules (attributes, Rage sources).
   **Done when:** every candidate has stripped-input `pob what-if` results, full old → new stat diff, and resistance totals at the `Next stage` penalty (plus the attribute switch or craft route for `plan` where applicable).
6. **Report (Upgrade search → HTML card).**
   - ⛔ **Hard rule:** every upgrade search (including follow-ups) must be rendered as an HTML card, never plain text. **Follow-up scope:** when the user asks for a few extra options, include ONLY the new lots — do NOT repeat items from previous cards unless asked; when the follow-up changes a filter or budget, render a new full ranked card. Never re-check found lots before replying (the user reports sold ones); a rate limit does not stop the card: build it from the lots already read. Give a ranked fallback.
   - Read `comparison.md` (next to this file) in full, then write `user/character/market.json`: that file says what goes into each comparison field, the docstring of `scripts/render_market.py` has the whole schema (tabs: `ready`, `attr_switch`, `craft`).
   - **Validate → fix loop:** run `py scripts/render_market.py`. Exit 1 → fix every listed error and re-run. ⛔ **Only proceed to `html_preview`/`html_render` when `render_market.py` exits 0 AND all 7 Gate checks PASS.**
   - ⛔ **Gate before sending** (`render_market.py` checks JSON schema presence for `#1/#3/#4/#5/#7`, NOT semantics — verify all 7 manually; **any FAIL → fix → re-run `render_market.py` (exit 0) → restart gate from #1**):
     | # | Check | Verify | FAIL if |
     |---|---|---|---|
     | 1 | Resistances | Re-sum per-item resists against the `Next stage` penalty + quest rewards | computed at current area or PoB penalty instead of `Next stage` |
     | 2 | Damage | Confirm `pob what-if` input had every line the build does not scale stripped (DEX and Accuracy too, unless it scales them) | any of those lines left in damage ranking |
     | 3 | Gold fee | Each `gold_fee` was read in the browser (the script compares it with gold in `stash.json`) | fee missing or guessed from JSON |
     | 4 | Losses | Diff every active stat of replaced item (implicit, rune, mana, Rage, attr) old → new; the losses `comparison.md` always wants shown are in `losses` | stat missing, higher stat called lost, such a loss only in `changes`, or INACTIVE mod counted |
     | 5 | Lots | Check `reloaded_at` is the time the lots were read | a later time than the lots were read |
     | 6 | Budget | Match browser tabs against every currency & required stat the user named | named currency not searched to cap, named stat omitted, or only cheapest rows read |
     | 7 | Drawbacks | List every downside line and granted skill of the item and every condition the user set (`conditions`) in the lot's `risks`; `verified` only with a quote about this item or its kind, else `unverified` (shown red above the price). A condition the item plainly meets → `met: true`, not drawn. Text = what the player loses or must do, in one plain sentence; questions about optional later steps go to `plan` | a drawback is dismissed («можна вимкнути») or a condition accepted from a general rule; a general source marked `verified` in `risks` (exit 1 when a granted skill or a `conditions` entry has no `risks` entry) |
   - Render with `t3-code` MCP tools: `html_preview` of line 2 (`market_measure.html`) for `contentHeight` (= tallest tab), `html_preview` of line 1 (`market.html`), then `html_render` of line 1 with that height and title `Маркет · <slot>`.
   - **App mode** (the chat has the `[PoE2 Market app]` mark; only the hand-over changes, every check and the gate stay): on each lot in `market.json`, add `search_url` (the tab's trade2 search URL) and `listing_id` (`listing_id` from `poe2 trade link` or `data-id` of the row; omit if unknown, never invent); run `render_market.py` with `--app` each time, call neither `html_preview` nor `html_render`, and after the gate end the reply with the last printed `[market-card:…]` line, unchanged and on its own line: the app opens the card from it.
   - In chat, write only what the card lacks (questions, choices, short note); never duplicate the card as a markdown table.
   **Done when:** `py scripts/render_market.py` exited 0, all 7 Gate checks passed, and `html_render` displayed `user/character/cards/market.html` (app mode: the reply ends with the `[market-card:…]` line).
7. **Post-purchase check:** compare the in-game resistance screenshot or refreshed snapshot with your numbers; a gap means a wrong assumption (which item was replaced, a capped value, a missed source) — find it before the next advice.
   **Done when:** in-game / refreshed snapshot resistances match computed numbers with 0 unexplained delta.
