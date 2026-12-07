# Manual checks for the application

Start the app with `python main.py` and tick the box when you have seen the
behaviour yourself.

**Auto** column: **yes** means the "window smoke test" in `experiments.py`
already drives this in a hidden window and checks what the widgets contain.
That does not judge how it *looks* or feels, so please still tick by hand.
**partly** means only some of the item can be checked that way.

| Done | Check | How | Auto |
| --- | --- | --- | --- |
| [ ] | Generation controls | Change node count, density, seed and multipliers, press **Generate Map**. The map and the status line change. | yes |
| [ ] | Same seed, same map | Generate twice with identical settings: identical picture. | partly |
| [ ] | Endpoint selection | Type start and goal IDs, run. START (green circle) and GOAL (purple square) are on those nodes. | partly |
| [ ] | Invalid endpoint | Goal `999`, run: a red message gives the valid ID range, no route stays on screen. | yes |
| [ ] | UCS | Select UCS, **Run Search**: route highlighted, panel shows path, cost units, expansions, ms, success. | yes |
| [ ] | Greedy | Same with Greedy. | yes |
| [ ] | A* straight-line | Select A*; the heuristic buttons become active. Run with straight-line. | yes |
| [ ] | A* zero | Same with zero: cost and expansions equal UCS. | partly |
| [ ] | Run All / Compare | Four table rows; clicking a row shows that route and its path. | yes |
| [ ] | Correct highlighting | The thick line follows existing roads from START to GOAL in the order listed under Path. | partly |
| [ ] | Map preserved | Switch algorithms and A* modes: map, start and goal do not change. | yes |
| [ ] | Repeated runs | Run the same search several times: one route on screen, same cost (time varies). | yes |
| [ ] | Cost labels | Toggle **Show road costs** and **Show node IDs** on and off. | yes |
| [ ] | Invalid settings | Node count `abc`, density `1.5`, min multiplier `0.5`: clear message, window stays open, old map kept. | yes |
| [ ] | Start equals goal | Same ID twice: cost 0.00, 0 expansions, success. | yes |
| [ ] | No route | 20 nodes, density 0.08, seed 3, start 19, goal 12: "No route found". | partly |
| [ ] | New map clears results | After a search, press **Generate Map**: route, panel and table are empty. | yes |
| [ ] | 250 nodes | 250 nodes, density 0.024: labels start hidden, map readable, searches respond at once. | partly |
| [ ] | 500 nodes | 500 nodes, density 0.012: window stays responsive, route stands out. | partly |
| [ ] | Traffic view | **Load 256-node traffic grid**: red congested block, legend shown; Compare shows Greedy crossing it and UCS going round. | partly |
| [ ] | Traffic view off | Untick **Traffic view**: roads turn grey, legend disappears. | yes |
| [ ] | Window resize | Resize and maximise: the map rescales and the route is still drawn. | no |
| [ ] | Recording screen | On the computer used for the video, at its display scaling, nothing is cut off. | no |
