import datetime
import shutil
import time
from pathlib import Path

import duckdb
import geopandas as gpd
import networkx as nx
import osmnx as ox
import pandas as pd
from faker import Faker
from shapely import box

from scooters_data_generator.city_utils import CityZone, prepare_city_zone
from scooters_data_generator.data_manager import DataManager
from scooters_data_generator.dataset_builder import DatasetBuilder, EventType
from scooters_data_generator.extra_files import (
    PUBLISHED_INPUT_FILES,
    prepare_city_stats,
    prepare_event_types,
    prepare_metadata,
    prepare_scooters,
)
from scooters_data_generator.faker_providers.datetime import DatetimeProvider
from scooters_data_generator.faker_providers.parking import ParkingProvider
from scooters_data_generator.faker_providers.person import PersonProvider
from scooters_data_generator.faker_providers.scooter import Scooter, ScooterProvider
from scooters_data_generator.faker_providers.weather import (
    WeatherCondition,
    WeatherProvider,
)
from scooters_data_generator.new_trips import NOT_FOUND_USER_ID, PAGE_SIZE, prepare_trips_new
from scooters_data_generator.planner import (
    DailyWeather,
    Planner,
    Ride,
    SimulationPlan,
)
from scooters_data_generator.ride_simulator import RideSimulator, SimulationState
from scooters_data_generator.settings import SETTINGS
from scooters_data_generator.vis.plot_business import plot_business
from scooters_data_generator.vis.plot_overview import plot_overview
from scooters_data_generator.vis.plot_trips import count_segment_trips, get_streets
from scooters_data_generator.vis.plot_users import plot_users
from scooters_data_generator.vis.report_base import connect_dataset

PARKING = [(48.850, 2.340), (48.855, 2.345), (48.860, 2.350), (48.865, 2.355)]
OUTSIDE_PARKING = (48.900, 2.340)
SEASON_START = datetime.date(2023, 6, 1)
SEASON_END = datetime.date(2023, 6, 30)
TABLES = ["trips", "payments", "users", "events"]


def make_city_zone() -> CityZone:
    graph = nx.MultiDiGraph(crs="epsg:4326")
    for node, (lat, lon) in enumerate(PARKING):
        graph.add_node(node, y=lat, x=lon)
    for u, v in [(0, 1), (1, 2), (2, 3)]:
        graph.add_edge(u, v, length=700.0)
        graph.add_edge(v, u, length=700.0)
    return prepare_city_zone(
        zone_polygon=box(2.33, 48.84, 2.36, 48.87),  # longitude first
        zone_graph=ox.project_graph(graph),
        parking=[*PARKING, OUTSIDE_PARKING],
        neighbor_distance_m=700,  # only adjacent parking lots
    )


def make_fake(city_zone: CityZone) -> Faker:
    fake = Faker()
    Faker.seed(0)
    fake.add_provider(ParkingProvider(generator=fake, zone_parking=city_zone.parking))
    fake.add_provider(ScooterProvider(generator=fake, popularity={"A": 1, "B": 2}))
    fake.add_provider(
        PersonProvider(generator=fake, names=DataManager().load_csv("names.csv"), config=SETTINGS.persons)
    )
    fake.add_provider(WeatherProvider)
    fake.add_provider(DatetimeProvider)
    return fake


def generate(data_dir: Path) -> dict[str, pd.DataFrame]:
    city_zone = make_city_zone()
    fake = make_fake(city_zone)
    plan = Planner(fake=fake, config=SETTINGS.rides).plan_simulation(
        start_date=SEASON_START, end_date=SEASON_END, persons_count=50, parking_capacity=20, scooters_count=30
    )
    dm = DataManager(data_dir)
    dm.dump_pickle(plan, "plan.pickle")
    dm.dump_pickle(RideSimulator().simulate_rides(plan=plan, city_zone=city_zone), "state.pickle")
    builder = DatasetBuilder(dm, fake=fake, timezone=SETTINGS.timezone)
    metadata = prepare_metadata(DataManager().load_csv("metadata.csv"), version="1.2.3")
    builder.prepare_data("state.pickle", plan_file="plan.pickle", tariff=SETTINGS.tariff, metadata=metadata)
    return {name: dm.load_parquet(f"{name}.parquet") for name in TABLES}


def test_city_zone_skips_parking_outside_polygon():
    city_zone = make_city_zone()
    assert [p.coordinates for p in city_zone.parking] == PARKING
    assert [p.graph_node for p in city_zone.parking] == [0, 1, 2, 3]


def simulate_ride(stock: list[int], start: int, end: int) -> SimulationState:
    """One ride between parking lots standing in a row, with the given numbers of scooters and three places in each"""
    city_zone = make_city_zone()
    fake = make_fake(city_zone)
    planner = Planner(fake=fake, config=SETTINGS.rides)
    parking = sorted(planner.plan_parking(capacity=3, scooters_count=0), key=lambda p: p.id)
    for p, scooters_count in zip(parking, stock):
        p.scooters = [fake.scooter() for _ in range(scooters_count)]
    persons = planner.plan_persons(parking, season_start=SEASON_START, season_end=SEASON_END, count=1)
    persons[0].find_available_time_limit_s = 60
    ride = Ride(
        person_id=persons[0].id,
        datetime=datetime.datetime.combine(SEASON_START, datetime.time(12)),
        start_parking_id=parking[start].id,
        end_parking_id=parking[end].id,
        speed=10,
    )
    return RideSimulator().simulate_rides(
        city_zone=city_zone,
        plan=SimulationPlan(
            start_date=SEASON_START, end_date=SEASON_START, persons=persons, weather=[], rides=[ride], parking=parking
        ),
    )


def test_person_takes_scooter_from_neighboring_parking():
    state = simulate_ride(stock=[0, 2, 0, 0], start=0, end=2)
    [ride] = state.ride_details
    assert ride.start_parking_id == sorted(state.parking)[1]
    # About 670 m on foot
    walk_time = ride.start_datetime - ride.desired_start_datetime
    assert datetime.timedelta(minutes=9) < walk_time < datetime.timedelta(minutes=10)
    assert [len(p.scooters) for p in state.parking.values()] == [0, 1, 1, 0]


def test_person_cancels_ride_when_scooters_are_far():
    state = simulate_ride(stock=[0, 0, 2, 0], start=0, end=2)
    [cancelled] = state.cancelled_rides
    assert not state.ride_details
    assert cancelled.cancel_datetime - cancelled.start_datetime == datetime.timedelta(seconds=60)


def test_scooter_is_left_nearby_when_parking_is_full():
    state = simulate_ride(stock=[1, 0, 3, 3], start=0, end=2)
    assert [len(p.scooters) for p in state.parking.values()] == [0, 1, 3, 3]


def test_popular_scooters_are_used_more(tmp_path):
    trips = generate(tmp_path)["trips"]
    plan = DataManager(tmp_path).load_pickle("plan.pickle")
    fleet = pd.Series([s.hardware_id for p in plan.parking for s in p.scooters]).value_counts()
    trips_per_scooter = trips["scooter_hw_id"].value_counts() / fleet
    assert trips_per_scooter["B"] > 1.2 * trips_per_scooter["A"] > 0


def test_datasets_are_consistent(tmp_path):
    data = generate(tmp_path)
    trips, payments, users, events = (data[name] for name in TABLES)
    assert len(trips) > 0
    assert trips["id"].is_unique
    assert trips["user_id"].isin(users["id"]).all()
    assert set(zip(trips["start_lat"], trips["start_lon"])) <= set(PARKING)
    assert set(trips["distance"]) <= {0.0, 700.0, 1400.0, 2100.0}
    assert (trips["finished_at"] >= trips["started_at"]).all()
    assert (trips["started_at"].dt.microsecond == 0).all()
    assert payments["price"].tolist() == trips["price"].tolist()
    assert (payments.loc[payments["promo"], "price"] == 0).all()
    assert users["phone"].is_unique
    assert users.set_index("id").loc[2, "first_name"] == "Danila"
    assert trips["started_at"].dt.date.max() == SEASON_END
    assert events["timestamp"].is_monotonic_increasing


def test_extra_files_match_trips(tmp_path):
    trips = generate(tmp_path)["trips"]
    scooters = [
        Scooter(id=i, hardware_id=hardware_id, popularity=1, distance_m=0) for i, hardware_id in enumerate("ABB")
    ]
    models = pd.DataFrame({"hardware_id": ["A", "B", "C"], "popularity": 1})
    assert prepare_scooters(models, scooters).to_dict("list") == {"hardware_id": ["A", "B", "C"], "scooters": [1, 2, 0]}
    other_cities = DataManager().load_csv("other_cities.csv")
    stats = prepare_city_stats(trips, city="Paris", other_cities=other_cities)
    paris_stats = stats[stats["city"] == "Paris"]
    assert stats.columns.tolist() == other_cities.columns.tolist()
    assert paris_stats["month"].tolist() == ["2023-06"]
    assert paris_stats["rides"].tolist() == [len(trips)]
    assert prepare_event_types()["type"].tolist() == [
        "start_search",
        "book_scooter",
        "release_scooter",
        "cancel_search",
    ]


def test_new_trips_have_pipeline_mistakes():
    ids = pd.RangeIndex(1, 3 * PAGE_SIZE + 1)
    start = pd.Series(pd.date_range("2023-06-01", periods=len(ids), freq="h", tz=SETTINGS.timezone))
    minutes = pd.Series([59, 60, 75, 75] + [10] * (len(ids) - 4))
    promo = pd.Series(ids == 4)
    trips = pd.DataFrame(
        {
            "id": ids,
            "user_id": [NOT_FOUND_USER_ID] + [1] * (len(ids) - 1),
            "started_at": start,
            "finished_at": start + pd.to_timedelta(minutes, unit="min"),
            "price": (minutes * 20).mask(promo, 0),
        }
    )
    payments = pd.DataFrame({"trip_id": ids, "tariff": 20, "promo": promo})

    trips_new = prepare_trips_new(trips, payments, lost_page_at=start[PAGE_SIZE + 10])
    first_page, last_page = ids[:PAGE_SIZE].tolist(), ids[-PAGE_SIZE:].tolist()
    assert trips_new["id"].tolist() == first_page + first_page + last_page
    assert trips_new["price"].head(4).tolist() == [59 * 20, 0, 15 * 20, 0]
    assert trips_new["user_id"].isna().sum() == 2
    assert pd.isna(trips_new["user_id"][0])


def test_fleet_has_given_size_and_fits_parking():
    planner = Planner(fake=make_fake(make_city_zone()), config=SETTINGS.rides)
    parking = planner.plan_parking(capacity=4, scooters_count=10)
    assert sum(len(p.scooters) for p in parking) == 10
    assert all(len(p.scooters) <= p.capacity for p in parking)


def test_fleet_does_not_affect_persons_and_weather():
    plans = [
        Planner(fake=make_fake(make_city_zone()), config=SETTINGS.rides).plan_simulation(
            start_date=SEASON_START, end_date=SEASON_END, persons_count=50, parking_capacity=20, scooters_count=count
        )
        for count in (10, 30)
    ]
    assert plans[0].parking != plans[1].parking
    assert plans[0].persons == plans[1].persons
    assert plans[0].weather == plans[1].weather
    assert plans[0].rides == plans[1].rides


def test_costs_cover_season():
    costs = DataManager().load_csv("costs.csv")
    months = pd.date_range(SETTINGS.season_start, SETTINGS.season_end, freq="MS")
    assert costs["month"].tolist() == months.strftime("%Y-%m-%d").tolist()


def test_datasets_keep_intended_defects(tmp_path):
    data = generate(tmp_path)
    trips, users, events = data["trips"], data["users"], data["events"]
    assert events.duplicated().any()
    assert users["sex"].isna().any()
    zero_trips = trips[trips["started_at"] == trips["finished_at"]]
    assert len(zero_trips) > 0
    assert (zero_trips["price"] == 0).all()
    assert ((trips["price"] == 0) & (trips["started_at"] < trips["finished_at"])).any()  # free trips


def test_people_ride_one_scooter_at_a_time(tmp_path):
    data = generate(tmp_path)
    trips = data["trips"].sort_values(["user_id", "started_at"])
    previous_finish = trips.groupby("user_id")["finished_at"].shift()
    assert (trips["started_at"] - previous_finish).min() >= pd.Timedelta(minutes=15)
    # Every search ends with a booking or a cancellation before the next one starts
    sequences = data["events"].drop_duplicates().sort_values(["user_id", "timestamp", "type_id"])
    previous_type = sequences.groupby("user_id")["type_id"].shift()
    assert set(zip(previous_type.dropna().astype(int), sequences.loc[previous_type.notna(), "type_id"])) <= {
        (EventType.START_SEARCH, EventType.BOOK_SCOOTER),
        (EventType.START_SEARCH, EventType.CANCEL_SEARCH),
        (EventType.BOOK_SCOOTER, EventType.RELEASE_SCOOTER),
        (EventType.RELEASE_SCOOTER, EventType.START_SEARCH),
        (EventType.CANCEL_SEARCH, EventType.START_SEARCH),
    }
    # Booking and release events match the trips, so a scooter is never released before it is booked
    events = data["events"].drop_duplicates()
    for type_id, column in [(EventType.BOOK_SCOOTER, "started_at"), (EventType.RELEASE_SCOOTER, "finished_at")]:
        timestamps = events.loc[events["type_id"] == type_id, "timestamp"]
        expected = trips[column].dt.tz_convert("UTC").dt.tz_localize(None)
        assert sorted(timestamps) == sorted(expected)


def test_same_route_takes_different_time(tmp_path):
    trips = generate(tmp_path)["trips"]
    trips["duration"] = trips["finished_at"] - trips["started_at"]
    routes = trips[trips["distance"] > 0].groupby(["user_id", "start_lat", "finish_lat"])["duration"]
    assert (routes.nunique()[routes.size() >= 5] > 1).all()


def test_commuters_live_away_from_work():
    planner = Planner(fake=make_fake(make_city_zone()), config=SETTINGS.rides)
    parking = planner.plan_parking(capacity=5, scooters_count=5)
    persons = planner.plan_persons(parking, season_start=SEASON_START, season_end=SEASON_END, count=300)
    neighbors = {p.id: p.neighbors for p in parking}
    commutes = [
        (p.home_parking_id, p.work_parking_id)
        for p in persons
        if p.home_parking_id is not None and p.work_parking_id is not None
    ]
    assert commutes
    assert all(home != work and work not in neighbors[home] for home, work in commutes)


def test_weekends_have_fewer_trips(tmp_path):
    trips = generate(tmp_path)["trips"]
    daily_trips = trips.groupby(trips["started_at"].dt.normalize()).size()
    is_weekend = pd.DatetimeIndex(daily_trips.index).day_of_week >= 5
    assert 0 < daily_trips[is_weekend].mean() < daily_trips[~is_weekend].mean()


def test_people_do_not_ride_before_joining_and_on_vacation(tmp_path):
    trips = generate(tmp_path)["trips"]
    persons = {p.id: p for p in DataManager(tmp_path).load_pickle("plan.pickle").persons}
    # A trip may be planned for the evening and start after midnight
    assert all(
        persons[user_id].is_active(started_at.date())
        or persons[user_id].is_active(started_at.date() - datetime.timedelta(days=1))
        for user_id, started_at in zip(trips["user_id"], trips["started_at"])
    )
    assert not all(p.is_active(SEASON_END) for p in persons.values())


def test_commuters_ride_less_on_holidays():
    fake = make_fake(make_city_zone())
    planner = Planner(fake=fake, config=SETTINGS.rides)
    parking = planner.plan_parking(capacity=5, scooters_count=5)
    persons = [
        p
        for p in planner.plan_persons(parking, season_start=SEASON_START, season_end=SEASON_END, count=300)
        if p.work_trip_chance > 0
    ]
    weather = [DailyWeather(date=SEASON_START, condition=WeatherCondition.SUN)]
    workday_rides = planner.plan_rides(persons, weather, parking)
    holiday_rides = planner.plan_rides(persons, weather, parking, holidays={SEASON_START})
    assert 0 < len(holiday_rides) < len(workday_rides)


def test_festive_night_only_adds_late_rides():
    plans = [
        Planner(fake=make_fake(make_city_zone()), config=SETTINGS.rides).plan_simulation(
            start_date=SEASON_START,
            end_date=SEASON_END,
            persons_count=100,
            parking_capacity=5,
            scooters_count=5,
            festive_nights=nights,
        )
        for nights in ((), {SEASON_START})
    ]
    usual_rides, festive_rides = [{r.model_dump_json() for r in plan.rides} for plan in plans]
    assert usual_rides < festive_rides
    evening = datetime.datetime.combine(SEASON_START, datetime.time(20))
    added = [r.datetime for r in plans[1].rides if r.model_dump_json() not in usual_rides]
    assert all(evening <= dt <= evening + datetime.timedelta(hours=10) for dt in added)


def test_birth_dates_do_not_depend_on_computer_time_zone(monkeypatch):
    birth_dates = []
    for timezone in ("Asia/Tokyo", "America/Los_Angeles"):
        monkeypatch.setenv("TZ", timezone)
        time.tzset()
        planner = Planner(fake=make_fake(make_city_zone()), config=SETTINGS.rides)
        parking = planner.plan_parking(capacity=5, scooters_count=5)
        persons = planner.plan_persons(parking, season_start=SEASON_START, season_end=SEASON_END, count=300)
        birth_dates.append([p.birth_date for p in persons])
    monkeypatch.undo()
    time.tzset()
    assert birth_dates[0] == birth_dates[1]


def test_teenagers_claim_to_be_adults():
    planner = Planner(fake=make_fake(make_city_zone()), config=SETTINGS.rides)
    parking = planner.plan_parking(capacity=5, scooters_count=5)
    persons = planner.plan_persons(parking, season_start=SEASON_START, season_end=SEASON_END, count=1000)
    ages = [SEASON_START.year - p.birth_date.year for p in persons]
    assert min(ages) == 18
    assert all(p.birth_date <= SEASON_START.replace(year=SEASON_START.year - 18) for p in persons)
    assert ages.count(18) > 2 * ages.count(19)
    assert 0 < sum(age >= 98 for age in ages) < 30


def test_first_names_identify_sex():
    names = DataManager().load_csv("names.csv")
    male_names, female_names = (set(names.loc[names["kind"] == kind, "name"]) for kind in ("male", "female"))
    assert male_names.isdisjoint(female_names)


def test_database_matches_parquet_files(tmp_path):
    data = generate(tmp_path)
    with duckdb.connect(tmp_path / "output" / "scooters.duckdb", read_only=True) as connection:
        for name in ["trips", "users", "events"]:
            table = connection.table(f"scooters_raw.{name}")
            parquet = connection.read_parquet(str(tmp_path / "output" / f"{name}.parquet"))
            assert table.types == parquet.types
            assert table.fetchall() == parquet.fetchall()
            assert table.shape == data[name].shape
        metadata = dict(connection.table("scooters_raw.metadata").fetchall())
        assert metadata["version"] == "1.2.3"


def test_generation_is_reproducible(tmp_path):
    first = generate(tmp_path / "first")
    second = generate(tmp_path / "second")
    for name in TABLES:
        pd.testing.assert_frame_equal(first[name], second[name])


def test_trips_are_counted_on_every_segment_of_the_path():
    streets = get_streets(make_city_zone().graph)
    assert count_segment_trips(streets, [(0, 2), (2, 0), (1, 0), (1, 1)]) == {(0, 1): 3, (1, 2): 2}


def test_reports_are_saved(tmp_path):
    trips = generate(tmp_path)["trips"]
    dm = DataManager(tmp_path)
    source = DataManager()
    models = source.load_csv("models.csv")
    scooters = [
        Scooter(id=i, hardware_id=name, popularity=1, distance_m=0) for i, name in enumerate(models["hardware_id"])
    ]
    dm.dump_csv(prepare_scooters(models, scooters), "scooters.csv")
    dm.dump_csv(prepare_event_types(), "event_types.csv")
    dm.dump_csv(
        prepare_city_stats(trips, city="TEST", other_cities=source.load_csv("other_cities.csv")),
        "city_monthly_stats.csv",
    )
    for file_name in PUBLISHED_INPUT_FILES:
        shutil.copy(source.input_dir / file_name, dm.output_dir)
    districts = gpd.GeoDataFrame(
        {"number": [1], "name": ["1st"]}, geometry=[box(2.33, 48.84, 2.36, 48.87)], crs="epsg:4326"
    )
    files = [tmp_path / name for name in ("overview.png", "business.png", "users.png")]
    with connect_dataset(dm.output_dir, timezone=SETTINGS.timezone) as connection:
        plot_overview(connection, make_city_zone(), title="TEST", file=files[0])
        plot_business(connection, districts, title="TEST", file=files[1])
        plot_users(connection, title="TEST", file=files[2])
    assert all(file.stat().st_size > 0 for file in files)
