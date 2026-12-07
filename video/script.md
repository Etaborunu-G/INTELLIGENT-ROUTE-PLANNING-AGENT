# Video script

**Assumed length limit: 10 minutes** (the brief did not give one). This script
runs about 9 minutes 40 seconds, with each speaker near 2 minutes 25 seconds.

If the limit is shorter, cut in this order: slide 9's second paragraph, demo
step 2, then slide 5. For an 8-minute limit, cut all three.

Say the numbers as written. They come from the files in `results/`. Search
*times* shown live will differ from run to run; costs and node counts will not.

---

## Leela (0:00 – 1:40)

**Slide 1 (0:00)**

Hello. We are Group 2. Our project is an intelligent route-planning agent. We
compare three search algorithms on road networks.

**Slide 2 (0:15)**

First, the problem. A state is the intersection where the agent is now. An
action is driving along one road to a neighbour. Each road has a cost. The goal
test is simple: are we at the goal node? We want the route with the lowest total
cost.

**Slide 3 (0:55)**

We make the maps ourselves. We choose the number of intersections, the road
density, a seed and a range of cost multipliers. The seed matters. The same
seed always gives the same map, so every algorithm gets exactly the same
problem.

A road's cost is its straight length times a multiplier of at least one. Our
heuristic is the straight-line distance to the goal. No road is cheaper than its
length, and no path is shorter than a straight line. So the estimate never
overestimates. That is called admissible, and it is why A star stays optimal.

## Gaetano (1:40 – 4:05)

**Slide 4 (1:40)**

All three algorithms keep a priority queue called the frontier. The only
difference is the priority.

Uniform Cost Search uses g, the cost so far. It spreads out evenly and always
finds the cheapest route.

Greedy Best-First uses only h, the estimate to the goal. It rushes towards the
goal and ignores what it has already paid.

A star uses f equals g plus h. It balances cost paid with cost still expected.

We wrote all three ourselves, using only a basic heap.

**Slide 5 (2:25)**

We check correctness before every experiment. UCS and A star must match a
separate Bellman-Ford solver on 500 small maps. Routes must use real roads and
the costs must add up. If one check fails, no results are saved.

**Demo steps 1 and 2 (2:55)** — follow the runbook.

## Inshal (4:05 – 6:25)

**Demo steps 3, 4 and 5 (4:05)** — follow the runbook.

**Slide 6 (5:35)**

So what is the trade-off with Greedy? It usually does the least work. But it
pays for that in route quality.

At 50 nodes, the middle Greedy route cost 1.35 times the best one. At 250 nodes
it was 1.53. At 1000 nodes it was 2.54. At 1000 nodes it found the best route
only 5 percent of the time.

The traffic grid shows why. Greedy only looks at distance to the goal. It
cannot see that a road is expensive until it has already chosen it. On all five
trips whose straight line crosses the traffic, Greedy drove right into it. It
paid between 59 and 129 percent extra.

## Hunayn (6:25 – 8:55)

**Slide 7 (6:25)**

We ran three experiments. One grows the map from 25 to 1000 nodes, keeping about
six roads per node. One changes a single factor at a time: density, cost range
or distance. One is the traffic grid. We used 20 seeds per setting and timed
each search ten times.

**Slide 8 (6:55)**

A star and UCS always return the same cost. The difference is effort. At 1000
nodes, UCS expanded a median of 488 nodes. A star expanded 205. Across 567
problems, A star never expanded more than UCS.

Time improves less than node count. At 1000 nodes it was about 1.2 milliseconds
for UCS and 0.8 for A star. Computing the heuristic has its own cost.

**Slide 9 (7:40)**

The benefit depends on how good the estimate is. Look at this test. We
multiplied every road cost by three. Same map, same roads. UCS expanded 137
nodes both times. But A star went from about 23 to about 86. The straight line
now explains only a third as much of the true cost.

Density matters too. At two roads per node, A star expanded 82 percent as much
as UCS, and was even a little slower. At forty roads per node it needed only 17
percent.

**Slide 10 (8:25)**

So no algorithm wins everything. A star gives the best route with less search,
when the estimate is informative. Greedy is quick but unreliable on cost. UCS
needs no heuristic, but does the most work.

## Leela (8:55 – 9:40)

**Slide 11 (8:55)**

Our work has limits. Our random maps are not real road networks. Costs never
change and every road goes both ways. Greedy's worst route cost more than eight
times the best one. Some sparse maps had no route at all, and then every
algorithm had to search everything it could reach. Timings come from one
computer running Python.

**Slide 12 (9:30)**

That is our route-planning agent. Thank you for watching.
