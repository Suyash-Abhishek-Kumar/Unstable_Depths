"""Configuration and rules data models for Unstable Depths."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple


@dataclass
class RulesConfig:
    """Tunable rule constants and limits."""

    starting_hp: int = 10
    max_hp: int = 10
    starting_supplies: int = 15
    starting_integrity: int = 300
    new_room_integrity_cost: int = 8
    known_room_integrity_cost: int = 2
    anchor_repair: int = 45
    max_anchor_pity: int = 15

    # Threshold rules
    planned_rooms: int = 10
    threshold_ratio: float = 0.4
    t_min: int = 3

    # Survival costs
    rest_supply_cost: int = 2
    rest_heal_amount: int = 2
    hazard_damage_min: int = 1
    hazard_damage_max: int = 3
    low_supply_warning: int = 3
    low_hp_warning: int = 3

    # Symptom cutoffs (percentages of starting integrity)
    symptom_stale_pct: float = 0.70
    symptom_morph_pct: float = 0.40

    # Loot ranges
    loot_min: int = 2
    loot_max: int = 5

    def compute_threshold(self) -> int:
        return max(self.t_min, round(self.planned_rooms * self.threshold_ratio))
