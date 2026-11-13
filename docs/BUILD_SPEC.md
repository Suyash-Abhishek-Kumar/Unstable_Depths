# UNSTABLE DEPTHS — Milestone Build Specification

**Companion to:** `GDD.md` (v0.8, canonical full GDD)
**Document version:** 0.1
**Purpose:** The GDD says *what the game is*. This document says *what to build, in what order, to what standard*. Each milestone has a goal, a scope, detailed requirements, data formats, acceptance criteria and a playtest plan, written so it can be built from directly, the way GDD Section 18 was for the slice.

---

## Table of Contents

1. [How to Use This Document](#1-how-to-use-this-document)
2. [Milestone Overview](#2-milestone-overview)
3. [Global Foundations (apply to every milestone)](#3-global-foundations)
4. [M0: Engine Skeleton](#4-m0-engine-skeleton)
5. [M1: Vertical Slice](#5-m1-vertical-slice)
6. [M2: Playtest and Tuning](#6-m2-playtest-and-tuning)
7. [M3a: Config, Pricing and Contracts](#7-m3a-config-pricing-and-contracts)
8. [M3b: Build Mode (the Generation Game)](#8-m3b-build-mode-the-generation-game)
9. [M3.5: Combat](#9-m35-combat)
10. [M4: Devices and Stakes](#10-m4-devices-and-stakes)
11. [M5: Reality Bending](#11-m5-reality-bending)
12. [M6: Meta-Progression and Themes](#12-m6-meta-progression-and-themes)
13. [M7: Two-Player Async](#13-m7-two-player-async)
14. [M8: Big Maps](#14-m8-big-maps)
15. [M9: Live Relations (Hot-Seat)](#15-m9-live-relations-hot-seat)
16. [Later Milestones (not specified yet)](#16-later-milestones)
17. [Appendix A: Rules Constants](#appendix-a-rules-constants)
18. [Appendix B: Event Catalogue](#appendix-b-event-catalogue)
19. [Appendix C: Decisions Register](#appendix-c-decisions-register)
20. [Appendix D: GDD Traceability](#appendix-d-gdd-traceability)

---

## 1. How to Use This Document

### 1.1 Tags

| Tag | Meaning |
|---|---|
| **[TUNABLE]** | A starting value. Change it through playtesting and simulation, not by argument |
| **[OPEN]** | Undecided. Needs a designer decision before the milestone starts |
| **[PROPOSED]** | A new design idea introduced in this document, **not yet approved**. Everything not tagged is either confirmed in the GDD or a direct consequence of it |
| **[CONFIRM]** | A value in the existing build that this document could not see. Record the actual value here |

All [PROPOSED], [OPEN] and [CONFIRM] items are collected in Appendix C. Review that list before starting each milestone.

### 1.2 Spec template

Every milestone section follows the same structure:

1. **Goal and question it answers**
2. **Depends on**
3. **In scope / Out of scope**
4. **Requirements** (work packages with numbered requirements)
5. **Data and interfaces**
6. **Acceptance criteria** (numbered, testable, `Mx-AC-nn`)
7. **Playtest plan and exit criteria**
8. **Risks and decisions needed**

### 1.3 Definition of Done (every milestone)

A milestone is done only when all of these are true:

1. Every acceptance criterion passes (automated where possible).
2. New content lives in data files, validated on load (Section 3.4).
3. Unit, property and replay tests exist for new engine logic (Section 3.10).
4. The playtest plan was run and the result logged in the GDD playtest log (GDD 19.4).
5. The GDD is updated for any rule that changed, and its version bumped.
6. Every [PROPOSED] and [OPEN] item touching the milestone is resolved or explicitly deferred in Appendix C.
7. A tagged build exists and the changelog notes what changed.

### 1.4 Change rule

A milestone may not change a GDD-confirmed number or rule without updating the GDD in the same change. The GDD is the source of truth for design. This document is the source of truth for build order and acceptance.

---

## 2. Milestone Overview

| ID | Name | Delivers | Question it answers | Status |
|---|---|---|---|---|
| **M0** | Engine skeleton | RNG streams, tables, events, data loading, headless runner, tests | Is the foundation solid enough to build on? | Audit needed (the slice exists) |
| **M1** | Vertical slice | Blind crawl, notebook, Integrity, supplies, hard-locked entrance | Is blind exploring plus the notebook fun? | **Done**, playtested |
| **M2** | Playtest and tuning | Bot simulation, cold playtest, metrics | Do fresh players make real decisions? | In progress |
| **M3a** | Config, pricing, contracts | Creator screen, budget, ratings, contracts, found exits | Do priced odds create real trade-offs? | Spec ready |
| **M3b** | Build Mode | Room-by-room building with stakes, dungeon file | Is generation fun as a game on its own? | Spec ready |
| **M3.5** | Combat | Turn-based encounters, enemies, items | Do fights add decisions without dominating? | Spec ready |
| **M4** | Devices and stakes | Wheel, deck, bag, draft, quirks, Heat, bets, cascades | Does each device feel distinct? | Spec ready |
| **M5** | Reality bending | Artifacts, reforges, bends, conservation, timing challenge | Is bending chaotic yet fair? | Spec ready |
| **M6** | Meta and themes | Shards, unlocks, three themes, special rooms | Is there a reason to replay? | Spec ready |
| **M7** | Two-player async | Dungeon handoff, briefing, Architect relation | Can two people play together? | Spec ready |
| **M8** | Big maps | Layout algorithms, tile draw, scalable notebook | Do large maps stay fun and readable? | Spec ready |
| **M9** | Live relations | Hot-seat Warden and Patron, Favor | Do the relations feel distinct? | Spec ready |
| **Later** | See Section 16 | AI Host, persistent dungeon, chains, networking | | Not specified |

**Change from GDD 19.1:** M3 is split into **M3a** and **M3b**. The generation game (Build Mode) is the design's biggest risk, so it moves ahead of combat, devices and reality bending rather than waiting until two-player play. This matches the GDD's own risk table.

### 2.1 Dependency graph

```
M0 ──► M1 ──► M2 ──► M3a ──► M3b ──► M3.5 ──► M4 ──► M5 ──► M6 ──► M7 ──► M9
                       │       │                                     │
                       │       └────────────────────────► M8 ◄───────┘ (needs M3b, M4)
                       └─► (sim, ratings reused by every later milestone)
```

Order notes:
- **M4 before M5:** reforges are edits on a bend table, which uses the device and edit system built in M4.
- **M6 before M7:** themes and unlocks make dungeons worth sharing.
- **M8 needs M3b and M4:** layout skeletons feed Build Mode and use tile draw as a device.
- **M9 needs M5 and M7:** Warden and Patron interventions are bends.

---

## 3. Global Foundations

These rules apply to every milestone.

### 3.1 Architecture rules

| # | Rule |
|---|---|
| R1 | **Engine is pure.** No printing, no input, no file access in `engine/`. It takes commands and returns state plus events |
| R2 | **UI is thin.** It renders state and turns key presses into commands. No game rules in the UI |
| R3 | **All randomness goes through `RandomSource` and named RNG streams.** No direct calls to a language's random function |
| R4 | **All content is data.** Tables, enemies, items, themes, contracts and messages live in files, validated on load |
| R5 | **Every state change emits an event** (Appendix B). Scoring, logging, Favor and any future AI Host read events |
| R6 | **Headless first.** Any milestone's logic must run without the UI so bots can test it |
| R7 | **Versioned schemas.** Every saved or shared file carries `schema_version` |
| R8 | **No hidden state in the UI.** Anything the player can see must derive from engine state |

### 3.2 Repository layout

```
/engine
  rng            seeded streams, roll log, replay
  random_source  RandomSource interface, tables, masks, quirks
  devices        d2d6, weighted, coin_streak (M3a); wheel, deck, bag, draft (M4)
  generation     pipeline, modules, pricing, ratings, blind generator, build session
  dungeon        rooms, grid, links, guardrails, layout (M8)
  reality        integrity, symptoms, bends, reforges (M5)
  run            state, commands, resources, threshold rule, exits
  combat         encounters, enemies (M3.5)
  notebook       map model, stale logic
  score          scoring, favor, meta rewards
  relations      relation presets, favor ledger (M7, M9)
  events         event bus
/data
  rules.yaml     global constants (Appendix A)
  tables/        room types, caches, loot, hazards, enemies, items
  themes/        medieval.yaml, arcane.yaml, candyworld.yaml
  contracts/     *.yaml
  messages/      room text pools, system message templates
/ui
  screens/       menu, creator, build, exploration, notebook, end
/sim
  bots.*         explorer bots
  harness.*      batch runner, metrics
/tests
/docs
  GDD.md  BUILD_SPEC.md  CHANGELOG.md
```

The stack is undecided (GDD 17.1). This document is language-agnostic. Schemas are shown in YAML or JSON.

### 3.3 RNG and roll log

- One **run seed** feeds separate **named streams**, derived as `stream(name) = hash(seed, name)`. Stream names: `exits`, `room_type`, `supply`, `loot`, `hazard`, `anchor`, `collision`, `build`, `bend`, `combat`, `meta`.
- A stream never shares state with another, so changing one module does not change others.
- Every roll appends a **RollRecord**:

```yaml
n: 41                      # sequence number
stream: room_type
device: weighted
table: room_type/plain
weights: {empty: 39, supplies: 20, hazard: 20, loot: 15, anchor: 5, exit: 1}
mask: []
modifiers: {heat: 0, pity_anchor: 3}
result: supplies
context: {room: r12, dir: N}
```

- **Determinism contract:** the same seed, config and command sequence always give the same events. Blind generation depends on the order doors are opened, and that is expected.
- **Replay:** the roll log plus commands reproduces a run exactly.

### 3.4 Data loading and validation

- Every data file has `schema_version` and is validated on load.
- A failed validation stops loading and names the file, the path inside it, and the rule broken.
- Tables must have at least one entry with weight above zero after masking.
- Global constants live in `rules.yaml` (Appendix A). A dungeon config may override only the fields the schema marks as overridable.

### 3.5 Core data models

**Table**
```yaml
id: room_type/plain
entries:
  - {id: empty,    weight: 39, tags: [safe]}
  - {id: supplies, weight: 20, tags: [resource]}
  - {id: hazard,   weight: 20, tags: [danger]}
  - {id: loot,     weight: 15, tags: [reward]}
  - {id: anchor,   weight: 5,  tags: [repair]}
  - {id: exit,     weight: 1,  tags: [extract]}
```

**RandomSource interface** (from GDD 7.1)
```
RandomSource {
  table, mask, state, quirks[]
  probabilities() -> map      # effective, after mask, quirks, heat
  roll(ctx) -> Outcome        # appends RollRecord
  apply_edit(edit) -> cost    # weight/mask/state changes; returns price in points
  serialize() / deserialize()
}
```

**Room**
```yaml
id: r12
pos: {x: 2, y: -3}
type: supplies            # empty | supplies | hazard | loot | anchor | exit (+ later types)
exits: {N: r13, E: null, S: r9, W: r14}    # room id, or null for wall
contents: {cache: stock, amount: 8}
flags: {spent: false, stale_for_player: false}
```

**RunState** holds: run id, seed, config, rooms, position, entered set, resources (hp, max_hp, supplies, loot, ri, ri_start), `explored_count`, `T`, `R0` (reachable non-entrance rooms only), notebook, spent flags, anchor pity counter, frontier set, event log cursor.

### 3.6 Commands and events

The engine's public API is `apply(state, command) -> (state, events)`.

| Command | Meaning |
|---|---|
| `Move(dir)` | Move through an exit |
| `Loot` | Take loot in the room |
| `Rest` | Rest to recover HP at a Supply cost |
| `UseItem(id)` | Use an item (M3.5+) |
| `Inspect` | Read more detail; free |
| `Extract` | Leave the dungeon (entrance after threshold, or found exit) |
| `NotebookEdit(...)` | Change the notebook; free |
| `ToggleAutoTrack` | Switch auto-track |
| `Quit` | Abandon the run |

Events are listed in Appendix B.

### 3.7 Invariants (must hold at all times; tested by property tests)

| # | Invariant |
|---|---|
| I1 | **Lifeline:** while `explored < T`, at least one unexplored exit exists (`reachable unexplored rooms >= T - explored`) |
| I2 | **Homeward path:** a path exists from the player's position to the entrance in the true map (the player may not know it) |
| I3 | **Persistence:** a generated room never changes except through an Integrity effect, a bend, or a scripted event |
| I4 | **Truthfulness:** room descriptions never contradict true state, except through an Integrity effect. Depleted rooms say so |
| I5 | **Threshold fixed:** `T` and `R0` never change after run start |
| I6 | **Explored is permanent:** a room entered counts forever, even if it later vanishes |
| I7 | **Conservation** (M5+): reality changes never create rooms for free |
| I8 | **Determinism:** replaying the roll log reproduces the run |

### 3.8 Message and text style guide

- **Room description format** (fixed order, GDD 9.2): title, flavor line, contents line(s), `Exits:` line listing exits in N, E, S, W order.
- **System messages** start with `! ` and are one line each.
- **Status line** every turn: `HP a/b  Supplies n  Loot n  Integrity ██████░░░░ cur/start`, then `Rooms explored: n` and, until the entrance is unsealed, the ratio hint.
- **Depleted room text** must differ from full room text (I4). Every room type with a one-shot effect needs a `spent` variant.
- **Warnings** appear before disaster, not after: low supplies at 3 or fewer, low HP at 3 or fewer.
- **Truthful failure:** if a description is deliberately wrong (an Integrity effect), the game shows a symptom message so the player can tell it is not a writing bug.
- Message templates live in `/data/messages`, one file per language, with variant pools so repeated rooms do not read identically.

### 3.9 Metrics and logging

Every run appends one JSON line to `runs.jsonl`:

```yaml
run_id, seed, config_id, mode, milestone_build
outcome: extracted | died | collapsed | quit
rooms_explored, R0, T, unsealed_at_room
farthest_distance, moves_new, moves_known
hp_end, supplies_end, ri_end, ri_min
anchors_found, supply_rooms_found, supplies_gained, loot_rooms_found
loot_carried, would_be_score, score
found_exit_used: bool
moves_from_entrance_at_end
cause_detail
duration_s
```

The end-of-run recap (GDD 18.7) shows a subset. Bots write the same format.

### 3.10 Testing standards

| Type | Rule |
|---|---|
| Unit | Every table, mask, device, price function, rule. Engine coverage of at least 85% |
| Property | Invariants I1 to I8 hold across at least 1,000 random seeded runs per config in CI |
| Replay | Stored roll logs replay to identical event hashes |
| Data | Every data file loads; every contract passes validation |
| Simulation | Bots (Section 6.3) run against every shipped config; results compared against targets |
| Golden | A small set of fixed-seed transcripts checked for unintended changes |
| UI smoke | Each screen renders at 80x24 without error |

### 3.11 UI conventions

- Keyboard only. Numbered menus plus single-key shortcuts. `Esc` always backs out; `Q` quits with confirmation.
- Works at 80x24. No color-only information. Animation speed setting: off, fast, normal.
- The notebook and the status line never overlap the room text.
- Every screen shows the available keys on its last line.

### 3.12 Terminology reminder

Terms follow the GDD glossary (Section 3). In this document, **points** are generation budget points; **Shards** are meta-currency; **Favor** is the creator's in-run currency; **NDP** is net danger points (Section 7.4).

---

## 4. M0: Engine Skeleton

### 4.1 Goal

The foundation every later milestone stands on. **Question:** is the engine deterministic, testable headless, and data-driven?

**Status note:** the slice (M1) already exists. M0 is therefore first an **audit**: compare the existing build against Section 3 and list gaps. Fix gaps before M3a, because M3a rewrites generation to be config-driven.

### 4.2 Depends on

Nothing.

### 4.3 Scope

**In:** RNG streams and roll log; `RandomSource`, table, mask, weighted and 2d6 devices; data loader with validation; event bus; `RunState` and `apply`; headless runner; test harness; run log writer.
**Out:** any UI beyond a stub; any content beyond the slice tables.

### 4.4 Requirements

| # | Requirement |
|---|---|
| M0-R1 | Named RNG streams derived from one seed (Section 3.3) |
| M0-R2 | Roll log records every roll; replay from log reproduces the run |
| M0-R3 | `RandomSource` implemented by a weighted table and 2d6 with masks |
| M0-R4 | Data loader with schema validation and clear errors (Section 3.4) |
| M0-R5 | Event bus; every command emits events from Appendix B |
| M0-R6 | `apply(state, command)` is the only way to change `RunState` |
| M0-R7 | Headless runner executes a scripted command list and prints the event log |
| M0-R8 | `rules.yaml` holds all constants in Appendix A; no magic numbers in engine code |
| M0-R9 | Run log writer produces `runs.jsonl` (Section 3.9) |
| M0-R10 | Test runner command that executes unit, property and replay tests |

### 4.5 Acceptance criteria

| ID | Criterion |
|---|---|
| M0-AC-01 | Same seed and command list produce an identical event-log hash across 100 runs |
| M0-AC-02 | Replaying a stored roll log reproduces the run's final state exactly |
| M0-AC-03 | Changing a value in `rules.yaml` changes behavior with no code change |
| M0-AC-04 | A malformed data file fails at load with a message naming the file and field |
| M0-AC-05 | The `engine/` package contains no I/O or UI imports (checked by a lint rule) |
| M0-AC-06 | A headless 50-move scripted run finishes in under 1 second |
| M0-AC-07 | Engine line coverage is at least 85% |
| M0-AC-08 | Two runs with different seeds differ; two with the same seed do not |

### 4.6 Exit criteria and risks

Exit: all acceptance criteria pass, and the audit gap list is empty or scheduled.
Risk: the existing slice mixes UI and logic. Mitigation: refactor behind `apply` before adding features, not after.

---

## 5. M1: Vertical Slice

### 5.1 Goal

**Question:** is blind exploring plus the notebook fun? **Answer so far: yes** (playtests 1 to 4, GDD 19.4).

This section records the slice **as specified and tuned**, so later milestones can refer to it. GDD Section 18 is the original spec; this section supersedes its numbers.

### 5.2 Final rules of the slice

| Area | Rule |
|---|---|
| Resources | HP 10, Supplies 15, Integrity 300 |
| Movement | Each move costs 1 Supply. At 0 Supplies, each move costs 1 HP. Rest needs Supplies |
| Integrity | -8 entering a new room, -2 moving into a known room, +45 from each anchor (once) |
| Symptoms | At 70% of start (210): one random visited room greys out. At 40% (120): leaving a room may change one of its exits. At 0: reality falls |
| Room table | Empty 40, Supplies 20, Hazard 20, Loot 15, Anchor 5 |
| Anchor pity | +1 anchor weight per new room without an anchor, cap +15, reset on anchor |
| Exits | 2d6 relative to entry direction (GDD 8.3) |
| Collisions | An exit into an existing room becomes a loop link |
| Supply caches | Scraps +4 (35), Stock +8 (40), Cache +12 (20), Hoard +20 (5); automatic on first entry; message `+N Supplies` |
| Hazards | Damage on first entry only; revisits say the danger has passed |
| Loot | Taken with `[L]`; adds to Loot |
| Threshold | `R0 = 10` hidden, `T = round(0.4 × R0) = 4`; entrance sealed until 4 unique rooms entered; ratio hint dropped once unsealed |
| Death or collapse | Loot lost, score 0 |
| Score | `loot × rooms_explored` (+ small manual mapping bonus) |
| Notebook | Grid, icons, notes, auto-track toggle, stale rooms greyed until revisited |
| End screen | Run recap (GDD 18.7) |

### 5.3 Values to confirm against the build [CONFIRM]

The build's actual values for these were not visible to this document. Record them in `rules.yaml` and here.

| Value | Reference default used in later specs | Actual |
|---|---|---|
| Rest: Supply cost and HP gained | 2 Supplies for +2 HP | |
| Hazard damage per first entry | Average about 2 (observed: 2) | |
| Loot value per loot room | Average about 2.3 | |
| Manual mapping bonus | +5% of score | |
| Grey-out frequency at tier 1 | One room per 5 moves while under 70% | |
| Anchor pickup | Automatic on first entry | |
| Warning thresholds | Supplies at 3, HP at 3 | |
| Key bindings | N/E/S/W move, L, R, B, T, Note, I, X, Q | |

### 5.4 Acceptance criteria (as met)

| ID | Criterion | Status |
|---|---|---|
| M1-AC-01 | A run is playable from start to extraction, death or collapse | Met |
| M1-AC-02 | Rooms persist once generated | Met |
| M1-AC-03 | The entrance is hard-locked until T unique rooms are entered | Met |
| M1-AC-04 | The notebook works in manual and auto-track modes; stale rooms grey out | Partly — auto-track, notes, and stale state work; true manual placement remains M2 work |
| M1-AC-05 | Supplies caches vary; pickup is automatic; spent rooms say so | Met (v0.7 change) |
| M1-AC-06 | At least 20 runs played | Partly (7 designer runs logged) |

### 5.5 Not in the slice (moved to later milestones)

Found exits (M3a), configuration and contracts (M3a), Build Mode (M3b), combat (M3.5), other devices (M4), bends (M5), themes and meta (M6).

---

## 6. M2: Playtest and Tuning

### 6.1 Goal

**Question:** do players who have never seen the rules make real decisions, and does the balance hold across many runs? M2 is a process milestone. Its outputs are a bot simulator, a cold-playtest report and tuned numbers.

### 6.2 Depends on

M0 (headless runner) and M1.

### 6.3 Bot simulator

A headless harness runs bots through a config and reports metrics in the Section 3.9 format.

| Bot | Policy |
|---|---|
| **Random** | Moves in a random legal direction; never extracts intentionally (extracts only by chance when standing on the unsealed entrance) |
| **Cautious** | Explores until the entrance is unsealed, then walks the shortest known route to it and extracts. Takes supplies, rests when HP is 5 or below and Supplies allow, loots loot rooms, avoids revisits |
| **Greedy** | Explores until Supplies plus HP would barely cover the route home (keeps a margin of 3), then returns. Aims for maximum score |

Bot requirements:
- **M2-R1:** all three bots run through `apply` only.
- **M2-R2:** `sim.run(config, bot, n, seed0)` returns aggregate metrics and per-run logs.
- **M2-R3:** 1,000 runs of the Cautious bot on the slice config finish in under 60 seconds.
- **M2-R4:** each bot is deterministic given a seed.

### 6.4 Balance targets for the slice config [TUNABLE]

| Metric | Cautious | Greedy | Random |
|---|---|---|---|
| Extraction rate | 70 to 90% | 20 to 50% | under 20% |
| Mean rooms explored | 6 to 12 | 15 to 30 | under 8 |
| Most common end | extraction | starvation or hazard | starvation |
| Runs ending in reality collapse | under 5% | under 15% | under 5% |
| Runs where tier 1 symptoms appear | under 40% | over 60% | under 20% |

Use the sim to find whether the current numbers meet these. Change one variable at a time.

### 6.5 Cold playtest protocol

- **Participants:** 5 people who have not seen the rules or GDD. Mix of roguelike and non-roguelike players.
- **Setup:** the slice, standard config, a one-page controls card only. No explanation of Integrity or the entrance rule beyond what the game shows.
- **Session:** 2 runs each, think aloud. The observer stays silent and notes every question asked, every confusion and every notebook action.
- **Observer checklist:** did they open the notebook without prompting? did they write notes or icons? did they notice the ratio hint? did they understand why the entrance was locked? what did they do at low Supplies? did they ever head back deliberately? what killed them?
- **Debrief questions:** what did you think Integrity was? what surprised you? what would you change? would you play again?

### 6.6 Acceptance criteria

| ID | Criterion |
|---|---|
| M2-AC-01 | Bot simulator runs all three bots deterministically |
| M2-AC-02 | Sim results are compared against Section 6.4 and any miss is either tuned or explained |
| M2-AC-03 | At least 4 of 5 testers finish a run without asking how a rule works |
| M2-AC-04 | At least 3 of 5 write at least 3 notes or icons in the notebook |
| M2-AC-05 | At least 3 of 5 say they would play again |
| M2-AC-06 | After a run, at least 4 of 5 can explain why the entrance was locked |
| M2-AC-07 | Every confusion the observer logged is either fixed in the text or explicitly deferred |
| M2-AC-08 | Tuned values are written to `rules.yaml` and the GDD playtest log |

### 6.7 Exit criteria and risks

Exit: M2-AC-01 to 08 pass. Risk: bots may not model human mapping problems. Mitigation: bots test economy and invariants, humans test clarity and feel.

---

## 7. M3a: Config, Pricing and Contracts

### 7.1 Goal and scope

**Question:** do priced probability choices create understandable trade-offs?
M3a creates saved, validated dungeon configurations and a fast Contract path. It
does **not** make room-by-room generation entertaining yet; that is M3b.

**In:** Config schema; module modes (`off`, `plain`, `custom`); Generation
Budget; live danger/reward/depth ratings; contract board; odds-only setup;
found exits; config validation and lightweight survivability warning.
**Out:** roll-time bets, Heat, drafts, build presentation, combat, live roles.

### 7.2 Requirements

| ID | Requirement |
| --- | --- |
| M3a-R1 | Define versioned `DungeonConfig` data with theme, planned room count, module configurations, briefing flags, and schema version. |
| M3a-R2 | Implement module modes: Off has no effect, Plain uses a locked default table/device, Custom exposes only supported edits. |
| M3a-R3 | Calculate budget delta, Danger Rating, Reward Rating, and score multiplier after every edit; show their inputs, not an unexplained number. |
| M3a-R4 | Enforce RI guardrail and lifeline validation before a config can start or save. |
| M3a-R5 | Implement a Contract board with at least three data-authored Medieval contracts and visible danger/reward/depth labels. |
| M3a-R6 | Add rare found-exit room type. It extracts immediately, does not require the threshold, and lowers reward rating through its config weight. |
| M3a-R7 | Save/load configs and start an Odds-Only run using the selected config. |

### 7.3 Data and interfaces

```yaml
schema_version: 1
id: cellar_job
mode: contract                 # contract | odds_only
theme: medieval
planned_rooms: 10
briefing: {show_theme: true, show_danger: true}
modules:
  room_type: {mode: plain, device: weighted, table: medieval_room_plain}
  exits: {mode: plain, device: two_d6}
  anchors_exits: {mode: off}
ratings: {danger: 2, reward: 1, multiplier: 1.0}
```

`validate_config(config) -> [ValidationIssue]` must name every rejected field.
`rate_config(config) -> RatingBreakdown` must be deterministic and unit-tested.

### 7.4 Acceptance and playtest

- M3a-AC-01: malformed configs fail with field-specific messages.
- M3a-AC-02: every shipped contract validates and a Cautious bot reaches the
  threshold at the required baseline rate.
- M3a-AC-03: changing an allowed config edit updates budget and ratings without
  regenerating unrelated values.
- M3a-AC-04: found exits extract immediately and never alter `T`.
- M3a-AC-05: five players can select and start a contract without explanation.

Playtest contracts against a plain slice run: can players predict *relative*
danger/reward from the ratings, and do they feel the choices matter?

### 7.5 Decisions needed

Initial budget, exact rating formula, rating bands, contract count, and
found-exit default weight are **[TUNABLE]**; record approved values in Appendix
A before implementation.

---

## 8. M3b: Build Mode (the Generation Game)

### 8.1 Goal and scope

**Question:** is building a dungeon fun before anyone explores it? M3b turns a
validated Custom config into a committed sequence of rolls and an exportable
dungeon. It is the first place the creator has stakes at the moment of a roll.

**In:** build session state, module pipeline screen, 2d6/weighted/coin-streak
starter devices, locked results, paid rerolls, stop/continue choice where
allowed, pre-generated dungeon export, roll log and reveal pacing.
**Out:** advanced devices, Heat, bets, two-player live intervention.

### 8.2 Requirements

| ID | Requirement |
| --- | --- |
| M3b-R1 | A BuildSession owns its config snapshot, budget ledger, device state, step list, committed results, RNG streams, and roll log. |
| M3b-R2 | Every roll exposes table, effective weights, mask, cost, result, and the consequence it feeds. A committed result cannot silently change. |
| M3b-R3 | Rerolls cost increasing budget and preserve the discarded result in the log. No free rerolls. |
| M3b-R4 | Implement the starter devices with distinct state: 2d6, weighted table, coin streak. |
| M3b-R5 | Resolve a valid pre-generated dungeon from the build result and export/import a versioned `.dungeon` JSON file. |
| M3b-R6 | Show final build recap: budget spent, ratings, room count, device outcomes, warnings, and generated seed. |

### 8.3 Acceptance and playtest

- M3b-AC-01: importing an exported dungeon produces the same rooms, exits,
  contents, threshold, and roll-log hash.
- M3b-AC-02: every build result passes the same guardrails as M3a configs.
- M3b-AC-03: all paid actions appear in the ledger and cannot make budget drift.
- M3b-AC-04: fixed seed plus the same creator choices gives identical output.
- M3b-AC-05: in a generation-only test, at least 3 of 5 players choose to make
  another build before being asked to explore one.

Run a think-aloud build test. Log whether each roll created anticipation,
whether costs were understood, and whether a player changed a plan after a roll.

---

## 9. M3.5: Combat

### 9.1 Goal and scope

**Question:** do fights test shared resources without taking over the crawl?
Implement data-driven 1v1 turn-based encounters for Hazard and Boss rooms.

**In:** enemy data, encounter state, Attack/Guard/Item/Flee, visible intent,
rewards, combat transcript, simple encounter UI.
**Out:** party members, creature collection, tactical grids, theme-specific new
action systems.

### 9.2 Requirements and acceptance

| ID | Requirement |
| --- | --- |
| M35-R1 | Enemy definitions contain HP, damage/moves, intent, drops, tags, and table weight. |
| M35-R2 | Each turn offers Attack, Guard, Item, Flee; Guard halves the next hit and Flee spends Supplies and RI with data-defined success. |
| M35-R3 | Combat consumes the normal HP/Supplies economy and emits events for every action. |
| M35-R4 | Encounter state serializes and replays mid-fight. |
| M35-AC-01 | A fixed-seed encounter replay has identical turn/event hashes. |
| M35-AC-02 | Bot simulation finds no required encounter with baseline survival below the configured guardrail. |
| M35-AC-03 | Five playtesters can identify enemy intent and explain one meaningful action choice. |

Tune enemies from data only. If combat is routinely described as a chore, cut
moves or frequency before adding enemy variety.

---

## 10. M4: Devices and Stakes

### 10.1 Goal and scope

**Question:** does each random source create a different decision? Add wheel,
deck, token bag, draft, depletion, quirks, Heat, bets, cascades, and doom track
to the common `RandomSource` contract.

### 10.2 Requirements

- M4-R1: Wheel, deck, bag, and draft serialize their state and render effective
  probabilities/state before resolution.
- M4-R2: support stable, depleting, and replenishing device policies.
- M4-R3: implement one data-authored quirk per device family and validate that
  no quirk can leave a table without an outcome.
- M4-R4: Heat, bets, cascades, and doom track are optional module layers; each
  logs its state change and cost at the roll where it mattered.
- M4-R5: all device edits use the M3a pricing engine and are visible in the
  build ledger.

Acceptance: property-test 1,000 stateful resolutions per device; replay every
device state exactly; conduct one generation-only test per device and require
players to describe its strategic difference without prompting.

---

## 11. M5: Reality Bending

### 11.1 Goal and scope

**Question:** are bends powerful, unpredictable, and fair? Add rare artifacts,
reforges, bend resolution, conservation, and notebook consequences.

**In:** minor/moderate/major/extreme bend catalog, pre-forged and unforged
artifacts, Lucky/Unlucky/Chaotic/Calm reforges, RI costs, stale map effects, and
an accessible alternative to real-time timing input.
**Out:** latent ability until its acquisition is decided; Patron/Warden actions.

### 11.2 Requirements and acceptance

| ID | Requirement |
| --- |
| M5-R1 | Every bend declares size, fixed RI cost, added costs, targeting rule, and conservation counterpart in data. |
| M5-R2 | Validate I1, I2, I5, and I7 after every bend; substitute a safe conservation result if a requested change would softlock the run. |
| M5-R3 | Reforge is a logged table edit with accept, paid escalating reroll, and permanent lock choices. |
| M5-R4 | Moderate+ bends offer timing and a non-real-time accessibility path with documented odds. |
| M5-R5 | Changed mapped rooms become stale; revisiting confirms their current state. |
| M5-AC-01 | 10,000 random bends preserve all invariants. |
| M5-AC-02 | A bend replay reproduces map, notebook, resources, and event hash. |
| M5-AC-03 | Players can state the RI and added cost before confirming a bend. |

Initial cost ranges are those in GDD 12.4; exact event tables and timing widths
remain **[OPEN]** and block implementation of the affected entries.

---

## 12. M6: Meta-Progression and Themes

### 12.1 Goal and scope

Add persistent Shards, unlocks, and the Medieval, Arcane, and Candyworld themes.
**Question:** does expanded choice create reasons to replay without becoming a
mandatory power grind?

### 12.2 Requirements and acceptance

- M6-R1: versioned profile save with atomic writes, migration, and corruption
  backup; Shards are never deducted on a failed run.
- M6-R2: award full run Shards on extraction and configurable 50% fail fraction
  on death/collapse; UI says what the player keeps.
- M6-R3: unlock catalog data declares cost, prerequisites, category, and what
  content it enables.
- M6-R4: Medieval and Arcane are data-only themes. Candyworld adds exactly one
  Sugar meter coupled to Supplies; its rates are **[OPEN]** before build.
- M6-R5: theme selection changes tables, flavor, and content through data, not
  theme conditionals scattered through engine code.
- M6-AC-01: profile migrations preserve existing Shards/unlocks.
- M6-AC-02: same run outcome awards the same Shards independently of UI.
- M6-AC-03: each theme passes bots and invariant suites.
- M6-AC-04: testers can identify a theme's gameplay difference within two runs.

---

## 13. M7: Two-Player Async

### 13.1 Goal and scope

Implement asynchronous Architect play using `.dungeon` handoff files. The
Explorer receives only the briefing; the author receives no live control.

### 13.2 Requirements and acceptance

- M7-R1: export contains schema version, immutable generated dungeon, config,
  seed, roll log, briefing, and integrity-protected content hash.
- M7-R2: import validates schema/hash and rejects corrupted or unsupported files
  without changing a profile/save.
- M7-R3: briefing defaults to theme and Danger Rating; creator may hide rating,
  but never exposes layout or contents by default.
- M7-R4: Architect Favor is calculated only after explorer end; Architect cannot
  intervene in this milestone.
- M7-AC-01: export/import preserves deterministic run state exactly.
- M7-AC-02: two people complete a file handoff with no shared process/network.
- M7-AC-03: author cannot discover explorer notes or choices from the file.

---

## 14. M8: Big Maps

### 14.1 Goal and scope

Add optional random-walk, BSP, cellular-automata, and template skeletons plus
tile draw. **Question:** can larger dungeons stay readable and safe?

### 14.2 Requirements and acceptance

- M8-R1: skeleton interface returns a connected grid with entrance, room budget,
  and candidate links; room contents remain separately generated.
- M8-R2: tile draws support rotation, legal placement preview, pool edits, and
  deterministic replay.
- M8-R3: notebook supports viewport, pan, bounds, stale state, and 80×24
  rendering for a 50-room map.
- M8-AC-01: 10,000 skeletons satisfy connectivity, threshold, and lifeline
  invariants.
- M8-AC-02: a 50-room run remains responsive and notebook rendering stays valid.
- M8-AC-03: players can return to entrance using their notebook in a big-map
  test without external mapping tools.

---

## 15. M9: Live Relations (Hot-Seat)

### 15.1 Goal and scope

Add hot-seat Warden and Patron roles. Architect remains passive. Every live
intervention uses the M5 bend path and costs RI.

### 15.2 Requirements and acceptance

- M9-R1: implement `CreatorAgent` interface and event subscription; `NoCreator`
  remains the solo default.
- M9-R2: Favor ledger uses data-defined earning formulas, caps, diminishing
  returns, and action costs.
- M9-R3: Warden rewards stress but peaks at survival with low HP, never death.
- M9-R4: Patron rewards discoveries, clutch escapes, bends, and extraction;
  repeated moment types earn less.
- M9-R5: creator turn is explicit, shows only allowed information, and cannot
  violate interference caps or guardrails.
- M9-AC-01: all interventions route through bend validation and RI charging.
- M9-AC-02: simulated Warden actions cannot make a valid threshold unreachable.
- M9-AC-03: hot-seat pairs can describe Warden and Patron as mechanically
  distinct after one run each.

Favor formulas and intervention menus are **[TUNABLE]** and require a balance
sheet before implementation.

---

## 16. Later Milestones (not specified yet)

AI Host, persistent dungeons, dungeon chains, networking, puzzle mode, and the
latent ability are intentionally not build-specified. Create a full section
only after their prerequisite milestone has playtest evidence.

---

## Appendix A: Rules Constants

`rules.yaml` is the runtime source; this table is the required initial inventory.

| Group | Constants |
| --- | --- |
| Slice | HP 10; Supplies 15; RI 300; new/known RI −8/−2; anchor +45; threshold ratio .4; R0 10; T minimum 3; rest 2 Supplies/+2 HP; low warnings 3 |
| Slice tables | rooms 40/20/20/15/5; anchor pity +1 cap 15; caches +4/+8/+12/+20 at 35/40/20/5 |
| Config | initial budget, price deltas, rating bands, reward multipliers, room-count bounds **[TUNABLE]** |
| Bends | minor −10..−15; moderate −25..−35; major −45..−75; extreme −90+ RI |
| Meta | fail Shard fraction .5; unlock costs **[TUNABLE]** |

---

## Appendix B: Event Catalogue

All events include `run_id`, monotonically increasing `n`, and `turn`.

| Event | Minimum payload |
| --- | --- |
| `RunStarted` | seed, config id, mode, R0, T |
| `RollResolved` | stream, device, table, weights, result, context |
| `RoomGenerated` / `RoomEntered` | room id, position, type, new/revisit |
| `Moved` | from, to, Supplies/HP cost |
| `ResourcesChanged` | before/after HP, Supplies, Loot, RI; cause |
| `RoomSpent` / `LootTaken` / `AnchorUsed` | room id, contents/value |
| `NotebookStaled` / `NotebookConfirmed` | room ids, cause |
| `EntranceUnsealed` / `Extracted` | explored count, location |
| `CombatStarted` / `CombatTurn` / `CombatEnded` | encounter id, action, result |
| `ConfigEdited` / `BudgetChanged` / `BuildCommitted` | edit, price, rating breakdown |
| `BendUsed` / `BendResolved` | artifact, size, costs, result, affected rooms |
| `FavorChanged` / `InterventionUsed` | relation, before/after, action |
| `RunEnded` | outcome, recap metrics, score |

---

## Appendix C: Decisions Register

| Item | Status before milestone |
| --- | --- |
| Language/production TUI stack | [OPEN]; Python prototype remains supported |
| M3a initial budget, ratings, found-exit weight | [TUNABLE] |
| M4 quirk catalog, Heat/bet/doom numbers | [TUNABLE] |
| M5 latent ability, timing zones, accessible alternative, bend tables | [OPEN] |
| M6 Candyworld Sugar rates and Arcane content | [OPEN] |
| M9 Favor formulas and intervention menus | [TUNABLE] |
| M1 values marked [CONFIRM] in Section 5.3 | must be audited before M0 close |

---

## Appendix D: GDD Traceability

| GDD sections | Build-spec owner |
| --- | --- |
| 6–7 generation, devices | M3a, M3b, M4 |
| 8–11 dungeon, notebook, Integrity | M0–M2, M8 |
| 12 reality bending | M5 |
| 13 extraction/found exits | M1, M3a |
| 14 scoring/Favor | M3a, M6, M9 |
| 15 meta-progression | M6 |
| 16 terminal UX | Global foundations and every UI acceptance test |
| 17 technical design | M0 and global foundations |
| 18 vertical slice | M1 and M2 |
| 19 roadmap/testing/risks | milestone order, M2, Definition of Done |
