"""Pure game logic for the v0.1 blind exploration slice."""

from __future__ import annotations

from dataclasses import dataclass, field
import random
from typing import Dict, Optional, Tuple

from .config import RulesConfig
from .content import ROOM_CONTENT, ROOM_WEIGHTS, SUPPLY_CACHES
from .generation.config import DungeonConfig, rate_config

Position = Tuple[int, int]
DIRECTIONS: Dict[str, Position] = {"n": (0, 1), "e": (1, 0), "s": (0, -1), "w": (-1, 0)}
OPPOSITE = {"n": "s", "s": "n", "e": "w", "w": "e"}
LEFT = {"n": "w", "w": "s", "s": "e", "e": "n"}
RIGHT = {value: key for key, value in LEFT.items()}


@dataclass
class Room:
    position: Position
    kind: str
    name: str
    description: str
    exits: set[str] = field(default_factory=set)
    visited: bool = False
    visits: int = 0
    stale: bool = False
    loot: int = 0
    supply_cache: str = ""
    supply_amount: int = 0
    claimed: bool = False
    used: bool = False


class Run:
    """A deterministic, lazy-generated dungeon run with no UI dependency."""

    def __init__(
        self,
        seed: int,
        config: Optional[RulesConfig] = None,
        dungeon_config: Optional[DungeonConfig] = None,
        pregenerated_dungeon: Optional[Any] = None,
    ):
        self.pregenerated_dungeon = pregenerated_dungeon
        self.dungeon_config = dungeon_config or DungeonConfig()
        if pregenerated_dungeon:
            self.config = config or RulesConfig(
                starting_hp=pregenerated_dungeon.starting_hp,
                max_hp=pregenerated_dungeon.starting_hp,
                starting_supplies=pregenerated_dungeon.starting_supplies,
                starting_integrity=pregenerated_dungeon.starting_integrity,
                planned_rooms=pregenerated_dungeon.planned_rooms,
            )
            self.seed = pregenerated_dungeon.seed
            self.score_multiplier = pregenerated_dungeon.score_multiplier
            self.threshold = pregenerated_dungeon.threshold
            from .generation.config import RatingBreakdown
            self.ratings = RatingBreakdown(
                danger_rating=pregenerated_dungeon.danger_rating,
                reward_rating=pregenerated_dungeon.reward_rating,
                depth_rating=min(5, max(1, round(pregenerated_dungeon.planned_rooms / 4))),
                score_multiplier=pregenerated_dungeon.score_multiplier,
                budget_delta=0,
            )
        elif dungeon_config:
            self.config = config or RulesConfig(
                starting_hp=dungeon_config.starting_hp,
                max_hp=dungeon_config.starting_hp,
                starting_supplies=dungeon_config.starting_supplies,
                starting_integrity=dungeon_config.starting_integrity,
                planned_rooms=dungeon_config.planned_rooms,
            )
            self.seed = seed
            self.ratings = rate_config(self.dungeon_config)
            self.score_multiplier = self.ratings.score_multiplier
            self.threshold = self.config.compute_threshold()
        else:
            self.config = config or RulesConfig()
            self.seed = seed
            self.ratings = rate_config(self.dungeon_config)
            self.score_multiplier = self.ratings.score_multiplier
            self.threshold = self.config.compute_threshold()

        self.rng = random.Random(self.seed)
        self.hp = self.config.starting_hp
        self.max_hp = self.config.max_hp
        self.supplies = self.config.starting_supplies
        self.loot = 0
        self.starting_integrity = self.config.starting_integrity
        self.integrity = self.starting_integrity
        self.new_room_integrity_cost = self.config.new_room_integrity_cost
        self.known_room_integrity_cost = self.config.known_room_integrity_cost
        self.anchor_repair = self.config.anchor_repair
        self.max_anchor_pity = self.config.max_anchor_pity
        self.planned_rooms = self.config.planned_rooms
        self.threshold_ratio = self.config.threshold_ratio
        # Every non-anchor room raises the next anchor's table weight by one.
        # This is intentionally generator state, not a player-visible resource.
        self.anchor_pity = 0
        self.position: Position = (0, 0)
        self.explored = 0
        self.found_exit_used = False
        self.unsealed = False
        self.unsealed_at_room: Optional[int] = None
        self.anchors_found = 0
        self.farthest_distance = 0
        self.status = "active"  # active, extracted, dead, collapsed, quit
        self.cause_detail = ""
        self.ri_min = self.starting_integrity
        self.moves_new = 0
        self.moves_known = 0
        self.supplies_gained = 0
        self.supply_rooms_found = 0
        self.loot_rooms_found = 0
        self.messages: list[str] = []
        self.auto_track = True
        self.notes: dict[Position, str] = {}

        if pregenerated_dungeon and pregenerated_dungeon.rooms:
            self.rooms: dict[Position, Room] = {}
            for r in pregenerated_dungeon.rooms:
                pos = (r.x, r.y)
                room_obj = Room(
                    position=pos,
                    kind=r.kind,
                    name=r.name,
                    description=r.description,
                    exits=set(r.exits),
                    visited=(pos == (0, 0)),
                    loot=r.loot,
                    supply_cache=r.supply_cache,
                    supply_amount=r.supply_amount,
                )
                self.rooms[pos] = room_obj
        else:
            entrance_exits = set(self.rng.sample(list(DIRECTIONS), k=2))
            self.rooms: dict[Position, Room] = {
                (0, 0): Room((0, 0), "entrance", "The Sealed Entrance", "The stair behind you is sealed by cold, unmoving stone.", entrance_exits, True)
            }

    @property
    def room(self) -> Room:
        return self.rooms[self.position]

    def visible_exits(self) -> list[str]:
        return sorted(direction.upper() for direction in self.room.exits)

    def weighted_kind(self) -> str:
        weights = dict(self.dungeon_config.get_room_weights())
        weights["anchor"] = weights.get("anchor", 0) + self.anchor_pity
        total = sum(weights.values())
        if total <= 0:
            return "empty"
        roll = self.rng.randrange(total)
        for kind, weight in weights.items():
            if roll < weight:
                return kind
            roll -= weight
        return "empty"

    def _roll_exits(self, entry: str) -> set[str]:
        """Resolve 2d6 exits relative to the direction the player entered from."""
        total = self.rng.randint(1, 6) + self.rng.randint(1, 6)
        forward, left, right, back = entry, LEFT[entry], RIGHT[entry], OPPOSITE[entry]
        if total == 2:
            exits = {back}
        elif total <= 4:
            exits = {back, left if self.rng.random() < 0.5 else right}
        elif total <= 6:
            exits = {back, forward}
        elif total == 7:
            exits = {back, forward, left if self.rng.random() < 0.5 else right}
        elif total <= 9:
            exits = {back, left, right}
        else:
            exits = {back, forward, left, right}
        # Lifeline: while the lock remains, a new room always offers a fresh way onward.
        if self.explored < self.threshold:
            exits.add(forward)
        return exits

    def _make_room(self, position: Position, entry: str) -> Room:
        kind = self.weighted_kind()
        if kind == "anchor":
            self.anchor_pity = 0
        else:
            self.anchor_pity = min(self.max_anchor_pity, self.anchor_pity + 1)
        name, description = self.rng.choice(ROOM_CONTENT[kind])
        room = Room(position, kind, name, description, self._roll_exits(entry))
        if kind == "loot":
            room.loot = self.rng.randint(2, 5)
        elif kind == "supplies":
            cache, amount, _, hint = self._weighted_supply_cache()
            room.supply_cache = cache
            room.supply_amount = amount
            room.description = f"{room.description} {hint}"
        self.rooms[position] = room
        return room

    def _weighted_supply_cache(self) -> tuple[str, int, int, str]:
        roll = self.rng.randrange(sum(cache[2] for cache in SUPPLY_CACHES))
        for cache in SUPPLY_CACHES:
            if roll < cache[2]:
                return cache
            roll -= cache[2]
        return SUPPLY_CACHES[0]

    def _enter(self, room: Room, new: bool) -> None:
        self.position = room.position
        room.visits += 1
        if new:
            self.moves_new += 1
            room.visited = True
            self.explored += 1
            self._change_integrity(-self.new_room_integrity_cost, "You press into uncharted space. Integrity -8.")
            self._resolve_room(room)
            if self.explored >= self.threshold and not self.unsealed:
                self.unsealed = True
                self.unsealed_at_room = self.explored
                self.messages.append("THE ENTRANCE UNSEALS. A distant mechanism answers with a heavy click.")
        else:
            self.moves_known += 1
            room.stale = False
            self._change_integrity(-self.known_room_integrity_cost, "You retrace a known route. Integrity -2.")
        distance = self.distance_to_entrance()
        if distance is not None:
            self.farthest_distance = max(self.farthest_distance, distance)
        self._integrity_symptoms(new)

    def _resolve_room(self, room: Room) -> None:
        if room.kind == "supplies":
            self.supply_rooms_found += 1
            gain = room.supply_amount
            self.supplies += gain
            self.supplies_gained += gain
            room.used = True
            self.messages.append(f"You take the {room.supply_cache.lower()}. +{gain} Supplies.")
        elif room.kind == "hazard":
            damage = self.rng.randint(self.config.hazard_damage_min, self.config.hazard_damage_max)
            self.hp -= damage
            room.used = True
            self.messages.append(f"The room bites back. HP -{damage}.")
            if self.hp <= 0:
                self.status = "dead"
                self.cause_detail = "killed by hazard"
                self.messages.append("You collapse in the dark.")
        elif room.kind == "loot":
            self.loot_rooms_found += 1
        elif room.kind == "anchor":
            self.anchors_found += 1
            repaired = min(self.anchor_repair, self.starting_integrity - self.integrity)
            self.integrity += repaired
            room.used = True
            self.messages.append(f"The anchor steadies the world. Integrity +{repaired}.")

    def _change_integrity(self, amount: int, message: Optional[str] = None) -> None:
        self.integrity = max(0, min(self.starting_integrity, self.integrity + amount))
        self.ri_min = min(self.ri_min, self.integrity)
        if message:
            self.messages.append(message)
        if self.integrity == 0 and self.status == "active":
            self.status = "collapsed"
            self.cause_detail = "reality collapse"
            self.messages.append("Reality gives way. The dungeon falls out from under you.")

    def _integrity_symptoms(self, entered_new: bool) -> None:
        visited = [room for room in self.rooms.values() if room.visited and room.position != self.position and room.kind != "entrance"]
        if self.integrity <= self.starting_integrity * self.config.symptom_stale_pct and visited:
            target = self.rng.choice(visited)
            if not target.stale:
                target.stale = True
                self.messages.append("Your notebook flickers: one earlier room is now unverified.")
        if self.integrity <= self.starting_integrity * self.config.symptom_morph_pct and not entered_new and self.status == "active":
            # Add an unexplored branch rather than remove a connection; this changes the map without softlocking it.
            candidates = [d for d in DIRECTIONS if d not in self.room.exits]
            if candidates:
                direction = self.rng.choice(candidates)
                self.room.exits.add(direction)
                self.messages.append(f"Stone scrapes somewhere nearby. A new exit opens to the {direction.upper()}.")

    def move(self, direction: str) -> bool:
        direction = direction.lower()
        if self.status != "active":
            return False
        if direction not in self.room.exits:
            self.messages.append("There is no exit in that direction.")
            return False
        if self.supplies <= self.config.low_supply_warning:
            self.messages.append(f"Supplies low: {self.supplies} moves before you start losing HP.")
        if self.integrity <= 20 and self.integrity > 0:
            self.messages.append(f"REALITY FAILING: {self.integrity} Integrity remaining before reality collapses.")
        dx, dy = DIRECTIONS[direction]
        destination = (self.position[0] + dx, self.position[1] + dy)
        if self.supplies > 0:
            self.supplies -= 1
        else:
            self.hp -= 1
            self.messages.append("With no supplies left, the march costs 1 HP.")
            if self.hp <= 0:
                self.status = "dead"
                self.cause_detail = "starvation on march"
                return False
        if destination in self.rooms:
            target = self.rooms[destination]
            target.exits.add(OPPOSITE[direction])
            self._enter(target, not target.visited and target.kind != "entrance")
        else:
            target = self._make_room(destination, direction)
            self._enter(target, True)
        return True

    def take_loot(self) -> None:
        room = self.room
        if room.kind != "loot" or room.claimed:
            self.messages.append("There is no loot left to take here.")
            return
        room.claimed = True
        self.loot += room.loot
        self.messages.append(f"You take {room.loot} loot. It only counts if you escape.")

    def rest(self) -> None:
        if self.status != "active":
            return
        if self.supplies < 2:
            self.messages.append("You need 2 Supplies to rest.")
            return
        self.supplies -= 2
        healed = min(2, self.max_hp - self.hp)
        self.hp += healed
        self._change_integrity(-self.known_room_integrity_cost, f"You rest. HP +{healed}; Integrity -2.")
        self._integrity_symptoms(False)

    def extract(self) -> bool:
        if self.room.kind == "exit":
            self.status = "extracted"
            self.found_exit_used = True
            self.messages.append("You squeeze through the forgotten shaft and reach the surface.")
            return True
        if self.position != (0, 0):
            self.messages.append("Extraction is only possible at the entrance or a found exit.")
            return False
        if not self.unsealed:
            self.messages.append("The entrance is still sealed. Explore further.")
            return False
        self.status = "extracted"
        self.messages.append("You climb into daylight with what you can carry.")
        return True

    def score(self) -> int:
        if self.status != "extracted":
            return 0
        return self.potential_score()

    def potential_score(self) -> int:
        """Score the current carried loot would earn if it were extracted now."""
        base = self.loot * self.explored + (2 if not self.auto_track else 0)
        return round(base * self.score_multiplier)


    def distance_to_entrance(self) -> Optional[int]:
        """Shortest currently mapped route to the entrance, or None if disconnected."""
        frontier = [(self.position, 0)]
        seen = {self.position}
        while frontier:
            position, distance = frontier.pop(0)
            if position == (0, 0):
                return distance
            room = self.rooms[position]
            for direction in room.exits:
                dx, dy = DIRECTIONS[direction]
                neighbor = (position[0] + dx, position[1] + dy)
                if neighbor in self.rooms and neighbor not in seen:
                    seen.add(neighbor)
                    frontier.append((neighbor, distance + 1))
        return None

    def consume_messages(self) -> list[str]:
        messages, self.messages = self.messages, []
        return messages

    def to_metrics_dict(self, config_id: Optional[str] = None, mode: Optional[str] = None) -> dict:
        """Produce the standardized metrics dictionary as specified in BUILD_SPEC § 3.9."""
        distance = self.distance_to_entrance()
        moves_back = distance if distance is not None else -1
        cause = self.cause_detail or {
            "extracted": "safe extraction",
            "dead": "character death",
            "collapsed": "reality collapse",
            "quit": "abandoned run",
        }.get(self.status, self.status)

        return {
            "seed": self.seed,
            "config_id": config_id or self.dungeon_config.id,
            "mode": mode or self.dungeon_config.mode,
            "outcome": self.status,
            "rooms_explored": self.explored,
            "R0": self.planned_rooms,
            "T": self.threshold,
            "unsealed_at_room": self.unsealed_at_room,
            "farthest_distance": self.farthest_distance,
            "moves_new": self.moves_new,
            "moves_known": self.moves_known,
            "hp_end": self.hp,
            "supplies_end": self.supplies,
            "ri_end": self.integrity,
            "ri_min": self.ri_min,
            "anchors_found": self.anchors_found,
            "supply_rooms_found": self.supply_rooms_found,
            "supplies_gained": self.supplies_gained,
            "loot_rooms_found": self.loot_rooms_found,
            "loot_carried": self.loot,
            "would_be_score": self.potential_score(),
            "score": self.score(),
            "found_exit_used": self.found_exit_used,
            "moves_from_entrance_at_end": moves_back,
            "cause_detail": cause,
        }

