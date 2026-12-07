# Slide outline

Timings match [script.md](script.md). Demo steps are screen recording, not
slides ([demo_runbook.md](demo_runbook.md)). Chart paths are relative to the
project folder. Keep text on slides short; the speaker gives the explanation.

| # | Time | Speaker | Title | Put on the slide |
| --- | --- | --- | --- | --- |
| 1 | 0:00 | Leela | Intelligent Route-Planning Agent | Course, Group 2, four names. |
| 2 | 0:15 | Leela | The search problem | State = intersection. Action = take a road. Cost = length × multiplier (≥ 1). Goal test = at the goal node. Objective = cheapest route. |
| 3 | 0:55 | Leela | Random maps and the heuristic | Settings: nodes, road density, seed, cost multipliers. h(n) = straight-line distance to goal. cost ≥ length ≥ straight line, so h never overestimates. |
| 4 | 1:40 | Gaetano | Three search strategies | UCS: g(n). Greedy: h(n). A*: f(n) = g(n) + h(n). Same graph, same result format. |
| 5 | 2:25 | Gaetano | Is it correct? | 20 automated checks. UCS and A* match an independent Bellman-Ford solver on 500 small maps. A* with h = 0 behaves exactly like UCS. |
| — | 2:55 | Gaetano | Demo steps 1–2 | Screen recording. |
| — | 4:05 | Inshal | Demo steps 3–5 | Screen recording. |
| 6 | 5:35 | Inshal | Greedy: fast but short-sighted | `results/traffic_comparison.png`. Table: nodes 50 / 250 / 1000 → median cost ratio 1.35 / 1.53 / 2.54; share optimal 20% / 30% / 5%. |
| 7 | 6:25 | Hunayn | Experimental design | A: 25 to 1000 nodes, degree 6, 20 seeds, 10 repeats. B: density, cost range, distance, one at a time at 250 nodes. C: traffic grid. Metrics: cost, expansions, time, success. |
| 8 | 6:55 | Hunayn | A* against UCS as maps grow | `results/expansions_vs_nodes.png` and `results/runtime_vs_nodes.png` side by side. |
| 9 | 7:40 | Hunayn | Heuristic quality decides the benefit | `results/factor_cost_range.png` (top-left panel is enough) and `results/heuristic_tightness.png`. |
| 10 | 8:25 | Hunayn | Conclusions | A*: optimal, about half the expansions of UCS at degree 6. Greedy: least work, no cost guarantee. UCS: optimal, most work. No single winner. |
| 11 | 8:55 | Leela | Limitations and failure cases | Random graphs are not real roads. Static two-way costs. Greedy up to 8.66× optimal. 29 of 567 instances had no route. A* slower than UCS on very sparse maps. One machine, Python timing noise. |
| 12 | 9:30 | Leela | Thank you | Repository name and the two commands: `python main.py`, `python experiments.py`. |

Backup slides, if questions come up or there is spare time:
`results/factor_density.png`, `results/factor_distance.png`,
`results/runtime_vs_nodes_fixed_probability.png`.
