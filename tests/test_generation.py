import unittest

from unstable_depths.engine import Run
from unstable_depths.generation import (
    DungeonConfig,
    ModuleConfig,
    get_default_contracts,
    rate_config,
    validate_config,
)
from sim import CautiousBot, run_simulation


class GenerationAndContractsTests(unittest.TestCase):
    def test_default_contracts_validate(self):
        contracts = get_default_contracts()
        self.assertEqual(len(contracts), 3)
        for c in contracts:
            issues = validate_config(c)
            self.assertEqual(issues, [], f"Contract {c.id} had validation issues: {issues}")

    def test_rating_breakdown_reflects_danger_and_reward(self):
        contracts = get_default_contracts()
        cellar_rating = rate_config(contracts[0])
        tomb_rating = rate_config(contracts[2])

        self.assertLess(cellar_rating.danger_rating, tomb_rating.danger_rating)
        self.assertLess(cellar_rating.score_multiplier, tomb_rating.score_multiplier)
        self.assertGreaterEqual(tomb_rating.danger_rating, 3)

    def test_ri_guardrail_validation_catches_invalid_configs(self):
        # A config where T * 8 > starting_RI - 10
        broken = DungeonConfig(
            id="impossible",
            planned_rooms=40,  # T = 16 => decay = 128
            starting_integrity=130,  # 130 - 10 = 120 < 128
        )
        issues = validate_config(broken)
        self.assertTrue(any("RI guardrail" in issue for issue in issues))

    def test_found_exit_allows_immediate_extraction_without_threshold(self):
        run = Run(seed=42)
        # Force current room to be a found exit
        run.rooms[run.position].kind = "exit"
        run.unsealed = False
        self.assertEqual(run.explored, 0)
        self.assertTrue(run.extract())
        self.assertEqual(run.status, "extracted")
        self.assertTrue(run.found_exit_used)

    def test_found_exit_lowers_multiplier(self):
        normal = DungeonConfig(
            planned_rooms=10,
            modules={"room_type": ModuleConfig(weights={"empty": 40, "loot": 20, "exit": 0})},
        )
        with_exit = DungeonConfig(
            planned_rooms=10,
            modules={"room_type": ModuleConfig(weights={"empty": 40, "loot": 20, "exit": 10})},
        )
        self.assertGreater(rate_config(normal).score_multiplier, rate_config(with_exit).score_multiplier)

    def test_contracts_simulation_cautious_survival(self):
        # M3a-AC-02: every shipped contract validates and Cautious bot reaches threshold
        contracts = get_default_contracts()
        for c in contracts:
            res = run_simulation(CautiousBot, num_runs=50, dungeon_config=c)
            self.assertGreaterEqual(res["extraction_rate"], 0.80)


if __name__ == "__main__":
    unittest.main()
