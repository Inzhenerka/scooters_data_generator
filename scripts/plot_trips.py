from pathlib import Path
import pandas as pd
from scooters_data_generator.city_utils import CityZone
from scooters_data_generator.data_manager import DataManager
from scooters_data_generator.vis.plot_trips import plot_trips

IMAGE_FILE = Path(__file__).parents[1] / 'images' / 'trip_map.png'

dm = DataManager()
city_zone: CityZone = dm.load_pickle('city_zone.pickle')
trips: pd.DataFrame = pd.read_parquet(dm.get_file_path('trips.parquet'))

parking_nodes: dict[tuple[float, float], int] = {p.coordinates: p.graph_node for p in city_zone.parking}
plot_trips(
    city_graph=city_zone.graph,
    trips=[
        (parking_nodes[start_lat, start_lon], parking_nodes[finish_lat, finish_lon])
        for start_lat, start_lon, finish_lat, finish_lon
        in trips[['start_lat', 'start_lon', 'finish_lat', 'finish_lon']].itertuples(index=False)
    ],
    title='PARIS',
    file=IMAGE_FILE
)
