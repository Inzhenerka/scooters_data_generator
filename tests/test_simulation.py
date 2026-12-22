import datetime
import random
from pathlib import Path
import networkx as nx
import osmnx as ox
import pandas as pd
import pytest
from faker import Faker
from shapely import box
from scooters_data_generator import dataset_builder
from scooters_data_generator.city_config import CITY
from scooters_data_generator.city_utils import CityZone, prepare_city_zone
from scooters_data_generator.data_manager import DataManager
from scooters_data_generator.faker_providers.datetime import DatetimeProvider
from scooters_data_generator.faker_providers.parking import ParkingProvider
from scooters_data_generator.faker_providers.person import PersonProvider
from scooters_data_generator.faker_providers.scooter import ScooterProvider
from scooters_data_generator.faker_providers.weather import WeatherProvider
from scooters_data_generator.planner import Planner
from scooters_data_generator.ride_simulator import RideSimulator
from scooters_data_generator.vis.plot_trips import count_segment_trips, get_streets, plot_trips

PARKING = [(48.850, 2.340), (48.855, 2.345), (48.860, 2.350)]
OUTSIDE_PARKING = (48.900, 2.340)
TABLES = ['trips', 'payments', 'users', 'events']


def make_city_zone() -> CityZone:
    graph = nx.MultiDiGraph(crs='epsg:4326')
    for node, (lat, lon) in enumerate(PARKING):
        graph.add_node(node, y=lat, x=lon)
    for u, v in [(0, 1), (1, 2)]:
        graph.add_edge(u, v, length=700.0)
        graph.add_edge(v, u, length=700.0)
    return prepare_city_zone(
        zone_polygon=box(2.33, 48.84, 2.36, 48.87),  # longitude first
        zone_graph=ox.project_graph(graph),
        parking=[*PARKING, OUTSIDE_PARKING]
    )


def generate(data_dir: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, pd.DataFrame]:
    city_zone = make_city_zone()
    fake = Faker()
    Faker.seed(0)
    random.seed(0)
    fake.add_provider(ParkingProvider(generator=fake, zone_parking=city_zone.parking))
    fake.add_provider(ScooterProvider(generator=fake, hardware_ids=['A', 'B']))
    fake.add_provider(PersonProvider(
        generator=fake,
        names=DataManager().load_csv('names.csv'),
        name_origins=CITY.name_origins,
        special_persons={2: ('M', 'Danila', 'Katalkin')},
        phone_mask=CITY.phone_mask
    ))
    fake.add_provider(WeatherProvider)
    fake.add_provider(DatetimeProvider)
    plan = Planner(fake=fake).plan_simulation(
        start_date=datetime.date(2023, 6, 1),
        end_date=datetime.date(2023, 6, 4),
        persons_count=50
    )
    dm = DataManager(str(data_dir))
    dm.dump_pickle(plan, 'plan.pickle')
    dm.dump_pickle(RideSimulator().simulate_rides(plan=plan, city_zone=city_zone), 'state.pickle')
    monkeypatch.setattr(dataset_builder, 'DataManager', lambda: dm)
    builder = dataset_builder.DatasetBuilder(fake=fake, timezone=CITY.timezone)
    builder.prepare_data('state.pickle', plan_file='plan.pickle', tariff=CITY.tariff)
    return {name: pd.read_parquet(data_dir / f'{name}.parquet') for name in TABLES}


def test_city_zone_skips_parking_outside_polygon():
    city_zone = make_city_zone()
    assert [p.coordinates for p in city_zone.parking] == PARKING
    assert [p.graph_node for p in city_zone.parking] == [0, 1, 2]


def test_datasets_are_consistent(tmp_path, monkeypatch):
    data = generate(tmp_path, monkeypatch)
    trips, payments, users, events = (data[name] for name in TABLES)
    assert len(trips) > 0
    assert trips['id'].is_unique
    assert trips['user_id'].isin(users['id']).all()
    assert set(zip(trips['start_lat'], trips['start_lon'])) <= set(PARKING)
    assert set(trips['distance']) <= {0.0, 700.0, 1400.0}
    assert (trips['finished_at'] >= trips['started_at']).all()
    assert payments['price'].tolist() == trips['price'].tolist()
    assert (payments.loc[payments['promo'], 'price'] == 0).all()
    assert users['phone'].is_unique
    assert users.set_index('id').loc[2, 'first_name'] == 'Danila'
    assert events['timestamp'].is_monotonic_increasing
    assert events.duplicated().any()  # the course teaches to remove them


def test_generation_is_reproducible(tmp_path, monkeypatch):
    first = generate(tmp_path / 'first', monkeypatch)
    second = generate(tmp_path / 'second', monkeypatch)
    for name in TABLES:
        pd.testing.assert_frame_equal(first[name], second[name])


def test_trips_are_counted_on_every_segment_of_the_path():
    streets = get_streets(make_city_zone().graph)
    assert count_segment_trips(streets, [(0, 2), (2, 0), (1, 0), (1, 1)]) == {(0, 1): 3, (1, 2): 2}


def test_trip_map_is_saved(tmp_path):
    file = tmp_path / 'trip_map.png'
    plot_trips(make_city_zone().graph, [(0, 2), (0, 1)], title='TEST', file=file)
    assert file.stat().st_size > 0
