"""Pre-authored contract definitions for M3a."""

from __future__ import annotations

from typing import List

from .config import DungeonConfig, ModuleConfig, rate_config


def get_default_contracts() -> List[DungeonConfig]:
    """Return the 3 starter Medieval contracts defined in BUILD_SPEC.md § 7.2."""
    contracts = [
        DungeonConfig(
            id="cellar_job",
            name="The Damp Cellar",
            description="A shallow storage cellar. Plentiful supplies, few hazards, low risk.",
            mode="contract",
            theme="medieval",
            planned_rooms=8,
            starting_hp=10,
            starting_supplies=18,
            starting_integrity=300,
            modules={
                "room_type": ModuleConfig(
                    mode="plain",
                    device="weighted",
                    table_id="cellar_easy",
                    weights={"empty": 45, "supplies": 25, "hazard": 10, "loot": 15, "anchor": 5, "exit": 0},
                )
            },
        ),
        DungeonConfig(
            id="crypt_descent",
            name="The Crypt Descent",
            description="The standard explorer's challenge through crumbling stone halls.",
            mode="contract",
            theme="medieval",
            planned_rooms=12,
            starting_hp=10,
            starting_supplies=15,
            starting_integrity=300,
            modules={
                "room_type": ModuleConfig(
                    mode="plain",
                    device="weighted",
                    table_id="crypt_medium",
                    weights={"empty": 38, "supplies": 20, "hazard": 20, "loot": 16, "anchor": 5, "exit": 1},
                )
            },
        ),
        DungeonConfig(
            id="iron_tomb",
            name="The Iron Tomb",
            description="A deep, unforgiving vault. Treacherous traps, scarce provisions, enormous reward.",
            mode="contract",
            theme="medieval",
            planned_rooms=18,
            starting_hp=10,
            starting_supplies=12,
            starting_integrity=280,
            modules={
                "room_type": ModuleConfig(
                    mode="plain",
                    device="weighted",
                    table_id="tomb_hard",
                    weights={"empty": 25, "supplies": 15, "hazard": 35, "loot": 22, "anchor": 3, "exit": 0},
                )
            },
        ),
    ]
    return contracts
