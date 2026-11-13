"""Small, readable keyboard UI for the prototype."""

from __future__ import annotations

from typing import Any, Optional

from .content import TYPE_ICONS
from .engine import DIRECTIONS, Run
from .generation.config import DungeonConfig


class TerminalUI:
    def __init__(
        self,
        seed: int,
        dungeon_config: Optional[DungeonConfig] = None,
        pregenerated_dungeon: Optional[Any] = None,
    ):
        self.run = Run(seed, dungeon_config=dungeon_config, pregenerated_dungeon=pregenerated_dungeon)



    def _bar(self, value: int, maximum: int, width: int = 10) -> str:
        filled = round(value / maximum * width)
        return "█" * filled + "░" * (width - filled)

    def _show_room(self) -> None:
        run, room = self.run, self.run.room
        if room.kind == "entrance" and run.unsealed:
            name = "The Unsealed Entrance"
            description = "The cold stone has split apart. Daylight and a way out wait up the stair. [X]tract when ready."
        else:
            name = room.name
            description = room.description
        print(f"\n== {name} ==")
        print(description)
        if room.kind == "loot" and not room.claimed:
            print(f"You see: a cache worth {room.loot} loot. [L]oot it.")
        elif room.kind == "supplies" and room.used and room.visits > 1:
            print("You see: the crate is empty; you took its contents earlier.")
        elif room.kind == "anchor" and room.used:
            print("Special: the anchor's glow has faded.")
        elif room.kind == "hazard" and room.used:
            print("The immediate danger has passed, leaving a sour smell behind.")
        elif room.kind == "exit":
            print("Special: An escape route to the surface! [X]tract now to bank your loot.")
        print("Exits: " + ", ".join(run.visible_exits()))
        seal = "ENTRANCE UNSEALED" if run.unsealed else "entrance sealed"
        mult_str = f"  Mult: {run.score_multiplier}x" if run.score_multiplier != 1.0 else ""
        print(f"HP {run.hp}/{run.max_hp}  Supplies {run.supplies}  Loot {run.loot}{mult_str}  Integrity {self._bar(run.integrity, run.starting_integrity)} {run.integrity}/{run.starting_integrity}")
        progress_hint = "" if run.unsealed else " (explore 40% of the dungeon)"
        print(f"Rooms explored: {run.explored} · {seal}{progress_hint}")

    def _show_notebook(self) -> None:
        rooms = [room for room in self.run.rooms.values() if room.visited or room.position == (0, 0)]
        xs = [room.position[0] for room in rooms]
        ys = [room.position[1] for room in rooms]
        print("\n== NOTEBOOK ==  N is up; ? marks a stale, unverified room.")
        for y in range(max(ys), min(ys) - 1, -1):
            cells = []
            for x in range(min(xs), max(xs) + 1):
                position = (x, y)
                if position == self.run.position:
                    cells.append("[P]")
                elif position in self.run.rooms and self.run.rooms[position].visited:
                    room = self.run.rooms[position]
                    icon = "?" if room.stale else TYPE_ICONS[room.kind]
                    cells.append(f"[{icon}]")
                else:
                    cells.append("   ")
            print(" ".join(cells))
        print("@ entrance · . empty · + supplies · ! hazard · $ loot · * anchor · ? stale")
        if self.run.notes:
            print("Notes:")
            for position, note in sorted(self.run.notes.items()):
                print(f"  {position}: {note}")
        print(f"Auto-track: {'ON' if self.run.auto_track else 'OFF'}")

    def _messages(self) -> None:
        for message in self.run.consume_messages():
            if message.startswith("THE ENTRANCE UNSEALS"):
                print("\a", end="")
            print(f"! {message}")

    def _show_recap(self) -> None:
        run = self.run
        distance = run.distance_to_entrance()
        moves_back = str(distance) if distance is not None else "no mapped route"
        cause = {
            "extracted": "extraction",
            "dead": "death",
            "collapsed": "reality collapse",
            "quit": "abandoned run",
        }[run.status]
        print("\n== RUN RECAP ==")
        print(f"Cause: {cause}")
        print(f"Rooms explored: {run.explored}  ·  Farthest distance: {run.farthest_distance}")
        print(f"Moves back to entrance: {moves_back}  ·  Anchors found: {run.anchors_found}")
        if run.status == "extracted":
            print(f"Loot banked: {run.loot}  ·  Final Score: {run.score()}")
        else:
            print(f"Loot carried (lost): {run.loot}  ·  Would-be score (not banked): {run.potential_score()}  ·  Final Score: 0")
        print(f"Integrity at end: {run.integrity}/{run.starting_integrity}")


    def play(self) -> None:
        run = self.run
        name = run.pregenerated_dungeon.name if run.pregenerated_dungeon else run.dungeon_config.name
        ratings = run.ratings
        print("\nUNSTABLE DEPTHS — Exploration")
        print(f"Dungeon: {name} (Seed: {run.seed})")
        print(f"Danger Rating: {'★' * ratings.danger_rating}{'☆' * (5 - ratings.danger_rating)}  ·  Reward Rating: {'★' * ratings.reward_rating}{'☆' * (5 - ratings.reward_rating)}  ·  Multiplier: {ratings.score_multiplier}x")
        if ratings.warnings:
            for w in ratings.warnings:
                print(f"! Warning: {w}")
        print("Reach the entrance again after it unseals, or escape through a found exit.")
        self._show_room()
        while self.run.status == "active":
            self._messages()
            command = input("[N/E/S/W] Move  [L]oot [R]est [B]ook [T]rack [Note] [I]nspect [X]tract [Q]uit > ").strip().lower()
            if command in DIRECTIONS:
                self.run.move(command)
                self._messages()
                if self.run.status == "active":
                    self._show_room()
            elif command == "l":
                self.run.take_loot(); self._messages()
            elif command == "r":
                self.run.rest(); self._messages()
            elif command == "b":
                self._show_notebook()
            elif command == "t":
                self.run.auto_track = not self.run.auto_track
                print(f"Auto-track {'enabled' if self.run.auto_track else 'disabled'}.")
            elif command == "note":
                note = input("Note for this room (blank cancels): ").strip()
                if note:
                    self.run.notes[self.run.position] = note
            elif command == "i":
                self._show_room()
            elif command == "x":
                self.run.extract(); self._messages()
            elif command == "q":
                self.run.status = "quit"
            elif command:
                print("Unknown command.")
        print("\n== RUN OVER ==")
        if self.run.status == "extracted":
            print(f"Extracted. Loot banked: {self.run.loot}. Score: {self.run.score()}.")
        elif self.run.status == "dead":
            print(f"You died. Loot lost. Rooms explored: {self.run.explored}.")
        elif self.run.status == "collapsed":
            print(f"Reality collapsed. Loot lost. Rooms explored: {self.run.explored}.")
        else:
            print("Run abandoned; nothing was banked.")
        self._show_recap()
        try:
            from .logger import log_run
            log_run(self.run.to_metrics_dict())
        except Exception:
            pass

