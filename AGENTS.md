# PoE2 — Agent Instructions

Obsidian vault and knowledge base for **Path of Exile 2 (v1.0, Conquerors of Wraeclast)**. **Reply in Ukrainian**, concisely and practically.
Session-start lines say who plays, on which build and with what: apply every one of them (`Build` rules, `Gear`, `Support req`, `Next stage`, `Stash`, `Supports`, `Weapon Set passives`) to every answer, not only the one the question names. Not in your context → run `py scripts/poe2_status.py` first. `User: beginner` → briefly explain game terms when used.

- **Fit the advice to now:** stage (campaign act or `endgame`), level, zone. Say what to do now and what is not worth it yet; docs back the advice, never just restate them. In the endgame leave out campaign acts, Waystone tiers below the one the user runs, tier minimums already passed, and how to get or craft Waystones of that tier, unless they ask.
- «Keep it for later?» and future crafts: judge the item against the `Next build` line too, slot by slot.
- The user catches a fact you missed → fix the cause in the same turn: make `scripts/poe2_status.py` print it at session start, or add a rule here.
- This file holds only rules true for every player and build. A rule of one build → `rules` in its `build.json`; changing state and decisions → `progress.md`.

| When | Skill |
|---|---|
| Trade market (upgrades, lots, prices, gold fees, items just bought); choice between rewards by price (Runeshape Combinations); pasted items to price for sale → `Sell check` (market value only; session-start and gear-comparison rules do not apply) | `market` |
| Crafting (orbs, omens, abyssal bones, runes, essences, alloys, sockets, quality, forgemarks, bloodvials, anoints, finishing a base, Well of Souls reveals) | `craft` |
| Next-step action card (`/advice`) | `advice` |
| First setup of the project, a new build or character; «онови проєкт» | `setup` |
| Conquerors of Wraeclast (factions, Stronghold / River Keep buildings & Supplies, troop screenshots, battle deployment, counters, castle war, Commanders) | `conquerors` |

Skills live in `.agents/skills`; `.claude/skills` is a link to it for Claude Code. `user/`, `soft/poe2brain`, `soft/pob4agents` or that link missing → run skill `setup` yourself; never hand the user commands to run. A `Setup check` line → answer the question first, then say in one or two sentences what is missing and what it costs, and offer to fix it; once per session. Hooks in `.claude/settings.json`, `.codex/hooks.json`, `.agents/hooks.json` run the same scripts: change all three together.

## Project map
`docs/structure.md` lists every file with its purpose. Read first by topic:
- `user/` — everything personal, ignored by this repo, with its own git: commit there with `git -C user`, never add it here. Fields of `config.json`: `scripts/config.py`; of `build.json`: `scripts/build_info.py`.
  - `character/snapshot.json` — live character (stats, gear of both Weapon Sets, skills, quest rewards, `pob_code`); `stash.json` — gold, currency, runes, essences, gems (`updated_at` per section); `army.json` — Conquerors army and reserve; `advice.json`, `market.json`, `conquerors.json` — last cards of those skills.
  - `character/progress.md` — goals, notes, decisions only. `character/campaign-checklist.md` — the user's campaign ticks and choices.
  - `my-build.md` — index of every build file. `builds/<build>/` — `build.json`, author guide, stage docs, `planner/*.build`, `filters/*.filter`.
- `mechanics/` — how the game works, one note per mechanic: `core-concepts` (basics), `ascension-trials`, `atlas-and-maps`, `map-encounters` (every map event), `delirium`, `temple-of-atziri`, `genesis-tree` (Breach), `conquerors-league`, `runes-and-verisium`, `runeshapes` (every Runeshape Combination with an approximate price), `bleed-and-master-at-arms`.
- `guides/` — `acts-1-6-checklist` (campaign bonuses; the clean original: never tick it), `atlas-fubgun` (Atlas order, Waystones by tier, farm strategies), `farm-strategies` (each farm: income, Atlas nodes in order, tablets, how to run), `tablet-combos`, `ui-and-hotkeys`, `ecosystem` (loot filters, overlays, Vendor Regex), `pc-settings`.
- `crafting/` — `crafting-guide.md`, `valuable-bases.md` (bases worth picking up with prices, Orb of Chance targets), `anoints.md` (rules) and `anoints-all.md` (recipes), `modifiers/` (affixes by item type, index in `modifiers.md`).
- `patches/1.0.md` — 1.0 and hotfix changes. `raw/gem-levels.json` — per-level requirements, mana and damage of the build's gems: read it instead of `level_scaling` or the web; the rest of `raw/` is already extracted to `user/builds/`.
- `hideouts/*.hideout` — Shoreline layouts for in-game Import. `docs/api.md` — official PoE API.
- `README.md` — the user's page, in plain words: update it when a capability or phrase changes. `templates/` — files for skill `setup`; the example build is another player's: never advise from it. `artifacts/atlas/` — Atlas web page, the same for every player: nothing about a character goes into it. «Відкрий сторінку Атласу» → give the public link https://claude.ai/artifact/9eejDQ8aQMsqAgbrkUcroA; fallback: local `artifacts/atlas/index.html` (missing → `py scripts/build_atlas_page.py`).
- Outside the project: game log `<game_dir from user/config.json>\logs\Client.txt` (level, zone, deaths, allocated passives); in-game planners `Documents\My Games\Path of Exile 2\BuildPlanner\*.build`.

<important if="you need to run a project script or the poe2brain CLI">
The user plays on this PC. Run heavy jobs (`--test`, PoB batches, anything over ~10 s of CPU) one at a time: only through the project scripts, which limit their own load, and only after the previous one, background ones included, has ended. Own scripts, loops and measurements too: call `pob_calc.limit_load()` first (idle priority, 2 cores); never raise `CORES`.

Never guess a flag: before the first run of a script in a session read its docstring, and only then, in a separate call, run it. Most scripts here have no `--help`: they ignore it and do their job. For `pob2` and `poe2` use `<cmd> --help`.

Scripts of a skill are described in its `SKILL.md`; upkeep of data, icons and the Atlas page in `docs/structure.md` → «Обслуговування».

| Command | What it does |
|---|---|
| `py scripts/passives.py [--act N] [--path "<node>" ...]` | Taken passives vs guide planner order, next nodes; `--path` = exact points to each node in the 1.0 tree (never count from the planner) |
| `py scripts/pob_calc.py <jobs.json>` | Several PoB what-if variants of the snapshot at once, cached |
| `py scripts/identify_stash.py "<image>"` | Names, counts and gem levels of 1×1 icons on a screenshot |
| `py scripts/update_snapshot.py "<ninja-*.json>"` | Write `snapshot.json` from a poe.ninja download |
| `py scripts/link_game_files.py` | Bring filters and planners into the game's folder |
| `py scripts/check_setup.py`, `check_docs.py` | What is not filled in; docs consistency |
| `py scripts/pob2.py <cmd> --json` | pob4agents (`pob2`): headless PoB2, Trade2, crafting. `<cmd> --help` lists the flags; end with `stop` |
| `... load @<file>` | Load `pob_code` or `.xml`; the code goes into a file first |
| `... audit`, `... skills supports --group N [--replace I] --autonomous` | Build audit, support gem ranking |
| `... what-if equip --slot "<slot>" --item-file <file> --autonomous` | One item in the loaded build, nothing is saved |
| `... trade search --query @<file>`, `... trade stats "<text>" --all-types` | Trade2 search by a query from `docs/trade-filters.md`, stat ids |
| `... craft next-v2\|plan-v2\|omens\|sweetspot ...` | Best next step and stop-loss, route, omens with prices |
| `py .agents/skills/craft/scripts/craft_odds.py --base "<base>" --ilvl N ...` | Chances of every mod for one orb: use it, never `pob2 craft odds` alone |
| `uv --directory "soft\poe2brain" run poe2 <cmd> --json` | poe2brain: PoE2 1.0 game data, currency rates |
| `... wiki gem\|base\|unique\|augment\|atlas\|milestones\|tablet\|search ...` | Game data and mechanics |
| `... wiki base "<base>" --ilvl N` | Base stats and the best tier of each affix at that ilvl: use it, never hand-made tier tables |
| `... econ rates ...` | Currency rates. Any price you state → skill `market` first, never `econ price` |

`--autonomous`: pob2 calculates although PoB does not know some effects of the build; name those effects (`warnings`) next to the numbers. Never pass `--red-text-ack`, `--apply` or run `pob2 setup`.
</important>

<important if="a hook reports the snapshot is STALE, or the user writes `онови`">

Refresh only in these two cases; otherwise advise from the current snapshot, even if it is hours old. Stale = `fetched_at` is from a previous day and `Client.txt` has a zone change, level-up or passive allocation newer than it, so auto-refresh happens at most once a day (hooks in `.claude/settings.json` and `.agents/hooks.json` run `poe2_status.py` at session start and `--if-stale` per turn). Refresh by script only, never read the page by eye:
1. `preview_open` `<profile_url from user/config.json>` (T3 built-in browser; direct HTTP → 403).
2. `preview_evaluate` with the full text of `scripts/ninja_fetch.js`. If it returns `next`, `preview_navigate` to the same URL and run it again.
3. Take the `ninja-<name>.json` path from `preview_status` → `downloads`, run `update_snapshot.py` on it. Exit 1: report the error. Exit 2 is normal while the game runs: do not loop, refresh once per question.
4. Close the tab only after step 3 ran: closing it deletes the download. Feed `pob_code` to `poe2brain` if needed.
</important>

<important if="a step needs `preview_*` or `html_render` and this session has no T3 Code tools">
Use another browser tool the agent has; with none, the user does the click work, you do the rest:
- Page script (`ninja_fetch.js`, `mobalytics_fetch.js`, `my_lots.js`, the `sell-search.js` that `sell_check.py` writes): put its text on the clipboard (`Get-Content -Raw -Encoding utf8 <file> | Set-Clipboard`), give the link, ask to press `F12` → Console, paste (Chrome first wants `allow pasting` typed), Enter. The file lands in Downloads.
- Card: run the skill's render, then `Start-Process` on the HTML file; skip the measuring copy.
- Tabs with lots: give the links instead.
</important>

<important if="you read or judge resistances from snapshot.json or PoB">
`resistances_pob` is not in-game: endgame -60% penalty, no quest rewards. Use `resistances_ingame_est` (poe.ninja value with the penalty of the last combat zone's area level, + claimed quest rewards, − charm effects). The penalty follows area level; towns have their own level, so the character sheet there shows other numbers (an endgame hideout is area level 65: full −60%, same as maps). Never infer quest progress from resistances. Judge gear you keep by the session-start `Next stage` line (next harsher area-level band, plus the next act's quest rewards while in the campaign), not by current numbers; no `Next stage` line = −60% (area level 65+) already applies.
</important>

<important if="you discuss allocated passives or the next passive point">
Use `passives.py`. Client.txt logs Mercenary names for shared start nodes: never read node names from the log directly.
- Guide nodes are a reference: weigh each against current numbers, say what the guide takes, what you would take and why. Its `[travel/leaf]` tag shows what a node leads to; same-name nodes differ, so quote the one `--path` lists.
- Routes follow the final planner (the user allocates by it in game), never a shorter detour: name the start node and every step in order.
- Tell where a node is only from the `--path` `from:` line (taken node + nearest taken notable). Log order is not tree position.
- A node the user rejects: add `skip-passive: <id>` to `progress.md` → «Рішення»; the script then hides it.
</important>

<important if="the user shares a screenshot with stash, currency, runes, essences, forgemarks or uncut gems">
Run `identify_stash.py "<image>" --write currency` (Currency Tab) or `--write stash` (stash tab): it names icons, reads counts and gem levels, and replaces that part of `user/character/stash.json`. Never edit those sections by hand or read icons/counts by eye.
A partial shot (only some items, e.g. just charms): run it without `--write` (recognition only): `--write stash` would wipe every stash section the shot lacks.
`UNKNOWN: occupied cell` = nothing recognized there, `--write` refuses. Look at the cell: gear, jewel or another item outside the catalog → rerun with `--force`; anything else is a miss.
If it misreads or misses an item: add the screenshot as a fixture (`data/stash-icons/fixtures/<name>.png` + `.json` with the true items), fix the script until `--test` passes, then `--write`.
</important>

<important if="you state PoE 2 mechanics, NPCs, quests, gems, items or prices">

Training data is pre-1.0: every such fact needs a source.
- **Order:** the vault or `poe2brain`, then the web with "1.0" in the query (sources after 2026-12-11), with links. Keep digging until the fact is confirmed or contradicted: one lookup is not enough. Still open → say «не перевірено для 1.0» and how to check it in game.
- **The source must name this exact item or its kind** (item-granted, unique, corrupted): how such skills or mods usually work is no proof. A keyword-conditioned node or mod: read the keyword's text (`wiki search`, kind `keyword`) before saying it does nothing, it may include other keywords.
- **Claims of the user** are checked the same way. A condition («X не вмикати», «без Y»): verify it is possible before advising anything that depends on it; if not, say so first, with what is lost. A number or rule that contradicts the data: test its arithmetic, then ask for a screenshot. Change scripts or docs only on evidence.
- **Web sources, most trusted first:** official patch notes ([1.0.0](https://pathofexile2.com/community/post/683), hotfix links in `patches/1.0.md`; JS page → `preview_open`), never unofficial copies; poe2db.tw; poe2wiki.net (`preview_open`; often still 0.5: read the banner and «Version history»); guides. A pre-1.0 source holds if neither the 1.0 notes nor the hotfixes changed that mechanic; say so («1.0 не змінював»). A rule marked as league-only holds only in that league.
- **Reddit:** find threads by web search, open them with `preview_open`, read all comments (`shreddit-comment` via `preview_evaluate`); the `reddit` skill is the second route. **YouTube:** `yt-dlp --skip-download` for description, comments and subtitles.
- **Save what you confirm** to an existing note or `mechanics/<mechanic>.md`, a source link per web fact; a fact seen in game stands without one. Such a note holds only how the mechanic works: no advice for the current character, no past-league history.
- `checked` in `patches/1.0.md` older than 3 days → check recent 1.0.x hotfixes and offer to append them; set `last_patch` to the date of the newest one.
</important>

<important if="you need backpack, gold, stash or other live game state">
Never guess. Check `user/character/snapshot.json`, `user/character/stash.json` (mind `updated_at` — it's a cache from the last screenshot/chat), `Client.txt`, or what the user shared; otherwise ask. Update `user/character/stash.json` when the user shares new gold or stash screenshots. Never subtract purchases said in chat: the next screenshot covers them. An item the plan needs: compare its `updated_at` with what the snapshot shows was done since (a new 5-socket skill = a Perfect Jeweller's Orb spent); in doubt, say it must be bought and give the price. Never copy live state into `user/character/progress.md`. Free points (Atlas, passives) are in no data: use the number the user gives in this chat, never save it; no number given → do not say how many are left.
</important>

<important if="you recommend swapping gear, gems, or passive nodes, or matching the guide's setup">
Compute every consequence from the data before replying; «якщо не вистачить…» is not an answer:
- **Item's ceiling, not its current numbers:** open affix slots, best tiers for its ilvl (`wiki base --ilvl`) vs the equipped item's, build essences it blocks (same mod group), rune sockets, use at a later stage. For a pasted item the hook prints these as `Item facts`.
- **What is equipped now** comes from `snapshot.json` or the session-start lines, never from the guide; check all slots before calling an item or mod absent. If you advised a change after `fetched_at`, give the snapshot's value with its time («на 18:00 був 15») and ask what is already done.
- **A difference from the guide may be intentional:** find what it compensates before suggesting the guide's setup.
- **Skill slots:** 9, for gems only. Skills granted by items or Ascendancy take none.
- **Attributes:** recount STR/DEX/INT against every equipped item and gem, in every Weapon Set that wears the item (`ONLY in WS…`; the snapshot total is for one set). Supports: start from `Support req`, +5 of its color per support added, −5 per removed; the total covers the supports of all skills together, duplicates included, and never raises a skill's own requirement. A support with `Additional Reservation: N Spirit` (Vitality, Cannibalism, Herbalism…) allows one copy of each rank across all skills: check the other skills first; `wiki gem` wrongly says unlimited. Active gems: `raw/gem-levels.json`, not top-level `req_*`. Uncut Gem level a support needs = `uncut_gem_tier`, not `support_tier`.
- **Attribute shortfall is no reason to reject yet:** each `Attribute` node can be switched for 5 points of another attribute (chosen now: `passive_overrides` in the snapshot). Check the item's base requirement (`wiki base`), then show the switch and every requirement left after it.
- **Damage:** count only what the build scales (`Build` line, `pob_notes` in `build.json`); remove the other lines in `what-if` before comparing.
- **Rage and sustain:** run `passives.py`, list all sources, supports included (by their text: PoB has no breakdown by source), and give the share per skill before saying what a lost one is worth.
</important>

<important if="the user adds or changes a .filter or .build file, or the session start shows `Game files`">
Files belong in `user/builds/<build>/filters/` and `planner/` (the user left them elsewhere → copy them there first). Then run `link_game_files.py`; warn first that Windows may ask once for administrator rights to link a filter. Prompt refused → the script copies the filter: tell the user it needs `--replace` after every change, never ask for rights again unasked.
`differs` or `is a link to another file` → the game folder has the user's own version: say which one is newer and ask which to keep. Only then `--replace "<name>"`, or copy the game's version into the build folder. Planners of finished stages are left out on purpose: add one only when asked, by name.
</important>

<important if="you write to a vault or `user/` file, add, rename or delete one, finish a task that changed files, or the session start shows `Docs check`">

- **A note is a reference, not a log:** write the fact as if it had always stood there, and correct a wrong line by rewriting it, not by adding an exception beside it. Who said it, how it was checked and what was wrong before go in the commit message. Only two marks stay in the text: the date of a decision in `progress.md`, and «не перевірено для 1.0» on an open fact.
- File added, renamed or deleted → update the tree in `docs/structure.md` (and the Project map above, if it names the file) in the same change. A note in `user/` is linked from `user/my-build.md` instead. Shared notes never link to `user/` and hold nothing about one character or build.
- Note header and table of contents: as in `mechanics/temple-of-atziri.md` (`Навігація:` of 3–4 links; numbered `> [!summary] Зміст` callout).
- Task done: run `py scripts/check_docs.py`, fix what your change caused, then commit.
- Commit only your own changes: `git status`, then `git commit -- <your files>`, never `-a` or `add .`.
- The commit message ends where the message ends: no `Co-Authored-By`, no `Generated with …`, no tool attribution, no emoji.
- Issues at session start that you did not cause: tell the user once and offer to fix; `progress.md` goals change only with the user.
</important>

<important if="the user asks to update the build from its source, or a decision in chat changes a gear priority">

Update: only on request, all steps of `docs/structure.md` → «Як оновити білд» in one go. Priority changed in chat → update the «| Слот |» tables of the stage docs at once.
</important>
