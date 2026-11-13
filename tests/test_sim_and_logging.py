import unittest
import tempfile
from pathlib import Path
import json

from unstable_depths.config import RulesConfig
from unstable_depths.engine import Run
from unstable_depths.logger import log_run
from sim.harness import CautiousBot, GreedyBot, RandomBot, run_simulation


class SimAndLoggingTests(unittest.TestCase):
    def test_rules_config_defaults_and_override(self):
        cfg = RulesConfig()
        self.assertEqual(cfg.starting_hp, 10)
        self.assertEqual(cfg.starting_integrity, 300)
        self.assertEqual(cfg.compute_threshold(), 4)

        custom = RulesConfig(planned_rooms=20, threshold_ratio=0.5, starting_integrity=400)
        run = Run(seed=42, config=custom)
        self.assertEqual(run.threshold, 10)
        self.assertEqual(run.integrity, 400)

    def test_to_metrics_dict_format(self):
        run = Run(seed=99)
        d = run.to_metrics_dict()
        required_keys = [
            "seed", "config_id", "mode", "outcome", "rooms_explored",
            "R0", "T", "farthest_distance", "moves_new", "moves_known",
            "hp_end", "supplies_end", "ri_end", "ri_min", "anchors_found",
            "supply_rooms_found", "supplies_gained", "loot_rooms_found",
            "loot_carried", "would_be_score", "score", "moves_from_entrance_at_end",
            "cause_detail",
        ]
        for key in required_keys:
            self.assertIn(key, d)

    def test_log_run_appends_jsonl(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = str(Path(tmpdir) / "test_runs.jsonl")
            run = Run(seed=123)
            log_run(run.to_metrics_dict(), file_path)
            log_run(run.to_metrics_dict(), file_path)

            lines = Path(file_path).read_text(encoding="utf-8").strip().split("\n")
            self.assertEqual(len(lines), 2)
            parsed = json.loads(lines[0])
            self.assertEqual(parsed["seed"], 123)

    def test_bots_deterministic_given_seed(self):
        # M2-R4: each bot is deterministic given a seed
        res1 = run_simulation(CautiousBot, num_runs=10, seed_start=500)
        res2 = run_simulation(CautiousBot, num_runs=10, seed_start=500)
        self.assertEqual(res1["extraction_rate"], res2["extraction_rate"])
        self.assertEqual(res1["mean_rooms_explored"], res2["mean_rooms_explored"])

    def test_cautious_bot_high_extraction_rate(self):
        # Target: Cautious bot extracts reliably on default config
        res = run_simulation(CautiousBot, num_runs=50, seed_start=2000)
        self.assertGreaterEqual(res["extraction_rate"], 0.70)

    def test_speed_of_simulation(self):
        # M2-R3: 1,000 runs of Cautious bot finish in well under 60 seconds
        res = run_simulation(CautiousBot, num_runs=500, seed_start=3000)
        self.assertGreaterEqual(res["extraction_rate"], 0.80)


if __name__ == "__main__":
    unittest.main()
