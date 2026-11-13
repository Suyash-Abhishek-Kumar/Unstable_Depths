import unittest
import json
import tempfile
from pathlib import Path

from unstable_depths.engine import Run
from unstable_depths.generation import (
    BuildSession,
    CoinStreakDevice,
    PreGeneratedDungeon,
    TwoD6Device,
    WeightedTableDevice,
)


class BuildModeTests(unittest.TestCase):
    def test_devices_deterministic(self):
        import random
        r1 = random.Random(42)
        r2 = random.Random(42)

        d1 = TwoD6Device()
        d2 = TwoD6Device()
        self.assertEqual(d1.roll(r1), d2.roll(r2))

        coin1 = CoinStreakDevice()
        coin2 = CoinStreakDevice()
        self.assertEqual(coin1.roll(r1), coin2.roll(r2))

        table = {"empty": 40, "hazard": 20, "loot": 15}
        w1 = WeightedTableDevice(table)
        w2 = WeightedTableDevice(table)
        self.assertEqual(w1.roll(r1), w2.roll(r2))

    def test_build_session_full_lifecycle(self):
        # M3b-R1 to R11: Room-by-room loop, doors, levers, sealing
        session = BuildSession(seed=123, starting_budget=12.0)
        self.assertEqual(session.rooms_placed, 0)
        self.assertGreater(len(session.frontier), 0)

        # Step 1: choose door 0
        self.assertTrue(session.choose_door(0))
        # Roll exits
        total = session.roll_exits()
        self.assertGreaterEqual(total, 2)
        # Nudge exits (costs 1 pt)
        initial_bal = session.balance
        ok, msg = session.nudge_exits(1 if total < 12 else -1)
        self.assertTrue(ok)
        self.assertEqual(session.balance, initial_bal - 1.0)
        # Accept exits
        self.assertTrue(session.accept_exits())

        # Tilt room type
        ok, msg = session.tilt_room_type("loot", "double")
        self.assertTrue(ok)
        self.assertEqual(session.balance, initial_bal - 2.0)

        # Roll room type and commit
        kind = session.roll_room_type()
        self.assertIsNotNone(kind)
        placed = session.commit_room()
        self.assertEqual(session.rooms_placed, 1)

        # Auto-fill the rest to verify termination and sealing
        session.auto_fill()
        self.assertTrue(session.sealed)
        dungeon = session.seal_dungeon()
        self.assertIsInstance(dungeon, PreGeneratedDungeon)
        self.assertGreater(dungeon.reachable_rooms, 0)
        self.assertGreaterEqual(dungeon.threshold, 3)
        self.assertEqual(dungeon.threshold, max(3, min(dungeon.reachable_rooms, round(dungeon.reachable_rooms * 0.4))))

    def test_dungeon_serialization_and_replay(self):
        # M3b-AC-01: exporting and importing produces identical dungeon
        session = BuildSession(seed=999)
        session.auto_fill()
        dungeon = session.seal_dungeon()
        json_data = dungeon.to_json()


        imported = PreGeneratedDungeon.from_json(json_data)
        self.assertEqual(imported.seed, dungeon.seed)
        self.assertEqual(imported.planned_rooms, dungeon.planned_rooms)
        self.assertEqual(imported.threshold, dungeon.threshold)
        self.assertEqual(len(imported.rooms), len(dungeon.rooms))
        self.assertEqual(imported.rooms[0].name, dungeon.rooms[0].name)

    def test_run_with_pregenerated_dungeon(self):
        session = BuildSession(seed=777)
        session.auto_fill()
        dungeon = session.seal_dungeon()

        run = Run(seed=dungeon.seed, pregenerated_dungeon=dungeon)
        self.assertEqual(run.threshold, dungeon.threshold)
        self.assertEqual(run.planned_rooms, dungeon.planned_rooms)
        self.assertIn((0, 0), run.rooms)
        self.assertEqual(run.rooms[(0, 0)].kind, "entrance")



if __name__ == "__main__":
    unittest.main()
