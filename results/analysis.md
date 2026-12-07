# Analysis of the search experiments

Every number below comes from the CSV files in this folder, produced by
`python experiments.py` (22,680 timed runs on 567 problem instances).
Machine: Intel Core Ultra 7 155H, Windows 11, Python 3.14.0
(`run_metadata.json`). Times will differ on another machine; costs and
expansion counts will not.

## 1. Problem and heuristic

| Element | In this project |
| --- | --- |
| State | the intersection (node) the agent is at |
| Initial state | the start node |
| Actions | drive along one road to a neighbouring node |
| Step cost | road length × a multiplier of at least 1 |
| Goal test | current node equals the goal node |
| Objective | minimise the total cost of the route |

The three algorithms differ only in how they order the frontier. With g(n) the
cost from the start to n and h(n) the straight-line distance from n to the goal:

| Algorithm | Priority | Guarantee |
| --- | --- | --- |
| UCS | g(n) | cheapest route |
| Greedy best-first | h(n) | finds a route if one exists, not necessarily cheap |
| A* | f(n) = g(n) + h(n) | cheapest route, because h is admissible |

**Why straight-line distance is admissible here.** Every road costs at least its
own straight-line length (multiplier ≥ 1). Any route from n to the goal is a
chain of roads, so its cost is at least the sum of their lengths, and by the
triangle inequality that sum is at least the straight line from n to the goal.
So h never overestimates. It is also consistent: h(n) ≤ cost(n, m) + h(m) for
every road n–m, so A* does not need to reopen a node. With h = 0, A* *is* UCS,
and the data shows it: same cost and same expansions on every instance.

The checks in `experiments.py` confirm this in practice: UCS and A* match an
independent Bellman-Ford solver on 500 small maps, and no results are written if
any instance disagrees.

## 2. Does A* reduce the search compared with UCS?

Yes, usually by about half on the main map family, and never the other way
round: A* expanded more nodes than UCS on 0 of 567 instances (it tied on 40).

Experiment A, fixed average degree 6, multipliers 1–3, 20 seeds per size
(`summary.csv`, `expansions_vs_nodes.png`). "Ratio" is the median of the
per-instance A*/UCS ratios.

| Nodes | UCS expanded (median) | A* expanded (median) | Expansion ratio | Time ratio |
| ---: | ---: | ---: | ---: | ---: |
| 25 | 8.5 | 3.5 | 0.53 | 0.88 |
| 50 | 26.5 | 12 | 0.55 | 0.86 |
| 100 | 41.5 | 17.5 | 0.53 | 0.81 |
| 250 | 114.5 | 47 | 0.44 | 0.71 |
| 500 | 261 | 110 | 0.46 | 0.74 |
| 1000 | 488 | 205 | 0.49 | 0.74 |

**Why.** UCS knows only what a node has cost so far, so it grows outward evenly
in every direction and expands every node cheaper to reach than the goal. A*
adds the estimate of what is still left. A node can only be expanded if
g(n) + h(n) does not exceed the optimal cost C*, so nodes that lie away from the
goal are postponed past the point where the goal is found.

**Time saved is smaller than work saved** (0.74 against 0.49 at 1000 nodes). A*
pays for a square-root distance calculation for every node it adds to the
frontier. In pure Python that overhead is a noticeable share of the work.

## 3. Greedy: less search, worse routes

Fixed degree 6 (`summary.csv`). "Cost ratio" is Greedy cost / optimal cost on
instances where both found a route.

| Nodes | Greedy expanded (median) | Cost ratio, median | Cost ratio, mean | Worst | Share optimal |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 25 | 2.5 | 1.04 | 1.49 | 2.89 | 50% |
| 50 | 6.5 | 1.35 | 1.67 | 3.22 | 20% |
| 100 | 13.5 | 1.49 | 1.61 | 3.37 | 40% |
| 250 | 21 | 1.53 | 1.61 | 2.99 | 30% |
| 500 | 43 | 1.92 | 2.08 | 5.27 | 0% |
| 1000 | 139 | 2.54 | 3.02 | 6.46 | 5% |

Across all 538 solvable instances Greedy found an optimal route on 125. Its
worst route cost 8.66 times the optimum.

**Why.** Greedy ranks nodes by h alone and ignores g. It takes whatever looks
closest to the goal, even over a very expensive road, and it does not go back to
improve a node it has already expanded. On a larger map a route has more such
choices, so the extra cost accumulates.

**Greedy is not always cheaper to run either.** On 34 of the 567 instances it
expanded more nodes than UCS. A node that is geometrically close to the goal may
have no useful road to it, and Greedy keeps exploring that neighbourhood.

## 4. How runtime grows with map size

Median search time in milliseconds, successful searches
(`runtime_vs_nodes.png`, log-log axes).

| Nodes | UCS | Greedy | A* | A* (zero) |
| ---: | ---: | ---: | ---: | ---: |
| 25 | 0.023 | 0.008 | 0.014 | 0.023 |
| 50 | 0.054 | 0.023 | 0.037 | 0.056 |
| 100 | 0.120 | 0.045 | 0.090 | 0.124 |
| 250 | 0.251 | 0.075 | 0.153 | 0.263 |
| 500 | 0.601 | 0.161 | 0.377 | 0.627 |
| 1000 | 1.222 | 0.567 | 0.770 | 1.263 |

With the average degree held at 6, UCS time rises about 54-fold for a 40-fold
increase in nodes: somewhat faster than linear, as expected when each
expansion handles about six roads and each priority-queue operation costs
O(log frontier). The smallest times are also the noisiest.

**Fixed edge probability is a different experiment** (p = 0.05,
`runtime_vs_nodes_fixed_probability.png`). Here the number of roads grows with
n², so size and density change together and these figures must not be mixed
with the table above.

| Nodes | Roads (median) | Success | UCS ms | A* ms | A*/UCS expansions |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 25 | 15 | 4/20 | 0.005 | 0.006 | 1.00 |
| 50 | 59 | 18/20 | 0.046 | 0.050 | 0.87 |
| 100 | 242 | 20/20 | 0.076 | 0.056 | 0.56 |
| 250 | 1568 | 20/20 | 0.576 | 0.241 | 0.31 |
| 500 | 6236 | 20/20 | 1.123 | 0.335 | 0.22 |
| 1000 | 24914 | 20/20 | 5.152 | 1.260 | 0.15 |

Every expansion scans more roads and pushes more entries onto the frontier, so
UCS slows down sharply. A*'s advantage grows at the same time, because dense
maps offer nearly straight routes (next section).

## 5. What changes the pattern

Experiment B changes one factor at a time at 250 nodes, 20 seeds each.

### 5.1 Road density (`factor_density.png`)

| Average degree | Success | Heuristic tightness | A*/UCS expansions | A*/UCS time | UCS ms |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | 14/20 | 0.08 | 0.82 | 1.09 | 0.120 |
| 3 | 16/20 | 0.15 | 0.67 | 0.95 | 0.212 |
| 4 | 19/20 | 0.17 | 0.56 | 0.82 | 0.237 |
| 6 | 20/20 | 0.28 | 0.44 | 0.70 | 0.240 |
| 10 | 20/20 | 0.35 | 0.35 | 0.58 | 0.457 |
| 20 | 20/20 | 0.51 | 0.26 | 0.41 | 0.961 |
| 40 | 20/20 | 0.72 | 0.17 | 0.31 | 1.398 |

On sparse maps the only route is often long and winding, so the straight line
says little about the true remaining cost. A* then behaves much like UCS and,
at degree 2, is even slightly *slower* because the heuristic costs more to
compute than it saves. Greedy's mean cost ratio stayed between 1.58 and 2.52
with no steady trend across these densities.

### 5.2 Road-cost range (`factor_cost_range.png`)

The same seed gives the same nodes and roads in every row; only costs change.

| Multipliers | Tightness | UCS expanded | A* expanded | A*/UCS | Greedy mean cost ratio |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1–1 | 0.53 | 137 | 22.5 | 0.22 | 1.48 |
| 1–1.5 | 0.43 | 127.5 | 39.5 | 0.30 | 1.50 |
| 1–3 | 0.28 | 114.5 | 47 | 0.44 | 1.61 |
| 1–6 | 0.17 | 115 | 62 | 0.57 | 1.82 |
| 1–10 | 0.12 | 97.5 | 66 | 0.67 | 2.00 |
| 3–3 | 0.18 | 137 | 85.5 | 0.62 | 1.48 |

Compare the first and last rows. Multiplying every cost by 3 leaves the problem
unchanged for UCS (137 expansions in both) and for Greedy, whose priority never
looks at cost (21 in both). Only A* changes, from 22.5 to 85.5 expansions,
because h is still measured in distance and now covers only a third as much of
the true cost. This isolates heuristic quality as the cause.

Wider ranges also make Greedy's routes worse: the more road costs differ, the
more it loses by not looking at them.

### 5.3 Start-to-goal distance (`factor_distance.png`)

| Bucket (straight-line) | Tightness | UCS expanded | A* expanded | A*/UCS | Greedy mean cost ratio |
| --- | ---: | ---: | ---: | ---: | ---: |
| near (under 25) | 0.07 | 102.5 | 46 | 0.52 | 1.75 |
| mid (40–60) | 0.19 | 141.5 | 70.5 | 0.48 | 1.76 |
| far (75 or more) | 0.35 | 158.5 | 72 | 0.49 | 1.86 |

Distance raises the amount of work but barely changes the comparison. In these
random graphs a road can join any two points, so two nearby nodes often need a
long detour (hence the very low tightness for near pairs) and being close on the
map does not mean being close in the graph.

### 5.4 Heuristic tightness (`heuristic_tightness.png`, `tightness_bins.csv`)

Tightness = h(start) / optimal cost, pooled over the successful random-map
instances. 1.0 would be a perfect estimate at the start.

| Tightness | Instances | Median A*/UCS expansions | Median A*/UCS time |
| --- | ---: | ---: | ---: |
| 0.0–0.2 | 216 | 0.60 | 0.87 |
| 0.2–0.3 | 90 | 0.48 | 0.74 |
| 0.3–0.4 | 61 | 0.39 | 0.62 |
| 0.4–0.5 | 62 | 0.39 | 0.64 |
| 0.5–0.6 | 45 | 0.33 | 0.51 |
| 0.6–0.7 | 28 | 0.18 | 0.34 |
| 0.7–0.8 | 20 | 0.20 | 0.34 |
| 0.8–0.9 | 3 | 0.08 | 0.16 |
| 0.9–1.0 | 6 | 0.14 | 0.25 |

The trend is clear but noisy (the top two bins hold very few instances).
Tightness is measured only at the start, while A*'s savings depend on h at every
node it considers, so it is a useful indicator, not a formula.

## 6. Traffic scenario (`traffic_comparison.png`, `traffic_routes.csv`)

A 16 × 16 grid (256 nodes). Roads in the central 6 × 6 block cost 4–6 times
their length; all others 1–1.2 times.

| Pair | Optimal cost | Greedy cost | Greedy / optimal | Congested roads Greedy used | UCS expanded | A* expanded |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| west to east | 151.9 | 243.1 | 1.60 | 5 | 248 | 126 |
| south to north | 151.1 | 240.2 | 1.59 | 5 | 248 | 125 |
| diagonal up | 210.9 | 482.4 | 2.29 | 10 | 255 | 244 |
| diagonal down | 212.4 | 473.4 | 2.23 | 10 | 255 | 241 |
| off centre | 129.6 | 227.5 | 1.76 | 5 | 233 | 126 |
| bottom edge (avoids block) | 109.2 | 109.2 | 1.00 | 0 | 125 | 20 |
| below block (avoids block) | 92.3 | 92.3 | 1.00 | 0 | 126 | 13 |

* Greedy drove through the congestion on all five pairs whose straight line
  crosses it, paying 59% to 129% more than the optimum. The optimal routes used
  no congested road at all.
* When the straight line avoids the block, the estimate is tight (0.92–0.94),
  Greedy is optimal and A* expands only 13–20 nodes against UCS's 125–126.
* On the diagonals A* saves very little (244 of 255) although tightness at the
  start is 0.67. A grid forces staircase routes that are longer than the
  diagonal, and the detour round the block adds more, so almost every node still
  has g + h below C*.

## 7. When to use which

* **UCS:** when no useful estimate exists or the map is tiny. It is simple and
  optimal, and does the most work.
* **A\*:** when an optimal route matters and the estimate is informative. It
  never expanded more nodes than UCS here, but its time advantage disappears on
  very sparse or tiny maps and shrinks when costs are far above straight-line
  distance.
* **Greedy:** when a quick, any-reasonable route is acceptable. It was usually
  the fastest, but gave no bound on route cost and was badly misled by
  congestion.

No algorithm wins on every measure.

## 8. Limitations and failure cases

**Failure cases seen in the data**

* Greedy suboptimality, up to 8.66 times the optimal cost, and systematically
  through the congested block.
* Disconnected maps: 29 of 567 instances had no route (mostly the 25-node
  fixed-probability maps and the sparsest density levels). All four searches
  then expand everything reachable from the start, so the heuristic gives no
  saving and only adds time (degree 2, failed searches: 0.118 ms for A* against
  0.096 ms for UCS).
* A* slower than UCS despite expanding fewer nodes: degree 2 (time ratio 1.09)
  and the smallest fixed-probability maps (1.25 at 25 nodes, 1.12 at 50).

**Limits of the study**

* Random graphs are not road networks. Roads join any pair of points regardless
  of distance, with no hierarchy of highways and side streets. The grid is the
  only road-like structure tested.
* Costs are static and the same in both directions. There are no one-way
  streets, time-of-day traffic or replanning.
* The heuristic relies on cost ≥ straight-line distance. If costs could be lower
  (for example travel time on fast roads) it would need rescaling by the best
  possible rate, or A* would lose its optimality guarantee.
* Timing noise: searches on small maps take tens of microseconds, comparable to
  operating-system jitter. The spread across seeds is also large because
  endpoints differ in difficulty.
* One machine, one Python version. Absolute milliseconds are not portable, and
  they shift noticeably between runs on the same machine. Costs and expansion
  counts are exactly reproducible.
* Python overhead (and sorting neighbours on every expansion for repeatable tie
  breaking) affects the time ratios; another language could give different
  ones.
* 20 seeds per setting. Small differences between neighbouring settings should
  not be over-read.
* Frontier size and memory use were not measured.
* Greedy breaks ties by node ID while UCS and A* use insertion order. With
  random real-valued coordinates exact ties are very rare.
