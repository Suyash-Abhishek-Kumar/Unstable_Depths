#!/usr/bin/env python3
"""Terminal entry point for Unstable Depths (with M3a Contracts & M3b Build Mode)."""

from __future__ import annotations

import argparse
from pathlib import Path
import random

from unstable_depths.generation import PreGeneratedDungeon, get_default_contracts, rate_config
from unstable_depths.generation.ui import BuildModeUI
from unstable_depths.ui import TerminalUI


def select_contract_or_build_interactively():
    contracts = get_default_contracts()
    print("\n== UNSTABLE DEPTHS — MAIN MENU ==")
    print("Choose game mode or contract:")
    for idx, c in enumerate(contracts, 1):
        r = rate_config(c)
        stars = "★" * r.danger_rating + "☆" * (5 - r.danger_rating)
        print(f"[{idx}] Contract: {c.name}")
        print(f"    {c.description}")
        print(f"    Danger: {stars}  ·  Reward Multiplier: {r.score_multiplier}x  ·  Planned Rooms: {c.planned_rooms}")
    print(f"[{len(contracts) + 1}] Build Mode (M3b: Author your own dungeon)")
    print(f"[{len(contracts) + 2}] Quick Play (Standard Crypt)")

    choice = input(f"\nSelect option [1-{len(contracts) + 2}] (default: 1) > ").strip()
    if choice.isdigit():
        val = int(choice)
        if 1 <= val <= len(contracts):
            return "contract", contracts[val - 1]
        elif val == len(contracts) + 1:
            return "build", None
    return "contract", contracts[0]


def main() -> None:
    parser = argparse.ArgumentParser(description="Play Unstable Depths")
    parser.add_argument("--seed", type=int, help="Use a reproducible run seed")
    parser.add_argument(
        "--contract",
        type=str,
        choices=["cellar", "crypt", "tomb"],
        help="Directly pick a contract (cellar, crypt, tomb)",
    )
    parser.add_argument("--build", action="store_true", help="Launch M3b interactive Build Mode")
    parser.add_argument("--dungeon-file", type=str, help="Load an exported .dungeon JSON file")
    args = parser.parse_args()
    seed = args.seed if args.seed is not None else random.SystemRandom().randrange(1, 2**31)

    if args.dungeon_file:
        file_path = Path(args.dungeon_file)
        if not file_path.exists():
            print(f"Error: dungeon file {args.dungeon_file} not found.")
            return
        dungeon = PreGeneratedDungeon.from_json(file_path.read_text(encoding="utf-8"))
        print(f"Loaded authored dungeon: {dungeon.name}")
        TerminalUI(seed, pregenerated_dungeon=dungeon).play()
        return

    if args.build:
        builder = BuildModeUI(seed)
        dungeon = builder.run_build_loop()
        if dungeon:
            play_now = input("\nExplore this authored dungeon now? [Y/n] > ").strip().lower()
            if play_now != "n":
                TerminalUI(seed, pregenerated_dungeon=dungeon).play()
        return

    contracts_map = {
        "cellar": 0,
        "crypt": 1,
        "tomb": 2,
    }
    all_contracts = get_default_contracts()
    if args.contract:
        selected_contract = all_contracts[contracts_map[args.contract]]
        TerminalUI(seed, dungeon_config=selected_contract).play()
    else:
        mode, contract = select_contract_or_build_interactively()
        if mode == "build":
            builder = BuildModeUI(seed)
            dungeon = builder.run_build_loop()
            if dungeon:
                play_now = input("\nExplore this authored dungeon now? [Y/n] > ").strip().lower()
                if play_now != "n":
                    TerminalUI(seed, pregenerated_dungeon=dungeon).play()
        else:
            TerminalUI(seed, dungeon_config=contract).play()


if __name__ == "__main__":
    main()


