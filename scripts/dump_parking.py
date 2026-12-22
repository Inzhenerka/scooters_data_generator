import logging
import random
import osmnx as ox
import pandas as pd
from shapely import Polygon
from scooters_data_generator.city_config import CITY
from scooters_data_generator.data_manager import DataManager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

dm = DataManager()
polygon: Polygon = dm.load_pickle('city_polygon.pickle')
features = ox.features_from_polygon(
    polygon,
    tags={'amenity': ['bicycle_parking', 'kick-scooter_parking']}
)
points = features.to_crs(features.estimate_utm_crs()).centroid.to_crs('epsg:4326')
places: list[tuple[float, float]] = sorted({(round(p.y, 6), round(p.x, 6)) for p in points})
logger.info('Found %d parking places', len(places))

random.seed(0)
parking: list[tuple[float, float]] = random.sample(places, CITY.parking_count - sum(CITY.hotspots.values()))
for (lat, lon), count in CITY.hotspots.items():
    # Several parking lots at one point make the place popular
    nearest = min(places, key=lambda p: ox.distance.great_circle(lat, lon, *p))
    parking.extend([nearest] * count)
dm.dump_csv(pd.DataFrame(parking, columns=['lat', 'lon']), 'parking.csv')
