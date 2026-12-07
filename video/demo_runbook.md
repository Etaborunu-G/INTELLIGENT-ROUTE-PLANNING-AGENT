# Demo screen-recording runbook

Total about 2 minutes 40 seconds. Gaetano records steps 1–2, Inshal steps 3–5.

**Before recording**

1. To confirm that all 20 checks pass on the recording computer, run
   `python experiments.py --quick` off camera. Do not use the full run for this:
   it replaces the saved results, and the new timings would no longer match the
   analysis.
2. Run `python main.py` and maximise the window.
3. Type values exactly as written. Expected costs and node counts come from
   `results/demo_instances.csv` and must match. Times will differ.

The boxes are named: Node count, Road density, Seed, Min cost multiplier, Max
cost multiplier, Start node, Goal node.

---

## Step 1: a simple map (Gaetano, about 35 s)

| Node count | Density | Seed | Min | Max | Start | Goal |
| --- | --- | --- | --- | --- | --- | --- |
| 12 | 0.25 | 26 | 1.0 | 3.0 | 3 | 7 |

Click: **Generate Map**, select **UCS**, **Run Search**.

Expected: path `3 > 0 > 6 > 7`, cost **123.81**, **6** nodes expanded.

Say: "Here is a small map with twelve intersections. The numbers on the roads
are their costs. Green is the start and purple is the goal. UCS highlights the
cheapest route, three roads, costing 123.81. It expanded six nodes."

## Step 2: compare all four (Gaetano, about 35 s)

| Node count | Density | Seed | Min | Max | Start | Goal |
| --- | --- | --- | --- | --- | --- | --- |
| 40 | 0.1 | 1 | 1.0 | 3.0 | 30 | 28 |

Click: **Generate Map**, **Run All / Compare**.

| Configuration | Cost | Expanded |
| --- | --- | --- |
| UCS | 287.77 | 23 |
| Greedy | 390.32 | 7 |
| A* (straight-line) | 287.77 | 14 |
| A* (zero) | 287.77 | 23 |

Say: "One button runs all four on the same map. UCS and A star agree on the
cost. A star needed 14 expansions instead of 23. With a zero heuristic it is
back to 23, exactly like UCS. Greedy only needed 7, but its route costs more."

## Step 3: where they clearly differ (Inshal, about 40 s)

| Node count | Density | Seed | Min | Max | Start | Goal |
| --- | --- | --- | --- | --- | --- | --- |
| 60 | 0.08 | 54 | 1.0 | 3.0 | 58 | 26 |

Click: **Generate Map**, **Run All / Compare**, then click the **Greedy** row,
then the **A\* (straight-line)** row.

| Configuration | Cost | Expanded |
| --- | --- | --- |
| UCS | 197.16 | 30 |
| Greedy | 363.46 | 13 |
| A* (straight-line) | 197.16 | 8 |
| A* (zero) | 197.16 | 30 |

Say: "We searched seeds for a map that shows the difference well, so this is a
chosen example, not a typical one. The pink dotted line is Greedy. It heads for
whatever looks closest to the goal, and pays 363 instead of 197. That is 1.84
times more. A star finds the cheapest route with only 8 expansions. UCS needed
30."

## Step 4: traffic grid (Inshal, about 35 s)

Click: **Load 256-node traffic grid**, **Run All / Compare**. Start 112 and goal
127 are filled in for you.

| Configuration | Cost | Expanded |
| --- | --- | --- |
| UCS | 151.86 | 248 |
| Greedy | 243.10 | 15 |
| A* (straight-line) | 151.86 | 126 |
| A* (zero) | 151.86 | 248 |

Say: "This is a city grid with traffic in the middle. The red roads cost four to
six times their length, as the legend shows. Greedy drives straight through. The
optimal route goes around. A star finds it with about half the work of UCS."

## Step 5: no route and bad input (Inshal, about 30 s)

First untick **Traffic view**. Then:

| Node count | Density | Seed | Min | Max | Start | Goal |
| --- | --- | --- | --- | --- | --- | --- |
| 20 | 0.08 | 3 | 1.0 | 3.0 | 19 | 12 |

Click: **Generate Map**, **Run All / Compare**.

Expected: all four rows say **No route**, each with **14** nodes expanded.

Say: "Here the goal cannot be reached. Every algorithm explores the 14 nodes it
can, then reports no route."

Now type `abc` in Node count, click **Generate Map**.
Expected message: *Invalid map settings: Node count must be a whole number. The
current map was not changed.*

Then set Node count back to `20`, Density `1.5`, click **Generate Map**.
Expected message: *Invalid map settings: edge_probability must be between 0 and
1. The current map was not changed.*

Say: "Bad settings do not crash the program. It explains the problem and keeps
the map."
