import logging

from scooters_data_generator.city_utils import CityZone, prepare_city_zone
from scooters_data_generator.data_manager import DataManager
from scooters_data_generator.settings import SETTINGS

logging.basicConfig(level=logging.INFO)

dm = DataManager()
parking: list[tuple[float, float]] = list(dm.load_csv("parking.csv").itertuples(index=False, name=None))

city_zone: CityZone = prepare_city_zone(
    zone_polygon=dm.load_geojson("districts.geojson").union_all(),
    zone_graph=dm.load_graph("streets.graphml.gz"),
    parking=parking,
    neighbor_distance_m=SETTINGS.neighbor_distance_m,
)

dm.dump_pickle(city_zone, "city_zone.pickle")
