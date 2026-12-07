"""Correctness checks and controlled experiments for the route-planning agent.

    python experiments.py          correctness checks, then the full experiments
    python experiments.py --quick  correctness checks, then a small trial run

The checks always run first. If any of them fails the script exits with a
non-zero status and no results are written.
"""
import itertools
import math
import random
import sys

import app_logic
from app_logic import CONFIGURATIONS, run_configuration, undirected_roads
from astar import straight_line_distance
from map_generator import generate_map
import traffic_map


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


def main(arguments=None):
    """Run the correctness checks and exit non-zero if any of them fails."""
    if not run_checks():
        sys.exit(1)


if __name__ == "__main__":
    main()
