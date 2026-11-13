# UNSTABLE DEPTHS — M3 Specification

**Milestones covered:** M3a (Config, Pricing and Contracts) and M3b (Build Mode)
**Replaces:** Sections 7 and 8 of `BUILD_SPEC.md`. Everything else in `BUILD_SPEC.md` (foundations, invariants, M0 to M2) still applies. Section numbers below refer to it as "BUILD_SPEC §n".
**Companion to:** `GDD.md` v0.8
**Document version:** 0.2 (fixes R0/build_goal_rooms naming clarity, computed: field wording, splits HP/Supplies authoring into its own decision — see changelog note below)

---

## Table of Contents

0. [Overview](#0-overview)
1. [M3a: Config, Pricing and Contracts](#1-m3a-config-pricing-and-contracts)
2. [M3b: Build Mode (the Generation Game)](#2-m3b-build-mode-the-generation-game)
3. [Appendices](#3-appendices)

---

## 0. Overview

### 0.1 Why M3 exists

The GDD's biggest risk is that generation feels like filling in a form. M3 attacks it in two steps:

- **M3a** proves that **priced odds create real trade-offs**. The player edits probabilities, every edit costs or earns points, and the result is a rated dungeon they then explore blind. It also delivers the Contract board, so there is always something to play.
- **M3b** proves that **building a dungeon room by room, with something at stake at every roll, is fun on its own**. It is the "generation game" from GDD Section 6.

If M3b's playtest fails, the GDD says adding more devices will not fix it. Stop and rethink before building M4.

### 0.2 Tags

Same as BUILD_SPEC §1.1: **[TUNABLE]** is a starting value, **[OPEN]** needs a decision, **[CONFIRM]** is a value in your current build I could not see, and **[PROPOSED]** is a new design idea here that you have not approved yet. Most of M3's specifics are [PROPOSED], because the GDD only says "priced, with ratings" and never gave a formula. Appendix C lists every one. **Review it before building.**

### 0.3 Depends on

M0 (engine foundations), M1 (the slice) and M2 (bot simulator). The bot simulator is a hard dependency: M3a's survivability check and rating tests both run bots.

### 0.4 What changes for the player

| Before M3 | After M3 |
|---|---|
| One fixed dungeon setup | Choose a Contract, or author your own odds |
| No difficulty or reward information | Danger stars, reward multiplier and depth label on everything |
| Found exits do not exist | Rare exit rooms end a run early |
| Dungeon is only ever blind | Build a dungeon yourself, room by room, and play or save it |

### 0.5 Suggested build order

| Step | Work | Size |
|---|---|---|
| 1 | M3a WP1: config schema and validation | M |
| 2 | M3a WP2 and WP4: modules, devices, config-driven generator, found exits | L |
| 3 | M3a WP3: pricing and ratings | M |
| 4 | M3a WP7: survivability check | S |
| 5 | M3a WP5 and WP6: creator screens, contracts | L |
| 6 | M3a WP8 and M3a playtests | S |
| 7 | M3b: session engine, levers, doom | L |
| 8 | M3b: blueprint UI, seal, export, pre-generated play | L |
| 9 | M3b generation-only playtest (go / no-go) | S |

---

## 1. M3a: Config, Pricing and Contracts

### 1.1 Goal and question

**Question:** do priced probability choices create understandable trade-offs?

M3a produces a validated, saved dungeon configuration, live danger and reward ratings, a Contract board, and a config-driven blind generator. It does **not** yet make the act of generating entertaining; that is M3b.

### 1.2 Scope

**In:**
- `DungeonConfig` schema, validation, save and load
- Module modes Off, Plain and Custom
- Devices: 2d6 (exits) and weighted tables (everything else). Coin streak is used in M3b
- Pricing engine, budget, Danger Rating, Reward multiplier
- Survivability check by bot simulation
- Config-driven blind generator (replaces the hard-coded slice tables)
- Found exits
- Creator screens (odds-only authoring)
- Contract board with seven starter contracts
- Roll reveal setting

**Out:** Build Mode (M3b), combat, other devices, bets, Heat, reality bends, themes beyond Medieval, meta-progression, two-player.

### 1.3 Work packages

| WP | Name |
|---|---|
| WP1 | Config schema and validation |
| WP2 | Modules and devices |
| WP3 | Pricing and ratings |
| WP4 | Config-driven blind generator and found exits |
| WP5 | Creator screens |
| WP6 | Contracts and job board |
| WP7 | Survivability check |
| WP8 | Roll reveal and settings |

---

### 1.4 WP1: Config schema and validation

**M3a-R1.** Define `DungeonConfig`, versioned by `schema_version`. The engine must never read a value from a config that the schema does not define.

```yaml
schema_version: 1
id: trap_alley                    # slug, unique
name: Trap Alley
theme: medieval                   # only medieval exists in M3a
mode: contract                    # contract | custom
run:          {mode: plain}                     # hp, supplies, ri when custom
room_count:   {mode: plain}                     # value when custom
modules:
  exits:        {mode: plain, preset: balanced}
  room_type:    {mode: custom, weights: {empty: 20, supplies: 15, hazard: 35, loot: 25, anchor: 5, exit: 0}}
  supply_cache: {mode: plain}
  loot:         {mode: plain}
  hazard:       {mode: custom, damage_weights: {1: 20, 2: 30, 3: 35, 4: 15}}
  anchor:       {mode: plain}
briefing:     {show_theme: true, show_danger: true}
```

**Rules for the file:**
- A `plain` module must not carry custom fields. If it does, validation fails (prevents a silently ignored edit).
- **`computed:` is a recognized, reserved field name** (not an "unknown" field): a file may carry a `computed:` block (ratings, hash) for human readability, but the loader always **discards and recomputes** it rather than trusting it. A mismatch between a file's `computed:` block and the recomputed value is a warning, never an error. This also protects M7 from tampered files.
- **All other unknown fields are rejected**, not silently ignored, so a typo or an old field name fails loudly instead of being dropped.

**M3a-R2.** Provide `plain_config()` returning the **Standard** configuration (Section 1.6) and `slice_compat_config()` reproducing the M1 tables exactly, for regression (Section 1.13).

**M3a-R3.** Validation returns a list of issues, each with an ID, a path and a message. Errors block starting and saving. Warnings do not.

| ID | Level | Rule |
|---|---|---|
| CFG-01 | Error | `schema_version` supported |
| CFG-02 | Error | No unknown fields |
| CFG-03 | Error | `theme` exists (only `medieval`) |
| CFG-04 | Error | Module mode is allowed for that module (Section 1.5 matrix) |
| CFG-05 | Error | Plain module contains no custom fields |
| CFG-06 | Error | Every weight is an integer from 0 to 100 |
| CFG-07 | Error | Every weighted table has a total weight above 0 |
| CFG-08 | Error | `room_type.exit` weight is 5 or less |
| CFG-09 | Error | `room_count` from 6 to 30; `hp` 4 to 20; `supplies` 5 to 40; `ri` 150 to 450 in steps of 30 |
| CFG-10 | Error | Hazard mode `off` implies room-type hazard weight 0 (the editor sets it; a file that disagrees fails) |
| CFG-11 | Error | Anchor mode `off` implies room-type anchor weight 0 |
| CFG-12 | Error | **RI guardrail:** `T × new_room_cost + margin <= ri`, with margin 60 **[TUNABLE]** (GDD 11.7) |
| CFG-13 | Error | **Budget balance** is 0 or more (Section 1.7) |
| CFG-14 | Error | Survivability is not "Rejected" (Section 1.10) |
| CFG-15 | Warning | Cache, loot or hazard table is dominated by one entry (over 90% of weight) |
| CFG-16 | Warning | Survivability is "Punishing" or "Risky" |

**Error message format:** `CFG-06 modules.room_type.weights.hazard: 120 is above the maximum of 100`.

---

### 1.5 WP2: Modules and devices

**M3a-R4.** The generation pipeline has these modules. A module is a small object: a device, a table or number, a set of allowed edits, and a price function.

| Module | Modes allowed | Device | Custom edits |
|---|---|---|---|
| `run` | Plain, Custom | none | HP, Supplies, Integrity at start |
| `room_count` | Plain, Custom | none | planned rooms R0 |
| `exits` | Plain, Custom | 2d6 | pick a preset (free) |
| `room_type` | Plain, Custom | weighted | weight of each of six entries |
| `supply_cache` | Plain, Custom | weighted | weight of each of four entries |
| `loot` | Plain, Custom | weighted | weight of each of four entries |
| `hazard` | Off, Plain, Custom | weighted | weight of each of four damage entries |
| `anchor` | Off, Plain, Custom | none | pity per room and pity cap |

**Mode meanings:**
- **Off:** the feature does not exist (no hazard rooms, no anchors). Only `hazard` and `anchor` allow it.
- **Plain:** the locked default. Price is 0. No editing.
- **Custom:** the edits in the table above.

**M3a-R5. Default tables (Standard).** Values marked [CONFIRM] must be replaced by what your build does today.

| Table | Entries (weight) | Notes |
|---|---|---|
| room_type | empty 39, supplies 20, hazard 20, loot 15, anchor 5, exit 1 | Slice used empty 40 and no exit |
| supply_cache | Scraps +4 (35), Stock +8 (40), Cache +12 (20), Hoard +20 (5) | Average +8.0 |
| loot | Trinket 1 (40), Coins 2 (35), Jewels 4 (20), Relic 8 (5) | Average 2.3 **[CONFIRM]** |
| hazard | damage 1 (30), 2 (40), 3 (25), 4 (5) | Average 2.05 **[CONFIRM]** |
| anchor | restore +45 (fixed rule), pity +1 per room, cap +15 | |
| run | HP 10, Supplies 15, Integrity 300 | |
| room_count | 10 | Hidden from the player |

**M3a-R6. Exits presets.** The 2d6 exits device maps the dice total to a shape. Presets change only that mapping and are **free** in M3a **[PROPOSED]**.

| 2d6 total | Balanced (default) | Corridors | Sprawl |
|---|---|---|---|
| 2 | dead end | dead end | dead end |
| 3 | turn | turn | turn |
| 4 | turn | turn | straight |
| 5 | straight | turn | ahead + side |
| 6 | straight | straight | ahead + side |
| 7 | ahead + side | straight | left + right |
| 8 | left + right | straight | left + right |
| 9 | left + right | ahead + side | left + right |
| 10 | all three | left + right | all three |
| 11 | all three | left + right | all three |
| 12 | all three | all three | all three |

Average new exits per room: Balanced 1.72, Corridors 1.28, Sprawl 1.97. "Turn" picks left or right by a coin flip; "ahead + side" picks the side by a coin flip. **[OPEN]** Pricing exits presets is deferred until playtests show whether shape changes danger.

**M3a-R7. Device requirements.**
- `two_d6`: rolls two dice, returns the total and the mapped shape, and exposes both in the RollRecord.
- `weighted`: a table with integer weights and a mask; `probabilities()` normalizes.
- Both implement `RandomSource` (BUILD_SPEC §3.5) and log every roll.

---

### 1.6 The Standard configuration

`Standard Crypt` is the reference every price is measured against: all modules Plain, room_count 10, briefing showing theme and danger. Its NDP is 0 and its reward multiplier is 1.00. A test asserts this.

---

### 1.7 WP3: Pricing and ratings

This section is the core of M3a and is entirely **[PROPOSED]**. Every coefficient lives in `data/pricing.yaml` and is calibrated by simulation (Section 1.10), not by opinion.

**M3a-R8. Vocabulary.**

| Term | Meaning |
|---|---|
| **Points** | Currency of the creator screen |
| **Spend** | An edit that makes the dungeon easier or richer for the explorer. Costs points |
| **Earn** | An edit that makes the dungeon harder. Gives points |
| **Price of a module** `p` | Positive means spend, negative means earn |
| **NDP** (net danger points) | `NDP = −Σ p` over all modules. Positive means harder than Standard |
| **Slack** | Free points every creator starts with: **5** |
| **Balance** | `slack − Σ p`. Must never go below 0 |

**M3a-R9. Price functions.** Each module's price is measured against Standard.

| Module | Price `p` | Notes |
|---|---|---|
| `room_type` | `10 × (EVI_custom − EVI_standard)` | `EVI = Σ (weight_i ÷ total) × value_i`. Values: empty 0, supplies +2, hazard −2, loot +1, anchor +3, exit +3. `EVI_standard = 0.33` |
| `supply_cache` | `0.5 × (avg_yield_custom − 8.0)` | Priced at the default supply-room frequency; interaction with room_type is ignored |
| `loot` | `1.0 × (avg_value_custom − 2.3)` | |
| `hazard` | `2.0 × (2.05 − avg_damage_custom)` | More damage earns points |
| `anchor` | `(pity_per_room − 1) × 1.0 + (pity_cap − 15) × 0.05` | Only if `pity_per_room > 0`. If pity is 0, the price is `−1.0`. If the anchor module is Off, `p = 0` (the room-type price already covers it) |
| `room_count` | `−0.4 × (R0 − 10)` | Bigger dungeon earns points |
| `run.hp` | `0.5 × (hp − 10)` | |
| `run.supplies` | `0.125 × (supplies − 15)` | |
| `run.ri` | `(ri − 300) ÷ 30` | |
| `exits` | `0` | Presets are free in M3a |

**Consistency check behind these numbers.** One extra supply per room costs about 2.5 points whether bought through more supply rooms or bigger caches, and one HP of hazard damage costs about 2 points per hazard-room frequency. If simulation shows a lever is systematically cheaper than its effect, adjust `pricing.yaml`, not the formulas.

**M3a-R10. Ratings.**

- `NDP_rounded = floor(NDP + 0.5)`.
- **Danger Rating** by `NDP_rounded`:

| NDP rounded | Rating |
|---|---|
| −5 to −3 | ★ Gentle |
| −2 to +2 | ★★ Standard |
| +3 to +8 | ★★★ Hard |
| +9 to +14 | ★★★★ Brutal |
| +15 or more | ★★★★★ Nightmare |

- **Reward multiplier** `m = clamp(1 + 0.05 × NDP, 0.75, 2.00)`, shown to two decimals. Uses unrounded NDP.
- **Reward label** by `m`: under 0.90 Low, 0.90 to 1.10 Standard, 1.11 to 1.40 High, over 1.40 Very high.
- **Depth label** (does not reveal R0): Shallow 10 or fewer rooms, Medium 11 to 18, Deep 19 to 26, Abyssal 27 or more.
- **Score:** `score = round(loot × rooms_explored × m) + manual_bonus`. Death and collapse still score 0.

**M3a-R11.** The creator screen shows, per module, the price and the running totals. It shows **inputs, not just outputs**: a player must be able to see why a number changed.

**Worked example (Trap Alley).**

| Module | Change from Standard | Price `p` |
|---|---|---|
| room_type | hazard 35, loot 25, supplies 15, empty 20, anchor 5, exit 0 gives `EVI = 0.00` | `10 × (0.00 − 0.33) = −3.3` |
| hazard | damage weights 20/30/35/15 give average 2.45 | `2.0 × (2.05 − 2.45) = −0.8` |
| all others | Plain | 0 |
| **Total** | | `Σ p = −4.1`, so **NDP +4.1**, ★★★ Hard, multiplier **×1.21**, balance `5 + 4.1 = 9.1` |

---

### 1.8 WP4: Config-driven blind generator and found exits

**M3a-R12.** Replace every hard-coded table in the slice with tables read from the active config. With `slice_compat_config()`, the generator must reproduce the M1 behavior (Section 1.13, AC-01).

**M3a-R13. Generation algorithm.** Triggered the first time a door is opened. Room contents are decided at that moment and stored (invariant I3).

```
generate_room(state, from_room, dir):
  pos      = from_room.pos + dir
  entry    = opposite(dir)
  room     = new Room(pos)
  room.exits[entry] = from_room

  # 1. Forced reciprocal doors (loop rule)
  for each direction d around pos:
      neighbor = room_at(pos + d)
      if neighbor exists and neighbor has an OPEN door facing pos:
          link(room, d, neighbor)        # this door already leads here

  # 2. Exits roll (device: exits), relative to travel direction
  shape = roll(exits)
  for each concrete direction d in shape:
      if room.exits[d] already set: continue
      target = pos + d
      if room_at(target) exists:  room.exits[d] = WALL      # no new doors into old rooms
      else:                       room.exits[d] = OPEN

  # 3. Lifeline
  if explored_count < T and frontier_count(state) == 0:
      force one OPEN exit on room toward an empty cell (prefer straight)

  # 4. Room type (device: room_type, anchor pity applied)
  type = roll(room_type, anchor_weight = base + min(cap, per_room × rooms_since_anchor))

  # 5. Contents
  supplies -> roll(supply_cache); loot -> roll(loot); hazard -> roll(hazard)

  # 6. Bookkeeping
  rooms_since_anchor = 0 if type == anchor else rooms_since_anchor + 1
```

**The loop rule is a refinement of the slice [PROPOSED, CONFIRM current behavior].** A new room may only connect to an existing room through a door that room **already had**. Otherwise a generated room would add a door to a room the player has already mapped, which breaks persistence (I3) and makes the notebook lie. If the current build adds reciprocal doors to existing rooms, change it, and expect fewer loops.

**M3a-R14. Guardrails** (BUILD_SPEC §3.7): I1 lifeline, I2 homeward path, I3 persistence, I5 threshold fixed.

**M3a-R15. R0 and T in blind mode.** `R0 = room_count.value` (hidden). `T = clamp(round(0.4 × R0), 3, R0)`. Both are fixed at run start. Examples: R0 8 gives T 3; R0 10 gives 4; R0 12 gives 5; R0 25 gives 10; R0 30 gives 12.

**M3a-R16. Found exits.** A new room type `exit`.

- On entry: `! A stair climbs toward daylight. You can [X]tract here.`
- `Extract` is valid if the player is at the unsealed entrance **or** in an `exit` room. Extracting from an exit room needs no threshold and carries no extra penalty (GDD 13.5).
- An exit room counts as an ordinary explored room. It does not change T.
- Frequency is the `room_type.exit` weight (default 1, maximum 5).
- Notebook icon: `E`. The legend line gains `E exit`.
- Trying to extract at the sealed entrance prints `! The entrance is sealed.`

---

### 1.9 WP5: Creator screens

**M3a-R17.** Main menu gains: `1 Contracts`, `2 Custom dungeon`, `3 Build mode` (shown but disabled until M3b), `4 Continue`, `5 Settings`.

**Flow:** Custom dungeon starts from Standard, then loops through Pipeline, Module editor, and Summary until the player starts, saves or backs out.

**Screen A: Pipeline** (rows are modules; `Esc` goes back; every screen lists its keys on the last line)

```
┌ CUSTOM DUNGEON ────────────────────────────────────────────────────────┐
│ Balance 9.1   Danger ★★★ Hard (+4.1)   Reward x1.21                    │
│ Survivability (cautious bot, 200 runs): 58% Risky                      │
├────────────────────────────────────────────────────────────────────────┤
│ > 1 Run start     Plain   HP 10 · Supplies 15 · Integrity 300      0.0 │
│   2 Room count    Plain   10 rooms                                 0.0 │
│   3 Exits         Plain   balanced                                free │
│   4 Room types    Custom  hazard 35% · loot 25% · supplies 15%  earn 3.3│
│   5 Supply caches Plain   average +8                               0.0 │
│   6 Loot          Plain   average 2.3                              0.0 │
│   7 Hazards       Custom  average 2.45 damage                   earn 0.8│
│   8 Anchors       Plain   pity +1 per room, cap +15                0.0 │
├────────────────────────────────────────────────────────────────────────┤
│ Earn = harder dungeon, gives points. Spend = easier, costs points.     │
│ [↑↓] select [Enter] edit [M] mode [R] reset [S] save [P] play [Esc]    │
└────────────────────────────────────────────────────────────────────────┘
```

**Screen B: Table editor** (weighted modules)

```
┌ ROOM TYPES · weighted ────────────────────────────────────────────────┐
│ Weights are relative. Total 100.                       Price: earn 3.3 │
│                                                                        │
│   Empty     ▮▮▮▮▮▮▮▮▮▮        20   20%     (was 39)                    │
│   Supplies  ▮▮▮▮▮▮▮▮          15   15%     (was 20)                    │
│ > Hazard    ▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮  35   35%     (was 20)   value -2        │
│   Loot      ▮▮▮▮▮▮▮▮▮▮▮▮      25   25%     (was 15)                    │
│   Anchor    ▮▮▮               5    5%      (was  5)                    │
│   Exit      ·                 0    0%      (was  1)                    │
│                                                                        │
│ Hazard 20 -> 35: earns 2.4 points                                      │
│ [←→] entry [+/-] weight 1 [ ] ] weight 5 [0] zero [R] reset [Enter] ok │
└────────────────────────────────────────────────────────────────────────┘
```

Editor rules: a change updates the price line and header **immediately**, before Enter. Entries at their limits refuse the change with a one-line reason. `Esc` discards the edit.

**Screen C: Summary** (before Play or Save)

```
┌ SUMMARY ───────────────────────────────────────────────────────────────┐
│ Name: Trap Alley (edit)                                                │
│ Danger ★★★ Hard      Reward x1.21 (High)      Depth: Shallow           │
│ Points: earned 4.1 · spent 0.0 · slack 5.0 · balance 9.1               │
│ Survivability: 58% of cautious bot runs extract. Risky.                │
│ Checks: RI guardrail ok · Lifeline ok · Balance ok                     │
│ Warnings: none                                                         │
│ [P] play   [S] save   [Esc] back                                       │
└────────────────────────────────────────────────────────────────────────┘
```

**M3a-R18. UI rules.**
- The UI shows engine values only (BUILD_SPEC R2, R8). It never calculates a price.
- Fits 80x24. Errors appear on the summary with their `CFG-nn` ID.
- Survivability computes asynchronously and shows `calculating...` until ready (Section 1.10).
- Saving writes `configs/<slug>.yaml`. A name collision asks to overwrite or rename.
- **Briefing on start:** theme, Danger, Reward, Depth label, and the tag list (Section 1.11). Nothing about the layout or contents.

---

### 1.10 WP7: Survivability check

**M3a-R19.** `survivability(config, n=200, seed)` runs the **Cautious** bot (BUILD_SPEC §6.3) headless and returns the extraction rate.

| Cautious success | Label | Effect |
|---|---|---|
| 60% or more | Reasonable | none |
| 30% to 59% | Risky | warning CFG-16 |
| 10% to 29% | Punishing | warning CFG-16 |
| under 10% | Rejected | error CFG-14: cannot start or save |

**Requirements:**
- **M3a-R20.** 200 runs finish within 2 seconds for room counts up to 30 **[TUNABLE]**.
- **M3a-R21.** Results are cached by a hash of the validated config and the bot version, and recomputed only when either changes.
- **M3a-R22.** Deterministic for a given seed.
- **M3a-R23. Drift check** (CI): sort all shipped contracts by NDP; success rate must be non-increasing with NDP, with a 5 percentage point tolerance. If it fails, the pricing model is wrong, not the contracts.

The label matters more than the number. A ★★★★★ contract is allowed to be Punishing, since the Danger Rating already says it is brutal.

---

### 1.11 WP6: Contracts and job board

**M3a-R24. Contract file.** A contract is a config plus metadata.

```yaml
schema_version: 1
contract:
  id: trap_alley
  title: Trap Alley
  blurb: "The guild is paying triple for loot. It is also paying for the funerals."
  author: The Guild
config: { ...DungeonConfig... }
```

**M3a-R25. Board screen.** One row per contract, sorted by NDP ascending. Tags appear only when they are true for that contract, and a row shows at most three (The Last Pantry also has Crumbling).

```
┌ CONTRACT BOARD ────────────────────────────────────────────────────────┐
│ > Gentle Cellar     ★      x0.83  Shallow                              │
│   Standard Crypt    ★★     x1.00  Shallow                              │
│   Feast or Famine   ★★     x1.03  Shallow   Scarce food · Feast or famine│
│   Trap Alley        ★★★    x1.21  Shallow   Trap-heavy · Rich          │
│   Anchorless        ★★★    x1.22  Medium    No repairs · Crumbling     │
│   Deep Bones        ★★★★   x1.47  Deep      Long · Frail               │
│   The Last Pantry   ★★★★★  x1.82  Abyssal   Long · Frail · Scarce food │
├────────────────────────────────────────────────────────────────────────┤
│ "The guild is paying triple for loot. It is also paying for funerals." │
│ [↑↓] select   [Enter] accept   [Esc] back                              │
└────────────────────────────────────────────────────────────────────────┘
```

**Tags** are derived from the config, never written by hand:
Scarce food (supplies weight 10 or less), Feast or famine (cache average 11 or more), Trap-heavy (hazard 30 or more), No repairs (anchor 0), Long (R0 19 or more), Frail (HP 8 or less), Crumbling (Integrity 240 or less), Rich (loot 20 or more).

**M3a-R26. The seven starter contracts.** Fields not listed are Standard. Prices use the formulas in Section 1.7.

| Contract | Key changes from Standard | Σp | NDP | Rating | Multiplier | Depth |
|---|---|---|---|---|---|---|
| **Gentle Cellar** | R0 8; Supplies 20; room weights empty 49, supplies 20, hazard 10, loot 15, anchor 5, exit 1 | +3.425 | −3.4 | ★ Gentle | ×0.83 | Shallow |
| **Standard Crypt** | none | 0 | 0.0 | ★★ Standard | ×1.00 | Shallow |
| **Feast or Famine** | Supplies 10; room weights empty 49, supplies 10, hazard 20, loot 15, anchor 5, exit 1; cache weights 10/30/35/25 (average 12.0) | −0.625 | +0.6 | ★★ Standard | ×1.03 | Shallow |
| **Trap Alley** | room weights empty 20, supplies 15, hazard 35, loot 25, anchor 5, exit 0; hazard damage 20/30/35/15 | −4.1 | +4.1 | ★★★ Hard | ×1.21 | Shallow |
| **Anchorless** | R0 12; Integrity 240; anchor Off; room weights empty 44, supplies 20, hazard 20, loot 15, anchor 0, exit 1 | −4.3 | +4.3 | ★★★ Hard | ×1.22 | Medium |
| **Deep Bones** | R0 25; HP 8; Supplies 10; room weights empty 42, supplies 20, hazard 20, loot 15, anchor 3, exit 0; hazard damage 20/30/35/15 | −9.325 | +9.3 | ★★★★ Brutal | ×1.47 | Deep |
| **The Last Pantry** | R0 30; HP 6; Supplies 8; Integrity 240; room weights empty 50, supplies 10, hazard 25, loot 12, anchor 3, exit 0; cache weights 20/30/30/20 (average 10.8); hazard damage 20/30/35/15 | −16.475 | +16.5 | ★★★★★ Nightmare | ×1.82 | Abyssal |

Multipliers are accurate to ±0.01 (rounding). Every contract must pass validation, including the RI guardrail. **The Last Pantry is provisional:** if the Cautious bot succeeds under 10% it is Rejected. In that case raise its HP to 8 (a small NDP loss) before shipping, and do not lower the rating bands.

**M3a-R27.** Contracts live in `data/contracts/` and load like any data file. Adding a contract needs no code change. All seven are available from the first run; unlock gating arrives in M6.

**M3a-R28. Run records.** `runs.jsonl` gains `config_id`, `ndp`, `danger`, `reward_multiplier` (BUILD_SPEC §3.9).

---

### 1.12 WP8: Roll reveal and settings

**M3a-R29. Settings screen:**

| Setting | Values | Default |
|---|---|---|
| Animation | off, fast, normal | normal |
| Show rolls | off, on | off |

**Door-open reveal.** One line before the room appears: `The door groans open...`, held for 0.4 s (normal) or 0.15 s (fast), and skipped when animation is off.

**Show rolls.** After the room text, one line per roll made for that room, for example:
`[exits 2d6: 4+3=7 → ahead and one side] [room type: supplies] [cache: stock +8]`.
This helps players learn the devices and helps debugging. It shows results only, never odds that would leak unrevealed rooms.

Cosmetic randomness (animation) uses a separate `ui` stream and is never written to the roll log (determinism I8).

---

### 1.13 Acceptance criteria

| ID | Criterion |
|---|---|
| M3a-AC-01 | With `slice_compat_config()` and 20 golden seeds, the event hash matches the recorded M1 hash (regression). **This requires M1 golden transcripts to be recorded first** |
| M3a-AC-02 | Standard Crypt has NDP exactly 0 and multiplier 1.00 |
| M3a-AC-03 | Each shipped contract's NDP and multiplier match Section 1.11 within ±0.01 |
| M3a-AC-04 | For every module, applying an edit and then its inverse returns the price to 0 |
| M3a-AC-05 | Fifteen invalid fixtures each produce the expected `CFG-nn` IDs, paths and messages |
| M3a-AC-06 | A config with balance below 0 cannot start or save (CFG-13) |
| M3a-AC-07 | The RI guardrail rejects R0 30 with Integrity 150 (CFG-12) |
| M3a-AC-08 | A `computed:` block in a loaded file is ignored and recomputed, and a mismatch raises a warning |
| M3a-AC-09 | Property test: 1,000 seeds on each contract never violate I1, I2, I3 or I5 |
| M3a-AC-10 | Property test: existing rooms' exit lists never change during generation |
| M3a-AC-11 | Loop rule: a new room facing an existing room's open door always gets the reciprocal exit; a new room never creates a door on an existing room |
| M3a-AC-12 | Found exit: `Extract` works immediately in an exit room, does not change T, and prints the entrance-sealed message elsewhere |
| M3a-AC-13 | Survivability: 200 runs in 2 s or less, deterministic, cached by config hash |
| M3a-AC-14 | Drift check passes across all shipped contracts (Section 1.10) |
| M3a-AC-15 | Every screen renders at 80x24; values on screen equal engine output (a test compares them) |
| M3a-AC-16 | With Show rolls on, the printed dice match the roll log exactly |
| M3a-AC-17 | Changing animation never changes the roll log |

---

### 1.14 Playtest plan and exit criteria

**Test A: Reading the ratings (Contracts).** 5 players who have not seen the pricing. Show the board with four contracts (Gentle Cellar, Standard Crypt, Trap Alley, Deep Bones). Ask them to rank them by expected difficulty before playing. Each plays two of them.
- Pass: at least 4 of 5 rank Gentle Cellar easiest and Deep Bones hardest.
- Pass: at least 3 of 5 can describe, in one sentence, how two contracts *felt* different.

**Test B: Authoring.** 5 players, 10 minutes on the Custom screen. Task: "Make a dungeon harder than Standard that you think you could still survive."
- Observe: do they find the Balance number? do they try to spend everything on ease? do they discover that earning points lets them spend elsewhere?
- Pass: at least 4 of 5 produce a config with NDP between +1 and +9.
- Pass: at least 3 of 5 can say why their points ran out or why they earned more.
- Log every confusion with the price display.

**Exit criteria for M3a:** all acceptance criteria pass; Test A and B pass; the drift check passes; contract numbers are updated in `pricing.yaml` from simulation where the model missed. If Test A fails, the ratings are not readable. Fix the presentation before touching the math.

### 1.15 Risks and decisions needed

| Risk | Mitigation |
|---|---|
| The pricing model is a guess | All coefficients are data; the drift check and bot simulation calibrate them |
| Players ignore the numbers and click randomly | Test B measures it; keep the summary screen short |
| Exits presets change danger but are free | Watch sim results by preset; price them in a later revision if needed |
| The loop-rule change reduces loops | Measure loop frequency in the sim; add an "extra loop door" option later if the map feels too tree-like |

**Decisions needed before building** are collected in Appendix C.

---

## 2. M3b: Build Mode (the Generation Game)

### 2.1 Goal and question

**Question:** is building a dungeon room by room, with something at stake at every roll, fun on its own?

M3b turns a valid config into a **pre-generated dungeon** that the creator builds step by step. Every step involves a roll, a small decision and a price. The output is a fixed dungeon that can be played immediately (practice) or saved as a `.dungeon` file (handed over in M7).

**This is a go / no-go milestone.** If the generation-only playtest (Section 2.14) fails, adding devices in M4 will not fix it (GDD 6). Stop and redesign the levers first.

### 2.2 Scope

**In:**
- Build session engine and ledger
- The build loop: choose a door, roll exits, roll room type, auto-roll contents
- Levers: Tilt, Nudge, Reroll, Dare (coin streak), Doom relief
- Doom track and termination
- Seal step: validation, survivability, rating
- Blueprint UI and reveal animation
- Auto-fill
- `.dungeon` export and import
- Pre-generated play path and practice mode

**Out:** bets, Heat, cascades, other devices (M4); layout algorithms (M8); handing files between two players, briefing rules and Favor (M7).

### 2.3 How a build works

```
  Config (from M3a) ──► Start build ──► pick a door ──► ROLL EXITS ──► ROLL ROOM TYPE
       │                                     ▲            (nudge/reroll)   (tilt/reroll)
       │ balance = lever pool                │                                  │
       │                                     │                          contents auto-roll
       │                                     │                                  │
       │                                     └────── place room ◄───────────────┘
       │                                       (doom, ledger, blueprint update)
       │
       └──► at N rooms, or doom full, or creator seals ──► SEAL ──► validate ──► rate ──► save / play
```

The creator sees the **whole blueprint** as it grows. The explorer, later, sees nothing. The tension is in the rolls, not in hidden information.

### 2.4 Data model

```yaml
BuildSession:
  id, seed, config            # config snapshot, validated, never edited during a build
  streams: {exits, room_type, supply, loot, hazard, build}
  build_goal_rooms: N         # config.room_count.value — a STOPPING GOAL for the build loop, NOT R0.
                               # R0 is computed at Seal from the actual reachable rooms (Section 2.8, M3b-R11,
                               # step 3). If doom forces an early seal, R0 and T are smaller than planned;
                               # this is intended and matches the GDD (R0 = actual reachable count at run start).
  rooms: {id: Room}           # includes the entrance
  frontier: [door ids]        # OPEN doors: {room, dir}
  rooms_placed: int           # excluding the entrance
  pity: {rooms_since_anchor}
  doom: {value, limit: 6, relief_used: 0}
  levers: {rerolls_used: 0, dares_used: 0}
  ledger: [LedgerEntry]
  balance: float              # derived from the ledger, never stored separately
  phase: idle | door_chosen | exits_rolled | type_rolled | dare_open | sealed
  step: {door, exits_result, type_result, pending_levers}
  log: [RollRecord]           # includes discarded results

LedgerEntry:
  n, kind: config | nudge | reroll | tilt | dare_bank | doom_relief
  points: float               # positive = spend, negative = earn (same sign as price p)
  balance_after: float
  context: {room, dir, roll_n}
```

**Balance is derived:** `balance = slack − Σ ledger.points`. The first ledger entry is `config` with `points = Σ p` from M3a. Any lever that would take the balance below 0 is disabled with a reason.

### 2.5 Requirements: the build loop

**M3b-R1. Start.** A build starts only from a config with no errors (Section 1.4). Choose a seed (random or typed). `build_goal_rooms = R0_planned` (the config's room_count value). This is a **goal**, not the final `R0` — see the note above. The current **balance carries over as the lever pool.** A config that earned points is allowed more control; this is the trade between harder odds and steering power.

**M3b-R2. Entrance.** The entrance sits at (0,0). Its exits are rolled with the exits device as if the creator had arrived from the south. A "dead end" result is re-rolled for free (log `free_reroll: entrance_needs_exit`).

**M3b-R3. Step flow.** One step creates one room.

| # | Action | Notes |
|---|---|---|
| 1 | **Choose a door.** Any OPEN door on any placed room | Cursor starts on the newest open door |
| 2 | **Exits roll.** The loop rule from Section 1.8 applies first (forced reciprocal doors), then the exits device rolls the shape | Levers after the roll: Nudge, Reroll |
| 3 | **Room-type roll** with anchor pity applied | Lever before the roll: Tilt. After: Reroll |
| 4 | **Contents auto-roll** (cache, loot value, hazard damage) | No levers |
| 5 | **Place the room.** Update frontier, doom, ledger, blueprint | |

A step is committed only after the player accepts the room-type result. Nothing can be undone after that (commitment, GDD 6.4).

**M3b-R4. Exits shape versus the map.** After the exits roll, exits that would point into an existing room without a facing open door become walls, and the rest become OPEN doors (same rules as the blind generator). Lifeline (I1) is enforced during the build: while `rooms_placed < T_planned`, if the frontier would become empty the last exit is forced open.

**M3b-R5. Every roll reveals** the table, the effective weights (after tilt, pity and mask), the result and the levers available, before the player accepts. A committed result cannot change silently.

---

### 2.6 Requirements: levers

All costs below are **[PROPOSED] [TUNABLE]**. Costs are in points and come out of the balance.

| Lever | When | Effect | Cost |
|---|---|---|---|
| **Tilt** | Before a room-type roll | Double or halve **one** entry's weight for this roll only | 1. Once per roll |
| **Nudge** | After an exits roll | Shift the 2d6 total by ±1 (stays within 2 to 12); the shape is remapped | 1 for the first nudge, 2 for the second. Max 2 per roll |
| **Reroll** | After an exits roll or room-type roll (not contents) | Discard the result and roll again. The new result is final for that roll | `min(5, 1 + rerolls_used)`. Once per roll |
| **Dare** | After placing a room; see below | Coin-streak gamble | Free to start; earns or forfeits points |
| **Doom relief** | Any time between steps | Doom −1 | 2. Max 2 per build |

**M3b-R6. No free rerolls.** Every discarded result stays in the roll log with `discarded: true` and the lever that discarded it. Reroll cost rises with every reroll in the whole session (1, 2, 3, 4, 5, then stays at 5).

**M3b-R7. Ledger.** Every lever writes a ledger entry. The ledger plus the config price must reproduce the balance exactly.

**M3b-R8. The Dare (coin streak device).** A push-your-luck lever that trades danger for points. **[PROPOSED]**

Availability: after a room is placed, on any OPEN door of that room, at most **3 dares per build**, and only once `rooms_placed >= 3` and `rooms_placed < build_goal_rooms − 1`. Unavailable if the hazard module is Off.

```
Dare:
  streak k = 0, unbanked = 0
  loop:
    flip a fair coin (stream: build)
    HEADS:
        generate a Dare room through the door:
            type forced to hazard (damage rolled normally), exits rolled with no levers,
            contents auto-rolled, counts toward the room budget
        k += 1;  unbanked += k
        creator chooses:  BANK  or  FLIP AGAIN
            BANK  : balance += unbanked (ledger: dare_bank); dare ends
            FLIP AGAIN: continue on the Dare room's first OPEN door
                        (if it has none, BANK is forced)
    TAILS:
        the door being dared becomes a WALL
        unbanked points are forfeited
        doom += 1
        dare ends (any Dare rooms already placed stay)
  if the room budget is reached mid-streak: unbanked is banked automatically
```

- The k-th consecutive heads is worth k points, so a streak of 1, 2, 3 banks 1, 3, 6 points.
- Each heads adds a real Hazard room, so the dungeon really is harder; the points are the payment.
- **Push-your-luck math:** flipping again is favorable after one heads, neutral after two, and unfavorable after three or more. That makes "flip once more?" a real decision.
- Tails costs points (the forfeited streak) and one doom, but the hazard rooms remain. That is the sting.

**Design note:** the Dare is the most speculative piece of M3. If the playtest shows it is confusing or dominates play, cut it (Section 2.14). The rest of Build Mode must still work without it.

---

### 2.7 Requirements: doom track

**M3b-R9.** A track from 0 to a limit of **6** **[TUNABLE]**.

| Event | Doom |
|---|---|
| A Hazard room is placed from a room-type roll (not from a Dare) | +1 |
| An exits roll of "dead end" is accepted | +1 |
| Dare tails | +1 |
| Doom relief (pay 2 points) | −1, max twice per build |

- When doom reaches the limit **and** `rooms_placed >= 6`, the build ends immediately: `! The build destabilizes. The dungeon is sealed as it stands.` The dungeon is then sealed with fewer rooms than planned.
- While `rooms_placed < 6`, doom is capped at `limit − 1`, so a build can never end with too few rooms.
- Typical builds reach doom 2 to 4. Hazard-heavy configs and dares push toward the limit. That coupling is intended.

---

### 2.8 Requirements: termination and sealing

**M3b-R10. A build ends when** `rooms_placed == build_goal_rooms`, or doom forces the end (Section 2.7), or the creator chooses **Seal** with `rooms_placed >= 6`. A manual Seal that would put the balance below 0 (because a shorter dungeon is easier, Section 1.7) is blocked with the reason and the amount.

**M3b-R11. Seal step.**

1. Every remaining OPEN door becomes a WALL.
2. Assert every placed room is connected to the entrance.
3. **`R0` is computed here, from the actual sealed map** — it is `rooms reachable from the entrance, not counting the entrance`, counted over whatever got built (which may be fewer than `build_goal_rooms` if doom forced an early seal). `T = clamp(round(0.4 × R0), 3, R0)`. Both are fixed for any run on this dungeon from this point on. **`R0` is never the planned goal; it is always the built result.**
4. Check the RI guardrail (CFG-12) with the real `T` and the config's Integrity.
5. Run **survivability on this exact map** (`survivability_map`): 200 Cautious-bot runs on the fixed dungeon. Labels and thresholds as in Section 1.10.
6. Rate it (Section 2.9). Build the recap.

**Unwinnable builds.** If survivability is Rejected, the dungeon cannot be played or exported. The creator may view it and start a new build. This is rare, because the config already passed the odds-level check, but a very unlucky build is possible.

**M3b-R12. Rating a built dungeon.**

```
NDP_built = NDP_config(with the actual R0 in the room_count term)
            − (points spent on Tilt, Nudge, Reroll, Doom relief)
            + (points banked from Dares)
```

Danger Rating and reward multiplier then follow Section 1.7 exactly. So steering the dungeon with levers lowers the reward; harder odds and banked dares raise it. Recap numbers must equal the engine's (BUILD_SPEC R8).

---

### 2.9 Presentation

**Blueprint screen.**

```
┌ BUILD · Trap Alley (draft) ───────── Room 7/12   Doom ▮▮▯▯▯▯ 2/6 ────┐
│ Balance 7.0    Next reroll costs 2    Dares 0/3                      │
├──────────────────────────────────────────────────────────────────────┤
│        [!]───[$]                                                     │
│         │                                                            │
│  [+]───[.]───[@]───[.]···                                            │
│         │       ·                                                    │
│        [!]                                                           │
│                                                                      │
│  @ entrance  . empty  + supplies  ! hazard  $ loot  * anchor  E exit │
│  · open door                                                         │
├──────────────────────────────────────────────────────────────────────┤
│ Choose a door: [arrows/Tab] cursor  [Enter] expand  [D] dare         │
│ [A] auto-fill  [O] doom relief (2)  [Z] seal  [Q] quit               │
└──────────────────────────────────────────────────────────────────────┘
```

**Roll screen** (exits roll shown; the room-type roll looks the same with a wheel-style list):

```
┌ ROOM 7 · EXITS ─────────────────────────────────── Balance 7.0 ─────┐
│ You open the north door of the Damp Cellar...                        │
│                                                                      │
│              2d6:   [ 4 ] [ 3 ]   =   7                              │
│              Result: ahead and one side                              │
│                                                                      │
│ [Enter] accept   [N] nudge ±1 (1 pt)   [R] reroll (2 pts)            │
└──────────────────────────────────────────────────────────────────────┘
```

```
┌ ROOM 7 · ROOM TYPE ───────────────────────────────── Balance 6.0 ────┐
│ Empty 20 · Supplies 15 · Hazard 35 · Loot 25 · Anchor 5 (+2 pity)    │
│ Tilt this roll?  [T] double/halve one entry (1 pt)   [Enter] roll    │
│                                                                      │
│    Trap... Trap... Loot?... Trap.                                    │
│    Result: HAZARD (damage 3)                                         │
│ [Enter] accept   [R] reroll (2 pts)                                  │
└──────────────────────────────────────────────────────────────────────┘
```

**M3b-R13. Reveal timing.**
- Dice: three flicker frames, then the result.
- Weighted rolls: cycle through entries, slowing at the end, then land. The last entry passed is shown as a near miss.
- Frames: 8 at 60 ms (fast); 12 with the last three at 250, 400, 600 ms (normal); instant when animation is off.
- Cosmetic randomness uses the `ui` stream and is **not** logged (I8).
- Every screen states plainly what each lever costs. No hidden odds.

**M3b-R14. Auto-fill.** `A` completes the remaining rooms with no levers and no dares, taking the **oldest** OPEN door each time, until `build_goal_rooms` or doom forces the end. It shows a compact summary of what it rolled. Ledger unchanged. **[PROPOSED]** Builds of 20+ rooms would otherwise be too long, and auto-fill also lets the creator invest levers early and coast after.

**Recap screen** after sealing:

```
┌ BUILD COMPLETE · Trap Alley ───────────────────────────────────────┐
│ 12 rooms · seed 88231 · T (hidden from explorer) = 5               │
│ Danger ★★★ Hard (+4.6)   Reward x1.23   Depth: Medium              │
│ Points: config +4.1 · levers -1.5 spent · dares +2.0 banked        │
│ Survivability on this map: 61% Reasonable                          │
│ Rooms: 3 supplies · 4 hazard · 3 loot · 1 anchor · 0 exit · 1 empty│
│ [P] play it now (practice)  [E] export  [B] build another  [D] discard│
└────────────────────────────────────────────────────────────────────┘
```

---

### 2.10 The dungeon file

Export writes `dungeons/<slug>.dungeon`, a JSON file. **M3b owns this schema.** M7 adds hand-off rules, briefing options and a result file on top of it.

```json
{
  "format": "unstable-depths.dungeon",
  "schema_version": 1,
  "id": "trap-alley-88231",
  "name": "Trap Alley",
  "author": "designer",
  "created": "2026-09-21T12:00:00Z",
  "builder_version": "M3b",
  "seed": 88231,
  "config": { "...DungeonConfig snapshot..." },
  "entrance": {"x": 0, "y": 0},
  "rooms": [
    {"id": "r0", "x": 0, "y": 0, "type": "entrance",
     "exits": {"N": "r1", "E": null, "S": null, "W": null}, "contents": {}},
    {"id": "r1", "x": 0, "y": 1, "type": "supplies",
     "exits": {"N": null, "E": "r2", "S": "r0", "W": null},
     "contents": {"cache": "stock", "amount": 8}}
  ],
  "ledger": [ {"n": 1, "kind": "config", "points": -4.1, "balance_after": 9.1} ],
  "build_log": [ "...RollRecords, including discarded..." ],
  "ratings": {"ndp": 4.6, "danger": 3, "reward_multiplier": 1.23, "depth": "Medium",
              "survivability": {"bot": "cautious", "n": 200, "success": 0.61, "label": "Reasonable"}},
  "briefing": {"show_theme": true, "show_danger": true},
  "content_hash": "sha256:..."
}
```

**Contents by type:** supplies `{cache, amount}`; loot `{value}`; hazard `{damage}` (`{enemy}` from M3.5); anchor `{}`; exit `{}`; empty `{}`.

**M3b-R15. Hash.** `content_hash` is the SHA-256 of the canonical JSON (sorted keys, no whitespace) of everything except `content_hash` and `ratings`.

**M3b-R16. Import validation.** Load fails with a specific message if any of these fail:

| ID | Rule |
|---|---|
| BLD-01 | `format` and `schema_version` supported |
| BLD-02 | `content_hash` matches |
| BLD-03 | Room ids unique; coordinates unique; entrance at its declared position |
| BLD-04 | Exits are reciprocal (a link from A to B exists in both directions) |
| BLD-05 | Every room is reachable from the entrance |
| BLD-06 | Room types and contents are valid for their type |
| BLD-07 | The embedded config validates (Section 1.4) |
| BLD-08 | The RI guardrail holds for the recomputed `T` |
| BLD-09 | The ledger reproduces the recorded balance (warning if not) |

The `ratings` block is always **recomputed** on load. A mismatch is a warning, never trusted.

---

### 2.11 Pre-generated play and practice mode

**M3b-R17. `PregenSource`.** Implements the same interface as the blind generator, but `open_door` returns the stored room and generates nothing. Everything else is unchanged: threshold, Integrity, notebook, stale rooms, scoring.

- `R0` and `T` come from the file (recomputed) and are fixed at run start (I5).
- Runtime changes (spent supplies, looted loot, Integrity effects that change exits) live in **run state overlays**. The file is never modified.
- No `RoomGenerated` events are emitted; `RoomEntered` is.

**M3b-R18. Practice mode.** Choosing `[P] play it now` on the recap starts the dungeon with `mode: practice`. The creator knows the map, so this is a test run: the run record is written with `mode: practice` and does **not** count toward score records or later Shards (M6). The notebook still works as normal. The screen says: `You know this map. This run does not count.` **[PROPOSED]**

**M3b-R19. Loading.** Main menu `6 Load dungeon` lists files in `dungeons/`, validates them (Section 2.10), shows the briefing (theme and danger by default) and starts a `mode: pregen` run.

---

### 2.12 Acceptance criteria

| ID | Criterion |
|---|---|
| M3b-AC-01 | Export then import gives identical rooms, exits, contents, `R0`, `T` and `content_hash` |
| M3b-AC-02 | Same seed plus the same scripted creator choices gives an identical `.dungeon` hash |
| M3b-AC-03 | Ledger integrity: for 1,000 random choice scripts, the ledger reproduces the balance and it never goes below 0 (except a doom-forced seal, Section 2.8) |
| M3b-AC-04 | Reroll costs follow 1, 2, 3, 4, 5, 5 across a session; every discarded result is in the log with `discarded: true` |
| M3b-AC-05 | Nudge and Tilt cost and limits (2 nudges, 1 tilt per roll) are enforced; disabled levers show the reason |
| M3b-AC-06 | Loop rule: forced reciprocal doors created; no door ever added to an existing room; exits reciprocal at seal (BLD-04) |
| M3b-AC-07 | Doom: increments as in Section 2.7; forced end only at `doom >= 6` and `rooms_placed >= 6`; capped below the limit before 6 rooms |
| M3b-AC-08 | Dare: with a scripted RNG, heads pay 1, 2, 3 and bank correctly; tails forfeits the unbanked amount, adds doom, and leaves Dare rooms in place |
| M3b-AC-09 | Auto-fill reaches the target or a doom end with the ledger unchanged |
| M3b-AC-10 | Seal: all OPEN doors become walls; all rooms connected; `R0` and `T` correct; guardrail enforced |
| M3b-AC-11 | Property test: 1,000 builds per shipped config never violate I1, I2, I3 or I5 |
| M3b-AC-12 | Ratings on the recap equal the engine's result for `NDP_built` (a test compares them) |
| M3b-AC-13 | Pre-generated play shows contents identical to the file, emits no `RoomGenerated` events, and never mutates the file |
| M3b-AC-14 | `survivability_map` runs 200 bots in 3 s or less on a 30-room dungeon |
| M3b-AC-15 | Every build screen renders at 80x24, including a 30-room blueprint via scrolling |
| M3b-AC-16 | Changing animation never changes the roll log or the dungeon |
| M3b-AC-17 | Practice runs are recorded with `mode: practice` and excluded from score records |

---

### 2.13 Metrics logged per build

`builds.jsonl`, one line per completed or abandoned build:

```yaml
build_id, seed, config_id, build_goal_rooms, rooms_placed, outcome: sealed | doom | abandoned
steps, duration_s, avg_seconds_per_step
levers: {tilt, nudge, reroll, dare_attempts, dare_heads, dare_banked, doom_relief}
balance_start, balance_end, doom_end
ndp_built, danger, reward_multiplier, survivability
auto_fill_used: bool, auto_fill_from_room
exported: bool, played_practice: bool
```

---

### 2.14 Playtest plan and go / no-go (generation only)

**Setup.** 5 players, not previously exposed to the pricing. A one-page card explains: points, balance, levers, doom, dare. Each builds up to three 12-room dungeons in one sitting. No exploring required; the goal is to test generation on its own.

**Observer records:** time per step; how often each lever is used; hesitations before accepting a result; audible or visible reactions at reveals; whether they build a second and third dungeon without being asked; what they say about the Dare.

**Survey (1 to 5), after the session:**
1. The rolls felt exciting.
2. My choices mattered.
3. I understood what things cost.
4. I would build another dungeon.

**Pass criteria (all required):**

| Measure | Pass |
|---|---|
| Players who build a second dungeon unprompted | at least 3 of 5 |
| Mean score for "the rolls felt exciting" | 3.5 or more |
| Mean score for "my choices mattered" | 3.5 or more |
| Players who use at least one paid lever | at least 4 of 5 |
| Players who attempt a Dare | at least 3 of 5 |
| Players who can state a lever's cost from memory | at least 4 of 5 |

**If it fails:** classify why.

| Symptom | Likely cause | First fix |
|---|---|---|
| Excitement below 3, choices matter high | Reveals are flat | Improve reveal pacing and near-miss display |
| Excitement low, choices matter low | Levers do not change outcomes enough | Raise the effect of Tilt and Nudge before changing costs |
| Players skip to auto-fill | Manual steps are too slow | Cut interactive rolls per room from two to one |
| Nobody uses Dares | Too risky or too confusing | Halve the risk (tails forfeits half) or cut the Dare |
| Players do not understand costs | Presentation | Simplify the header; show lever costs only when relevant |

If nothing works after two iteration rounds, treat generation-as-a-game as unproven and rethink before M4.

**Exit criteria for M3b:** all acceptance criteria pass, the playtest passes (or the failure is diagnosed and M4 is re-planned), and the GDD playtest log records the results.

### 2.15 Risks

| Risk | Mitigation |
|---|---|
| Builds take too long | Auto-fill; only two interactive rolls per room; target 12 rooms in about 8 minutes |
| Levers feel like bookkeeping | Playtest table above; costs are small integers; the header shows only what matters |
| The Dare dominates or confuses | Cap at 3 per build; cut it if the playtest says so |
| Balance-as-lever-pool creates degenerate play (earn points, then buy safety) | It nets to the same NDP, so the reward multiplier stays honest. Watch for it in playtests |
| Blueprint does not fit large dungeons | Viewport and scrolling; M8 adds full scaling |
| The creator's knowledge makes "practice" trivial | Practice runs do not count; the real test is another player (M7) |

---

## 3. Appendices

### Appendix A: Constants added to `rules.yaml` and `pricing.yaml`

```yaml
# rules.yaml additions
config:
  slack_points: 5
  ri_guardrail_margin: 60
  room_count: {min: 6, max: 30, default: 10}
  hp:         {min: 4, max: 20, default: 10}
  supplies:   {min: 5, max: 40, default: 15}
  ri:         {min: 150, max: 450, step: 30, default: 300}
  exit_weight_max: 5
survivability:
  bot: cautious
  runs: 200
  labels: {reasonable: 0.60, risky: 0.30, punishing: 0.10}   # below 0.10 = rejected
  drift_tolerance: 0.05
ratings:
  bands: [[-99, -3, 1, Gentle], [-2, 2, 2, Standard], [3, 8, 3, Hard], [9, 14, 4, Brutal], [15, 99, 5, Nightmare]]
  reward: {per_ndp: 0.05, min: 0.75, max: 2.0}
  depth_labels: [[0, 10, Shallow], [11, 18, Medium], [19, 26, Deep], [27, 99, Abyssal]]
build:
  min_rooms: 6
  doom_limit: 6
  max_dares: 3
  dare_min_rooms: 3
  doom_relief: {cost: 2, max: 2}
  levers: {tilt: 1, nudge: [1, 2], reroll_cap: 5}
  reveal_ms: {fast: 60, normal_tail: [250, 400, 600]}

# pricing.yaml
room_type_values: {empty: 0, supplies: 2, hazard: -2, loot: 1, anchor: 3, exit: 3}
room_type_k: 10
standard: {evi: 0.33, cache_avg: 8.0, loot_avg: 2.3, hazard_avg: 2.05, pity_per_room: 1, pity_cap: 15, rooms: 10, hp: 10, supplies: 15, ri: 300}
factors: {cache: 0.5, loot: 1.0, hazard: 2.0, pity_per_room: 1.0, pity_cap: 0.05, pity_off: -1.0, room: -0.4, hp: 0.5, supplies: 0.125, ri_per_step: 1.0}
```

### Appendix B: Error and message catalogue

| Range | Meaning |
|---|---|
| `CFG-01` to `CFG-16` | Config validation (Section 1.4) |
| `BLD-01` to `BLD-09` | Dungeon file validation (Section 2.10) |
| System messages | Sealed entrance: `! The entrance is sealed.`; exit room: `! A stair climbs toward daylight. You can [X]tract here.`; build end by doom: `! The build destabilizes. The dungeon is sealed as it stands.`; practice: `You know this map. This run does not count.` |

### Appendix C: Decisions register

Each item has a **recommended default**. If you approve the defaults, nothing else is needed before building.

| # | Item | Tag | Recommended default |
|---|---|---|---|
| 1 | Pricing model: room-type values, price factors, formulas (Section 1.7) | PROPOSED | Approve as written; calibrate by simulation |
| 1b | **Letting the creator author starting HP and Supplies at all** (not just Integrity). The GDD only confirms Integrity as a config-driven start value (GDD 9.4, 11.6); authoring HP/Supplies is a new idea introduced here, not something the GDD asked for | PROPOSED, separate from item 1 | Approve as a small, capped range (Section 1.4, CFG-09), or cut it and keep HP/Supplies fixed at the slice values (10/15) if you'd rather not open that door yet |
| 2 | Slack of 5 points, rating bands, reward multiplier `1 + 0.05 × NDP` (clamped 0.75 to 2.0) | PROPOSED | Approve |
| 3 | Exits presets are free (Balanced, Corridors, Sprawl) | PROPOSED | Approve; revisit after playtests |
| 4 | Loop rule: new rooms only connect through doors that already exist | PROPOSED | Approve (it protects notebook truthfulness). Confirm what the current build does |
| 5 | Depth is shown as a label, not a room count | PROPOSED | Approve |
| 6 | The seven starter contracts and their values | PROPOSED | Approve; The Last Pantry may need HP 8 |
| 7 | Survivability thresholds; Rejected below 10% | PROPOSED | Approve |
| 8 | Found exit default weight 1, maximum 5 | PROPOSED (GDD said about 1 to 2%) | Approve |
| 9 | Balance is the Build Mode lever pool | PROPOSED | Approve |
| 10 | Lever costs: Tilt 1, Nudge 1 or 2, Reroll 1 to 5, Doom relief 2 | PROPOSED | Approve; tune in playtests |
| 11 | The Dare mechanic (Section 2.6) | PROPOSED | Approve, but cut it if the playtest says so |
| 12 | Doom track limit 6 and its triggers | PROPOSED | Approve |
| 13 | Unwinnable builds cannot be played or exported | PROPOSED | Approve |
| 14 | Auto-fill | PROPOSED | Approve |
| 15 | Practice mode does not count toward scores | PROPOSED | Approve |
| 16 | `R0` does not count the entrance | PROPOSED clarification | Approve |
| 17 | Show rolls setting | PROPOSED | Approve |
| 18 | Rest values, hazard damage, loot values, manual bonus, tier 1 grey-out frequency, key bindings | CONFIRM | Read them from the build and put them in `rules.yaml` |
| 19 | Do golden M1 transcripts exist for the regression test (M3a-AC-01)? | CONFIRM | If not, record 20 first |
| 20 | Whether exits presets should ever be priced | OPEN | Decide after M3a playtests |

### Appendix D: GDD updates needed if this spec is approved

| GDD section | Change |
|---|---|
| 19.1 roadmap | Split M3 into M3a and M3b; M7 row no longer includes building the `.dungeon` file, only hand-off |
| 6.3 price list | Replace the illustrative list with a reference to the pricing model in this document |
| 6.5 levers | Note which levers are in M3b (reveal, tilt, nudge, reroll, dare, doom track) and which are in M4 (bets, Heat, cascades) |
| 8.2 room types | Add the exit room icon `E` |
| 13.5 found exits | Default weight 1, maximum 5 |
| 14.1 score | Add the reward multiplier |
| 3 glossary | Add Balance, NDP, Dare, Doom, Tilt, Nudge |

### Appendix E: Merging into `BUILD_SPEC.md`

1. Replace Sections 7 and 8 of `BUILD_SPEC.md` with Sections 1 and 2 of this document, renumbering to keep the table of contents.
2. In the overview table, set M3a and M3b to "Spec ready (pending approval of Appendix C)". Leave M3.5 onward as "Outline" until they are expanded.
3. Add the constants in Appendix A to `rules.yaml` and Appendix A of `BUILD_SPEC.md`.
4. Move the Appendix C items into the decisions register in `BUILD_SPEC.md`.
