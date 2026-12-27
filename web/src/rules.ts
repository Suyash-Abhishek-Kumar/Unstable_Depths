/** Every number worth tuning, in one place. */
export const RULES = {
  health: 10,
  supplies: 15,
  /** Reality at the start. The screen shows it as a percentage. */
  reality: 120,
  newRoom: 4,
  knownRoom: 1,
  anchor: 25,
  /** Rooms to explore before the entrance opens again. */
  toOpen: 6,
  rest: { supplies: 2, health: 2, reality: 1 },
  hazard: [1, 3],
  loot: [2, 5],
  /** How much more loot is worth for each room of distance from the entrance. */
  deeper: 0.35,
  /**
   * Below each share of reality, the chance that a mapped room changes after a move, and how many
   * rooms may be wrong at once. If the whole map were wrong, the clues would mean nothing.
   */
  changes: [{ below: 0.4, chance: 0.6, atOnce: 5 }, { below: 0.7, chance: 0.35, atOnce: 3 }],
  /** The longest detour a closing door may cause on the way home. */
  detour: 6,
  /** When to warn: health and reality (%) this low, or this few supplies more than the way home needs. */
  warn: { health: 3, reality: 25, spare: 2 },
  /** The dungeon reaches this many rooms from the entrance in each direction. */
  reach: 5,
  /** Share of the passages that are left over after every room is connected, kept as loops. */
  loops: 0.3,
} as const
