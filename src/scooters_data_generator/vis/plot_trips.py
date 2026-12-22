from collections import Counter
from collections.abc import Iterable
from pathlib import Path
import networkx as nx
import numpy as np
import osmnx as ox
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, LogNorm
from matplotlib.figure import Figure
from networkx import MultiDiGraph

type Segment = tuple[int, int]  # sorted IDs of adjacent graph nodes
type Point = tuple[float, float]

BACKGROUND_COLOR = '#070d19'
STREET_COLOR = '#24364f'
TITLE_COLOR = '#dfe8f5'
CREDIT_COLOR = '#7f92ad'
TRIPS_COLORMAP = LinearSegmentedColormap.from_list(
    'trips', ['#4a0f3f', '#8c1d40', '#d1432b', '#f58a1f', '#ffd23f', '#fff6cf']
)
CONTRAST = 2.2  # higher values leave fewer bright streets
FIGURE_WIDTH = 12.0
MARGIN_M = 150


def get_streets(city_graph: MultiDiGraph) -> nx.Graph:
    """Undirected graph that keeps only the shortest of parallel edges"""
    return nx.Graph(ox.convert.to_digraph(city_graph, weight='length'))


def count_segment_trips(streets: nx.Graph, trips: Iterable[tuple[int, int]]) -> Counter[Segment]:
    """Number of trips over every street segment if each trip takes the shortest path between its nodes"""
    destinations: dict[int, Counter[int]] = {}
    for start_node, finish_node in trips:
        destinations.setdefault(start_node, Counter())[finish_node] += 1

    segment_trips: Counter[Segment] = Counter()
    for start_node, finish_nodes in destinations.items():
        paths: dict[int, list[int]] = nx.single_source_dijkstra_path(streets, start_node, weight='length')
        for finish_node, trips_count in finish_nodes.items():
            for u, v in nx.utils.pairwise(paths[finish_node]):
                segment_trips[min(u, v), max(u, v)] += trips_count
    return segment_trips


def plot_trips(city_graph: MultiDiGraph, trips: Iterable[tuple[int, int]], title: str, file: Path) -> None:
    streets = get_streets(city_graph)
    # The busiest segments are drawn last, on top of the others
    segments, counts = zip(*reversed(count_segment_trips(streets, trips).most_common()))
    intensity = LogNorm(vmin=1, vmax=counts[-1])(np.array(counts)) ** CONTRAST
    colors = TRIPS_COLORMAP(intensity)
    lines = [_get_segment_line(streets, segment) for segment in segments]

    x_coords, y_coords = zip(*(_get_node_point(streets, node) for node in streets))
    x_min, x_max = min(x_coords) - MARGIN_M, max(x_coords) + MARGIN_M
    y_min, y_max = min(y_coords) - MARGIN_M, max(y_coords) + MARGIN_M

    fig = Figure(figsize=(FIGURE_WIDTH, FIGURE_WIDTH * (y_max - y_min) / (x_max - x_min)), facecolor=BACKGROUND_COLOR)
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set(xlim=(x_min, x_max), ylim=(y_min, y_max))
    ax.set_axis_off()
    ax.add_collection(LineCollection(
        [_get_segment_line(streets, segment) for segment in streets.edges], colors=STREET_COLOR, linewidths=0.35
    ))
    # Wide transparent lines make the streets glow
    ax.add_collection(LineCollection(lines, colors=colors, linewidths=1.5 + 4.5 * intensity, alpha=0.1))
    ax.add_collection(LineCollection(lines, colors=colors, linewidths=0.5 + 1.6 * intensity, capstyle='round'))
    ax.text(0.012, 0.97, title, transform=ax.transAxes, color=TITLE_COLOR, fontsize=26, fontweight='bold', va='top')
    ax.text(
        0.99, 0.012, '© OpenStreetMap contributors', transform=ax.transAxes, color=CREDIT_COLOR, fontsize=9, ha='right'
    )
    fig.savefig(file, dpi=100)


def _get_node_point(streets: nx.Graph, node: int) -> Point:
    return streets.nodes[node]['x'], streets.nodes[node]['y']


def _get_segment_line(streets: nx.Graph, segment: Segment) -> list[Point]:
    geometry = streets.edges[segment].get('geometry')
    if geometry is not None:
        return list(geometry.coords)
    return [_get_node_point(streets, node) for node in segment]
