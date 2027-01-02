---
name: setup
description: "Use when the user sets up this project for themselves (налаштуй проєкт, перший запуск, з чого почати), adds or switches a build or its guide link (додай білд, новий білд), starts a new character (новий персонаж), or updates the project itself (онови проєкт)."
---

# setup

Sets the project up for one player: programs → profile → first snapshot → build → checks. **You do all the work**: run every command, open every page, edit every file. The user only answers questions, logs in, accepts Windows prompts and confirms the build; one question message at a time, in plain words, no commands or file names to handle. Something only they can click → say exactly where. Each step looks at what is already there and does only the rest. Never invent a value: ask, or leave it empty and say what does not work without it.

## Modes

| Mode | Steps |
|---|---|
| **First setup** | 1 → 6 |
| **New build** (another one, or a next build) | 3 → 4 → 6; a build only planned goes to `next_build`, the active one stays |
| **New character** | Confirm first. Commit `user/`, then replace `character/campaign-checklist.md` and `character/progress.md` with fresh copies as `setup.ps1` makes them (delete the two files, run `setup.ps1`), `profile_url` → step 2; other build → steps 3–4; then 6 |
| **Update** | `git pull --rebase --autostash` in the project folder (a conflict → keep both sides' meaning, explain it) → `setup.ps1` as in step 1 → step 6 → tell in a few sentences what is new (`git log`) |

Never push the shared project repo unless the user asks for exactly that.

## Steps

1. **Files.** `user/config.json`, `soft/poe2brain` or `soft/pob4agents` missing → tell the user you are preparing the project (a few minutes, ~0.4 GB) and run `powershell -ExecutionPolicy Bypass -File setup.ps1` yourself, in the background. Exit 3 = programs are missing: name them and what each is for, ask once, then rerun with `-Install` (Windows may show its own prompt: warn first). Another error → fix the cause and rerun. It ends by asking to restart the agent's app → your session cannot see the new programs: ask the user to close the app completely, open it again in the project folder and write «продовж налаштування»; go on only there. Then ask in one message, and write the answers to `user/config.json`:
   - poe.ninja character link: `https://poe.ninja/poe2/profile/<account>/<league>/character/<name>` → `profile_url`. They have none or do not know → open `https://poe.ninja/account` in the browser and lead them through README «Профіль на poe.ninja» (they log in, you read the link yourself);
   - account name with its #number → `trade_account` (only for their own trade lots, may stay empty);
   - new to the game or experienced → `experience`: `beginner` / `experienced` (beginner = terms get explained);
   - the build: guide link, or «без гайду».
   `game_dir` stays empty when `setup.ps1` found the game; not found (no Steam, or never started) → ask where the game is installed.
   **Done when:** the link is saved and `setup.ps1` reported the game folder (`гра: …`).
2. **Snapshot.** Refresh by the `AGENTS.md` steps (`ninja_fetch.js` → `update_snapshot.py`).
   **Done when:** `snapshot.json` holds the right name, class and level.
3. **Build data.** Folder `user/builds/<short-name>/` with `planner/` and `filters/`; `active_build` (or `next_build`) = its name.
   - **Mobalytics:** open the page, run `scripts/mobalytics_fetch.js`, copy the download to `raw/mobalytics/<guide.raw>` and note the printed variant names. On the page «Download Build File» gives the `.build` planners → `planner/`.
   - **Other site, video or PoB code:** read it (PoB: `py scripts/pob2.py load @<file>`, then `summary`, `items --full`, `skills`), write `guide.md` and the stage docs yourself with the source link; leave `raw`, `variants` out of `guide`, keep `source_url`. Planner: a `.build` the author shares, or one the user has in `Documents\My Games\Path of Exile 2\BuildPlanner`; none → omit `planner` in the stages and say that passives cannot be compared with a plan.
   - **No guide:** stages only from what the user says; `core_skills` from the snapshot.
   - Loot filters the user has → `filters/`.
4. **`build.json`.** Draft it from `templates/build/build.json` (example of another build: replace every value) by the field list in `scripts/build_info.py`:
   - `core_skills`: the skills that deal the damage, names exactly as in `snapshot.json`; `ascendancy` as in the game;
   - `stages` in order, `planner` patterns matching real files, each endgame stage with a `doc` and, when the guide lists jewels, a `goal` (the author's document it leads to); the switch between endgame stages by `needs_passive` or `min_level`;
   - `rules`: only what a guide or the data proves and an agent would otherwise get wrong. `off_build`: words of passives this build cannot use; unsure → leave out;
   - `guide.variants`: endgame variants only; the names from step 3.

   Then, only for a Mobalytics guide, `py scripts/extract_build.py <build>`; for every build one manual doc per endgame stage from `templates/build/stage.md`: the «| Слот |» table filled from the guide's gear and the snapshot, mod names from `MODS` in `.agents/skills/advice/scripts/advice_facts.py`. The generated files get overwritten, so the table never goes there.
   Show the user in Ukrainian, short: main skills, stages, rules, priorities per slot. Wait for corrections or «так».
   **Done when:** the user confirmed and `py scripts/passives.py` picks the stage that fits the character.
5. **Links and files.** Link every new note from `user/my-build.md` (guide date, stage docs, filters). Run `link_game_files.py` by its `AGENTS.md` rule. Character past Act 1 → ask which rewards of the finished acts were taken (`snapshot.json` lists the claimed ones) and tick them in `user/character/campaign-checklist.md`. Offer a stash screenshot (Currency Tab and one stash tab): without it budget and crafting advice has no resources to count.
6. **Check.** One at a time: `py scripts/check_setup.py` (prints only what is missing: fix it or tell the user why it stays), `py scripts/poe2_status.py`, `py scripts/passives.py`, `py .agents/skills/advice/scripts/advice_facts.py`, `py scripts/check_docs.py`. Fix what fails. Commit `user/`.
   **Done when:** all five ran without `ERROR`. Session was started outside the project folder (you cloned it): hooks and skills load only from inside it, so add the folder as a project if your tools can (T3 Code: `t3_project_create`), else tell the user to open it. Tell the user what is set, what stayed empty with its effect, and three things to try now (`/advice`; in Codex `$advice`; a pasted item; «що далі?»).
   Codex (including T3): run `py scripts/check_setup.py --codex` from the project after setup or update. Missing hooks → check the tracked file and project trust. For trust prompts, guide the user through Codex CLI in this folder: trust the project, then review and enable both project commands in `/hooks`. Rerun the check. If unavailable or failing, report hooks as unverified. Verify in a new chat that `PoE2 live state` appears at startup and pasting `Item Class: Boots` adds `Item pasted.` Ordinary prompts with a fresh snapshot produce no output.
