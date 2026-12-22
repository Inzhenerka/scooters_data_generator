import logging

from networkx import MultiDiGraph
from shapely.geometry import Polygon

from scooters_data_generator.city_utils import CityZone, prepare_city_zone
from scooters_data_generator.data_manager import DataManager
from scooters_data_generator.settings import SETTINGS

logging.basicConfig(level=logging.INFO)

dm = DataManager()
city_polygon: Polygon = dm.load_pickle("city_polygon.pickle")
city_graph: MultiDiGraph = dm.load_pickle("city_graph.pickle")
parking: list[tuple[float, float]] = list(dm.load_csv("parking.csv").itertuples(index=False, name=None))

city_zone: CityZone = prepare_city_zone(
    zone_polygon=city_polygon, zone_graph=city_graph, parking=parking, neighbor_distance_m=SETTINGS.neighbor_distance_m
)

dm.dump_pickle(city_zone, "city_zone.pickle")
