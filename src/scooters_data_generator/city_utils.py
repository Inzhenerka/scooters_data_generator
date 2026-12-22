from logging import getLogger
from pydantic import BaseModel, ConfigDict
import networkx as nx
from networkx import MultiDiGraph
import osmnx as ox
from shapely.geometry import Polygon, Point
from scipy.sparse import csr_array
from scipy.sparse.csgraph import dijkstra
import geopandas as gpd

logger = getLogger(__name__)


class ZoneParking(BaseModel):
    id: int
    coordinates: tuple[float, float]
    graph_node: int
    closest_parking_id: list[int]


class CityZone(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    polygon: Polygon
    graph: MultiDiGraph
    parking: list[ZoneParking]


def get_node_distances(graph: MultiDiGraph, nodes: set[int]) -> dict[tuple[int, int], float]:
    """Shortest path lengths in meters between all pairs of the given nodes"""
    index: dict[int, int] = {node: i for i, node in enumerate(graph)}
    # csr_array sums duplicates, so parallel edges are reduced to the shortest one
    rows, cols, lengths = zip(*(
        (index[u], index[v], min(edge['length'] for edge in edges.values()))
        for u, neighbors in graph.adjacency()
        for v, edges in neighbors.items()
    ))
    matrix = csr_array((lengths, (rows, cols)), shape=(len(graph), len(graph)))
    node_list: list[int] = list(nodes)
    node_indices: list[int] = [index[node] for node in node_list]
    distances = dijkstra(matrix, indices=node_indices)[:, node_indices].tolist()
    return {
        (u, v): distance
        for u, row in zip(node_list, distances)
        for v, distance in zip(node_list, row)
    }


def prepare_city_zone(
        zone_polygon: Polygon,
        zone_graph: MultiDiGraph,
        parking: list[tuple[float, float]]
) -> CityZone:
    logger.info('Keeping the largest connected part of the graph')
    largest_component: set[int] = max(nx.weakly_connected_components(zone_graph), key=len)
    zone_graph.remove_nodes_from(set(zone_graph) - largest_component)

    logger.info('Finding parking in the zone')
    parking = [(lat, lon) for lat, lon in parking if zone_polygon.contains(Point(lon, lat))]

    logger.info('Finding closest graph node for every parking')
    zone_parking: list[ZoneParking] = []
    parking_id: int = 1
    for p in parking:
        logger.info(f'Finding node for parking [{parking_id}/{len(parking)}] at {p}')
        shapely_coordinates = gpd.GeoSeries(Point(p[1], p[0]), crs='epsg:4326')
        proj_point: gpd.GeoSeries = shapely_coordinates.to_crs(zone_graph.graph['crs'])
        node: int = ox.nearest_nodes(zone_graph, proj_point.x[0], proj_point.y[0])
        zone_parking.append(ZoneParking(
            id=parking_id,
            coordinates=p,
            graph_node=node,
            closest_parking_id=[]
        ))
        parking_id += 1

    logger.info('Finding closest parking for every parking')
    for parking1 in zone_parking:
        node = parking1.graph_node
        closest_parking_id: list[int] = [p.id for p in zone_parking if p.graph_node == node and p.id != parking1.id]
        if len(closest_parking_id) < 3:
            successors: list[int] = list(set(zone_graph.successors(node)) | set(zone_graph.predecessors(node)))
            while len(closest_parking_id) < 3 and len(successors) > 0:
                node_id: int = successors.pop(0)
                closest_parking_id.extend([p.id for p in zone_parking if p.graph_node == node_id])
        parking1.closest_parking_id = list(set(closest_parking_id))

    city_zone = CityZone(
        polygon=zone_polygon,
        graph=zone_graph,
        parking=zone_parking
    )
    return city_zone
