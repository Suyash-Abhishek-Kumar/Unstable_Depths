"""Bot explorer implementations and headless simulation harness.

Specification: BUILD_SPEC.md § 6.3 - 6.4
Bots:
- Random: moves randomly; extracts only if standing on unsealed entrance by chance.
- Cautious: explores until threshold/unsealed, then returns along shortest route to entrance and extracts. Rests when HP <= 5 and Supplies >= 2.
- Greedy: pushes exploration until Supplies + HP would barely cover the return journey (margin of 3), then returns.
"""

from __future__ import annotations

import random
from typing import Any, Callable, Dict, List, Optional, Tuple

from unstable_depths.config import RulesConfig
from unstable_depths.engine import DIRECTIONS, OPPOSITE, Position, Run


def _get_path_to_entrance(run: Run) -> Optional[List[str]]:
    """BFS to find the shortest list of directional moves to (0, 0)."""
    if run.position == (0, 0):
        return []
    queue: List[Tuple[Position, List[str]]] = [(run.position, [])]
    seen = {run.position}
    while queue:
        pos, path = queue.pop(0)
        if pos == (0, 0):
            return path
        room = run.rooms.get(pos)
        if not room:
            continue
        for d in sorted(room.exits):
            dx, dy = DIRECTIONS[d]
            nxt = (pos[0] + dx, pos[1] + dy)
            if nxt in run.rooms and nxt not in seen:
                seen.add(nxt)
                queue.append((nxt, path + [d]))
    return None


class Bot:
    """Base class for automated explorer bots."""

    def act(self, run: Run) -> bool:
        """Perform one decision turn. Return False if bot decides to quit or can't act."""
        raise NotImplementedError


class RandomBot(Bot):
    """Moves in a random legal direction; never extracts intentionally."""

    def __init__(self, rng: Optional[random.Random] = None):
        self.rng = rng or random.Random()

    def act(self, run: Run) -> bool:
        if run.status != "active":
            return False

        # Randomly extract only if standing on unsealed entrance
        if run.position == (0, 0) and run.unsealed:
            if self.rng.random() < 0.2:
                run.extract()
                return True

        # Loot if loot room has loot
        if run.room.kind == "loot" and not run.room.claimed:
            run.take_loot()
            return True

        exits = list(run.room.exits)
        if not exits:
            return False

        direction = self.rng.choice(exits)
        return run.move(direction)


class CautiousBot(Bot):
    """Explores until entrance is unsealed, then walks the shortest path home and extracts.

    Rests when HP is <= 5 and Supplies allow; loots loot rooms; avoids revisits when exploring.
    """

    def __init__(self, rng: Optional[random.Random] = None):
        self.rng = rng or random.Random()

    def act(self, run: Run) -> bool:
        if run.status != "active":
            return False

        # 1. Take loot if available
        if run.room.kind == "loot" and not run.room.claimed:
            run.take_loot()
            return True

        # 2. Extract if unsealed at entrance
        if run.position == (0, 0) and run.unsealed:
            return run.extract()

        # 3. Rest if hurt and supplies allow
        if run.hp <= 5 and run.supplies >= run.config.rest_supply_cost:
            run.rest()
            return True

        # 4. If unsealed, head straight home
        if run.unsealed:
            path = _get_path_to_entrance(run)
            if path:
                return run.move(path[0])

        # 5. Explore: prefer unexplored directions (doors leading to coordinates not yet generated)
        unexplored_moves = []
        explored_moves = []
        for d in sorted(run.room.exits):
            dx, dy = DIRECTIONS[d]
            target_pos = (run.position[0] + dx, run.position[1] + dy)
            if target_pos not in run.rooms:
                unexplored_moves.append(d)
            elif not run.rooms[target_pos].visited:
                unexplored_moves.append(d)
            else:
                explored_moves.append(d)

        if unexplored_moves:
            choice = self.rng.choice(unexplored_moves)
            return run.move(choice)
        elif explored_moves:
            choice = self.rng.choice(explored_moves)
            return run.move(choice)

        return False


class GreedyBot(Bot):
    """Explores until Supplies + HP would barely cover the route home (keeps margin of 3).

    Aims for maximum score by looting and pressing deeper.
    """

    def __init__(self, rng: Optional[random.Random] = None):
        self.rng = rng or random.Random()

    def act(self, run: Run) -> bool:
        if run.status != "active":
            return False

        # 1. Take loot whenever present
        if run.room.kind == "loot" and not run.room.claimed:
            run.take_loot()
            return True

        # 2. Extract if at entrance and unsealed
        if run.position == (0, 0) and run.unsealed:
            # If low on resources, definitely extract
            distance_home = 0
            if run.supplies <= 2 or run.hp <= 3:
                return run.extract()

        # 3. Check route to entrance
        dist = run.distance_to_entrance()
        dist_home = dist if dist is not None else 0

        # Safety budget: each move takes 1 Supply, or 1 HP when Supplies=0.
        # Margin of 3 means we must have at least (dist_home + 3) resource points.
        resource_pool = run.supplies + (run.hp - 1)  # keep 1 HP alive
        heading_home = run.unsealed and (resource_pool <= dist_home + 3)

        if heading_home:
            if run.position == (0, 0):
                return run.extract()
            path = _get_path_to_entrance(run)
            if path:
                return run.move(path[0])

        # 4. Rest if low HP but plenty of supplies
        if run.hp <= 4 and run.supplies > dist_home + 5:
            run.rest()
            return True

        # 5. Push forward into unexplored rooms
        unexplored_moves = []
        explored_moves = []
        for d in sorted(run.room.exits):
            dx, dy = DIRECTIONS[d]
            target_pos = (run.position[0] + dx, run.position[1] + dy)
            if target_pos not in run.rooms or not run.rooms[target_pos].visited:
                unexplored_moves.append(d)
            else:
                explored_moves.append(d)

        if unexplored_moves:
            choice = self.rng.choice(unexplored_moves)
            return run.move(choice)
        elif explored_moves:
            choice = self.rng.choice(explored_moves)
            return run.move(choice)

        return False


def run_simulation(
    bot_factory: Callable[[random.Random], Bot],
    num_runs: int = 100,
    seed_start: int = 1000,
    config: Optional[RulesConfig] = None,
    dungeon_config: Optional[Any] = None,
    max_steps_per_run: int = 500,
) -> Dict[str, Any]:
    """Execute a batch of simulated runs and return aggregated metrics."""
    results: List[Dict[str, Any]] = []

    for i in range(num_runs):
        run_seed = seed_start + i
        run = Run(run_seed, config=config, dungeon_config=dungeon_config)
        bot_rng = random.Random(run_seed ^ 0x5DEECE66D)
        bot = bot_factory(bot_rng)

        steps = 0
        while run.status == "active" and steps < max_steps_per_run:
            stepped = bot.act(run)
            steps += 1
            if not stepped:
                break

        results.append(run.to_metrics_dict())

    # Aggregate metrics
    extracted = sum(1 for r in results if r["outcome"] == "extracted")
    died = sum(1 for r in results if r["outcome"] == "dead")
    collapsed = sum(1 for r in results if r["outcome"] == "collapsed")
    quit_or_timeout = sum(1 for r in results if r["outcome"] not in ("extracted", "dead", "collapsed"))

    mean_explored = sum(r["rooms_explored"] for r in results) / num_runs
    mean_score = sum(r["score"] for r in results) / num_runs
    mean_would_be_score = sum(r["would_be_score"] for r in results) / num_runs
    runs_with_symptoms = sum(1 for r in results if r["ri_min"] <= (config or RulesConfig()).starting_integrity * 0.70)

    return {
        "num_runs": num_runs,
        "extraction_rate": extracted / num_runs,
        "death_rate": died / num_runs,
        "collapse_rate": collapsed / num_runs,
        "quit_rate": quit_or_timeout / num_runs,
        "mean_rooms_explored": mean_explored,
        "mean_score": mean_score,
        "mean_would_be_score": mean_would_be_score,
        "symptom_rate": runs_with_symptoms / num_runs,
        "runs": results,
    }
