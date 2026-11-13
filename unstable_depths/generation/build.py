"""Full M3b Build Mode session engine per M3_SPEC.md § 2.

Features:
- Room-by-room build loop on a 2D coordinate grid with open doors (frontier).
- Levers:
    - Tilt: Double or halve one weight before a room-type roll (Cost: 1 pt)
    - Nudge: Shift exits 2d6 total by +/- 1 (Cost: 1 pt for 1st, 2 for 2nd)
    - Reroll: Escalating cost (min(5, 1 + rerolls_used))
    - Dare: Push-your-luck coin streak gamble. Heads places Hazard room & banks points. Tails turns door to wall, +1 Doom.
    - Doom relief: Pay 2 points to reduce Doom by 1 (max 2 per build)
- Doom track (0 to 6): Advances on hazard rooms, dead ends, and Dare tails.
- Sealing:
    - Sets all open doors to walls.
    - Computes R0 from actual reachable rooms (excluding entrance).
    - T = clamp(round(0.4 * R0), 3, R0).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
import random
from typing import Any, Dict, List, Optional, Set, Tuple

from .config import DungeonConfig, ModuleConfig, RatingBreakdown, rate_config, validate_config
from .devices import CoinStreakDevice, CoinStreakResult, RandomDevice, RollRecord, TwoD6Device, WeightedTableDevice
from ..content import ROOM_CONTENT, SUPPLY_CACHES

DIRECTIONS: Dict[str, Tuple[int, int]] = {"n": (0, 1), "e": (1, 0), "s": (0, -1), "w": (-1, 0)}
OPPOSITE = {"n": "s", "s": "n", "e": "w", "w": "e"}
LEFT = {"n": "w", "w": "s", "s": "e", "e": "n"}
RIGHT = {value: key for key, value in LEFT.items()}


@dataclass
class Door:
    """An open door on the frontier."""

    from_pos: Tuple[int, int]
    direction: str  # n, e, s, w
    target_pos: Tuple[int, int]


@dataclass
class PreGeneratedRoom:
    """Room data for a fully resolved pre-generated dungeon."""

    id: str
    x: int
    y: int
    kind: str
    name: str
    description: str
    exits: List[str]
    loot: int = 0
    supply_cache: str = ""
    supply_amount: int = 0


@dataclass
class PreGeneratedDungeon:
    """Versioned shareable dungeon container (.dungeon file)."""

    format: str = "unstable-depths.dungeon"
    schema_version: int = 1
    dungeon_id: str = "custom_build"
    name: str = "Authored Dungeon"
    seed: int = 0
    planned_rooms: int = 10  # build_goal_rooms
    reachable_rooms: int = 10  # actual R0
    threshold: int = 4  # T computed from actual R0
    starting_hp: int = 10
    starting_supplies: int = 15
    starting_integrity: int = 300
    danger_rating: int = 2
    reward_rating: int = 2
    score_multiplier: float = 1.0
    briefing: Dict[str, Any] = field(default_factory=dict)
    rooms: List[PreGeneratedRoom] = field(default_factory=list)
    roll_log: List[Dict[str, Any]] = field(default_factory=list)

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2)

    @classmethod
    def from_json(cls, json_str: str) -> PreGeneratedDungeon:
        data = json.loads(json_str)
        rooms_data = [PreGeneratedRoom(**r) for r in data.get("rooms", [])]
        data["rooms"] = rooms_data
        return cls(**data)


@dataclass
class LedgerEntry:
    n: int
    kind: str  # config | nudge | reroll | tilt | dare_bank | doom_relief
    points: float
    balance_after: float
    context: Dict[str, Any] = field(default_factory=dict)


class BuildSession:
    """Room-by-room interactive build session per M3_SPEC.md § 2."""

    def __init__(self, seed: int, base_config: Optional[DungeonConfig] = None, starting_budget: float = 12.0):
        self.seed = seed
        self.rng = random.Random(seed)
        self.config = base_config or DungeonConfig(mode="odds_only")
        self.build_goal_rooms = self.config.planned_rooms  # Stopping goal, NOT R0

        self.balance = float(starting_budget)
        self.ledger: List[LedgerEntry] = [
            LedgerEntry(n=1, kind="config", points=0.0, balance_after=self.balance, context={"base_budget": starting_budget})
        ]
        self.roll_log: List[RollRecord] = []

        # Map state: pos -> RoomData dict
        self.rooms: Dict[Tuple[int, int], Dict[str, Any]] = {}
        # Frontier: list of open Door objects
        self.frontier: List[Door] = []
        self.rooms_placed = 0  # excluding entrance
        self.anchor_pity = 0

        # Doom track (limit 6)
        self.doom = 0
        self.doom_limit = 6
        self.doom_relief_used = 0

        # Lever counters
        self.rerolls_used = 0
        self.dares_used = 0
        self.sealed = False

        # Build step state
        self.active_door: Optional[Door] = None
        self.phase = "choose_door"  # choose_door | exits_rolled | type_rolled | sealed
        self.pending_exits_2d6: Optional[int] = None
        self.pending_exits_shape: Optional[Set[str]] = None
        self.pending_room_kind: Optional[str] = None
        self.tilt_applied: Optional[Tuple[str, str]] = None  # (outcome, "double"|"halve")
        self.nudge_count_this_roll = 0

        # Initialize entrance at (0, 0)
        self._init_entrance()

    def _add_ledger(self, kind: str, delta: float, context: Optional[Dict[str, Any]] = None) -> None:
        self.balance += delta
        entry = LedgerEntry(
            n=len(self.ledger) + 1,
            kind=kind,
            points=delta,
            balance_after=self.balance,
            context=context or {},
        )
        self.ledger.append(entry)

    def _init_entrance(self) -> None:
        """Place entrance at (0, 0) and roll initial exits."""
        # Roll exits as if arriving from south
        entry_dir = "s"
        d1 = self.rng.randint(1, 6)
        d2 = self.rng.randint(1, 6)
        total = d1 + d2
        if total == 2:  # Re-roll dead end for free at entrance
            total = 7

        exits = self._resolve_2d6_shape(total, entry_dir)
        # Ensure at least 1 valid exit
        if not exits:
            exits = {"n"}

        self.rooms[(0, 0)] = {
            "id": "r0",
            "x": 0,
            "y": 0,
            "kind": "entrance",
            "name": "The Sealed Entrance",
            "description": "The stair behind you is sealed by cold, unmoving stone.",
            "exits": set(exits),
            "loot": 0,
            "supply_cache": "",
            "supply_amount": 0,
        }

        for d in sorted(exits):
            dx, dy = DIRECTIONS[d]
            target_pos = (dx, dy)
            self.frontier.append(Door(from_pos=(0, 0), direction=d, target_pos=target_pos))

    def _resolve_2d6_shape(self, total: int, entry_dir: str) -> Set[str]:
        """Convert a 2d6 total into relative exit directions."""
        forward, left, right, back = entry_dir, LEFT[entry_dir], RIGHT[entry_dir], OPPOSITE[entry_dir]
        if total <= 2:
            return {back}
        elif total <= 4:
            return {back, left if self.rng.random() < 0.5 else right}
        elif total <= 6:
            return {back, forward}
        elif total == 7:
            return {back, forward, left if self.rng.random() < 0.5 else right}
        elif total <= 9:
            return {back, left, right}
        else:
            return {back, forward, left, right}

    def choose_door(self, door_index: int) -> bool:
        if self.phase != "choose_door" or self.sealed:
            return False
        if not (0 <= door_index < len(self.frontier)):
            return False

        self.active_door = self.frontier[door_index]
        self.phase = "roll_exits"
        self.tilt_applied = None
        self.nudge_count_this_roll = 0
        return True

    def roll_exits(self) -> int:
        """Roll 2d6 for the chosen door's exits."""
        if not self.active_door:
            return 7

        d1 = self.rng.randint(1, 6)
        d2 = self.rng.randint(1, 6)
        total = d1 + d2
        self.pending_exits_2d6 = total
        self.pending_exits_shape = self._resolve_2d6_shape(total, self.active_door.direction)
        self.phase = "exits_rolled"
        return total

    def nudge_exits(self, delta: int) -> Tuple[bool, str]:
        """Nudge 2d6 total by +1 or -1."""
        if self.phase != "exits_rolled" or self.pending_exits_2d6 is None:
            return False, "Not in exits roll phase."
        if delta not in (-1, 1):
            return False, "Nudge must be +1 or -1."

        cost = 1.0 if self.nudge_count_this_roll == 0 else 2.0
        if self.balance < cost:
            return False, f"Insufficient balance for Nudge ({cost} pts required)."

        new_total = max(2, min(12, self.pending_exits_2d6 + delta))
        if new_total == self.pending_exits_2d6:
            return False, "Total cannot exceed 2-12 range."

        self.pending_exits_2d6 = new_total
        self.pending_exits_shape = self._resolve_2d6_shape(new_total, self.active_door.direction)
        self.nudge_count_this_roll += 1
        self._add_ledger("nudge", -cost, {"nudge": delta, "new_total": new_total})
        return True, f"Nudged total to {new_total} (-{cost} pts)."

    def reroll_exits(self) -> Tuple[bool, str]:
        if self.phase != "exits_rolled":
            return False, "Not in exits roll phase."
        cost = min(5.0, 1.0 + self.rerolls_used)
        if self.balance < cost:
            return False, f"Insufficient balance for Reroll ({cost} pts required)."

        self.rerolls_used += 1
        self._add_ledger("reroll", -cost, {"phase": "exits"})
        new_total = self.roll_exits()
        return True, f"Rerolled exits: landed on 2d6 = {new_total} (-{cost} pts)."

    def accept_exits(self) -> bool:
        if self.phase != "exits_rolled":
            return False
        self.phase = "roll_type"
        return True

    def tilt_room_type(self, outcome: str, mode: str = "double") -> Tuple[bool, str]:
        """Tilt a room type before rolling (Cost: 1 pt)."""
        if self.phase != "roll_type":
            return False, "Tilt can only be used before rolling room type."
        if self.tilt_applied:
            return False, "Tilt already applied to this roll."
        if self.balance < 1.0:
            return False, "Insufficient balance for Tilt (1 pt required)."

        self.tilt_applied = (outcome, mode)
        self._add_ledger("tilt", -1.0, {"outcome": outcome, "mode": mode})
        return True, f"Tilted [{outcome.upper()}]: will {mode} weight for this roll (-1 pt)."

    def get_effective_type_weights(self) -> Dict[str, int]:
        weights = dict(self.config.get_room_weights())
        weights["anchor"] = weights.get("anchor", 0) + self.anchor_pity
        if self.tilt_applied:
            out, mode = self.tilt_applied
            if out in weights:
                if mode == "double":
                    weights[out] = weights[out] * 2
                elif mode == "halve":
                    weights[out] = max(1, weights[out] // 2)
        return weights

    def roll_room_type(self) -> str:
        """Roll the room type wheel with tilt and anchor pity."""
        weights = self.get_effective_type_weights()
        tot = sum(weights.values())
        r = self.rng.randrange(tot)
        kind = "empty"
        for k, w in weights.items():
            if r < w:
                kind = k
                break
            r -= w

        self.pending_room_kind = kind
        self.phase = "type_rolled"
        return kind

    def reroll_room_type(self) -> Tuple[bool, str]:
        if self.phase != "type_rolled":
            return False, "Not in room type roll phase."
        cost = min(5.0, 1.0 + self.rerolls_used)
        if self.balance < cost:
            return False, f"Insufficient balance for Reroll ({cost} pts required)."

        self.rerolls_used += 1
        self._add_ledger("reroll", -cost, {"phase": "room_type"})
        new_kind = self.roll_room_type()
        return True, f"Rerolled room type: landed on [{new_kind.upper()}] (-{cost} pts)."

    def commit_room(self) -> Dict[str, Any]:
        """Finalize and place the room on the blueprint."""
        if self.phase != "type_rolled" or not self.active_door or not self.pending_room_kind:
            return {}

        door = self.active_door
        kind = self.pending_room_kind
        pos = door.target_pos

        # Update pity
        if kind == "anchor":
            self.anchor_pity = 0
        else:
            self.anchor_pity = min(15, self.anchor_pity + 1)

        # Update doom if hazard or dead end
        if kind == "hazard":
            self._increase_doom()
        if self.pending_exits_2d6 == 2:
            self._increase_doom()

        # Connect back to entry
        exits = set(self.pending_exits_shape or {OPPOSITE[door.direction]})
        exits.add(OPPOSITE[door.direction])

        # Content generation
        name, desc = self.rng.choice(ROOM_CONTENT.get(kind, [("Vault Cell", "Dusty masonry.")]))
        loot = self.rng.randint(2, 5) if kind == "loot" else 0
        cache_name, cache_amt = "", 0
        if kind == "supplies":
            roll = self.rng.randrange(sum(c[2] for c in SUPPLY_CACHES))
            for c in SUPPLY_CACHES:
                if roll < c[2]:
                    cache_name, cache_amt = c[0], c[1]
                    break
                roll -= c[2]

        self.rooms_placed += 1
        room_dict = {
            "id": f"r{self.rooms_placed}",
            "x": pos[0],
            "y": pos[1],
            "kind": kind,
            "name": name,
            "description": desc,
            "exits": exits,
            "loot": loot,
            "supply_cache": cache_name,
            "supply_amount": cache_amt,
        }
        self.rooms[pos] = room_dict

        # Remove the door we just built through from the frontier
        self.frontier = [d for d in self.frontier if d.target_pos != pos and d != door]

        # Add new frontier doors from the placed room
        for d in sorted(exits):
            if d == OPPOSITE[door.direction]:
                continue
            dx, dy = DIRECTIONS[d]
            nbr_pos = (pos[0] + dx, pos[1] + dy)
            if nbr_pos in self.rooms:
                # Reciprocal link if neighbour has open exit facing here
                nbr_room = self.rooms[nbr_pos]
                if OPPOSITE[d] in nbr_room["exits"]:
                    nbr_room["exits"].add(OPPOSITE[d])
            else:
                self.frontier.append(Door(from_pos=pos, direction=d, target_pos=nbr_pos))

        self.active_door = None
        self.pending_exits_2d6 = None
        self.pending_exits_shape = None
        self.pending_room_kind = None
        self.tilt_applied = None

        # Check termination condition
        if self.doom >= self.doom_limit and self.rooms_placed >= 6:
            self.seal_dungeon()
        elif self.rooms_placed >= self.build_goal_rooms:
            self.seal_dungeon()
        else:
            self.phase = "choose_door"

        return room_dict

    def _increase_doom(self) -> None:
        if self.rooms_placed >= 6:
            self.doom = min(self.doom_limit, self.doom + 1)
        else:
            self.doom = min(self.doom_limit - 1, self.doom + 1)

    def relief_doom(self) -> Tuple[bool, str]:
        """Doom relief lever: Pay 2 points to reduce Doom by 1 (max 2 per build)."""
        if self.doom_relief_used >= 2:
            return False, "Doom relief already used maximum 2 times."
        if self.doom <= 0:
            return False, "Doom is already 0."
        if self.balance < 2.0:
            return False, "Insufficient balance for Doom relief (2 pts required)."

        self.doom -= 1
        self.doom_relief_used += 1
        self._add_ledger("doom_relief", -2.0, {"new_doom": self.doom})
        return True, f"Relieved 1 Doom! Current Doom: {self.doom}/{self.doom_limit} (-2 pts)."

    def dare_push_luck(self) -> Tuple[bool, str, int]:
        """Execute The Dare push-your-luck gamble on the frontier per M3_SPEC § 2.6."""
        if self.dares_used >= 3:
            return False, "Maximum 3 Dares per build reached.", 0
        if self.rooms_placed < 3 or self.rooms_placed >= self.build_goal_rooms - 1:
            return False, "Dare is only available between 3 rooms and (goal - 1) rooms.", 0
        if not self.frontier:
            return False, "No open doors on the frontier for a Dare.", 0

        self.dares_used += 1
        streak = 0
        unbanked = 0
        flips = []

        # Dare loop
        while self.frontier and self.rooms_placed < self.build_goal_rooms:
            flip = "HEADS" if self.rng.random() < 0.55 else "TAILS"
            flips.append(flip)
            if flip == "HEADS":
                streak += 1
                unbanked += streak
                # Place a Dare Hazard room through the newest door
                door = self.frontier.pop()
                pos = door.target_pos
                self.rooms_placed += 1
                exits = {OPPOSITE[door.direction], "n" if door.direction != "s" else "e"}
                self.rooms[pos] = {
                    "id": f"dare_{self.rooms_placed}",
                    "x": pos[0],
                    "y": pos[1],
                    "kind": "hazard",
                    "name": "Dare Trap Room",
                    "description": "A spiked hall spawned by a risky gambit.",
                    "exits": exits,
                    "loot": 0,
                    "supply_cache": "",
                    "supply_amount": 0,
                }
                # Check if we reached goal mid-streak
                if self.rooms_placed >= self.build_goal_rooms:
                    self._add_ledger("dare_bank", float(unbanked), {"streak": streak, "flips": flips})
                    return True, f"Dare completed at goal! Banked +{unbanked} pts with streak {streak}!", unbanked
                # Creator flips again up to 2 heads comfortably
                if streak >= 2 and self.rng.random() < 0.6:  # Bank
                    self._add_ledger("dare_bank", float(unbanked), {"streak": streak, "flips": flips})
                    return True, f"Banked Dare: +{unbanked} pts with streak {streak} ({', '.join(flips)})!", unbanked
            else:
                # Tails: lose unbanked points, door becomes a wall, +1 doom
                if self.frontier:
                    self.frontier.pop()
                self._increase_doom()
                return False, f"Dare failed on Tails! Forfeited unbanked points. +1 Doom ({self.doom}/{self.doom_limit}).", 0

        if unbanked > 0:
            self._add_ledger("dare_bank", float(unbanked), {"streak": streak, "flips": flips})
            return True, f"Banked +{unbanked} pts from Dare!", unbanked
        return False, "Dare ended.", 0

    def auto_fill(self) -> None:
        """Complete the remaining rooms taking oldest open doors without levers."""
        while not self.sealed and self.frontier and self.rooms_placed < self.build_goal_rooms:
            self.choose_door(0)
            self.roll_exits()
            self.accept_exits()
            self.roll_room_type()
            self.commit_room()
            if self.doom >= self.doom_limit:
                break
        self.seal_dungeon()

    def seal_dungeon(self) -> PreGeneratedDungeon:
        """Seal the dungeon, compute true R0 and T, and create PreGeneratedDungeon container."""
        self.sealed = True
        self.phase = "sealed"

        # 1. Clean up remaining frontier doors (turn them to walls)
        self.frontier.clear()

        # 2. Count actual reachable rooms from entrance (0, 0)
        reachable = self._compute_reachable_rooms()
        r0 = len(reachable)  # excluding entrance
        t = max(3, min(r0, round(r0 * 0.4)))

        # 3. Clean up room exits to only connect to actual reachable neighbours
        pregen_rooms: List[PreGeneratedRoom] = []
        all_positions = set(self.rooms.keys())

        for pos, r in sorted(self.rooms.items(), key=lambda item: item[1]["id"]):
            valid_exits = []
            for d in sorted(r["exits"]):
                dx, dy = DIRECTIONS[d]
                nbr = (pos[0] + dx, pos[1] + dy)
                if nbr in all_positions:
                    valid_exits.append(d)

            pregen_rooms.append(
                PreGeneratedRoom(
                    id=r["id"],
                    x=r["x"],
                    y=r["y"],
                    kind=r["kind"],
                    name=r["name"],
                    description=r["description"],
                    exits=valid_exits,
                    loot=r["loot"],
                    supply_cache=r["supply_cache"],
                    supply_amount=r["supply_amount"],
                )
            )

        # 4. Ratings
        ratings = rate_config(self.config)

        roll_records = [asdict(r) for r in self.roll_log]

        return PreGeneratedDungeon(
            dungeon_id=f"build_{self.seed}",
            name=f"Vault #{self.seed % 10000}",
            seed=self.seed,
            planned_rooms=self.build_goal_rooms,
            reachable_rooms=r0,
            threshold=t,
            starting_hp=self.config.starting_hp,
            starting_supplies=self.config.starting_supplies,
            starting_integrity=self.config.starting_integrity,
            danger_rating=ratings.danger_rating,
            reward_rating=ratings.reward_rating,
            score_multiplier=ratings.score_multiplier,
            briefing=self.config.briefing,
            rooms=pregen_rooms,
            roll_log=roll_records,
        )

    def _compute_reachable_rooms(self) -> Set[Tuple[int, int]]:
        """BFS from (0, 0) to find all connected non-entrance rooms."""
        visited = set()
        queue = [(0, 0)]
        while queue:
            curr = queue.pop(0)
            room = self.rooms.get(curr)
            if not room:
                continue
            for d in room["exits"]:
                dx, dy = DIRECTIONS[d]
                nbr = (curr[0] + dx, curr[1] + dy)
                if nbr in self.rooms and nbr not in visited and nbr != (0, 0):
                    visited.add(nbr)
                    queue.append(nbr)
        return visited
