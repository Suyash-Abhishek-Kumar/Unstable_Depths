"""Dungeon configuration schema, pricing, ratings, and validation for M3a.

Reference: BUILD_SPEC.md § 7 (M3a: Config, Pricing, and Contracts)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ModuleConfig:
    """Configuration for a generation module."""

    mode: str = "plain"  # off | plain | custom
    device: str = "weighted"  # weighted | two_d6 | coin_streak
    table_id: str = "medieval_plain"
    weights: Dict[str, int] = field(default_factory=dict)
    masks: List[str] = field(default_factory=list)


@dataclass
class RatingBreakdown:
    """Calculated ratings for a dungeon configuration."""

    danger_rating: int  # 1 to 5
    reward_rating: int  # 1 to 5
    depth_rating: int   # 1 to 5
    score_multiplier: float  # e.g. 1.0 to 2.5
    budget_delta: int   # Net points spent or earned
    warnings: List[str] = field(default_factory=list)


@dataclass
class DungeonConfig:
    """Full versioned configuration for a run or contract."""

    id: str = "default_medieval"
    name: str = "The Crypt Descent"
    description: str = "A standard run through cold medieval vaults."
    schema_version: int = 1
    mode: str = "contract"  # contract | odds_only
    theme: str = "medieval"
    planned_rooms: int = 10
    starting_hp: int = 10
    starting_supplies: int = 15
    starting_integrity: int = 300
    briefing: Dict[str, bool] = field(default_factory=lambda: {"show_theme": True, "show_danger": True})
    modules: Dict[str, ModuleConfig] = field(default_factory=dict)

    def __post_init__(self):
        if not self.modules:
            self.modules = {
                "room_type": ModuleConfig(
                    mode="plain",
                    device="weighted",
                    table_id="medieval_room_plain",
                    weights={"empty": 40, "supplies": 20, "hazard": 20, "loot": 15, "anchor": 5, "exit": 0},
                ),
                "exits": ModuleConfig(mode="plain", device="two_d6"),
                "anchors_exits": ModuleConfig(mode="off"),
            }

    def get_room_weights(self) -> Dict[str, int]:
        """Return effective room weights taking custom modules into account."""
        room_mod = self.modules.get("room_type")
        if room_mod and room_mod.weights:
            w = dict(room_mod.weights)
            for m in room_mod.masks:
                w.pop(m, None)
            return w
        return {"empty": 40, "supplies": 20, "hazard": 20, "loot": 15, "anchor": 5, "exit": 0}


def validate_config(config: DungeonConfig) -> List[str]:
    """Validate a DungeonConfig against core guardrails and rules.

    Returns a list of validation error messages. Empty list means valid.
    """
    errors: List[str] = []

    if config.schema_version != 1:
        errors.append(f"Unsupported schema_version: {config.schema_version}")

    if config.planned_rooms < 3:
        errors.append(f"planned_rooms must be at least 3, got {config.planned_rooms}")

    # Threshold calculation
    t = max(3, round(config.planned_rooms * 0.4))
    # RI Guardrail: T * decay_new <= starting_RI - safety_margin (safety margin = 10)
    decay_cost = t * 8
    safety_margin = 10
    if decay_cost > config.starting_integrity - safety_margin:
        errors.append(
            f"RI guardrail violated: required baseline decay {decay_cost} exceeds starting RI {config.starting_integrity} minus margin {safety_margin}"
        )

    # Validate room weights
    weights = config.get_room_weights()
    if not weights or sum(weights.values()) <= 0:
        errors.append("Room weights must have at least one outcome with positive weight.")

    # At least one resource or safe outcome to prevent pure trap deadlocks
    safe_outcomes = weights.get("empty", 0) + weights.get("supplies", 0) + weights.get("anchor", 0)
    if safe_outcomes <= 0:
        errors.append("Room table must include at least one safe, supply, or anchor outcome.")

    return errors


def rate_config(config: DungeonConfig) -> RatingBreakdown:
    """Deterministically compute Danger Rating, Reward Rating, Score Multiplier, and Budget Delta."""
    weights = config.get_room_weights()
    total_w = max(1, sum(weights.values()))

    hazard_pct = (weights.get("hazard", 0) / total_w) * 100
    loot_pct = (weights.get("loot", 0) / total_w) * 100
    anchor_pct = (weights.get("anchor", 0) / total_w) * 100
    exit_pct = (weights.get("exit", 0) / total_w) * 100

    warnings: List[str] = []

    # 1. Depth rating (1 to 5 based on planned rooms)
    if config.planned_rooms <= 8:
        depth = 1
    elif config.planned_rooms <= 11:
        depth = 2
    elif config.planned_rooms <= 15:
        depth = 3
    elif config.planned_rooms <= 20:
        depth = 4
    else:
        depth = 5

    # 2. Danger rating (1 to 5)
    # Baseline: hazard ~20%, starting_supplies=15, anchor ~5%, depth=2 -> danger=2
    danger_score = (hazard_pct * 0.08) + (depth * 0.3) - (anchor_pct * 0.1)
    if config.starting_supplies < 12:
        danger_score += 1.0
    if config.starting_integrity < 250:
        danger_score += 1.0
        warnings.append("Low starting Reality Integrity increases danger.")

    danger_rating = max(1, min(5, round(danger_score)))

    # 3. Reward rating (1 to 5)
    reward_score = (loot_pct * 0.1) + (depth * 0.4) - (exit_pct * 0.25)
    reward_rating = max(1, min(5, round(reward_score)))

    # 4. Multiplier: baseline 1.0 at danger <= 2 and depth <= 2
    # Scales above 1.0 only for higher danger or deeper contracts
    extra_danger = max(0, danger_rating - 2)
    extra_depth = max(0, depth - 2)
    multiplier = 1.0 + (extra_danger * 0.3) + (extra_depth * 0.15)
    if exit_pct > 0:
        multiplier = max(0.8, multiplier - 0.2)
    multiplier = round(multiplier, 2)

    # 5. Budget delta (for odds authoring):
    # Base defaults: empty=40, supplies=20, hazard=20, loot=15, anchor=5
    # Favoring player costs budget (-), making it harder grants budget (+)
    budget_delta = 0
    # Higher hazards earn budget (+2 per 10% above baseline)
    hazard_delta = weights.get("hazard", 20) - 20
    budget_delta += round(hazard_delta / 5)

    # Higher loot costs budget (-2 per 5 points above baseline)
    loot_delta = weights.get("loot", 15) - 15
    budget_delta -= round(loot_delta / 5) * 2

    # Anchors cost budget (-3 per anchor point above baseline 5)
    anchor_delta = weights.get("anchor", 5) - 5
    budget_delta -= anchor_delta * 3

    # Found exits cost budget (-5 if present)
    if exit_pct > 0:
        budget_delta -= 5

    return RatingBreakdown(
        danger_rating=danger_rating,
        reward_rating=reward_rating,
        depth_rating=depth,
        score_multiplier=multiplier,
        budget_delta=budget_delta,
        warnings=warnings,
    )
