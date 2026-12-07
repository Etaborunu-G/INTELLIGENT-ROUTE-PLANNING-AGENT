"""Tkinter interface for the route-planning agent. Run with: python main.py"""
import tkinter as tk
from tkinter import ttk

import app_logic
from traffic_map import TRAFFIC_PAIRS, build_traffic_grid

ROUTE_COLOUR = "#257de0"
SECOND_ROUTE_COLOUR = "#c2185b"
START_COLOUR = "#008a17"
GOAL_COLOUR = "#6a4ce2"


class RoutePlannerApp:
    """The window. Roads and nodes are drawn once per map; searches only
    redraw the route and the start/goal markers."""

    def __init__(self, root):
        self.root = root
        self.graph = None
        self.points = {}
        self.results = {}          # results of the last Run / Run All
        self.endpoints = None      # (start, goal) those results belong to
        self.shown_routes = []     # [(path, colour, dash)]
        self._resize_job = None
        self._drawn_size = None

        self.nodes_var = tk.StringVar(value="50")
        self.probability_var = tk.StringVar(value="0.1")
        self.seed_var = tk.StringVar(value="42")
        self.min_var = tk.StringVar(value="1.0")
        self.max_var = tk.StringVar(value="3.0")
        self.start_var = tk.StringVar(value="0")
        self.goal_var = tk.StringVar(value="1")
        self.algorithm_var = tk.StringVar(value="ucs")
        self.heuristic_var = tk.StringVar(value="straight_line")
        self.show_ids_var = tk.BooleanVar(value=True)
        self.show_costs_var = tk.BooleanVar(value=False)
        self.traffic_var = tk.BooleanVar(value=False)

        root.title("Route-Planning Agent")
        root.geometry("1200x800")
        root.minsize(900, 640)
        # Show unexpected errors in the window instead of only on the console.
        root.report_callback_exception = (
            lambda kind, value, trace: self.set_status(
                f"Unexpected error: {kind.__name__}: {value}", error=True))
        self._build_widgets()
        self.generate()

    # ----- layout ---------------------------------------------------------

    def _build_widgets(self):
        side = ttk.Frame(self.root, padding=8)
        side.pack(side="left", fill="y")

        map_box = ttk.LabelFrame(side, text="Map", padding=6)
        map_box.pack(fill="x")
        for row, (label, variable) in enumerate([
                ("Node count", self.nodes_var),
                ("Road density (0 to 1)", self.probability_var),
                ("Seed", self.seed_var),
                ("Min cost multiplier", self.min_var),
                ("Max cost multiplier", self.max_var)]):
            ttk.Label(map_box, text=label).grid(row=row, column=0, sticky="w")
            ttk.Entry(map_box, textvariable=variable, width=12).grid(
                row=row, column=1, sticky="e", pady=1)
        ttk.Button(map_box, text="Generate Map", command=self.generate).grid(
            row=5, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        ttk.Button(map_box, text="Load 256-node traffic grid",
                   command=self.load_traffic_grid).grid(
            row=6, column=0, columnspan=2, sticky="ew")
        map_box.columnconfigure(0, weight=1)

        search_box = ttk.LabelFrame(side, text="Search", padding=6)
        search_box.pack(fill="x", pady=6)
        for row, (label, variable) in enumerate(
                [("Start node", self.start_var), ("Goal node", self.goal_var)]):
            ttk.Label(search_box, text=label).grid(row=row, column=0, sticky="w")
            ttk.Entry(search_box, textvariable=variable, width=12).grid(
                row=row, column=1, sticky="e", pady=1)
        radios = ttk.Frame(search_box)
        radios.grid(row=2, column=0, columnspan=2, sticky="w")
        for text, value in [("UCS", "ucs"), ("Greedy", "greedy"), ("A*", "astar")]:
            ttk.Radiobutton(radios, text=text, value=value,
                            variable=self.algorithm_var,
                            command=self._update_heuristic_state).pack(side="left")
        heuristic = ttk.Frame(search_box)
        heuristic.grid(row=3, column=0, columnspan=2, sticky="w")
        ttk.Label(heuristic, text="A* heuristic:").pack(side="left")
        self.heuristic_buttons = []
        for text, value in [("straight-line", "straight_line"), ("zero", "zero")]:
            button = ttk.Radiobutton(heuristic, text=text, value=value,
                                     variable=self.heuristic_var)
            button.pack(side="left")
            self.heuristic_buttons.append(button)
        ttk.Button(search_box, text="Run Search", command=self.run_search).grid(
            row=4, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        ttk.Button(search_box, text="Run All / Compare",
                   command=self.run_compare).grid(
            row=5, column=0, columnspan=2, sticky="ew")
        search_box.columnconfigure(0, weight=1)
        self._update_heuristic_state()

        view_box = ttk.LabelFrame(side, text="Display", padding=6)
        view_box.pack(fill="x")
        for text, variable, command in [
                ("Show node IDs", self.show_ids_var, self.update_labels),
                ("Show road costs", self.show_costs_var, self.update_labels),
                ("Traffic view (cost / distance)", self.traffic_var,
                 self.update_traffic_view)]:
            ttk.Checkbutton(view_box, text=text, variable=variable,
                            command=command).pack(anchor="w")
        self.legend = tk.Canvas(view_box, width=230, height=76,
                                highlightthickness=0)
        self.legend.pack(anchor="w")

        main_area = ttk.Frame(self.root, padding=(0, 8, 8, 8))
        main_area.pack(side="left", fill="both", expand=True)

        self.status = tk.Label(main_area, anchor="w", justify="left")
        self.status.pack(side="top", fill="x")

        bottom = ttk.Frame(main_area)
        bottom.pack(side="bottom", fill="x")
        self.result_text = tk.Text(bottom, height=9, width=48, wrap="word",
                                   state="disabled", font=("TkDefaultFont", 10))
        self.result_text.pack(side="left", fill="both", expand=True)
        columns = ("config", "success", "cost", "expanded", "time")
        self.table = ttk.Treeview(bottom, columns=columns, show="headings",
                                  height=4, selectmode="browse")
        for column, heading, width in [
                ("config", "Configuration", 125), ("success", "Success", 60),
                ("cost", "Cost (units)", 90), ("expanded", "Expanded", 84),
                ("time", "Time (ms)", 80)]:
            self.table.heading(column, text=heading)
            self.table.column(column, width=width, anchor="center")
        self.table.pack(side="left", fill="y", padx=(6, 0))
        self.table.bind("<<TreeviewSelect>>", self._show_selected_row)

        self.canvas = tk.Canvas(main_area, background="white",
                                highlightthickness=1,
                                highlightbackground="#cccccc")
        self.canvas.pack(side="top", fill="both", expand=True)
        self.canvas.bind("<Configure>", self._schedule_resize)

    def _update_heuristic_state(self):
        state = "!disabled" if self.algorithm_var.get() == "astar" else "disabled"
        for button in self.heuristic_buttons:
            button.state([state])

    # ----- actions --------------------------------------------------------

    def set_status(self, message, error=False):
        """Show a one-line message above the map."""
        self.status.configure(text=message,
                              foreground="#b3001b" if error else "#222222")

    def generate(self):
        """Generate a random map from the text fields."""
        try:
            graph = app_logic.build_map(
                self.nodes_var.get(), self.probability_var.get(),
                self.seed_var.get(), self.min_var.get(), self.max_var.get())
        except ValueError as error:
            self.set_status(f"Invalid map settings: {error} "
                            "The current map was not changed.", error=True)
            return
        self._set_graph(graph, "Random map")

    def load_traffic_grid(self):
        """Load the fixed 16 x 16 grid with a congested centre."""
        self.traffic_var.set(True)
        _, start, goal, _ = TRAFFIC_PAIRS[0]
        self.start_var.set(str(start))
        self.goal_var.set(str(goal))
        self._set_graph(build_traffic_grid(), "Traffic grid")

    def _set_graph(self, graph, name):
        self.graph = graph
        self.clear_results()
        show_ids, show_costs = app_logic.labels_visible_by_default(graph)
        self.show_ids_var.set(show_ids)
        self.show_costs_var.set(show_costs)
        self.draw_map()
        roads = sum(1 for _ in app_logic.undirected_roads(graph))
        self.set_status(f"{name}: {len(graph['positions'])} nodes, "
                        f"{roads} two-way roads.")

    def _read_endpoints(self):
        try:
            start = app_logic.parse_endpoint(self.start_var.get(), self.graph,
                                             "Start")
            goal = app_logic.parse_endpoint(self.goal_var.get(), self.graph,
                                            "Goal")
        except ValueError as error:
            self.clear_results()
            self.set_status(str(error), error=True)
            return None
        return start, goal

    def _selected_key(self):
        choice = self.algorithm_var.get()
        if choice != "astar":
            return choice
        return "astar_sl" if self.heuristic_var.get() == "straight_line" else "astar_zero"

    def run_search(self):
        """Run the selected algorithm and highlight its route."""
        endpoints = self._read_endpoints()
        if endpoints is None:
            return
        self.clear_results()
        start, goal = self.endpoints = endpoints
        key = self._selected_key()
        result = app_logic.run_configuration(self.graph, start, goal, key)
        self.results = {key: result}
        label = app_logic.CONFIGURATION_BY_KEY[key][1]
        self._write_text(app_logic.format_result(label, start, goal, result))
        self.shown_routes = [(result["path"], ROUTE_COLOUR, ())]
        self.draw_routes()
        self.set_status(f"{label}: route highlighted." if result["success"]
                        else f"{label}: No route found.",
                        error=not result["success"])

    def run_compare(self):
        """Run all four configurations on the same map and endpoints."""
        endpoints = self._read_endpoints()
        if endpoints is None:
            return
        self.clear_results()
        start, goal = self.endpoints = endpoints
        self.results = app_logic.run_all(self.graph, start, goal)
        for key, *values in app_logic.comparison_rows(self.results):
            self.table.insert("", "end", iid=key, values=values)

        best, greedy_result = self.results["ucs"], self.results["greedy"]
        # Greedy is drawn on top, dotted, so shared roads show both colours.
        self.shown_routes = [(best["path"], ROUTE_COLOUR, ()),
                             (greedy_result["path"], SECOND_ROUTE_COLOUR, (6, 4))]
        self.draw_routes()
        if best["success"]:
            self._write_text(
                f"Compare: node {start} to node {goal}\n"
                "Map: solid blue = UCS (optimal), dotted pink = Greedy.\n"
                "Click a table row to see that route and its full path.\n"
                f"Greedy cost / optimal cost: "
                f"{greedy_result['cost'] / best['cost'] if best['cost'] else 1:.3f}")
            self.set_status("All four configurations finished.")
        else:
            self._write_text(f"Compare: node {start} to node {goal}\nNo route found")
            self.set_status("No route found.", error=True)

    def _show_selected_row(self, _event):
        selection = self.table.selection()
        if not selection:
            return
        key = selection[0]
        result = self.results[key]
        label = app_logic.CONFIGURATION_BY_KEY[key][1]
        self._write_text(app_logic.format_result(label, *self.endpoints, result))
        colour = SECOND_ROUTE_COLOUR if key == "greedy" else ROUTE_COLOUR
        self.shown_routes = [(result["path"], colour, ())]
        self.draw_routes()

    def clear_results(self):
        """Remove the route highlight, the result text and the table."""
        self.results = {}
        self.endpoints = None
        self.shown_routes = []
        self.table.delete(*self.table.get_children())
        self._write_text("")
        self.canvas.delete("route", "marker")

    def _write_text(self, text):
        self.result_text.configure(state="normal")
        self.result_text.delete("1.0", "end")
        self.result_text.insert("1.0", text)
        self.result_text.configure(state="disabled")

    # ----- drawing --------------------------------------------------------

    def _canvas_size(self):
        self.canvas.update_idletasks()
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        # Before the window is mapped Tk reports 1 x 1.
        return (width, height) if width > 1 and height > 1 else (800, 560)

    def _schedule_resize(self, event):
        if self._resize_job:
            self.root.after_cancel(self._resize_job)
            self._resize_job = None
        if self.graph and (event.width, event.height) != self._drawn_size:
            self._resize_job = self.root.after(150, self.draw_map)

    def draw_map(self):
        """Redraw everything. Only needed for a new map or a window resize."""
        self._resize_job = None
        self.canvas.delete("all")
        self._drawn_size = self._canvas_size()
        self.points = app_logic.screen_positions(self.graph, *self._drawn_size)
        for a, b, cost in app_logic.undirected_roads(self.graph):
            band = app_logic.traffic_band(self.graph, a, b, cost)
            self.canvas.create_line(*self.points[a], *self.points[b],
                                    tags=("road", f"band{band}"))
        radius = 4 if len(self.points) <= 100 else 2
        for x, y in self.points.values():
            self.canvas.create_oval(x - radius, y - radius, x + radius,
                                    y + radius, fill="#444444", outline="",
                                    tags="node")
        self.update_traffic_view()
        self.update_labels()
        self.draw_routes()

    def update_traffic_view(self):
        """Recolour roads in place and show or hide the legend."""
        self.legend.delete("all")
        if self.traffic_var.get():
            for index, (_, text, colour, width) in enumerate(
                    app_logic.TRAFFIC_BANDS):
                self.canvas.itemconfigure(f"band{index}", fill=colour, width=width)
                y = 10 + index * 18
                self.legend.create_line(4, y, 34, y, fill=colour, width=width + 2)
                self.legend.create_text(42, y, anchor="w",
                                        text=f"cost {text} length")
            for index in range(len(app_logic.TRAFFIC_BANDS)):
                self.canvas.tag_raise(f"band{index}")
            self.canvas.tag_raise("node")
            for tag in ("cost_label", "id_label", "route", "marker"):
                self.canvas.tag_raise(tag)
        else:
            self.canvas.itemconfigure("road", fill="#c4c4c4", width=1)

    def update_labels(self):
        """Show or hide labels, creating them the first time they are wanted."""
        if not self.graph or not self.points:
            return
        if self.show_costs_var.get() and not self.canvas.find_withtag("cost_label"):
            for a, b, cost in app_logic.undirected_roads(self.graph):
                (x1, y1), (x2, y2) = self.points[a], self.points[b]
                self.canvas.create_text((x1 + x2) / 2, (y1 + y2) / 2,
                                        text=f"{cost:.1f}", fill="#555555",
                                        font=("TkDefaultFont", 7),
                                        tags="cost_label")
        if self.show_ids_var.get() and not self.canvas.find_withtag("id_label"):
            for node, (x, y) in self.points.items():
                self.canvas.create_text(x + 5, y - 7, text=str(node),
                                        anchor="w", font=("TkDefaultFont", 8),
                                        tags="id_label")
        for variable, tag in [(self.show_costs_var, "cost_label"),
                              (self.show_ids_var, "id_label")]:
            self.canvas.itemconfigure(
                tag, state="normal" if variable.get() else "hidden")
        self.canvas.tag_raise("route")
        self.canvas.tag_raise("marker")

    def draw_routes(self):
        """Redraw only the route overlay and the start/goal markers."""
        self.canvas.delete("route", "marker")
        for path, colour, dash in self.shown_routes:
            if len(path) > 1:
                coordinates = [value for node in path for value in self.points[node]]
                self.canvas.create_line(*coordinates, fill=colour, width=4,
                                        dash=dash, tags="route")
        if self.endpoints:
            start, goal = self.endpoints
            for node, colour, name, offset in [
                    (start, START_COLOUR, "START", 18),
                    (goal, GOAL_COLOUR, "GOAL", -18)]:
                x, y = self.points[node]
                if name == "START":
                    self.canvas.create_oval(x - 9, y - 9, x + 9, y + 9,
                                            fill=colour, outline="black",
                                            tags="marker")
                else:
                    self.canvas.create_rectangle(x - 7, y - 7, x + 7, y + 7,
                                                 fill=colour, outline="black",
                                                 tags="marker")
                # Keep the caption on the canvas for nodes near an edge.
                text_y = y + offset
                if not 8 <= text_y <= self._drawn_size[1] - 8:
                    text_y = y - offset
                text_x = min(max(x, 32), self._drawn_size[0] - 32)
                self.canvas.create_text(text_x, text_y, text=f"{name} {node}",
                                        fill=colour,
                                        font=("TkDefaultFont", 9, "bold"),
                                        tags="marker")


def main():
    """Open the application window."""
    root = tk.Tk()
    RoutePlannerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
