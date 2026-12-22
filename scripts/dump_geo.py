from scooters_data_generator.data_manager import DataManager
from scooters_data_generator.geo_utils import get_districts, get_region_graph
from scooters_data_generator.settings import SETTINGS

dm = DataManager()
dm.dump_graph(get_region_graph(SETTINGS.regions), "streets.graphml.gz")
dm.dump_geojson(get_districts(SETTINGS.regions, city=SETTINGS.city), "districts.geojson")
