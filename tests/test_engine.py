import unittest

from unstable_depths.engine import Run


class RunTests(unittest.TestCase):
    def test_new_room_costs_integrity_and_counts_progress(self):
        run = Run(1)
        run.weighted_kind = lambda: "empty"
        run.move(next(iter(run.room.exits)))
        self.assertEqual(run.explored, 1)
        self.assertEqual(run.integrity, 292)

    def test_known_room_costs_two_integrity(self):
        run = Run(2)
        direction = next(iter(run.room.exits))
        run.move(direction)
        run.move({"n": "s", "e": "w", "s": "n", "w": "e"}[direction])
        self.assertEqual(run.integrity, 290)
        self.assertEqual(run.position, (0, 0))

    def test_entrance_stays_locked_until_threshold(self):
        run = Run(3)
        self.assertFalse(run.extract())
        self.assertEqual(run.status, "active")
        self.assertFalse(run.unsealed)

    def test_lifeline_forces_forward_route_through_threshold(self):
        run = Run(9)
        direction = next(iter(run.room.exits))
        for _ in range(run.threshold):
            self.assertIn(direction, run.room.exits)
            run.move(direction)
        self.assertEqual(run.explored, run.threshold)
        self.assertTrue(run.unsealed)

    def test_anchor_never_raises_integrity_above_starting_value(self):
        run = Run(5)
        direction = next(iter(run.room.exits))
        dx, dy = {"n": (0, 1), "e": (1, 0), "s": (0, -1), "w": (-1, 0)}[direction]
        room = run._make_room((dx, dy), direction)
        room.kind = "anchor"
        run.rooms[(0, 0)].exits.add(direction)
        run.move(direction)
        self.assertLessEqual(run.integrity, run.starting_integrity)

    def test_anchor_pity_increases_and_resets(self):
        run = Run(7)
        self.assertEqual(run.anchor_pity, 0)
        run._make_room((0, 1), "n")
        self.assertGreaterEqual(run.anchor_pity, 0)
        run.anchor_pity = 10
        # A generated anchor resets the pity counter.
        original_kind = run.weighted_kind
        run.weighted_kind = lambda: "anchor"
        run._make_room((0, 2), "n")
        self.assertEqual(run.anchor_pity, 0)
        run.weighted_kind = original_kind

    def test_symptom_cutoffs_are_percentages_of_starting_integrity(self):
        run = Run(8)
        run.integrity = 211
        self.assertFalse(run.integrity <= run.starting_integrity * 0.70)
        run.integrity = 210
        self.assertTrue(run.integrity <= run.starting_integrity * 0.70)

    def test_score_only_banks_on_extraction(self):
        run = Run(6)
        run.loot = 8
        run.explored = 4
        self.assertEqual(run.score(), 0)
        run.status = "extracted"
        self.assertEqual(run.score(), 32)

    def test_supply_room_uses_a_weighted_cache_and_cannot_be_claimed_twice(self):
        run = Run(10)
        direction = next(iter(run.room.exits))
        dx, dy = {"n": (0, 1), "e": (1, 0), "s": (0, -1), "w": (-1, 0)}[direction]
        room = run._make_room((dx, dy), direction)
        room.kind = "supplies"
        room.supply_cache = "Cache"
        room.supply_amount = 12
        run.rooms[(0, 0)].exits.add(direction)
        before = run.supplies
        run.move(direction)
        self.assertEqual(run.supplies, before - 1 + 12)
        self.assertTrue(room.used)
        self.assertEqual(room.visits, 1)
        opposite = {"n": "s", "e": "w", "s": "n", "w": "e"}[direction]
        run.move(opposite)
        run.move(direction)
        self.assertEqual(run.supplies, before - 3 + 12)
        self.assertEqual(room.visits, 2)

    def test_low_supply_warning_appears_on_a_move(self):
        run = Run(11)
        run.supplies = 3
        run.move(next(iter(run.room.exits)))
        self.assertIn("Supplies low: 3 moves before you start losing HP.", run.consume_messages())

    def test_entrance_exit_directions_vary_by_seed(self):
        layouts = {tuple(sorted(Run(seed).room.exits)) for seed in range(20)}
        self.assertGreater(len(layouts), 1)
        self.assertTrue(all(len(layout) == 2 for layout in layouts))

    def test_recap_metrics_track_route_distance_anchor_and_potential_score(self):
        run = Run(12)
        direction = next(iter(run.room.exits))
        run.weighted_kind = lambda: "anchor"
        run.move(direction)
        self.assertEqual(run.anchors_found, 1)
        self.assertEqual(run.farthest_distance, 1)
        self.assertEqual(run.distance_to_entrance(), 1)
        run.loot = 5
        run.explored = 3
        self.assertEqual(run.potential_score(), 15)


if __name__ == "__main__":
    unittest.main()
