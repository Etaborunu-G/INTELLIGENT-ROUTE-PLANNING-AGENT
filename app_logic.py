"""Display-free logic behind main.py, so it can be tested without a window."""
import math

from astar import astar, straight_line_distance
from greedy import greedy
from map_generator import generate_map
from ucs import ucs

# (key, label, algorithm name, heuristic mode, function of graph/start/goal)
CONFIGURATIONS = [
    ("ucs", "UCS", "UCS", "none", ucs),
    ("greedy", "Greedy", "Greedy", "straight_line", greedy),
    ("astar_sl", "A* (straight-line)", "A*", "straight_line",
     lambda graph, start, goal: astar(graph, start, goal, use_heuristic=True)),
    ("astar_zero", "A* (zero)", "A*", "zero",
     lambda graph, start, goal: astar(graph, start, goal, use_heuristic=False)),
]
CONFIGURATION_BY_KEY = {entry[0]: entry for entry in CONFIGURATIONS}

# Window limits that keep drawing responsive. generate_map() itself has none.
MAX_UI_NODES = 2000
MAX_UI_EXPECTED_ROADS = 30000

# Cost / straight-line length bands: (upper limit, legend text, colour, width)
TRAFFIC_BANDS = [
    (1.5, "under 1.5x", "#b9b9b9", 1),
    (2.0, "1.5x to 2x", "#f2c200", 1),
    (2.5, "2x to 2.5x", "#f47230", 2),
    (math.inf, "2.5x or more", "#b3001b", 3),
]


def _parse(text, converter, message):
    try:
        return converter(text.strip())
    except ValueError:
        raise ValueError(message) from None


def build_map(nodes_text, probability_text, seed_text, min_text, max_text):
    """Turn the text fields into a graph, or raise ValueError with a message."""
    num_nodes = _parse(nodes_text, int, "Node count must be a whole number.")
    probability = _parse(probability_text, float,
                         "Road density must be a number from 0 to 1.")
    seed = _parse(seed_text, int, "Seed must be a whole number.")
    low = _parse(min_text, float, "Min multiplier must be a number.")
    high = _parse(max_text, float, "Max multiplier must be a number.")

    if num_nodes > MAX_UI_NODES:
        raise ValueError(f"The window draws at most {MAX_UI_NODES} nodes.")
    if 0 <= probability <= 1:
        expected_roads = probability * num_nodes * (num_nodes - 1) / 2
        if expected_roads > MAX_UI_EXPECTED_ROADS:
            raise ValueError(
                f"About {expected_roads:,.0f} roads is too many to draw "
                f"(limit {MAX_UI_EXPECTED_ROADS:,}). Lower the density."
            )

    graph = generate_map(num_nodes, probability, seed, low, high)

    if any(not math.isfinite(cost)
           for neighbours in graph["roads"].values()
           for cost in neighbours.values()):
        raise ValueError("Max multiplier is so large that road costs overflow.")
    return graph


def parse_endpoint(text, graph, name):
    """Return a node ID that exists in the graph, or raise ValueError."""
    if graph is None:
        raise ValueError("Generate a map first.")
    highest = len(graph["positions"]) - 1
    message = f"{name} must be a node ID from 0 to {highest}."
    node = _parse(text, int, message)
    if node not in graph["roads"]:
        raise ValueError(message)
    return node


def run_configuration(graph, start, goal, key):
    """Run one search configuration and return its result dictionary."""
    return CONFIGURATION_BY_KEY[key][4](graph, start, goal)


def run_all(graph, start, goal):
    """Run all four configurations, returning {key: result}."""
    return {key: run_configuration(graph, start, goal, key)
            for key, *_ in CONFIGURATIONS}


def format_result(label, start, goal, result):
    """Return the results-panel text for one search."""
    lines = [f"{label}: node {start} to node {goal}"]
    if result["success"]:
        lines.append("Success: yes")
        lines.append(f"Total cost: {result['cost']:.2f} cost units")
        lines.append(f"Roads in route: {len(result['path']) - 1}")
    else:
        lines.append("No route found")
        lines.append("Success: no")
    lines.append(f"Nodes expanded: {result['nodes_expanded']}")
    lines.append(f"Search time: {result['execution_time'] * 1000:.3f} ms")
    if result["success"]:
        lines.append("Path: " + " > ".join(str(node) for node in result["path"]))
    return "\n".join(lines)


def comparison_rows(results):
    """Return table rows (key, label, success, cost, expanded, time in ms)."""
    rows = []
    for key, label, *_ in CONFIGURATIONS:
        result = results[key]
        rows.append((
            key,
            label,
            "yes" if result["success"] else "no",
            f"{result['cost']:.2f}" if result["success"] else "No route",
            str(result["nodes_expanded"]),
            f"{result['execution_time'] * 1000:.3f}",
        ))
    return rows


def undirected_roads(graph):
    """Yield each two-way road once as (a, b, cost) with a < b."""
    for a, neighbours in graph["roads"].items():
        for b, cost in neighbours.items():
            if a < b:
                yield a, b, cost


def traffic_band(graph, a, b, cost):
    """Return the index into TRAFFIC_BANDS for one road."""
    ratio = cost / straight_line_distance(graph, a, b)
    for index, (upper, *_) in enumerate(TRAFFIC_BANDS):
        if ratio < upper:
            return index
    return len(TRAFFIC_BANDS) - 1


def screen_positions(graph, width, height, margin=18):
    """Map node coordinates into a canvas of the given size (y points up)."""
    xs = [x for x, _ in graph["positions"].values()]
    ys = [y for _, y in graph["positions"].values()]
    span_x = max(xs) - min(xs)
    span_y = max(ys) - min(ys)
    usable_x = max(width - 2 * margin, 1)
    usable_y = max(height - 2 * margin, 1)
    points = {}
    for node, (x, y) in graph["positions"].items():
        # A single node (zero span) is centred.
        fx = (x - min(xs)) / span_x if span_x else 0.5
        fy = (y - min(ys)) / span_y if span_y else 0.5
        points[node] = (margin + fx * usable_x, margin + (1 - fy) * usable_y)
    return points


def labels_visible_by_default(graph):
    """Return (show node IDs, show road costs) suited to the map's size."""
    road_count = sum(len(n) for n in graph["roads"].values()) // 2
    return len(graph["positions"]) <= 60, road_count <= 60
