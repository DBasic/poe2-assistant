# Comparison on the card

What to write in `main` and in each lot of `market.json`. The player reads a lot in one glance: buy or not, how much better, what is lost. You give only was and now; `scripts/render_market.py` computes every difference, sign, colour and lost resistance, and rejects texts that do not fit, saying what to write instead.

`was` = the character with the worn item, `now` = the same character with this lot instead (nothing else changed).

## Card

- **`main`**: the three numbers that decide this slot for this build, once for all lots.
  1. Damage of the main skill (`DPS`, PoB). For a slot without damage: what the slot is for.
  2. Survival (`Живучість`, PoB EHP).
  3. The number the search is for: the stat the user or the build named (`Life Leech`, `Armour`, `Spirit`); none named → the stat of this slot that differs most between the lots.
- Names of up to 11 characters, short but clear: `Movement Speed` → `Швидкість`, `Energy Shield` → `ES`.
- `rel: true` shows the difference in percent (DPS, EHP). Without it: in the unit of the value (Armour, Leech, levels).
- `better: "less"` when a smaller number is better (mana cost, reservation, damage taken); `"none"` when neither is (another damage type).
- **`current.resists`** and every lot's `resists`: all four, uncapped, at the `Next stage` penalty.

## Lot

| Field | Write | Limit |
|---|---|---|
| `verdict` | For whom or why this lot, in plain words. Numbers stand right below it, so none here | 42 |
| `fav` | `true` on the one lot you would buy | |
| `main` | Value of each main number with this lot on, also when it stays the same | |
| `losses` | What must not go unnoticed, each with a minus or «без» (below) | 44 together |
| `also` | What the user must do or buy besides this lot for it to work, one phrase | 38 |
| `changes` | Every other stat that changes and matters to the build, one line each | name 22, value 5, note 45 |
| `quality` | Main numbers and changes after 20% quality, only when they differ | |
| `plan` | The steps behind `also`, with every requirement left after them | 320 |

The first five are always in view. The rest is behind «Усі зміни», where the script also puts was → now of the main numbers and the resistances.

- **Losses that are always shown:** a lost effect of a unique that the build uses; a skill slot when no free one is left; a main mechanic of the build (Leech, Rage) that ends or gets clearly weaker and is not a main number. The script adds each resistance that gets worse and ends below 75%.
- A loss that costs nothing (a free skill slot, a stat the build does not use) is not a loss: one line in `changes`, or nothing.
- **`changes`:** full numbers (`28400`), a unit where there is one (`"7.65%"`, `"2.6 м"`), `0` or `"0%"` for nothing, a range `"13–19"` (average it above 99), `"є"` / `"немає"` for an effect. Parts of DPS or EHP that are printed on the item are already counted: leave them out.
- **`also` and `plan`:** the attribute switch (`attr_switch`), the craft with its price (`craft`: `main` holds the finished item with average rolls), a rune to swap, a stat another item must bring.
- Drawbacks and granted skills go to `risks` (Gate #7), not here.
- No `;`, brackets, arrows or dots as signs. Game terms stay in English, the rest is Ukrainian.

## Example

A ring for a build that looks for Life Leech:

```json
{
  "main": [
    {"name": "DPS", "was": 412000, "rel": true},
    {"name": "Живучість", "was": 28400, "rel": true},
    {"name": "Life Leech", "was": "0%"}
  ],
  "current": {"resists": [{"name": "Fire", "val": 79}, {"name": "Cold", "val": 79}, {"name": "Lightning", "val": 76}, {"name": "Chaos", "val": 47}]},
  "lot": {
    "verdict": "Лише щоб зберегти Divine на меч",
    "main": {"DPS": 404150, "Живучість": 24400, "Life Leech": "7.17%"},
    "resists": [{"name": "Fire", "val": 75}, {"name": "Cold", "val": 81}, {"name": "Lightning", "val": 70}, {"name": "Chaos", "val": 22}],
    "losses": ["без регену від Rage"],
    "also": "меч із 2.83%+ Leech і 19 DEX",
    "changes": [
      {"name": "Реген від Rage", "was": "є", "now": "немає"},
      {"name": "Mana за Cyclone", "was": 40, "now": 46, "better": "less"},
      {"name": "Слоти скілів", "was": 10, "now": 9, "note": "зайнято 6, вільні лишаються"}
    ],
    "quality": {"percent": 20, "changes": [{"name": "Life Leech", "now": "8.60%"}]},
    "plan": "Після заміни меча бракуватиме 19 DEX: добери їх на мечі або поясі."
  }
}
```

The card shows: −1.9%, −14.1% and +7.17%, then «без регену від Rage, −25% Chaos Resistance, Lightning лише 70%», then «Крім покупки: меч із 2.83%+ Leech і 19 DEX».
