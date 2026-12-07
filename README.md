# Intelligent Route-Planning Agent

SOFE 3720U (Introduction to Artificial Intelligence), Group 2: Gaetano, Inshal,
Leela and Hunayn.

An agent finds routes through simulated road networks. We implemented Uniform
Cost Search, Greedy Best-First Search and A* ourselves and compared them in
controlled experiments.

## Run it

Tested with Python 3.13 and 3.14. The app needs only the standard library (with
Tkinter). The experiments also need matplotlib.

```bash
pip install -r requirements.txt
python main.py
python experiments.py --quick
```

| Command | What it does |
| --- | --- |
| `python main.py` | Opens the application. |
| `python experiments.py --quick` | Runs the 20 correctness checks, then a small version of every experiment. Output goes to `results/quick/`. |
| `python experiments.py` | Runs the checks, then the full experiments (about 20 seconds). This overwrites the CSVs and charts in `results/`. |

The numbers quoted in `results/analysis.md` and in the video material come from
the saved full run. A new full run gives the same costs and node counts but
different timings. To put the saved results back, run `git restore results`.

## Using the application

1. Enter the node count, road density, seed and cost multipliers, then press
   **Generate Map**. The same settings and seed always give the same map.
   **Load 256-node traffic grid** loads the fixed traffic scenario instead.
2. Enter a start node and a goal node.
3. Choose UCS, Greedy or A*. For A*, choose the straight-line heuristic or a
   zero heuristic.
4. Press **Run Search** to see the route, its total cost, the nodes expanded
   and the search time. Press **Run All / Compare** to run all four
   configurations on the same problem and compare them in a table.

The display options show or hide node IDs and road costs. **Traffic view**
colours each road by its cost relative to its length.

## Files

| File | Owner | Purpose |
| --- | --- | --- |
| `map_generator.py` | Leela | Random road networks from a seed |
| `traffic_map.py` | Group | Fixed 16 x 16 grid with a congested centre |
| `ucs.py` | Gaetano | Uniform Cost Search |
| `greedy.py` | Inshal | Greedy Best-First Search |
| `astar.py` | Gaetano | A* and the straight-line heuristic |
| `app_logic.py` | Group | Input checking and formatting used by the app |
| `main.py` | Gaetano | Tkinter application |
| `experiments.py` | Hunayn | Correctness checks, experiments, CSVs and charts |
| `results/` | Hunayn | Saved results, charts and `analysis.md` |
| `video/` | Group | Script and demo runbook for the final video |
| `MANUAL_CHECKS.md` | Group | Checklist for testing the app by hand |

## The problem

| Component | In this project |
| --- | --- |
| State | The intersection (node) the agent is at |
| Initial state | The start node |
| Actions | Drive along one road to a neighbouring node |
| Step cost | Road length x a multiplier of at least 1 |
| Goal test | Current node equals the goal node |
| Path cost | Sum of the step costs, to be minimised |

| Algorithm | Frontier priority | Guarantee |
| --- | --- | --- |
| UCS | g(n), cost so far | Cheapest route |
| Greedy Best-First | h(n), straight-line distance to the goal | A route if one exists, not necessarily cheap |
| A* | f(n) = g(n) + h(n) | Cheapest route, because h is admissible |

Every road costs at least its straight-line length, so the straight-line
distance to the goal never overestimates the remaining cost. With a zero
heuristic, A* behaves exactly like UCS.

The search algorithms use only `heapq`, `itertools`, `math` and `time`. No
search or graph library is used.

## The map and result formats

```python
graph = {
    "positions": {0: (0, 0), 1: (3, 0), 2: (3, 4)},
    "roads": {
        0: {1: 3.0, 2: 7.0},
        1: {0: 3.0, 2: 4.0},
        2: {0: 7.0, 1: 4.0},
    },
}
```

Roads go both ways with the same cost. Every node appears in both dictionaries,
even if it has no roads.

```python
ucs(graph, start, goal)
greedy(graph, start, goal)
astar(graph, start, goal, use_heuristic=True)
```

Each search returns the same dictionary:

```python
{
    "path": [0, 1, 2],        # ordered node IDs, [] if no route
    "cost": 7.0,              # float("inf") if no route
    "nodes_expanded": 2,
    "execution_time": 0.001,  # seconds
    "success": True,
}
```

An expansion is counted when the neighbours of a valid non-goal node are
examined. Outdated queue entries and the goal itself are not counted. If start
equals goal the result is `[start]`, zero cost and zero expansions. Invalid node
IDs raise `ValueError`.

## Experiments

| Experiment | What changes | What stays fixed |
| --- | --- | --- |
| A. Map size | 25 to 1,000 nodes | About 6 roads per node, multipliers 1 to 3 |
| B. Density | 2 to 40 roads per node | 250 nodes |
| B. Cost range | Six multiplier ranges | 250 nodes, same roads |
| B. Distance | Near, mid and far start/goal pairs | 250 nodes |
| C. Traffic | Seven start/goal pairs | The fixed traffic grid |

Each problem is solved by UCS, Greedy, A* and A* with a zero heuristic on the
identical map, start and goal. There are 20 seeds per setting and 10 timed
repeats per search. We record route cost, nodes expanded, search time and
success. Failed searches are kept and reported separately.

Results are in `results/`: `search_results.csv` (every run), `summary.csv`
(aggregates), `run_metadata.json` (machine and settings), the charts, and
`analysis.md`, which explains the findings and the limitations.

## Main findings

- A* and UCS always returned the same route cost. At 1,000 nodes A* expanded a
  median of 205 nodes against 488 for UCS, and it never expanded more than UCS
  on any of the 567 problems.
- Greedy usually did the least work but its median route cost 2.54 times the
  optimum at 1,000 nodes. On the traffic grid it drove through the congestion
  on every trip that crossed the centre.
- How much A* saves depends on the heuristic. Tripling every road cost left UCS
  unchanged and raised A* from 22.5 to 85.5 expansions.
- On very sparse maps A* was slightly slower than UCS despite expanding fewer
  nodes.
