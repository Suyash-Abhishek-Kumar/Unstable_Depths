"""Full Blueprint terminal UI for Build Mode per M3_SPEC.md § 2.9."""

from __future__ import annotations

import time
from typing import Optional

from .build import BuildSession, PreGeneratedDungeon


class BuildModeUI:
    """Renders the blueprint screen, door selection, levers, and doom track."""

    def __init__(self, seed: int, starting_budget: float = 12.0):
        self.session = BuildSession(seed=seed, starting_budget=starting_budget)
        self.cursor_door_idx = 0

    def _render_blueprint(self) -> None:
        s = self.session
        rooms = s.rooms
        frontier = s.frontier

        all_coords = list(rooms.keys()) + [d.target_pos for d in frontier]
        xs = [pos[0] for pos in all_coords]
        ys = [pos[1] for pos in all_coords]

        doom_filled = "▮" * s.doom
        doom_empty = "▯" * (s.doom_limit - s.doom)
        next_reroll = min(5, 1 + s.rerolls_used)

        print("\n" + "=" * 70)
        print(f" BUILD · {s.config.name} (Seed {s.seed})  |  Rooms: {s.rooms_placed}/{s.build_goal_rooms}  |  Doom: [{doom_filled}{doom_empty}] {s.doom}/{s.doom_limit}")
        print(f" Balance: {s.balance:.1f} pts  |  Next Reroll: {next_reroll} pts  |  Dares Used: {s.dares_used}/3")
        print("-" * 70)

        icon_map = {
            "entrance": "@",
            "empty": ".",
            "supplies": "+",
            "hazard": "!",
            "loot": "$",
            "anchor": "*",
            "exit": "E",
        }

        for y in range(max(ys), min(ys) - 1, -1):
            row_chars = []
            for x in range(min(xs), max(xs) + 1):
                pos = (x, y)
                if pos in rooms:
                    r = rooms[pos]
                    icon = icon_map.get(r["kind"], "?")
                    row_chars.append(f"[{icon}]")
                elif any(d.target_pos == pos for d in frontier):
                    door_indices = [idx for idx, d in enumerate(frontier) if d.target_pos == pos]
                    if s.phase == "choose_door" and door_indices and door_indices[0] == self.cursor_door_idx:
                        row_chars.append("[>]")
                    else:
                        row_chars.append(" · ")
                else:
                    row_chars.append("   ")
            print(" ".join(row_chars))

        print("-" * 70)
        print(" @ entrance  . empty  + supplies  ! hazard  $ loot  * anchor  E exit  · open door  [>] cursor")

    def run_build_loop(self) -> Optional[PreGeneratedDungeon]:
        s = self.session

        while not s.sealed:
            self._render_blueprint()

            # Phase 1: Choose an open door
            if s.phase == "choose_door":
                if not s.frontier:
                    print("! No more open doors on the frontier. Sealing dungeon...")
                    break

                self.cursor_door_idx = min(self.cursor_door_idx, len(s.frontier) - 1)
                active = s.frontier[self.cursor_door_idx]
                from_room = s.rooms.get(active.from_pos, {})
                print(f"\nFrontier Door [{self.cursor_door_idx + 1}/{len(s.frontier)}]: Leading {active.direction.upper()} from {from_room.get('name', 'Room')} into ({active.target_pos[0]}, {active.target_pos[1]})")
                print("Options:")
                print(" [Enter] Expand this door")
                print(" [N/P]   Next/Previous frontier door cursor")
                print(" [D]     Dare push-your-luck gamble (flip coin)")
                print(" [O]     Doom relief (-2 pts for -1 Doom)" + ("" if s.balance >= 2.0 and s.doom > 0 else " [DISABLED]"))
                print(" [A]     Auto-fill remaining rooms")
                print(" [Z]     Seal dungeon now" if s.rooms_placed >= 6 else "")
                print(" [Q]     Abort build")

                cmd = input("\nAction > ").strip().lower()
                if cmd == "" or cmd == "enter":
                    s.choose_door(self.cursor_door_idx)
                elif cmd == "n":
                    self.cursor_door_idx = (self.cursor_door_idx + 1) % len(s.frontier)
                elif cmd == "p":
                    self.cursor_door_idx = (self.cursor_door_idx - 1) % len(s.frontier)
                elif cmd == "d":
                    ok, msg, pts = s.dare_push_luck()
                    print(f"\n{msg}")
                    time.sleep(1.0)
                elif cmd == "o":
                    ok, msg = s.relief_doom()
                    print(f"\n{msg}")
                    time.sleep(1.0)
                elif cmd == "a":
                    print("\nAuto-filling remaining rooms...")
                    s.auto_fill()
                    break
                elif cmd == "z" and s.rooms_placed >= 6:
                    s.seal_dungeon()
                    break
                elif cmd == "q":
                    print("Build aborted.")
                    return None

            # Phase 2: Roll Exits
            elif s.phase == "roll_exits":
                print(f"\n--- ROLLING EXITS (2d6) ---")
                total = s.roll_exits()
                print(f"Result: 2d6 = {total} -> Exits shape: {sorted(list(s.pending_exits_shape or []))}")

            # Phase 3: Exits Rolled (Nudge, Reroll, Accept)
            elif s.phase == "exits_rolled":
                print(f"\nExits Result: 2d6 = {s.pending_exits_2d6} -> Exits: {sorted(list(s.pending_exits_shape or []))}")
                nudge_cost = 1.0 if s.nudge_count_this_roll == 0 else 2.0
                reroll_cost = min(5.0, 1.0 + s.rerolls_used)

                print(f" [Enter] Accept exits")
                print(f" [N+]    Nudge +1 ({nudge_cost} pts)" + ("" if s.balance >= nudge_cost else " [NO BALANCE]"))
                print(f" [N-]    Nudge -1 ({nudge_cost} pts)" + ("" if s.balance >= nudge_cost else " [NO BALANCE]"))
                print(f" [R]     Reroll exits ({reroll_cost} pts)" + ("" if s.balance >= reroll_cost else " [NO BALANCE]"))

                cmd = input("\nDecision > ").strip().lower()
                if cmd == "" or cmd == "enter":
                    s.accept_exits()
                elif cmd in ("n+", "+"):
                    ok, msg = s.nudge_exits(1)
                    print(f"\n{msg}")
                elif cmd in ("n-", "-"):
                    ok, msg = s.nudge_exits(-1)
                    print(f"\n{msg}")
                elif cmd == "r":
                    ok, msg = s.reroll_exits()
                    print(f"\n{msg}")

            # Phase 4: Room Type Roll (Tilt or Roll)
            elif s.phase == "roll_type":
                print(f"\n--- ROOM TYPE WHEEL ---")
                weights = s.get_effective_type_weights()
                tot = sum(weights.values())
                print("Slices & Odds:")
                for k, w in weights.items():
                    print(f"  {k.capitalize():10} : {w} pts ({(w/tot)*100:.1f}%)")

                print("\nOptions:")
                print(" [Enter] Spin room-type wheel")
                print(" [T]     Tilt weight of one slice (Cost: 1 pt)")

                cmd = input("\nDecision > ").strip().lower()
                if cmd == "" or cmd == "enter":
                    kind = s.roll_room_type()
                    print(f"\nWheel landed on: [{kind.upper()}]!")
                elif cmd == "t":
                    target = input("Which slice to tilt? (empty, supplies, hazard, loot, anchor) > ").strip().lower()
                    mode = input("Tilt mode? ([D]ouble / [H]alve) > ").strip().lower()
                    m = "double" if mode in ("", "d", "double") else "halve"
                    ok, msg = s.tilt_room_type(target, m)
                    print(f"\n{msg}")

            # Phase 5: Room Type Rolled (Accept or Reroll)
            elif s.phase == "type_rolled":
                print(f"\nOutcome: [{s.pending_room_kind.upper()}]")
                reroll_cost = min(5.0, 1.0 + s.rerolls_used)
                print(f" [Enter] Commit room to blueprint")
                print(f" [R]     Reroll room type ({reroll_cost} pts)" + ("" if s.balance >= reroll_cost else " [NO BALANCE]"))

                cmd = input("\nDecision > ").strip().lower()
                if cmd == "" or cmd == "enter":
                    placed = s.commit_room()
                    print(f"\n✓ Placed room #{s.rooms_placed}: {placed.get('name', 'Room')} [{placed.get('kind', '').upper()}]!")
                    time.sleep(0.5)
                elif cmd == "r":
                    ok, msg = s.reroll_room_type()
                    print(f"\n{msg}")

        # Sealing & Recap
        dungeon = s.seal_dungeon() if not s.sealed else s.seal_dungeon()
        self._render_blueprint()

        print("\n" + "=" * 70)
        print("                   DUNGEON SEALED & COMPLETE!                 ")
        print("=" * 70)
        print(f"Name: {dungeon.name}  ·  Seed: {dungeon.seed}")
        print(f"Reachable Rooms (R0): {dungeon.reachable_rooms}  ·  Threshold (T): {dungeon.threshold}")
        print(f"Planned Stopping Goal: {dungeon.planned_rooms}")
        print(f"Danger Rating: {'★' * dungeon.danger_rating}{'☆' * (5 - dungeon.danger_rating)}")
        print(f"Reward Rating: {'★' * dungeon.reward_rating}{'☆' * (5 - dungeon.reward_rating)}")
        print(f"Score Multiplier: {dungeon.score_multiplier}x")
        print(f"Remaining Balance: {s.balance:.1f} pts  |  Total Rooms Built: {len(dungeon.rooms)}")

        export_choice = input("\nExport to custom_vault.dungeon? [y/N] > ").strip().lower()
        if export_choice == "y":
            Path("custom_vault.dungeon").write_text(dungeon.to_json(), encoding="utf-8")
            print("✓ Saved to custom_vault.dungeon")

        return dungeon
