"""Starter random devices for M3b: 2d6, Weighted Table, and Coin Streak.

Specification: GDD § 7.1 - 7.2, BUILD_SPEC.md § 8.2 (M3b-R4)
"""

from __future__ import annotations

from dataclasses import dataclass, field
import random
from typing import Any, Dict, List, Optional, Set, Tuple


@dataclass
class RollRecord:
    """Audit log of a single roll."""

    step_name: str
    device: str
    table: Dict[str, int]
    mask: List[str]
    result: Any
    reroll_count: int = 0
    cost_paid: int = 0


class RandomDevice:
    """Base interface for all generation devices."""

    def roll(self, rng: random.Random, context: Optional[Dict[str, Any]] = None) -> Any:
        raise NotImplementedError


class TwoD6Device(RandomDevice):
    """2d6 bell-curve dice roll (2-12). Direction and layout generator."""

    def __init__(self, modifier: int = 0, banned_totals: Optional[Set[int]] = None):
        self.modifier = modifier
        self.banned_totals = banned_totals or set()

    def roll(self, rng: random.Random, context: Optional[Dict[str, Any]] = None) -> int:
        for _ in range(100):
            d1 = rng.randint(1, 6)
            d2 = rng.randint(1, 6)
            total = d1 + d2 + self.modifier
            total = max(2, min(12, total))
            if total not in self.banned_totals:
                return total
        return 7  # fallback to median if all banned


class WeightedTableDevice(RandomDevice):
    """Weighted table / wheel device with weights and banned masks."""

    def __init__(self, table: Dict[str, int], mask: Optional[Set[str]] = None):
        self.table = dict(table)
        self.mask = mask or set()

    def get_effective_weights(self) -> Dict[str, int]:
        return {k: v for k, v in self.table.items() if k not in self.mask and v > 0}

    def roll(self, rng: random.Random, context: Optional[Dict[str, Any]] = None) -> str:
        weights = self.get_effective_weights()
        if not weights:
            return "empty"
        total = sum(weights.values())
        r = rng.randrange(total)
        for outcome, weight in weights.items():
            if r < weight:
                return outcome
            r -= weight
        return next(iter(weights))


@dataclass
class CoinStreakResult:
    streak: int
    flips: List[str]  # e.g. ["HEADS", "HEADS", "TAILS"]

    def __str__(self) -> str:
        return f"{self.streak} Heads ({', '.join(self.flips)})"

    def __int__(self) -> int:
        return self.streak


class CoinStreakDevice(RandomDevice):
    """Coin streak push-your-luck device.

    Flips a coin until failure or stop. Streak count decides tier/loot/bonus.
    """

    def __init__(self, win_chance: float = 0.5, max_flips: int = 5):
        self.win_chance = win_chance
        self.max_flips = max_flips

    def roll(self, rng: random.Random, context: Optional[Dict[str, Any]] = None) -> CoinStreakResult:
        flips: List[str] = []
        streak = 0
        while streak < self.max_flips:
            if rng.random() < self.win_chance:
                flips.append("HEADS")
                streak += 1
            else:
                flips.append("TAILS")
                break
        return CoinStreakResult(streak=streak, flips=flips)

