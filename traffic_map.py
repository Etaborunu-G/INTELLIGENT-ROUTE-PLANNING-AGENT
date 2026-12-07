"""Fixed 256-node traffic grid shared by main.py and experiments.py.

A 16 x 16 street grid on the same 100 x 100 area as the random maps. Roads
inside the central block are congested (static, higher cost). Every cost is
the road's straight-line length times a factor of at least 1, so the
straight-line heuristic stays admissible.
"""
import math
import random

GRID_SIZE = 16
SPACING = 100.0 / (GRID_SIZE - 1)
CLUSTER_FIRST = 5   # first row/column inside the congested block
CLUSTER_LAST = 10   # last row/column inside the congested block
NORMAL_MULTIPLIERS = (1.0, 1.2)
CONGESTED_MULTIPLIERS = (4.0, 6.0)
TRAFFIC_SEED = 3720


def grid_node(row, column):
    """Return the node ID at a grid row and column (both 0 to 15)."""
    return row * GRID_SIZE + column


def is_congested_road(a, b):
    """True when both ends of the road lie inside the congested block."""
    return all(
        CLUSTER_FIRST <= node // GRID_SIZE <= CLUSTER_LAST
        and CLUSTER_FIRST <= node % GRID_SIZE <= CLUSTER_LAST
        for node in (a, b)
    )


def congested_steps(path):
    """Count the roads of a route that lie inside the congested block."""
    return sum(is_congested_road(a, b) for a, b in zip(path, path[1:]))


def build_traffic_grid(seed=TRAFFIC_SEED):
    """Return the traffic grid in the same dictionary format as generate_map."""
    rng = random.Random(seed)
    positions = {
        grid_node(row, column): (column * SPACING, row * SPACING)
        for row in range(GRID_SIZE)
        for column in range(GRID_SIZE)
    }
    roads = {node: {} for node in positions}

    for node, (x, y) in positions.items():
        row, column = divmod(node, GRID_SIZE)
        neighbours = []
        if column + 1 < GRID_SIZE:
            neighbours.append(grid_node(row, column + 1))
        if row + 1 < GRID_SIZE:
            neighbours.append(grid_node(row + 1, column))

        for other in neighbours:
            if is_congested_road(node, other):
                multipliers = CONGESTED_MULTIPLIERS
            else:
                multipliers = NORMAL_MULTIPLIERS
            other_x, other_y = positions[other]
            cost = math.hypot(other_x - x, other_y - y) * rng.uniform(*multipliers)
            roads[node][other] = cost
            roads[other][node] = cost

    return {"positions": positions, "roads": roads}


# Named start/goal pairs: (name, start, goal, straight line crosses the block)
TRAFFIC_PAIRS = [
    ("west_to_east", grid_node(7, 0), grid_node(7, 15), True),
    ("south_to_north", grid_node(0, 8), grid_node(15, 8), True),
    ("diagonal_up", grid_node(0, 0), grid_node(15, 15), True),
    ("diagonal_down", grid_node(15, 0), grid_node(0, 15), True),
    ("off_centre", grid_node(6, 2), grid_node(9, 13), True),
    ("bottom_edge", grid_node(0, 0), grid_node(0, 15), False),
    ("below_block", grid_node(2, 1), grid_node(2, 14), False),
]
