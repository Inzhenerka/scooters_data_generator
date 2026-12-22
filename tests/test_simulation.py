import datetime
import random
from pathlib import Path
import duckdb
import networkx as nx
import osmnx as ox
import pandas as pd
from faker import Faker
from shapely import box
from scooters_data_generator.city_config import CITY
from scooters_data_generator.city_utils import CityZone, prepare_city_zone
from scooters_data_generator.data_manager import DataManager
from scooters_data_generator.dataset_builder import DatasetBuilder
from scooters_data_generator.faker_providers.datetime import DatetimeProvider
from scooters_data_generator.faker_providers.parking import ParkingProvider
from scooters_data_generator.faker_providers.person import PersonProvider
from scooters_data_generator.faker_providers.scooter import ScooterProvider
from scooters_data_generator.faker_providers.weather import WeatherProvider
from scooters_data_generator.planner import Planner
from scooters_data_generator.ride_simulator import RideSimulator
from scooters_data_generator.vis.plot_report import plot_report
from scooters_data_generator.vis.plot_trips import count_segment_trips, get_streets

PARKING = [(48.850, 2.340), (48.855, 2.345), (48.860, 2.350)]
OUTSIDE_PARKING = (48.900, 2.340)
SEASON_END = datetime.date(2023, 6, 4)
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


def generate(data_dir: Path) -> dict[str, pd.DataFrame]:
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
        end_date=SEASON_END,
        persons_count=50
    )
    dm = DataManager(data_dir)
    dm.dump_pickle(plan, 'plan.pickle')
    dm.dump_pickle(RideSimulator().simulate_rides(plan=plan, city_zone=city_zone), 'state.pickle')
    builder = DatasetBuilder(dm, fake=fake, timezone=CITY.timezone)
    builder.prepare_data('state.pickle', plan_file='plan.pickle', tariff=CITY.tariff)
    return {name: dm.load_parquet(f'{name}.parquet') for name in TABLES}


def test_city_zone_skips_parking_outside_polygon():
    city_zone = make_city_zone()
    assert [p.coordinates for p in city_zone.parking] == PARKING
    assert [p.graph_node for p in city_zone.parking] == [0, 1, 2]


def test_datasets_are_consistent(tmp_path):
    data = generate(tmp_path)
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
    assert trips['started_at'].dt.date.max() == SEASON_END
    assert events['timestamp'].is_monotonic_increasing


def test_datasets_keep_defects_for_course(tmp_path):
    data = generate(tmp_path)
    trips, users, events = data['trips'], data['users'], data['events']
    assert events.duplicated().any()
    assert users['sex'].isna().any()
    zero_trips = trips[trips['started_at'] == trips['finished_at']]
    assert len(zero_trips) > 0
    assert (zero_trips['price'] == 0).all()
    assert ((trips['price'] == 0) & (trips['started_at'] < trips['finished_at'])).any()  # free trips


def test_weekends_have_fewer_trips(tmp_path):
    trips = generate(tmp_path)['trips']
    is_weekend = trips['started_at'].dt.day_of_week >= 5  # the test season has two workdays and two weekend days
    assert 0 < is_weekend.sum() < (~is_weekend).sum()


def test_first_names_identify_sex():
    names = DataManager().load_csv('names.csv')
    male_names, female_names = (set(names.loc[names['kind'] == kind, 'name']) for kind in ('male', 'female'))
    assert male_names.isdisjoint(female_names)


def test_database_matches_parquet_files(tmp_path):
    data = generate(tmp_path)
    with duckdb.connect(tmp_path / 'output' / 'scooters.duckdb', read_only=True) as connection:
        for name in ['trips', 'users', 'events']:
            table = connection.table(f'scooters_raw.{name}')
            parquet = connection.read_parquet(str(tmp_path / 'output' / f'{name}.parquet'))
            assert table.types == parquet.types
            assert table.fetchall() == parquet.fetchall()
            assert table.shape == data[name].shape


def test_generation_is_reproducible(tmp_path):
    first = generate(tmp_path / 'first')
    second = generate(tmp_path / 'second')
    for name in TABLES:
        pd.testing.assert_frame_equal(first[name], second[name])


def test_trips_are_counted_on_every_segment_of_the_path():
    streets = get_streets(make_city_zone().graph)
    assert count_segment_trips(streets, [(0, 2), (2, 0), (1, 0), (1, 1)]) == {(0, 1): 3, (1, 2): 2}


def test_report_is_saved(tmp_path):
    generate(tmp_path)
    output_dir = tmp_path / 'output'
    file = tmp_path / 'report.png'
    plot_report(
        database=output_dir / 'scooters.duckdb',
        weather=output_dir / 'weather.json',
        city_zone=make_city_zone(),
        timezone=CITY.timezone,
        title='TEST',
        file=file
    )
    assert file.stat().st_size > 0
