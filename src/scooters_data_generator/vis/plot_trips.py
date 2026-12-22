from collections import Counter
from collections.abc import Iterable

import networkx as nx
import numpy as np
import osmnx as ox
from matplotlib.axes import Axes
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, LogNorm
from networkx import MultiDiGraph
from scipy.sparse.csgraph import dijkstra

type Segment = tuple[int, int]  # sorted IDs of adjacent graph nodes
type Point = tuple[float, float]

BACKGROUND_COLOR = "#070d19"
STREET_COLOR = "#24364f"
CREDIT_COLOR = "#7f92ad"
TRIPS_COLORMAP = LinearSegmentedColormap.from_list(
    "trips", ["#4a0f3f", "#8c1d40", "#d1432b", "#f58a1f", "#ffd23f", "#fff6cf"]
)
CONTRAST = 2.2  # higher values leave fewer bright streets


def get_streets(city_graph: MultiDiGraph) -> nx.Graph:
    """Undirected graph that keeps only the shortest of parallel edges"""
    return nx.Graph(ox.convert.to_digraph(city_graph, weight="length"))


def count_segment_trips(streets: nx.Graph, trips: Iterable[tuple[int, int]]) -> Counter[Segment]:
    """Number of trips over every street segment if each trip takes the shortest path between its nodes"""
    trip_counts: Counter[tuple[int, int]] = Counter(trips)
    nodes: list[int] = list(streets)
    index: dict[int, int] = {node: i for i, node in enumerate(nodes)}
    start_nodes: list[int] = list({start_node for start_node, _ in trip_counts})
    _, predecessors = dijkstra(
        nx.to_scipy_sparse_array(streets, weight="length"),
        indices=[index[node] for node in start_nodes],
        return_predecessors=True,
    )
    # Lists are faster than arrays when elements are read one by one
    previous_nodes: dict[int, list[int]] = dict(zip(start_nodes, predecessors.tolist()))

    segment_trips: Counter[Segment] = Counter()
    for (start_node, finish_node), trips_count in trip_counts.items():
        node = finish_node
        while node != start_node:
            previous_node = nodes[previous_nodes[start_node][index[node]]]
            segment_trips[min(node, previous_node), max(node, previous_node)] += trips_count
            node = previous_node
    return segment_trips


def plot_trips(ax: Axes, city_graph: MultiDiGraph, trips: Iterable[tuple[int, int]]) -> None:
    streets = get_streets(city_graph)
    # The busiest segments are drawn last, on top of the others
    segments, counts = zip(*reversed(count_segment_trips(streets, trips).most_common()))
    intensity = LogNorm(vmin=1, vmax=counts[-1])(np.array(counts)) ** CONTRAST
    colors = TRIPS_COLORMAP(intensity)
    lines = [_get_segment_line(streets, segment) for segment in segments]

    ax.set(xticks=[], yticks=[], facecolor=BACKGROUND_COLOR)
    ax.spines[:].set_visible(False)
    ax.margins(0.03)
    ax.set_aspect("equal", adjustable="datalim")
    ax.add_collection(
        LineCollection(
            [_get_segment_line(streets, segment) for segment in streets.edges], colors=STREET_COLOR, linewidths=0.35
        )
    )
    # Wide transparent lines make the streets glow
    ax.add_collection(LineCollection(lines, colors=colors, linewidths=1.5 + 4.5 * intensity, alpha=0.1))
    ax.add_collection(LineCollection(lines, colors=colors, linewidths=0.5 + 1.6 * intensity, capstyle="round"))
    ax.text(
        0.99, 0.012, "© OpenStreetMap contributors", transform=ax.transAxes, color=CREDIT_COLOR, fontsize=9, ha="right"
    )


def _get_node_point(streets: nx.Graph, node: int) -> Point:
    return streets.nodes[node]["x"], streets.nodes[node]["y"]


def _get_segment_line(streets: nx.Graph, segment: Segment) -> list[Point]:
    geometry = streets.edges[segment].get("geometry")
    if geometry is not None:
        return list(geometry.coords)
    return [_get_node_point(streets, node) for node in segment]
