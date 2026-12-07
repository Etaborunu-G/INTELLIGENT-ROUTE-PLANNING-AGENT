"""Correctness checks and controlled experiments for the route-planning agent.

    python experiments.py          correctness checks, then the full experiments
    python experiments.py --quick  correctness checks, then a small trial run

The checks always run first. If any of them fails the script exits with a
non-zero status and no results are written. Full results go to results/,
quick-run results to results/quick/ so they cannot overwrite the real ones.
"""
import argparse
import csv
import datetime
import itertools
import json
import math
import os
import platform
import random
import statistics
import subprocess
import sys
import time

import app_logic
from app_logic import CONFIGURATIONS, run_configuration, undirected_roads
from astar import straight_line_distance
from map_generator import generate_map
import traffic_map

# =========================================================================
# Experiment settings (change them here)
# =========================================================================
FULL_SETTINGS = {
    # Experiment A: runtime against node count.
    "sizes": [25, 50, 100, 250, 500, 1000],
    "seeds": list(range(1, 21)),      # one map and one start/goal per seed
    "repeats": 10,                    # timed runs of each search per instance
    "target_degree": 6,               # primary series: p = degree / (n - 1)
    "multipliers": (1.0, 3.0),        # road cost = length * uniform(min, max)
    "fixed_probability": 0.05,        # separate series: same p at every size
    # Experiment B: one factor at a time; the others stay at the values above.
    "factor_nodes": 250,
    "density_degrees": [2, 3, 4, 6, 10, 20, 40],
    "cost_ranges": [(1.0, 1.0), (1.0, 1.5), (1.0, 3.0), (1.0, 6.0),
                    (1.0, 10.0), (3.0, 3.0)],
    # Straight-line start-to-goal distance on the 100 x 100 map.
    "distance_buckets": {"near": (0, 25), "mid": (40, 60), "far": (75, 142)},
}
QUICK_SETTINGS = dict(
    FULL_SETTINGS, sizes=[25, 50, 100], seeds=[1, 2, 3], repeats=3,
    factor_nodes=100, density_degrees=[2, 6, 20],
    cost_ranges=[(1.0, 1.0), (1.0, 3.0), (3.0, 3.0)],
)
# Endpoint policy: a pair of different nodes drawn uniformly at random with
# random.Random(seed * ENDPOINT_SEED_FACTOR + node_count). Connectivity is not
# checked, so unreachable goals stay in the data as failures.
ENDPOINT_SEED_FACTOR = 10007
# Live-demo instance: the first seed whose search results meet these limits.
SHOWCASE = {"num_nodes": 60, "edge_probability": 0.08, "min_multiplier": 1.0,
            "max_multiplier": 3.0, "min_greedy_cost_ratio": 1.5,
            "max_astar_expansion_ratio": 0.4, "min_ucs_expansions": 30}
RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")


# =========================================================================
# Correctness checks
# =========================================================================

class CheckFailed(Exception):
    """A correctness check did not hold."""


class CheckSkipped(Exception):
    """A check cannot run on this machine (for example, no display)."""


def require(condition, message):
    """Fail the current check unless the condition holds (works with -O too)."""
    if not condition:
        raise CheckFailed(message)


def expect_value_error(function, description):
    """Fail the current check unless calling function raises ValueError."""
    try:
        function()
    except ValueError:
        return
    raise CheckFailed(f"{description} did not raise ValueError")


CHECKS = []


def check(name):
    """Register a function as a named correctness check."""
    def register(function):
        CHECKS.append((name, function))
        return function
    return register


def line_map(roads, xs):
    """Build a hand-written map with nodes on a line at the given x values."""
    return {"positions": {node: (x, 0) for node, x in enumerate(xs)},
            "roads": roads}


# The three maps from the progress report (originally in test_search.py).
ONE_ROUTE = line_map({0: {1: 3.0}, 1: {0: 3.0, 2: 3.0}, 2: {1: 3.0}}, [0, 3, 6])
COMPETING = line_map(
    {0: {1: 3.0, 2: 10.0}, 1: {0: 3.0, 2: 3.0}, 2: {0: 10.0, 1: 3.0}}, [0, 3, 6])
DISCONNECTED = line_map({0: {1: 3.0}, 1: {0: 3.0}, 2: {}}, [0, 3, 6])
# Node 2 is first reached for 10 and later for 2, leaving a stale queue entry
# that is popped before the goal (cost 22).
IMPROVED = line_map(
    {0: {1: 1.0, 2: 10.0}, 1: {0: 1.0, 2: 1.0},
     2: {0: 10.0, 1: 1.0, 3: 20.0}, 3: {2: 20.0}}, [0, 1, 2, 3])
# Two arms leave node 0 in opposite directions; the goal is on the right arm.
TWO_ARMS = line_map(
    {0: {1: 1.0, 3: 1.0}, 1: {0: 1.0, 2: 1.0}, 2: {1: 1.0},
     3: {0: 1.0, 4: 1.0}, 4: {3: 1.0}}, [0, -1, -2, 1, 2])

KEYS = [entry[0] for entry in CONFIGURATIONS]
OPTIMAL_KEYS = ["ucs", "astar_sl", "astar_zero"]


def random_cases(count, seed, max_nodes=12):
    """Yield (description, graph, start, goal) for small seeded random maps."""
    rng = random.Random(seed)
    for _ in range(count):
        nodes = rng.randint(2, max_nodes)
        probability = rng.choice([0.1, 0.25, 0.5, 0.9])
        map_seed = rng.randrange(10**6)
        high = rng.choice([1.0, 1.5, 3.0, 8.0])
        graph = generate_map(nodes, probability, map_seed, 1.0, high)
        start, goal = rng.randrange(nodes), rng.randrange(nodes)
        yield (f"n={nodes} p={probability} seed={map_seed} max={high} "
               f"{start}->{goal}", graph, start, goal)


def bellman_ford(graph, start, goal):
    """Independent shortest-path cost used to cross-check UCS and A*."""
    best = {node: math.inf for node in graph["roads"]}
    best[start] = 0.0
    for _ in range(len(best) - 1):
        for a, neighbours in graph["roads"].items():
            for b, cost in neighbours.items():
                if best[a] + cost < best[b]:
                    best[b] = best[a] + cost
    return best[goal]


def route_problem(graph, start, goal, result):
    """Return None for a consistent result, otherwise what is wrong with it."""
    path = result["path"]
    if not result["success"]:
        if path != [] or result["cost"] != math.inf:
            return f"failed result has path {path} and cost {result['cost']}"
        return None
    if not path or path[0] != start or path[-1] != goal:
        return f"path {path} does not run from {start} to {goal}"
    total = 0.0
    for a, b in zip(path, path[1:]):
        if b not in graph["roads"][a]:
            return f"path uses missing road {a}-{b}"
        total += graph["roads"][a][b]
    if not math.isclose(total, result["cost"], rel_tol=1e-9, abs_tol=1e-9):
        return f"reported cost {result['cost']} but roads add up to {total}"
    return None


def expect_outcome(graph, goal, expected):
    """expected maps configuration key to (path, cost, success, expansions)."""
    for key, (path, cost, success, expanded) in expected.items():
        result = run_configuration(graph, 0, goal, key)
        actual = (result["path"], result["cost"], result["success"],
                  result["nodes_expanded"])
        require(actual == (path, cost, success, expanded),
                f"{key}: expected {(path, cost, success, expanded)}, got {actual}")


@check("known route: one-route map (paths, costs, expansion counts)")
def check_one_route():
    expect_outcome(ONE_ROUTE, 2, {key: ([0, 1, 2], 6.0, True, 2) for key in KEYS})


@check("known route: competing routes (UCS/A* optimal, Greedy takes 10)")
def check_competing_routes():
    expected = {key: ([0, 1, 2], 6.0, True, 2) for key in OPTIMAL_KEYS}
    expected["greedy"] = ([0, 2], 10.0, True, 1)
    expect_outcome(COMPETING, 2, expected)


@check("no route: disconnected goal returns [], inf, False")
def check_disconnected():
    expect_outcome(DISCONNECTED, 2, {key: ([], math.inf, False, 2) for key in KEYS})


@check("start equals goal: [start], cost 0, 0 expansions")
def check_same_endpoint():
    for graph in (ONE_ROUTE, DISCONNECTED, generate_map(30, 0.2, 5)):
        for node in graph["roads"]:
            for key in KEYS:
                result = run_configuration(graph, node, node, key)
                require((result["path"], result["cost"], result["nodes_expanded"],
                         result["success"]) == ([node], 0, 0, True),
                        f"{key} from {node} to itself returned {result}")


@check("cheaper route found later: cost and parent updated, stale entry skipped")
def check_improved_path():
    expect_outcome(IMPROVED, 3,
                   {key: ([0, 1, 2, 3], 22.0, True, 3) for key in OPTIMAL_KEYS})


@check("expansion counts: heuristic avoids the wrong arm (UCS 4, A*/Greedy 2)")
def check_two_arms():
    expect_outcome(TWO_ARMS, 4, {
        "ucs": ([0, 3, 4], 2.0, True, 4),
        "astar_zero": ([0, 3, 4], 2.0, True, 4),
        "astar_sl": ([0, 3, 4], 2.0, True, 2),
        "greedy": ([0, 3, 4], 2.0, True, 2),
    })


@check("greedy tie-break: equal heuristic values go to the lower node ID")
def check_greedy_tie_break():
    graph = {"positions": {0: (0, 0), 1: (1, 1), 2: (1, -1), 3: (2, 0)},
             "roads": {0: {2: 1.5, 1: 5.0}, 1: {0: 5.0, 3: 5.0},
                       2: {0: 1.5, 3: 1.5}, 3: {1: 5.0, 2: 1.5}}}
    result = run_configuration(graph, 0, 3, "greedy")
    require(result["path"] == [0, 1, 3], f"greedy chose {result['path']}")


@check("cycles: searches terminate and expand each node at most once")
def check_cycles():
    complete = generate_map(15, 1.0, 11)
    # A complete graph plus one unreachable node forces full exploration.
    complete["positions"][15] = (200.0, 200.0)
    complete["roads"][15] = {}
    for key in KEYS:
        result = run_configuration(complete, 0, 15, key)
        require(not result["success"] and result["nodes_expanded"] == 15,
                f"{key} on a cyclic map: {result}")


@check("invalid start or goal ID raises ValueError")
def check_invalid_endpoints():
    for key in KEYS:
        for start, goal in [(-1, 2), (0, 3), (99, 0), (0, "2"), (None, 1)]:
            expect_value_error(
                lambda: run_configuration(ONE_ROUTE, start, goal, key),
                f"{key} with start={start!r} goal={goal!r}")


@check("result dictionary: required fields, finite time, integer expansions")
def check_result_format():
    fields = {"path", "cost", "nodes_expanded", "execution_time", "success"}
    for description, graph, start, goal in random_cases(60, seed=1):
        for key in KEYS:
            result = run_configuration(graph, start, goal, key)
            label = f"{key} on {description}"
            require(set(result) == fields, f"{label}: fields {sorted(result)}")
            require(math.isfinite(result["execution_time"])
                    and result["execution_time"] >= 0,
                    f"{label}: time {result['execution_time']}")
            require(type(result["nodes_expanded"]) is int
                    and result["nodes_expanded"] >= 0,
                    f"{label}: expansions {result['nodes_expanded']!r}")
            require(type(result["success"]) is bool, f"{label}: success type")


@check("route validity: endpoints, existing roads, cost equals road sum")
def check_route_validity():
    for description, graph, start, goal in random_cases(300, seed=2, max_nodes=30):
        for key in KEYS:
            problem = route_problem(graph, start, goal,
                                    run_configuration(graph, start, goal, key))
            require(problem is None, f"{key} on {description}: {problem}")


@check("oracle: UCS and A* match Bellman-Ford on 500 small random maps")
def check_oracle():
    outcomes = set()
    for description, graph, start, goal in random_cases(500, seed=3):
        best = bellman_ford(graph, start, goal)
        outcomes.add(math.isfinite(best))
        for key in OPTIMAL_KEYS:
            result = run_configuration(graph, start, goal, key)
            require(result["success"] == math.isfinite(best),
                    f"{key} on {description}: success {result['success']}")
            require(math.isclose(result["cost"], best, rel_tol=1e-9, abs_tol=1e-9),
                    f"{key} on {description}: cost {result['cost']}, oracle {best}")
        greedy_result = run_configuration(graph, start, goal, "greedy")
        require(greedy_result["success"] == math.isfinite(best),
                f"greedy on {description}: wrong success flag")
        require(greedy_result["cost"] >= best - 1e-9,
                f"greedy on {description}: cheaper than the optimum")
    require(outcomes == {True, False}, "oracle cases must include both outcomes")


@check("generated maps: UCS, A* and A*(zero) agree; zero matches UCS expansions")
def check_generated_comparison():
    for seed in range(40):
        graph = generate_map(120, 0.03, seed)
        rng = random.Random(seed)
        start, goal = rng.sample(range(120), 2)
        results = {key: run_configuration(graph, start, goal, key) for key in KEYS}
        ucs_result = results["ucs"]
        for key in ("astar_sl", "astar_zero"):
            require(results[key]["success"] == ucs_result["success"],
                    f"seed {seed}: {key} success differs from UCS")
            require(math.isclose(results[key]["cost"], ucs_result["cost"],
                                 rel_tol=1e-9),
                    f"seed {seed}: {key} cost differs from UCS")
        require(results["astar_zero"]["nodes_expanded"]
                == ucs_result["nodes_expanded"],
                f"seed {seed}: zero-heuristic A* expansions differ from UCS")
        require(results["astar_zero"]["path"] == ucs_result["path"],
                f"seed {seed}: zero-heuristic A* path differs from UCS")


def graph_problem(graph, nodes):
    """Return None for a well-formed road network, otherwise the problem."""
    positions, roads = graph["positions"], graph["roads"]
    if set(positions) != set(range(nodes)) or set(roads) != set(range(nodes)):
        return "positions/roads do not cover exactly the requested nodes"
    if len(set(positions.values())) != nodes:
        return "coordinates are not unique"
    if not all(math.isfinite(value) for point in positions.values() for value in point):
        return "coordinates are not finite"
    for a, neighbours in roads.items():
        for b, cost in neighbours.items():
            if b not in positions:
                return f"road {a}-{b} has an unknown endpoint"
            if a == b:
                return f"self-loop at {a}"
            if roads[b].get(a) != cost:
                return f"road {a}-{b} is not two-way with matching cost"
            if not (math.isfinite(cost) and cost > 0):
                return f"road {a}-{b} cost {cost}"
            if cost < straight_line_distance(graph, a, b):
                return f"road {a}-{b} is cheaper than its straight-line length"
    return None


@check("map generator: structure and admissible costs across settings")
def check_generator_structure():
    for nodes, probability, low, high in itertools.product(
            [1, 2, 10, 80], [0, 0.05, 0.5, 1], [1, 2.5], [2.5, 10]):
        graph = generate_map(nodes, probability, 7, low, high)
        label = f"n={nodes} p={probability} multipliers={low}-{high}"
        problem = graph_problem(graph, nodes)
        require(problem is None, f"{label}: {problem}")
        for a, b, cost in undirected_roads(graph):
            ratio = cost / straight_line_distance(graph, a, b)
            require(low - 1e-9 <= ratio <= high + 1e-9,
                    f"{label}: multiplier {ratio} out of range")
        count = sum(1 for _ in undirected_roads(graph))
        if probability == 0:
            require(count == 0, f"{label}: expected no roads")
        if probability == 1:
            require(count == nodes * (nodes - 1) // 2, f"{label}: expected all roads")


@check("map generator: same seed and settings reproduce the identical map")
def check_generator_reproducible():
    first = generate_map(100, 0.07, 99, 1.0, 4.0)
    random.seed(0)
    random.random()  # the global RNG must have no influence
    require(generate_map(100, 0.07, 99, 1.0, 4.0) == first, "same seed differs")
    require(generate_map(100, 0.07, 100, 1.0, 4.0) != first, "seed has no effect")


@check("map generator: invalid settings are rejected")
def check_generator_rejects():
    nan, inf = float("nan"), float("inf")
    invalid = (
        [{"num_nodes": v} for v in (0, -1, 2.5, "5", True, None)]
        + [{"edge_probability": v} for v in (-0.1, 1.1, nan, inf, "0.5", None)]
        + [{"seed": v} for v in (1.5, "42", None, False)]
        + [{"min_multiplier": v} for v in (0.5, nan, inf, "1")]
        + [{"max_multiplier": v} for v in (0.5, nan, inf, "3")]
        + [{"min_multiplier": 3.0, "max_multiplier": 2.0}]
    )
    for settings in invalid:
        expect_value_error(lambda: generate_map(**settings),
                           f"generate_map({settings})")


@check("traffic grid: 256 nodes, 480 roads, admissible, congested centre")
def check_traffic_grid():
    graph = traffic_map.build_traffic_grid()
    problem = graph_problem(graph, 256)
    require(problem is None, str(problem))
    require(traffic_map.build_traffic_grid() == graph, "grid is not reproducible")
    roads = list(undirected_roads(graph))
    require(len(roads) == 480, f"{len(roads)} roads")
    for a, b, cost in roads:
        ratio = cost / straight_line_distance(graph, a, b)
        low, high = (traffic_map.CONGESTED_MULTIPLIERS
                     if traffic_map.is_congested_road(a, b)
                     else traffic_map.NORMAL_MULTIPLIERS)
        require(low - 1e-9 <= ratio <= high + 1e-9, f"road {a}-{b} ratio {ratio}")
        expected_band = 3 if traffic_map.is_congested_road(a, b) else 0
        require(app_logic.traffic_band(graph, a, b, cost) == expected_band,
                f"road {a}-{b} is in the wrong colour band")
    for name, start, goal, _ in traffic_map.TRAFFIC_PAIRS:
        require(math.isclose(run_configuration(graph, start, goal, "ucs")["cost"],
                             bellman_ford(graph, start, goal), rel_tol=1e-9),
                f"pair {name}: UCS is not optimal")


@check("app logic: map settings and endpoints are validated with messages")
def check_app_validation():
    require(app_logic.build_map(" 20 ", "0.2", "7", "1", "2")
            == generate_map(20, 0.2, 7, 1.0, 2.0), "text fields change the map")
    valid = ["20", "0.2", "7", "1", "2"]
    bad_values = [
        ["", "abc", "2.5", "0", "-3", "100000"], ["", "x", "-1", "2", "nan"],
        ["", "1.5", "seed"], ["", "0.9", "inf", "x"], ["", "0.5", "nan", "x"],
    ]
    for field, values in enumerate(bad_values):
        for value in values:
            fields = list(valid)
            fields[field] = value
            expect_value_error(lambda: app_logic.build_map(*fields),
                               f"build_map{tuple(fields)}")
    expect_value_error(lambda: app_logic.build_map("1000", "0.5", "1", "1", "2"),
                       "a map with too many roads to draw")
    expect_value_error(lambda: app_logic.build_map("50", "1", "1", "1", "1e308"),
                       "overflowing road costs")
    require(app_logic.parse_endpoint(" 2 ", ONE_ROUTE, "Start") == 2, "parse 2")
    for text in ("3", "-1", "a", "", "1.0"):
        expect_value_error(
            lambda: app_logic.parse_endpoint(text, ONE_ROUTE, "Goal"),
            f"endpoint {text!r}")
    expect_value_error(lambda: app_logic.parse_endpoint("0", None, "Start"),
                       "endpoint without a map")


@check("app logic: result text, comparison rows, canvas coordinates")
def check_app_display():
    results = app_logic.run_all(COMPETING, 0, 2)
    rows = app_logic.comparison_rows(results)
    require([row[0] for row in rows] == KEYS, "row order")
    require([row[3] for row in rows] == ["6.00", "10.00", "6.00", "6.00"], str(rows))
    text = app_logic.format_result("UCS", 0, 2, results["ucs"])
    require("Path: 0 > 1 > 2" in text and "cost units" in text and " ms" in text, text)
    failed = app_logic.run_all(DISCONNECTED, 0, 2)
    require("No route found" in app_logic.format_result("UCS", 0, 2, failed["ucs"]),
            "missing no-route message")
    require(all(row[3] == "No route" for row in app_logic.comparison_rows(failed)),
            "failed rows must not show a cost")
    for graph in (generate_map(1), ONE_ROUTE, generate_map(40, 0.1, 3)):
        points = app_logic.screen_positions(graph, 800, 500)
        require(all(0 <= x <= 800 and 0 <= y <= 500 for x, y in points.values()),
                "node drawn outside the canvas")


@check("window smoke test: every control path in a hidden Tk window")
def check_window():
    try:
        import tkinter as tk
        import main
        root = tk.Tk()
    except Exception as error:  # no Tk installation or no display
        raise CheckSkipped(f"cannot open a window ({error})") from None
    try:
        root.withdraw()
        exercise_window(root, main.RoutePlannerApp(root))
    finally:
        root.destroy()


def exercise_window(root, app):
    """Drive the application the way a user would and verify what it shows."""
    def text():
        return app.result_text.get("1.0", "end").strip()

    def overlay():
        return app.canvas.find_withtag("route"), app.canvas.find_withtag("marker")

    def settings(nodes, probability, seed):
        app.nodes_var.set(nodes)
        app.probability_var.set(probability)
        app.seed_var.set(seed)
        app.generate()
        root.update()

    settings("30", "0.15", "4")
    graph = app.graph
    require(len(app.canvas.find_withtag("node")) == 30, "30 nodes drawn")
    roads_drawn = app.canvas.find_withtag("road")
    app.start_var.set("0")
    app.goal_var.set("7")
    for algorithm, heuristic, key in [
            ("ucs", "straight_line", "ucs"), ("greedy", "straight_line", "greedy"),
            ("astar", "straight_line", "astar_sl"), ("astar", "zero", "astar_zero")]:
        app.algorithm_var.set(algorithm)
        app.heuristic_var.set(heuristic)
        for _ in range(2):  # repeated runs must not pile up overlays
            app.run_search()
            result = app.results[key]
            routes, markers = overlay()
            require(len(routes) == (1 if len(result["path"]) > 1 else 0),
                    f"{key}: {len(routes)} route items")
            require(len(markers) == 4, f"{key}: start/goal markers")
            if routes:
                expected = [v for node in result["path"] for v in app.points[node]]
                require(all(math.isclose(a, b, abs_tol=0.01) for a, b in
                            zip(app.canvas.coords(routes[0]), expected)),
                        f"{key}: highlight does not follow the returned path")
            require(app_logic.CONFIGURATION_BY_KEY[key][1] in text(),
                    f"{key}: result panel label")
        require(app.graph is graph and app.start_var.get() == "0"
                and app.goal_var.get() == "7", "map or endpoints changed")
    require(app.canvas.find_withtag("road") == roads_drawn,
            "a search redrew the roads")

    app.run_compare()
    require(len(app.table.get_children()) == 4, "compare table needs 4 rows")
    app.table.selection_set("greedy")
    root.update()
    require("Greedy: node 0 to node 7" in text(), "row selection shows details")

    for variable, tag in [(app.show_costs_var, "cost_label"),
                          (app.show_ids_var, "id_label")]:
        for visible in (True, False, True):
            variable.set(visible)
            app.update_labels()
            states = {app.canvas.itemcget(item, "state")
                      for item in app.canvas.find_withtag(tag)}
            if visible:
                require(states == {"normal"}, f"{tag} should be visible: {states}")
            else:
                require(states == {"hidden"}, f"{tag} should be hidden: {states}")

    app.goal_var.set("0")
    app.algorithm_var.set("ucs")
    app.run_search()
    require("Total cost: 0.00" in text() and "Nodes expanded: 0" in text(),
            "start equals goal")

    app.goal_var.set("999")
    app.run_search()
    require("0 to 29" in app.status.cget("text") and overlay() == ((), ()),
            "invalid goal message")

    app.goal_var.set("7")
    app.run_compare()
    app.nodes_var.set("-5")
    app.generate()
    require("Invalid map settings" in app.status.cget("text") and app.graph is graph,
            "invalid settings must keep the current map and explain")

    settings("10", "0", "1")
    require(not app.table.get_children() and not text() and overlay() == ((), ()),
            "a new map must clear old results")
    app.start_var.set("0")
    app.goal_var.set("5")
    app.run_search()
    require("No route found" in text(), "no-route message")
    app.run_compare()
    require("No route found" in text(), "no-route message in compare")

    for nodes, probability in [("250", "0.024"), ("500", "0.012")]:
        settings(nodes, probability, "2")
        require(len(app.canvas.find_withtag("node")) == int(nodes), "large map")
        require(not app.show_ids_var.get() and not app.show_costs_var.get(),
                "labels should default to hidden on large maps")
        app.run_compare()
        require(len(app.table.get_children()) == 4, "compare on a large map")

    app.load_traffic_grid()
    root.update()
    require(len(app.canvas.find_withtag("node")) == 256, "traffic grid nodes")
    require(len(app.canvas.find_withtag("band3")) > 0 and app.legend.find_all(),
            "traffic view needs coloured roads and a legend")
    app.run_compare()
    app.traffic_var.set(False)
    app.update_traffic_view()
    require(not app.legend.find_all(), "legend hidden with traffic view off")


def run_checks():
    """Run every check, print the totals and return True if none failed."""
    failures, skipped = [], []
    for name, function in CHECKS:
        try:
            function()
            print(f"  PASS  {name}")
        except CheckSkipped as reason:
            skipped.append(name)
            print(f"  SKIP  {name}: {reason}")
        except Exception as error:  # an unexpected crash is also a failure
            failures.append((name, f"{type(error).__name__}: {error}"))
            print(f"  FAIL  {name}")
    passed = len(CHECKS) - len(failures) - len(skipped)
    print(f"Correctness checks: {passed} passed, {len(failures)} failed, "
          f"{len(skipped)} skipped")
    for name, detail in failures:
        print(f"  {name}\n      {detail}")
    return not failures


# =========================================================================
# Experiment harness
# =========================================================================

RAW_COLUMNS = [
    "scenario", "factor_level", "instance_id", "seed", "node_count",
    "actual_undirected_road_count", "edge_probability", "min_multiplier",
    "max_multiplier", "start", "goal", "algorithm", "heuristic_mode",
    "repeat", "success", "path_cost", "nodes_expanded", "execution_time_s",
    "heuristic_tightness",
]


def random_endpoints(seed, nodes):
    """Apply the documented endpoint policy for one instance."""
    rng = random.Random(seed * ENDPOINT_SEED_FACTOR + nodes)
    return tuple(rng.sample(range(nodes), 2))


def bucket_endpoints(graph, seed, low, high):
    """Pick a seeded random pair whose straight-line distance is in [low, high)."""
    pairs = [(a, b) for a, b in itertools.combinations(graph["positions"], 2)
             if low <= straight_line_distance(graph, a, b) < high]
    return random.Random(seed * ENDPOINT_SEED_FACTOR + low).choice(pairs)


def make_instance(scenario, level, seed, nodes, probability, multipliers,
                  graph=None, endpoints=None, name=None):
    """Describe one problem instance; the graph is generated here, once."""
    if graph is None:
        graph = generate_map(nodes, probability, seed, *multipliers)
    start, goal = endpoints or random_endpoints(seed, nodes)
    return {
        "scenario": scenario, "factor_level": level, "seed": seed,
        "instance_id": name or f"{scenario}-{level}-n{nodes}-s{seed}",
        "node_count": nodes, "edge_probability": probability,
        "min_multiplier": multipliers[0], "max_multiplier": multipliers[1],
        "graph": graph, "start": start, "goal": goal,
    }


def scenario_instances(settings):
    """Yield every instance of experiments A, B and C."""
    multipliers = settings["multipliers"]
    degree = settings["target_degree"]
    for nodes in settings["sizes"]:
        for seed in settings["seeds"]:
            yield make_instance("A_fixed_degree", f"degree {degree}", seed, nodes,
                                min(1.0, degree / (nodes - 1)), multipliers)
    probability = settings["fixed_probability"]
    for nodes in settings["sizes"]:
        for seed in settings["seeds"]:
            yield make_instance("A_fixed_probability", f"p {probability}", seed,
                                nodes, probability, multipliers)

    nodes = settings["factor_nodes"]
    base_probability = min(1.0, degree / (nodes - 1))
    for target in settings["density_degrees"]:
        for seed in settings["seeds"]:
            yield make_instance("B_density", str(target), seed, nodes,
                                min(1.0, target / (nodes - 1)), multipliers)
    for low, high in settings["cost_ranges"]:
        for seed in settings["seeds"]:
            # Same seed gives the same nodes and roads; only costs change.
            yield make_instance("B_cost_range", f"{low:g}-{high:g}", seed, nodes,
                                base_probability, (low, high))
    for bucket, (low, high) in settings["distance_buckets"].items():
        for seed in settings["seeds"]:
            graph = generate_map(nodes, base_probability, seed, *multipliers)
            yield make_instance("B_distance", bucket, seed, nodes,
                                base_probability, multipliers, graph=graph,
                                endpoints=bucket_endpoints(graph, seed, low, high))

    grid = traffic_map.build_traffic_grid()
    grid_range = (traffic_map.NORMAL_MULTIPLIERS[0],
                  traffic_map.CONGESTED_MULTIPLIERS[1])
    for name, start, goal, crosses in traffic_map.TRAFFIC_PAIRS:
        yield make_instance(
            "C_traffic", "crosses block" if crosses else "avoids block",
            traffic_map.TRAFFIC_SEED, len(grid["positions"]), "", grid_range,
            graph=grid, endpoints=(start, goal), name=f"C_traffic-{name}")


def verify_instance(instance, results):
    """Stop the run if any measured result contradicts the correctness rules."""
    graph, start, goal = instance["graph"], instance["start"], instance["goal"]
    reference = results["ucs"]
    for key, result in results.items():
        problem = route_problem(graph, start, goal, result)
        require(problem is None, f"{instance['instance_id']} {key}: {problem}")
        require(result["success"] == reference["success"],
                f"{instance['instance_id']} {key}: success differs from UCS")
    for key in ("astar_sl", "astar_zero"):
        require(math.isclose(results[key]["cost"], reference["cost"], rel_tol=1e-9),
                f"{instance['instance_id']} {key}: cost differs from UCS")
    require(results["astar_zero"]["nodes_expanded"] == reference["nodes_expanded"],
            f"{instance['instance_id']}: A*(zero) expansions differ from UCS")


def measure(instance, repeats):
    """Time all configurations on one instance and return its CSV rows."""
    graph, start, goal = instance["graph"], instance["start"], instance["goal"]
    for key in KEYS:  # untimed warm-up
        run_configuration(graph, start, goal, key)

    runs = []
    for repeat in range(repeats):
        shift = repeat % len(KEYS)  # rotate which algorithm goes first
        for key in KEYS[shift:] + KEYS[:shift]:
            runs.append((repeat, key, run_configuration(graph, start, goal, key)))

    results = {key: result for _, key, result in runs}
    verify_instance(instance, results)
    optimal = results["ucs"]["cost"]
    tightness = ""
    if results["ucs"]["success"] and optimal > 0:
        tightness = straight_line_distance(graph, start, goal) / optimal

    roads = sum(1 for _ in undirected_roads(graph))
    rows = []
    for repeat, key, result in runs:
        _, _, algorithm, mode, _ = app_logic.CONFIGURATION_BY_KEY[key]
        row = {column: instance.get(column) for column in RAW_COLUMNS}
        row.update(
            actual_undirected_road_count=roads, algorithm=algorithm,
            heuristic_mode=mode, repeat=repeat, success=result["success"],
            path_cost=result["cost"], nodes_expanded=result["nodes_expanded"],
            execution_time_s=result["execution_time"],
            heuristic_tightness=tightness)
        rows.append(row)
    return rows


def quartiles(values):
    """Return (first quartile, median, third quartile), or blanks if empty."""
    if not values:
        return "", "", ""
    if len(values) == 1:
        return values[0], values[0], values[0]
    return tuple(statistics.quantiles(values, n=4, method="inclusive"))


def per_instance(rows):
    """Collapse repeats: one record per (instance, algorithm), median time."""
    grouped = {}
    for row in rows:
        key = (row["instance_id"], row["algorithm"], row["heuristic_mode"])
        grouped.setdefault(key, []).append(row)
    records = {}
    for key, repeats in grouped.items():
        record = dict(repeats[0])
        record["execution_time_s"] = statistics.median(
            r["execution_time_s"] for r in repeats)
        records[key] = record
    return records


def summarise(records):
    """Aggregate per-instance medians across seeds (median and quartiles)."""
    groups = {}
    for (_, algorithm, mode), record in records.items():
        key = (record["scenario"], record["factor_level"], record["node_count"],
               algorithm, mode)
        groups.setdefault(key, []).append(record)

    summary = []
    for (scenario, level, nodes, algorithm, mode), group in groups.items():
        good = [r for r in group if r["success"]]
        bad = [r for r in group if not r["success"]]
        row = {"scenario": scenario, "factor_level": level, "node_count": nodes,
               "algorithm": algorithm, "heuristic_mode": mode,
               "instances": len(group), "successes": len(good),
               "success_rate": len(good) / len(group),
               "median_road_count": statistics.median(
                   r["actual_undirected_road_count"] for r in group)}
        for prefix, chosen in (("success", good), ("failed", bad)):
            for field, source in (("time_s", "execution_time_s"),
                                  ("expanded", "nodes_expanded")):
                q1, median, q3 = quartiles([r[source] for r in chosen])
                row[f"{field}_{prefix}_median"] = median
                row[f"{field}_{prefix}_q1"] = q1
                row[f"{field}_{prefix}_q3"] = q3
        row["cost_success_median"] = quartiles([r["path_cost"] for r in good])[1]

        # Paired comparisons with UCS, only where both found a route.
        pairs = [(r, records[(r["instance_id"], "UCS", "none")]) for r in good]
        pairs = [(r, u) for r, u in pairs if u["success"] and u["path_cost"] > 0]
        cost = [r["path_cost"] / u["path_cost"] for r, u in pairs]
        expansions = [r["nodes_expanded"] / u["nodes_expanded"] for r, u in pairs]
        times = [r["execution_time_s"] / u["execution_time_s"] for r, u in pairs]
        row["paired_instances"] = len(pairs)
        row["cost_ratio_median"] = quartiles(cost)[1]
        row["cost_ratio_mean"] = statistics.mean(cost) if cost else ""
        row["cost_ratio_max"] = max(cost) if cost else ""
        row["share_optimal"] = (
            sum(math.isclose(c, 1, rel_tol=1e-9) for c in cost) / len(cost)
            if cost else "")
        (row["expansion_ratio_q1"], row["expansion_ratio_median"],
         row["expansion_ratio_q3"]) = quartiles(expansions)
        row["time_ratio_median"] = quartiles(times)[1]
        row["tightness_median"] = quartiles(
            [r["heuristic_tightness"] for r in good
             if r["heuristic_tightness"] != ""])[1]
        summary.append(row)
    return summary


def tightness_bins(records):
    """Group random-map instances by heuristic tightness (A* against UCS)."""
    points = []
    for (instance_id, algorithm, mode), record in records.items():
        if (algorithm, mode) != ("A*", "straight_line") or not record["success"]:
            continue
        if record["scenario"] == "C_traffic":
            continue
        reference = records[(instance_id, "UCS", "none")]
        points.append((record["heuristic_tightness"],
                       record["nodes_expanded"] / reference["nodes_expanded"],
                       record["execution_time_s"] / reference["execution_time_s"]))
    bins = []
    edges = [0.0, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.01]
    for low, high in zip(edges, edges[1:]):
        chosen = [p for p in points if low <= p[0] < high]
        if not chosen:
            continue
        q1, median, q3 = quartiles([p[1] for p in chosen])
        bins.append({
            "tightness_from": low, "tightness_to": min(high, 1.0),
            "instances": len(chosen), "expansion_ratio_q1": q1,
            "expansion_ratio_median": median, "expansion_ratio_q3": q3,
            "time_ratio_median": quartiles([p[2] for p in chosen])[1]})
    return points, bins


def traffic_routes(records):
    """Per traffic pair and configuration: route cost and congested roads used."""
    grid = traffic_map.build_traffic_grid()
    table = []
    for name, start, goal, crosses in traffic_map.TRAFFIC_PAIRS:
        optimal = records[(f"C_traffic-{name}", "UCS", "none")]["path_cost"]
        for key in KEYS:
            _, _, algorithm, mode, _ = app_logic.CONFIGURATION_BY_KEY[key]
            record = records[(f"C_traffic-{name}", algorithm, mode)]
            path = run_configuration(grid, start, goal, key)["path"]
            table.append({
                "pair": name, "start": start, "goal": goal,
                "straight_line_crosses_block": crosses, "algorithm": algorithm,
                "heuristic_mode": mode, "path_cost": record["path_cost"],
                "optimal_cost": optimal,
                "cost_ratio": record["path_cost"] / optimal,
                "nodes_expanded": record["nodes_expanded"],
                "roads_in_route": len(path) - 1,
                "congested_roads_in_route": traffic_map.congested_steps(path),
                "heuristic_tightness": record["heuristic_tightness"]})
    return table


def find_showcase():
    """Search seeds in order for a map where the algorithms visibly differ."""
    settings = {name: SHOWCASE[name] for name in (
        "num_nodes", "edge_probability", "min_multiplier", "max_multiplier")}
    for seed in range(1, 5000):
        graph = generate_map(seed=seed, **settings)
        start, goal = random_endpoints(seed, SHOWCASE["num_nodes"])
        results = app_logic.run_all(graph, start, goal)
        reference = results["ucs"]
        if (reference["success"]
                and reference["nodes_expanded"] >= SHOWCASE["min_ucs_expansions"]
                and results["greedy"]["cost"] / reference["cost"]
                >= SHOWCASE["min_greedy_cost_ratio"]
                and results["astar_sl"]["nodes_expanded"]
                / reference["nodes_expanded"]
                <= SHOWCASE["max_astar_expansion_ratio"]):
            return dict(settings, seed=seed, start=start, goal=goal)
    raise RuntimeError("no seed satisfies the showcase limits")


def never_doubles_back(graph, path):
    """True when no turn along the route is sharper than 90 degrees."""
    points = [graph["positions"][node] for node in path]
    return all((b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1]) > 0
               for a, b, c in zip(points, points[1:], points[2:]))


def first_demo_seed(nodes, probability, accept):
    """Return settings for the first seed whose search results are accepted."""
    for seed in range(1, 5000):
        graph = generate_map(nodes, probability, seed, 1.0, 3.0)
        start, goal = random_endpoints(seed, nodes)
        if accept(graph, app_logic.run_all(graph, start, goal)):
            return {"num_nodes": nodes, "edge_probability": probability,
                    "seed": seed, "min_multiplier": 1.0, "max_multiplier": 3.0,
                    "start": start, "goal": goal}
    raise RuntimeError("no seed found for a demo map")


def demo_instances(showcase):
    """Expected numbers for the maps used in the video demonstration."""
    demos = {
        # A small map with a route of three or more roads that is easy to see.
        "simple": first_demo_seed(
            12, 0.25, lambda g, r: len(r["ucs"]["path"]) >= 4
            and never_doubles_back(g, r["ucs"]["path"])),
        # A mid-sized map where A* saves work.
        "compare": first_demo_seed(
            40, 0.1, lambda g, r: len(r["ucs"]["path"]) >= 4
            and r["astar_sl"]["nodes_expanded"] < r["ucs"]["nodes_expanded"]),
        "showcase": showcase,
        # The start has roads, but the goal cannot be reached.
        "no_route": first_demo_seed(
            20, 0.08, lambda g, r: not r["ucs"]["success"]
            and r["ucs"]["nodes_expanded"] >= 5),
    }
    _, start, goal, _ = traffic_map.TRAFFIC_PAIRS[0]
    demos["traffic"] = {
        "num_nodes": 256, "edge_probability": "", "seed": traffic_map.TRAFFIC_SEED,
        "min_multiplier": "", "max_multiplier": "", "start": start, "goal": goal}

    table = []
    for name, demo in demos.items():
        if name == "traffic":
            graph = traffic_map.build_traffic_grid()
        else:
            graph = generate_map(
                demo["num_nodes"], demo["edge_probability"], demo["seed"],
                demo["min_multiplier"], demo["max_multiplier"])
        results = app_logic.run_all(graph, demo["start"], demo["goal"])
        for key, result in results.items():
            table.append({
                "demo": name,
                **{k: demo[k] for k in (
                    "num_nodes", "edge_probability", "seed", "min_multiplier",
                    "max_multiplier", "start", "goal")},
                "configuration": app_logic.CONFIGURATION_BY_KEY[key][1],
                "success": result["success"], "path_cost": result["cost"],
                "nodes_expanded": result["nodes_expanded"],
                "path": " ".join(map(str, result["path"]))})
    return table


def write_csv(path, rows):
    """Write a list of dictionaries with identical keys to a CSV file."""
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]),
                                lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path, data):
    """Write data as an indented JSON file."""
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, indent=2)
        handle.write("\n")


def git_output(*arguments):
    """Return the output of a git command run in the project, or 'unknown'."""
    try:
        return subprocess.run(
            ["git", *arguments], capture_output=True, text=True, check=True,
            cwd=os.path.dirname(os.path.abspath(__file__))).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def processor_name():
    """Return a readable processor name where the operating system gives one."""
    if sys.platform == "win32":
        import winreg
        with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    return platform.processor() or platform.machine()


# ----- charts ------------------------------------------------------------

# Colour, marker and line style per (algorithm, heuristic mode). A*(zero) is
# dashed with crosses so it stays visible on top of the identical UCS line.
STYLES = {
    ("UCS", "none"): ("UCS", "#257de0", "o", "-"),
    ("Greedy", "straight_line"): ("Greedy", "#f47230", "s", "-"),
    ("A*", "straight_line"): ("A* (straight-line)", "#00b894", "^", "-"),
    ("A*", "zero"): ("A* (zero)", "#f2a600", "x", "--"),
}


def chart_setup():
    """Import matplotlib with the non-interactive Agg backend."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        "axes.grid": True, "grid.color": "#e5e5e5", "axes.axisbelow": True,
        "axes.spines.top": False, "axes.spines.right": False,
        "font.size": 10, "figure.dpi": 150, "lines.linewidth": 2,
        "legend.frameon": False})
    return plt


def configuration_rows(rows, scenario, key):
    """Return the rows of one scenario that belong to one configuration."""
    return [r for r in rows if r.get("scenario", scenario) == scenario
            and (r["algorithm"], r["heuristic_mode"]) == key]


def plot_lines(axis, summary, scenario, x_of, field, scale=1.0):
    """Draw median and IQR band of one measure, one line per configuration."""
    for key, (label, colour, marker, style) in STYLES.items():
        rows = [r for r in configuration_rows(summary, scenario, key)
                if r[f"{field}_median"] != ""]
        xs = [x_of(r) for r in rows]
        axis.plot(xs, [r[f"{field}_median"] * scale for r in rows], label=label,
                  color=colour, marker=marker, linestyle=style, markersize=6)
        axis.fill_between(xs, [r[f"{field}_q1"] * scale for r in rows],
                          [r[f"{field}_q3"] * scale for r in rows],
                          color=colour, alpha=0.12, linewidth=0)


def size_chart(plt, summary, scenario, field, scale, ylabel, title, path):
    """Line chart of one measure against node count on log-log axes."""
    figure, axis = plt.subplots(figsize=(8, 5))
    plot_lines(axis, summary, scenario, lambda r: r["node_count"], field, scale)
    sizes = sorted({r["node_count"] for r in summary if r["scenario"] == scenario})
    axis.set_xscale("log")
    axis.set_yscale("log")
    axis.set_xticks(sizes, [str(size) for size in sizes])
    axis.minorticks_off()
    axis.set_xlabel("Node count (log scale)")
    axis.set_ylabel(ylabel + " (log scale)")
    axis.set_title(title + "\nmedian across seeds, band = interquartile range, "
                   "successful searches", fontsize=10)
    axis.legend()
    figure.tight_layout()
    figure.savefig(path)
    plt.close(figure)


def factor_chart(plt, summary, scenario, levels, xlabel, title, path):
    """Four panels for one Experiment B factor."""
    figure, axes = plt.subplots(2, 2, figsize=(11, 7.5))

    def position(row):
        return levels.index(row["factor_level"])

    plot_lines(axes[0][0], summary, scenario, position, "expanded_success")
    axes[0][0].set_ylabel("Nodes expanded (median, IQR)")
    plot_lines(axes[0][1], summary, scenario, position, "time_s_success", 1000)
    axes[0][1].set_ylabel("Search time in ms (median, IQR)")
    for key, (label, colour, marker, style) in STYLES.items():
        rows = configuration_rows(summary, scenario, key)
        xs = [position(r) for r in rows]
        axes[1][0].plot(xs, [r["cost_ratio_mean"] for r in rows], label=label,
                        color=colour, marker=marker, linestyle=style)
        axes[1][1].plot(xs, [100 * r["success_rate"] for r in rows],
                        label=label, color=colour, marker=marker, linestyle=style)
    axes[1][0].set_ylabel("Mean route cost / optimal cost")
    axes[1][1].set_ylabel("Success rate (%)")
    axes[1][1].set_ylim(0, 105)
    for axis in axes.flat:
        axis.set_xticks(range(len(levels)), levels)
        axis.set_xlabel(xlabel)
    for axis in axes[0]:
        axis.set_ylim(bottom=0)
    figure.suptitle(title)
    figure.legend(*axes[0][0].get_legend_handles_labels(), ncol=4,
                  loc="lower center")
    figure.tight_layout(rect=(0, 0.05, 1, 0.97))
    figure.savefig(path)
    plt.close(figure)


def traffic_chart(plt, routes, path):
    """Grouped bars: route cost and nodes expanded for every traffic pair."""
    figure, axes = plt.subplots(2, 1, figsize=(11, 7.5), sharex=True)
    names = [pair[0] for pair in traffic_map.TRAFFIC_PAIRS]
    width = 0.2
    for index, (key, (label, colour, _, _)) in enumerate(STYLES.items()):
        rows = configuration_rows(routes, "C_traffic", key)
        xs = [names.index(r["pair"]) + (index - 1.5) * width for r in rows]
        for axis, field in zip(axes, ("path_cost", "nodes_expanded")):
            axis.bar(xs, [r[field] for r in rows], width * 0.9, label=label,
                     color=colour)
    axes[0].set_ylabel("Route cost (cost units)")
    axes[1].set_ylabel("Nodes expanded")
    axes[1].set_xticks(range(len(names)), [
        name.replace("_", " ")
        + ("\n(crosses block)" if crosses else "\n(avoids block)")
        for name, _, _, crosses in traffic_map.TRAFFIC_PAIRS])
    axes[0].set_title("Traffic grid (256 nodes, congested centre): "
                      "route cost and search effort")
    axes[0].set_ylim(top=axes[0].get_ylim()[1] * 1.15)
    axes[0].legend(ncol=4, loc="upper center")
    figure.tight_layout()
    figure.savefig(path)
    plt.close(figure)


def tightness_chart(plt, points, bins, path):
    """Scatter of A* expansions relative to UCS against heuristic tightness."""
    figure, axis = plt.subplots(figsize=(8, 5))
    axis.scatter([p[0] for p in points], [p[1] for p in points], s=9,
                 alpha=0.25, color="#00b894", linewidths=0,
                 label="one random-map instance")
    axis.plot([(b["tightness_from"] + b["tightness_to"]) / 2 for b in bins],
              [b["expansion_ratio_median"] for b in bins], color="#191919",
              marker="o", label="median per tightness bin")
    axis.axhline(1.0, color="#999999", linestyle=":", linewidth=1)
    axis.set_xlabel("Heuristic tightness: h(start) / optimal cost")
    axis.set_ylabel("A* nodes expanded / UCS nodes expanded")
    axis.set_title("A* work relative to UCS by heuristic tightness")
    axis.set_xlim(0, 1.02)
    axis.set_ylim(0, 1.08)
    axis.legend(loc="upper right", bbox_to_anchor=(1.0, 0.88))
    figure.tight_layout()
    figure.savefig(path)
    plt.close(figure)


def make_charts(summary, routes, points, bins, settings, folder):
    """Create every PNG from the aggregated results."""
    plt = chart_setup()

    def path(name):
        return os.path.join(folder, name)

    degree = settings["target_degree"]
    probability = settings["fixed_probability"]
    for scenario, suffix, label in [
            ("A_fixed_degree", "", f"fixed average degree {degree}"),
            ("A_fixed_probability", "_fixed_probability",
             f"fixed edge probability {probability} (roads grow with n squared)")]:
        size_chart(plt, summary, scenario, "time_s_success", 1000,
                   "Search time (ms)", f"Search time vs map size, {label}",
                   path(f"runtime_vs_nodes{suffix}.png"))
        size_chart(plt, summary, scenario, "expanded_success", 1,
                   "Nodes expanded", f"Nodes expanded vs map size, {label}",
                   path(f"expansions_vs_nodes{suffix}.png"))
    nodes = settings["factor_nodes"]
    factor_chart(plt, summary, "B_density",
                 [str(d) for d in settings["density_degrees"]],
                 "Target average degree",
                 f"Effect of road density ({nodes} nodes)",
                 path("factor_density.png"))
    factor_chart(plt, summary, "B_cost_range",
                 [f"{a:g}-{b:g}" for a, b in settings["cost_ranges"]],
                 "Cost multiplier range (min-max)",
                 f"Effect of road-cost range ({nodes} nodes, degree {degree})",
                 path("factor_cost_range.png"))
    factor_chart(plt, summary, "B_distance",
                 list(settings["distance_buckets"]),
                 "Start-to-goal straight-line distance",
                 f"Effect of start-goal distance ({nodes} nodes, degree {degree})",
                 path("factor_distance.png"))
    traffic_chart(plt, routes, path("traffic_comparison.png"))
    tightness_chart(plt, points, bins, path("heuristic_tightness.png"))


def run_experiments(quick=False):
    """Measure every instance, then write the CSVs, metadata and charts."""
    started = time.perf_counter()
    settings = QUICK_SETTINGS if quick else FULL_SETTINGS
    folder = os.path.join(RESULTS_DIR, "quick") if quick else RESULTS_DIR
    # Recorded before any output file changes the working tree.
    commit = git_output("rev-parse", "HEAD")
    uncommitted = bool(git_output("status", "--porcelain", "--", "*.py"))

    rows, scenario = [], None
    for instance in scenario_instances(settings):
        if instance["scenario"] != scenario:
            scenario = instance["scenario"]
            print(f"  running {scenario} ...", flush=True)
        rows.extend(measure(instance, settings["repeats"]))

    records = per_instance(rows)
    summary = summarise(records)
    points, bins = tightness_bins(records)
    routes = traffic_routes(records)
    showcase = find_showcase()
    demos = demo_instances(showcase)

    os.makedirs(folder, exist_ok=True)

    def path(name):
        return os.path.join(folder, name)

    write_csv(path("search_results.csv"), rows)
    write_csv(path("summary.csv"), summary)
    write_csv(path("tightness_bins.csv"), bins)
    write_csv(path("traffic_routes.csv"), routes)
    write_csv(path("demo_instances.csv"), demos)
    write_json(path("showcase_instance.json"), {
        "how_to_reproduce": "Run python main.py, type these values, press "
                            "Generate Map, then Run All / Compare.",
        "selection_rule": "first seed, counting from 1, that meets the limits",
        "limits": SHOWCASE,
        "settings": showcase,
        "expected_results": [
            {k: d[k] for k in ("configuration", "success", "path_cost",
                               "nodes_expanded", "path")}
            for d in demos if d["demo"] == "showcase"],
    })
    make_charts(summary, routes, points, bins, settings, folder)

    import matplotlib
    write_json(path("run_metadata.json"), {
        "mode": "quick" if quick else "full",
        "finished": datetime.datetime.now().isoformat(timespec="seconds"),
        "run_seconds": round(time.perf_counter() - started, 1),
        "python_version": platform.python_version(),
        "matplotlib_version": matplotlib.__version__,
        "operating_system": platform.platform(),
        "processor": processor_name(),
        "logical_cpus": os.cpu_count(),
        "git_commit": commit,
        "uncommitted_python_changes": uncommitted,
        "timed_runs": len(rows),
        "settings": settings,
        "endpoint_seed_factor": ENDPOINT_SEED_FACTOR,
        "traffic_grid": {
            "seed": traffic_map.TRAFFIC_SEED,
            "normal_multipliers": traffic_map.NORMAL_MULTIPLIERS,
            "congested_multipliers": traffic_map.CONGESTED_MULTIPLIERS,
            "congested_rows_and_columns": [traffic_map.CLUSTER_FIRST,
                                           traffic_map.CLUSTER_LAST],
            "pairs": traffic_map.TRAFFIC_PAIRS},
        "showcase_limits": SHOWCASE,
    })
    print(f"Wrote {len(rows)} timed runs to {folder} "
          f"in {time.perf_counter() - started:.1f} s")


def main(arguments=None):
    """Run the checks first; only a clean pass is followed by experiments."""
    parser = argparse.ArgumentParser(
        description="Correctness checks and route-search experiments.")
    parser.add_argument("--quick", action="store_true",
                        help="small sizes and few seeds, written to results/quick/")
    options = parser.parse_args(arguments)
    if not run_checks():
        print("Experiments were not run because a correctness check failed.")
        sys.exit(1)
    run_experiments(quick=options.quick)


if __name__ == "__main__":
    main()
