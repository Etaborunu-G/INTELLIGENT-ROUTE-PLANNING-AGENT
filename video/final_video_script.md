# Final video: script and demo runbook

This replaces `script.md`, `demo_runbook.md` and `slide_outline.md`, which were
written for an assumed 10-minute video with the demo in the middle. The real
requirement is one video of 10 to 15 minutes in two separate parts:

| Part | Required | This plan |
| --- | --- | --- |
| 1. Final presentation | 7 to 10 min | about 8:35 (slides 1 to 15) |
| 2. Project demonstration | 3 to 5 min | about 4:10 (slide 16, then the app) |
| Total | 10 to 15 min | about 12:45 |

Slides: "Route-Planning Agent Final Presentation" (16 slides). Each slide's
speaker notes hold the same words as below.

Every number comes from the files in `results/`. Search times shown live will
differ from run to run. Costs and node counts will not.

## Who speaks when

| Speaker | Slides | Demo | Approx. time |
| --- | --- | --- | --- |
| Leela | 1 to 3, 14, 15 | none | 2:30 |
| Gaetano | 4 to 6, 16 | steps 0 to 2 | 4:05 |
| Hunayn | 7 to 11 | none | 2:50 |
| Inshal | 12, 13 | steps 3 to 5 | 3:35 |

To even this out, Leela can narrate demo step 5 or Hunayn can narrate step 0.

---

# Part 1: presentation

Times assume about 150 words a minute. Slower speakers will still finish inside 10 minutes.

## Leela

**Slide 1, title (0:00)**

Hello. We are Group 2. Our project is an intelligent route-planning agent. We built three search algorithms, tested them on hundreds of route problems, and will show you the results and then the system running.

**Slide 2, problem, scope and objectives (0:14)**

The problem is route planning. An agent must get from one intersection to another, and every road has a cost. We want the route with the lowest total cost.

Our scope is simulated maps: random road networks from 25 to 1000 intersections, plus one city grid with traffic.

We had three objectives. Implement Uniform Cost Search, Greedy Best-First and A star ourselves. Compare them on identical problems. And explain why they behave differently.

**Slide 3, formulation (0:43)**

Here is the formulation. A state is the intersection the agent is at. The initial state is the start node. An action is driving along one road to a neighbour, and the result is certain. The step cost is the road's length times a multiplier of at least one, which stands for things like slow traffic. The goal test checks if we are at the goal node. The path cost is the sum of the step costs, and we minimise it.

The environment is fully observable, deterministic and static, so the agent can plan the whole route before it moves.

## Gaetano

**Slide 4, three algorithms (1:23)**

All three algorithms keep a priority queue called the frontier, and always expand the node with the lowest priority. Only the priority differs.

Uniform Cost Search uses g, the cost paid so far. It spreads out evenly and always finds the cheapest route.

Greedy uses only h, the estimated cost left. It rushes toward the goal and ignores what it has paid, so there is no cost guarantee.

A star uses f equals g plus h: cost paid plus cost expected.

We wrote all three ourselves with a basic heap. No search library is used.

**Slide 5, the heuristic (2:01)**

Our heuristic is the straight-line distance from a node to the goal. Why is it appropriate? Every road costs at least its own length, and no chain of roads is shorter than a straight line. So the estimate never overestimates. That is called admissible, and it keeps A star optimal. It is also consistent, so A star never reopens a node.

We also test A star with a zero heuristic. That makes it behave like UCS, so we can measure exactly what the heuristic adds.

**Slide 6, system design (2:35)**

The system has three layers. The map generator builds a graph from a seed. The three search modules take that same graph and return the same result: path, cost, nodes expanded, time and success. On top, the app draws maps and routes, and the experiments script runs the comparisons.

Some design decisions matter. We test for the goal when a node leaves the frontier, which keeps UCS and A star optimal. Outdated queue entries are skipped when a cheaper path appears. And 20 automated checks run before every experiment. One compares our results with a separate Bellman-Ford solver on 500 small maps. If a check fails, nothing is saved.

## Hunayn

**Slide 7, experimental design (3:19)**

We ran three controlled experiments. Experiment A grows the map from 25 to 1000 nodes, keeping about six roads per node so only size changes. Experiment B stays at 250 nodes and changes one factor at a time: road density, cost range, or start-to-goal distance. Experiment C is the traffic grid.

Every problem is solved by four configurations on the exact same map, start and goal. With 20 seeds per setting we have 567 problems, each search timed ten times. We measure route cost, nodes expanded, search time and success.

**Slide 8, A star against UCS (3:55)**

First, map size. A star and UCS always return the same route cost. The difference is effort. At 1000 nodes, UCS expanded a median of 488 nodes and A star expanded 205, about half. A star never expanded more than UCS on any of the 567 problems.

Why? UCS only knows the cost so far, so it grows evenly in every direction. A star's estimate pushes back nodes that lead away from the goal.

And the dashed line, A star with a zero heuristic, sits exactly on UCS. So the saving comes from the heuristic alone.

**Slide 9, runtime (4:33)**

Now search time. At 1000 nodes the median was about 1.2 milliseconds for UCS, 0.8 for A star and 0.6 for Greedy.

A star did 49 percent of the expansions but took 74 percent of the time. Time improves less than node count, because A star computes a distance for every node it adds to the frontier.

**Slide 10, heuristic quality (4:56)**

How much A star saves depends on the quality of the estimate. Here is our cleanest test. On the same maps we multiplied every road cost by three. UCS expanded 137 nodes both times. Greedy expanded 21 both times. Only A star changed, from about 23 to about 86.

The heuristic still measures distance, so it now covers only a third as much of the true cost.

The chart shows this across all random maps: the closer the estimate is to the true cost, the smaller the share of UCS's work that A star needs.

**Slide 11, density and distance (5:34)**

Density matters too. With two roads per node, routes are long and winding, so the straight line says little. A star needed 82 percent of UCS's expansions and was slightly slower, because the heuristic cost more than it saved. With forty roads per node it needed only 17 percent.

Distance did not change the comparison: near, middle and far trips all gave about 50 percent.

And on the sparsest maps only 14 of 20 problems had a route. We keep those failures in the data.

## Inshal

**Slide 12, Greedy (6:08)**

Now Greedy. It usually does the least work: 139 expansions at 1000 nodes, against 488 for UCS. But it pays in route quality.

Its median route cost 1.35 times the best at 50 nodes, 1.53 at 250, and 2.54 at 1000, where it found the best route only 5 percent of the time. Its worst route cost 8.66 times the optimum.

Why? Greedy ranks nodes only by the estimate. It never looks at what a road costs and never revisits a choice, so on bigger maps the extra cost adds up.

It is not always less work either: on 34 problems it expanded more nodes than UCS.

**Slide 13, traffic grid (6:51)**

The traffic grid makes this visible. Roads in the centre cost four to six times their length.

On all five trips whose straight line crosses the centre, Greedy drove into the congestion and paid 59 to 129 percent extra. The optimal routes went around. Cost is simply not part of Greedy's priority.

When the straight line avoids the traffic, Greedy is optimal, and A star expands 13 to 20 nodes against about 125 for UCS.

But on the diagonal trips A star expanded 244 of 255 nodes, almost as many as UCS, because the detour makes the straight line a weak estimate.

## Leela

**Slide 14, limitations and failure cases (7:32)**

Our work has limits. Failure cases first. Greedy's worst route cost over eight times the best. 29 of 567 problems had no route, and then every algorithm searches everything it can reach. And on very sparse or very small maps A star was slower than UCS, despite expanding fewer nodes.

As for the study: random graphs are not real road networks. Costs never change and roads go both ways. The heuristic relies on cost being at least distance. And timings come from one computer running Python, so milliseconds are noisy, while costs and node counts repeat exactly.

**Slide 15, conclusions (8:10)**

To conclude: no algorithm wins on every measure. UCS is optimal but does the most work. A star is optimal with about half the search, and its advantage depends on how informative the heuristic is. Greedy does the least work but gives no guarantee on cost.

So the trade-off is route quality against search effort. Now we will show the system running.

---

# Part 2: demonstration (about 4:10)

**Slide 16 (8:35), Gaetano:** This is the second part: the demonstration. We
will run the automated checks, then use the application on five different
problems. Every map comes from a fixed seed, so the numbers you see match our
saved results.

## Before recording

1. Use `python experiments.py --quick` for step 0. Do not use the full run: it
   replaces the saved results, and new timings would no longer match the slides.
2. Run `python main.py` and maximise the window. Record at a resolution where
   the results table is readable.
3. Type values exactly as written. Costs and node counts must match
   `results/demo_instances.csv`. If one does not, stop and check before
   recording.
4. Practise step 5 once: the start-equals-goal result has not been checked by
   hand yet.

The boxes are named: Node count, Road density, Seed, Min cost multiplier, Max
cost multiplier, Start node, Goal node.

## Step 0: correctness checks (Gaetano, about 25 s)

In a terminal run `python experiments.py --quick`. Show the check summary.

Expected: 20 of 20 checks pass.

Say: "Before any experiment, our script checks itself. It tests known routes,
no-route cases, invalid inputs, route validity, and it compares UCS and A star
with a separate Bellman-Ford solver on 500 small maps. All 20 checks pass. If
one failed, the script would stop and save nothing."

If the run takes more than a few seconds, cut the wait in editing.

## Step 1: one small map, every algorithm (Gaetano, about 60 s)

| Node count | Density | Seed | Min | Max | Start | Goal |
| --- | --- | --- | --- | --- | --- | --- |
| 12 | 0.25 | 26 | 1.0 | 3.0 | 3 | 7 |

Click **Generate Map**. Then run each one in turn with **Run Search**: UCS,
Greedy, A* with the straight-line heuristic, A* with the zero heuristic.

| Configuration | Path | Cost | Expanded |
| --- | --- | --- | --- |
| UCS | 3 > 0 > 6 > 7 | 123.81 | 6 |
| Greedy | 3 > 6 > 7 | 167.21 | 4 |
| A* (straight-line) | 3 > 0 > 6 > 7 | 123.81 | 4 |
| A* (zero) | 3 > 0 > 6 > 7 | 123.81 | 6 |

Say: "Here is a map with twelve intersections. I choose the map settings, the
start, the goal and the algorithm. The numbers on the roads are costs. UCS
highlights the cheapest route, costing 123.81, after expanding six nodes.
Greedy takes the road that looks most direct and pays 167.21. A star finds the
cheapest route again with four expansions. If I switch its heuristic to zero,
it needs six, exactly like UCS. The map, start and goal stay the same while I
switch."

## Step 2: compare all four at once (Gaetano, about 35 s)

| Node count | Density | Seed | Min | Max | Start | Goal |
| --- | --- | --- | --- | --- | --- | --- |
| 40 | 0.1 | 1 | 1.0 | 3.0 | 30 | 28 |

Click **Generate Map**, **Run All / Compare**.

| Configuration | Cost | Expanded |
| --- | --- | --- |
| UCS | 287.77 | 23 |
| Greedy | 390.32 | 7 |
| A* (straight-line) | 287.77 | 14 |
| A* (zero) | 287.77 | 23 |

Say: "One button runs all four on the same problem. UCS and A star agree on the
cost. A star needed 14 expansions instead of 23. Greedy only needed 7, but its
route costs 390 instead of 288."

## Step 3: where they clearly differ (Inshal, about 45 s)

| Node count | Density | Seed | Min | Max | Start | Goal |
| --- | --- | --- | --- | --- | --- | --- |
| 60 | 0.08 | 54 | 1.0 | 3.0 | 58 | 26 |

Click **Generate Map**, **Run All / Compare**, then the **Greedy** row, then
the **A\* (straight-line)** row.

| Configuration | Cost | Expanded |
| --- | --- | --- |
| UCS | 197.16 | 30 |
| Greedy | 363.46 | 13 |
| A* (straight-line) | 197.16 | 8 |
| A* (zero) | 197.16 | 30 |

Say: "We searched seeds for a map that shows the difference well, so this is a
chosen example, not a typical one. Greedy heads for whatever looks closest to
the goal. It never checks what the road costs, so it pays 363 instead of 197.
That is 1.84 times more. A star finds the cheapest route with only 8
expansions, because the estimate keeps it away from nodes that lead the wrong
way. UCS needed 30."

## Step 4: traffic grid (Inshal, about 45 s)

Click **Load 256-node traffic grid**, **Run All / Compare**. Start 112 and goal
127 are filled in. Click the **Greedy** row, then the **A\*** row.

| Configuration | Cost | Expanded |
| --- | --- | --- |
| UCS | 151.86 | 248 |
| Greedy | 243.10 | 15 |
| A* (straight-line) | 151.86 | 126 |
| A* (zero) | 151.86 | 248 |

Say: "This is a city grid with traffic in the middle. The red roads cost four
to six times their length, as the legend shows. Greedy drives straight through
the traffic and pays 243. The optimal route goes around and costs 152. A star
finds it with 126 expansions, about half of what UCS needs. This also shows the
display stays usable on a larger map."

## Step 5: edge cases (Inshal, about 40 s)

Untick **Traffic view**. Then:

| Node count | Density | Seed | Min | Max | Start | Goal |
| --- | --- | --- | --- | --- | --- | --- |
| 20 | 0.08 | 3 | 1.0 | 3.0 | 19 | 12 |

Click **Generate Map**, **Run All / Compare**.

Expected: all four rows say **No route**, each with **14** nodes expanded.

Say: "Here the goal cannot be reached. Every algorithm explores the 14 nodes it
can reach, then reports no route."

Set Goal node to `19` (same as start), **Run Search**. Expected: the route is
just node 19, cost 0, 0 nodes expanded.

Say: "If start and goal are the same, the answer is immediate: cost zero."

Type `abc` in Node count, click **Generate Map**. Expected message: *Invalid map
settings: Node count must be a whole number. The current map was not changed.*

Say: "Bad settings do not crash the program. It explains the problem and keeps
the map. That is our route-planning agent. Thank you for watching."

---

# How this maps to the rubric

| Criterion | Marks | Covered by |
| --- | --- | --- |
| Presentation: problem definition | 1 | Slides 2 and 3 |
| Presentation: algorithms, techniques, system design | 1 | Slides 4 to 6 |
| Presentation: experimental methodology and results | 2 | Slides 7 to 11 |
| Presentation: analysis, discussion, conclusions | 2 | The "why" on slides 8 to 13, then 14 and 15 |
| Demo: implementation and completeness | 2 | Steps 1 and 2: all three algorithms, both heuristic modes, map, start, goal and algorithm selection |
| Demo: functionality and correctness | 2 | Step 0 checks, valid routes and costs in steps 1 to 4, edge cases in step 5 |
| Demo: comparative AI behaviour | 2 | Steps 2 to 4, with the reason said aloud each time |

# Submission checklist

- One file, MP4 with H.264, under 5 GB.
- Total 10 to 15 minutes. Presentation 7 to 10. Demo 3 to 5.
- All four members speak.
- The app is shown actually running, with narration.
- Text on screen is readable at normal playback size. Check the exported file
  before submitting.
