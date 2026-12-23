"""Checks of the generated dataset against docs/data_requirements.md, one test for every requirement"""

import datetime
import re
from pathlib import Path

import duckdb
import geopandas as gpd
import pytest
from duckdb import DuckDBPyConnection

from scooters_data_generator.data_manager import DataManager
from scooters_data_generator.settings import SETTINGS

REQUIREMENTS_FILE = Path(__file__).resolve().parents[1] / "docs" / "data_requirements.md"
TABLES = ["trips", "users", "events", "payments"]
CSV_FILES = [
    "scooters",
    "trips_sample",
    "costs",
    "city_monthly_stats",
    "event_types",
    "age_groups",
    "maintenance_policies",
    "metadata",
]


@pytest.fixture(scope="module")
def output_dir() -> Path:
    path = DataManager().output_dir
    if not (path / "scooters.duckdb").exists():
        pytest.skip("The dataset is not generated")
    return path


@pytest.fixture(scope="module")
def db(output_dir):
    with duckdb.connect(config={"TimeZone": SETTINGS.timezone}) as connection:
        for name in TABLES:
            connection.execute(f"create table {name} as from '{output_dir / name}.parquet'")
        connection.execute(f"""
            create table trips_new as from '{output_dir / "trips_new.parquet"}';
            create view trips_new_unique as select distinct * from trips_new;
        """)
        for name in CSV_FILES:
            connection.execute(f"create table {name} as from '{output_dir / name}.csv'")
        connection.execute(f"""
            create table weather as select date::date as date, condition from '{output_dir / "weather.json"}';
            create table trips_full as
                select t.*, epoch(finished_at - started_at)::int as duration_s, tariff, promo, company,
                    year(started_at) - year(birth_date) as age, started_at::date as date,
                    isodow(started_at) > 5 as is_weekend, hour(started_at) as hour
                from trips as t
                join payments as p on p.trip_id = t.id
                join users as u on u.id = t.user_id
                join scooters as s on s.hardware_id = t.scooter_hw_id;
            create table days as
                select date, condition = 'rain' as is_rainy, isodow(date) > 5 as is_weekend, count(*) as trips
                from trips_full join weather using (date)
                group by all;
        """)
        yield connection


def value(db: DuckDBPyConnection, query: str):
    """The only value returned by the query"""
    [[result]] = db.sql(query).fetchall()
    return result


def test_every_requirement_has_test():
    requirements = re.findall(r"^\| ([A-F]\d+) \|", REQUIREMENTS_FILE.read_text(), flags=re.MULTILINE)
    tests = [name.split("_")[1].upper() for name in globals() if re.match(r"test_[a-f]\d+_", name)]
    assert tests == requirements


def test_a1_season_is_complete(db):
    expected = (SETTINGS.season_start, SETTINGS.season_end, (SETTINGS.season_end - SETTINGS.season_start).days + 1)
    for table in ["trips_full", "weather"]:
        assert db.sql(f"select min(date), max(date), count(distinct date) from {table}").fetchall() == [expected]


def test_a2_size_is_suitable(db, output_dir):
    assert 30_000 <= value(db, "select count(*) from trips") <= 60_000
    assert 900 <= value(db, "select count(*) from users") <= 1100
    assert (output_dir / "scooters.duckdb").stat().st_size <= 5_000_000


def test_a3_database_matches_files(db, output_dir):
    db.execute(f"attach if not exists '{output_dir / 'scooters.duckdb'}' as published (read_only)")
    for name in ["trips", "users", "events", "metadata"]:
        published = f"published.scooters_raw.{name}"
        assert value(db, f"select count(*) from {published}") == value(db, f"select count(*) from {name}")
        assert value(db, f"select count(*) from (from {name} except all from {published})") == 0
    assert db.sql("select key from metadata").fetchall() == [("version",), ("source",)]


def test_a4_texts_are_english(db, output_dir):
    assert (
        value(
            db,
            """
        select count(*) from users
        where not regexp_full_match(concat(first_name, last_name), '[A-Za-z ''-]+')
    """,
        )
        == 0
    )
    phone_pattern = SETTINGS.persons.phone_mask.replace("+", "[+]").replace("#", "[0-9]")
    assert value(db, f"select count(*) from users where not regexp_full_match(phone, '{phone_pattern}')") == 0
    for file in output_dir.glob("*.csv"):
        assert file.read_text().isascii(), file.name


def test_b1_identifiers_are_unique(db):
    for name in ["trips", "users", "payments"]:
        assert value(db, f"select count(*) - count(distinct id) from {name}") == 0
    assert value(db, "select count(*) - count(distinct phone) from users") == 0
    assert (
        value(
            db,
            """
        select count(*) from (select started_at < lag(started_at) over (order by id) as is_wrong from trips)
        where is_wrong
    """,
        )
        == 0
    )


def test_b2_references_exist(db):
    trips_count = value(db, "select count(*) from trips")
    assert value(db, "select count(*) from trips_full") == trips_count
    assert value(db, "select count(distinct trip_id) from payments") == trips_count
    assert value(db, "select count(*) from payments") == trips_count
    assert value(db, "select count(*) from events anti join users on users.id = events.user_id") == 0


def test_b3_person_rides_one_scooter_at_a_time(db):
    assert (
        value(
            db,
            """
        select min(epoch(started_at - previous_finish)) from (
            select started_at, lag(finished_at) over (partition by user_id order by started_at) as previous_finish
            from trips
        )
    """,
        )
        >= 15 * 60
    )


def test_b4_speed_is_realistic(db):
    speed = "distance / duration_s * 3.6"
    assert value(db, f"select min({speed}) from trips_full where duration_s > 0") >= 3
    assert value(db, f"select max({speed}) from trips_full where duration_s > 0") <= 25
    assert (
        value(
            db,
            """
        select count(*) from (
            select count(distinct duration_s) as durations from trips_full where duration_s > 0
            group by user_id, start_lat, start_lon, finish_lat, finish_lon having count(*) >= 5
        ) where durations = 1
    """,
        )
        == 0
    )


def test_b5_distance_is_not_shorter_than_straight_line(db):
    assert (
        value(
            db,
            """
        select max(2 * 6371000 * asin(sqrt(
            sin(radians(finish_lat - start_lat) / 2) ** 2
            + cos(radians(start_lat)) * cos(radians(finish_lat)) * sin(radians(finish_lon - start_lon) / 2) ** 2
        )) - distance) from trips
    """,
        )
        <= 100
    )


def test_b6_trips_are_within_districts(db, output_dir):
    city = gpd.read_file(output_dir / "districts.geojson").union_all()
    points = db.sql("""
        select start_lat as lat, start_lon as lon from trips union select finish_lat, finish_lon from trips
    """).df()
    assert gpd.GeoSeries.from_xy(points["lon"], points["lat"]).within(city).all()


def test_b7_price_matches_tariff(db):
    tariff = SETTINGS.tariff
    assert (
        value(
            db,
            f"""
        select count(*) from trips_full
        where tariff != if(
            hour >= {tariff.day_start_hour} and hour < {tariff.night_start_hour},
            round({tariff.day} * 100), round({tariff.night} * 100)
        )
    """,
        )
        == 0
    )
    # The price is rounded down to a whole cent
    assert (
        value(
            db,
            """
        select count(*) from trips_full
        where if(promo, price != 0, duration_s / 60 * tariff - price not between -0.001 and 1.001)
    """,
        )
        == 0
    )
    assert (
        value(
            db,
            """
        select count(*) from trips join payments on trips.id = trip_id where trips.price != payments.price
    """,
        )
        == 0
    )


def test_b8_events_follow_each_other(db):
    pairs = db.sql("""
        with named as (select distinct user_id, timestamp, type_id, type from events join event_types using (type_id))
        select distinct lag(type) over (partition by user_id order by timestamp, type_id) as previous, type from named
    """).fetchall()
    assert set(pairs) == {
        (None, "start_search"),
        ("start_search", "book_scooter"),
        ("start_search", "cancel_search"),
        ("book_scooter", "release_scooter"),
        ("release_scooter", "start_search"),
        ("cancel_search", "start_search"),
    }


def test_b9_events_match_trips(db):
    for event_type, column in [("book_scooter", "started_at"), ("release_scooter", "finished_at")]:
        from_events = f"""
            select distinct user_id, timestamp from events join event_types using (type_id) where type = '{event_type}'
        """
        from_trips = f"select user_id, {column} at time zone 'UTC' from trips"
        assert value(db, f"select count(*) from (({from_events}) except ({from_trips}))") == 0
        assert value(db, f"select count(*) from (({from_trips}) except ({from_events}))") == 0


def test_b10_users_are_adults(db):
    adult_birth_date = SETTINGS.season_start.replace(year=SETTINGS.season_start.year - 18)
    assert value(db, "select max(birth_date) from users") <= adult_birth_date


def test_c1_events_have_duplicates(db):
    events_count = value(db, "select count(*) from events")
    unique_count = value(db, "select count(*) from (select distinct * from events)")
    assert 0.03 <= 1 - unique_count / events_count <= 0.07


def test_c2_users_have_missing_values(db):
    assert 0.05 <= value(db, "select avg((sex is null)::int) from users") <= 0.15
    assert 0.30 <= value(db, "select avg((last_name is null)::int) from users") <= 0.45
    for name in TABLES:
        for column in db.table(name).columns:
            if (name, column) not in {("users", "sex"), ("users", "last_name")}:
                assert value(db, f'select count(*) - count("{column}") from {name}') == 0, (name, column)


def test_c3_some_trips_have_zero_length(db):
    assert value(db, "select count(*) from trips_full where (distance = 0) != (duration_s = 0)") == 0
    assert 0 < value(db, "select avg((distance = 0)::int) from trips") < 0.01


def test_c4_teenagers_claim_to_be_18(db):
    year = SETTINGS.season_start.year
    users = dict(db.sql(f"select {year} - year(birth_date), count(*) from users group by 1").fetchall())
    trips = dict(db.sql("select age, count(*) from trips_full group by 1").fetchall())
    assert users[18] >= 2 * users[19]
    assert trips[18] >= 1.3 * trips[20]


def test_c5_some_users_claim_to_be_about_100(db):
    assert 98 <= value(db, "select max(age) from trips_full") <= 100
    share = value(db, f"select avg(({SETTINGS.season_start.year} - year(birth_date) >= 98)::int) from users")
    assert 0 < share <= 0.03


def test_d1_workdays_have_two_peaks(db):
    trips = dict(db.sql("select hour, count(*) from trips_full where not is_weekend group by 1").fetchall())
    midday_trips = max(trips[hour] for hour in range(11, 15))
    assert max(trips[hour] for hour in (7, 8, 9)) > 2 * midday_trips
    assert max(trips[hour] for hour in (17, 18, 19)) > 2 * midday_trips
    workday, weekend = [
        value(db, f"select avg(trips) from days where is_weekend = {is_weekend}") for is_weekend in (False, True)
    ]
    assert workday > 1.1 * weekend


def test_d2_night_trips_are_rare(db):
    workday, weekend = [
        value(
            db,
            f"""
        select count(*) filter (hour < 5) / count(distinct date) from trips_full where is_weekend = {is_weekend}
    """,
        )
        for is_weekend in (False, True)
    ]
    assert weekend > 3 * workday > 0
    assert value(db, "select avg((hour < 5)::int) from trips_full") < 0.1


def test_d3_rain_reduces_trips(db):
    assert 0.05 <= value(db, "select avg(is_rainy::int) from days") <= 0.25
    rainy, dry = [value(db, f"select avg(trips) from days where is_rainy = {is_rainy}") for is_rainy in (True, False)]
    assert rainy <= 0.75 * dry
    assert value(db, "select avg(is_rainy::int) from (from days order by trips limit 5)") > 0.5


def test_d4_some_searches_are_cancelled(db):
    share = value(
        db,
        """
        select count(*) filter (type = 'cancel_search') / count(*) filter (type = 'start_search')
        from (select distinct * from events) join event_types using (type_id)
    """,
    )
    assert 0.05 <= share <= 0.2


def test_d5_user_activity_is_uneven(db):
    db.execute("create or replace temp table activity as select user_id, count(*) as trips from trips group by 1")
    assert value(db, "select avg((trips <= 10)::int) from activity") >= 0.15
    assert value(db, "select count(*) from activity where trips >= 92") >= 20  # at least one trip a day
    assert 0 < value(db, "select count(*) from users anti join activity on user_id = id") <= 50


def test_d6_new_users_come_during_season(db):
    share = value(
        db,
        f"""
        select avg((first_date >= date '{SETTINGS.season_start}' + interval 30 days)::int)
        from (select min(date) as first_date from trips_full group by user_id)
    """,
    )
    assert 0.1 <= share <= 0.4


def test_d7_promo_codes_matter_at_start(db):
    shares = [
        share
        for (share,) in db.sql("""
        select avg(promo::int) from trips_full group by date_trunc('week', date) order by date_trunc('week', date)
    """).fetchall()
    ]
    assert shares[0] >= 0.3
    assert max(shares[-4:]) <= 0.02


def test_d8_some_places_are_popular(db):
    assert (
        value(
            db,
            """
        select max(trips) / median(trips) from (select count(*) as trips from trips group by start_lat, start_lon)
    """,
        )
        >= 3
    )


def test_d9_small_sample_is_misleading(db):
    price = "select company, avg(price) as price from {} join scooters on hardware_id = scooter_hw_id group by 1"
    spread = "select max(price) - min(price) from ({})"
    average_price = value(db, "select avg(price) from trips")
    assert value(db, spread.format(price.format("trips"))) <= 0.1 * average_price
    assert value(db, spread.format(price.format("trips_sample"))) >= 0.25 * average_price


def test_d10_time_zone_matters(db):
    assert value(db, "select count(*) from trips_full where date != (started_at at time zone 'UTC')::date") >= 100
    assert value(db, "select count(*) from trips_full where date != finished_at::date") >= 50


def test_d11_first_day_starts_early(db):
    assert value(db, f"select count(*) from trips_full where date = '{SETTINGS.season_start}' and hour < 7") > 0


def test_d12_small_fleet_is_used_most(db):
    manufacturers = db.sql("""
        select trips / fleet as trips_per_scooter, fleet
        from (select company, count(*) as trips from trips_full group by company)
        join (select company, sum(scooters) as fleet from scooters group by company) using (company)
        order by 1 desc
    """).fetchall()
    (best, best_fleet), (second, _), *_ = manufacturers
    assert best >= 1.1 * second
    assert best_fleet <= 0.5 * max(fleet for _, fleet in manufacturers)


def test_d13_people_do_not_commute_on_holidays(db):
    for holiday in SETTINGS.holidays:
        morning_trips = dict(
            db.sql(f"""
            select date, count(*) from trips_full join weather using (date)
            where hour between 7 and 9 and isodow(date) = isodow(date '{holiday}')
                and (condition != 'rain' or date = '{holiday}')
            group by 1
        """).fetchall()
        )
        assert morning_trips.pop(holiday) <= 0.5 * min(morning_trips.values())


def test_d14_festive_nights_stand_out(db):
    # A night ends at 5:00 of the next day
    nights = dict(
        db.sql("""
        select (started_at - interval 5 hour)::date, count(*) from trips_full where hour >= 21 or hour < 5 group by 1
    """).fetchall()
    )
    for festive_night in SETTINGS.festive_nights:
        other_nights = [
            trips
            for night, trips in nights.items()
            if night.weekday() == festive_night.weekday() and night not in SETTINGS.festive_nights
        ]
        assert nights[festive_night] >= 2 * max(other_nights)


def test_e1_fleet_is_diverse(db):
    assert value(db, "select count(distinct hardware_id) from scooters") == 10
    assert value(db, "select sum(scooters) from scooters") == SETTINGS.scooters_count
    fleet = db.sql("select sum(scooters) as total, count(*) from scooters group by company order by 1 desc").fetchall()
    assert fleet[0][0] > fleet[1][0]
    assert max(models for _, models in fleet) > 1


def test_e2_every_month_is_profitable(db):
    profits = [
        profit
        for (profit,) in db.sql("""
        with monthly as (
            select date_trunc('month', date) as month, sum(price) / 100 as revenue, sum(distance) / 1000 as km
            from trips_full group by 1
        )
        select revenue - staff_cost - office_cost - it_cost
            - km * (scooter_cost / scooter_lifetime_km + maintenance_per_km + electricity_per_km)
        from monthly left join costs using (month)
    """).fetchall()
    ]
    assert len(profits) == 3
    assert min(profits) > 0


def test_e3_city_statistics_match_trips(db):
    assert value(db, "select min(cities) from (select count(*) as cities from city_monthly_stats group by month)") >= 3
    from_trips = db.sql("""
        select strftime(date, '%Y-%m') as month, count(*), round(sum(price) / 100)::int, count(distinct user_id)
        from trips_full group by 1 order by 1
    """).fetchall()
    published = db.sql(f"""
        select month, rides, revenue, active_users from city_monthly_stats where city = '{SETTINGS.city}' order by 1
    """).fetchall()
    assert published == from_trips


def test_e4_districts_do_not_overlap(output_dir):
    districts = gpd.read_file(output_dir / "districts.geojson").to_crs("epsg:3857")
    assert districts["number"].tolist() == list(range(1, 12))
    assert districts["name"].is_unique
    assert districts.is_valid.all()
    assert districts.area.sum() == pytest.approx(districts.union_all().area, rel=1e-4)


def test_e5_age_groups_cover_all_ages(db):
    groups = db.sql("select age_start, age_end from age_groups order by 1").fetchall()
    assert len(groups) <= 7
    assert [age for start, end in groups for age in range(start, end + 1)] == list(range(101))


def test_e6_event_types_are_described(db):
    described = db.sql("select type_id from event_types order by 1").fetchall()
    assert db.sql("select distinct type_id from events order by 1").fetchall() == described


def test_e7_scooters_need_maintenance(db):
    average_km = value(db, f"select sum(distance) / 1000 / {SETTINGS.scooters_count} from trips")
    assert average_km > value(db, "select min(interval_km) from maintenance_policies")


def test_e8_sample_contains_first_trips(db):
    first_trips = db.sql("select id, user_id, price from trips order by id limit 50").fetchall()
    assert db.sql("select id, user_id, price from trips_sample").fetchall() == first_trips


def test_f1_new_trips_look_the_same(db):
    assert db.table("trips_new").columns == db.table("trips").columns
    assert db.table("trips_new").types == db.table("trips").types
    totals = "select count(*), min(id), max(id) from {}"
    assert db.sql(totals.format("trips_new")).fetchall() == db.sql(totals.format("trips")).fetchall()
    trips_count = value(db, "select count(*) from trips")
    assert value(db, "select count(*) from trips join trips_new using (id)") == trips_count
    first_trips = "select * from {} order by id limit 100"
    assert db.sql(first_trips.format("trips_new")).fetchall() == db.sql(first_trips.format("trips")).fetchall()


def test_f2_page_of_new_trips_is_lost(db):
    [(lost, first_lost, last_lost, start, finish)] = db.sql("""
        select count(*), min(id), max(id), min(started_at), max(started_at) from trips anti join trips_new using (id)
    """).fetchall()
    repeated = db.sql("""
        select count(*), min(id), max(id), max(copies)
        from (select id, count(*) as copies from trips_new group by id having copies > 1)
    """).fetchall()
    assert lost == last_lost - first_lost + 1 == 200
    assert repeated == [(200, first_lost - 200, first_lost - 1, 2)]
    assert start.date() == max(SETTINGS.festive_nights) == finish.date() - datetime.timedelta(days=1)
    booked = value(
        db,
        """
        select count(distinct trips.id) from trips anti join trips_new using (id)
        join events on events.user_id = trips.user_id and events.timestamp = trips.started_at at time zone 'UTC'
        join event_types using (type_id) where type = 'book_scooter'
    """,
    )
    assert booked == lost


def test_f3_new_trips_miss_one_user(db):
    users = db.sql("""
        select trips.user_id, count(*) from trips_new_unique as n join trips using (id) where n.user_id is null group by 1
    """).fetchall()
    assert len(users) == 1
    [(user_id, trips_count)] = users
    assert user_id == 404
    assert trips_count >= 30
    assert value(db, "select count(*) from trips_new where user_id = 404") == 0


def test_f4_new_price_misses_hours(db):
    cheaper, wrong = db.sql("""
        select count(*) filter (n.price < t.price),
            count(*) filter (n.price != t.price and (duration_s < 3600 or n.price > t.price
                or abs(t.price - n.price - duration_s // 3600 * 60 * tariff) > 1))
        from trips_new_unique as n join trips_full as t using (id)
    """).fetchall()[0]
    assert 100 <= cheaper <= 300
    assert wrong == 0
    assert (
        value(
            db,
            """
        select count(*) from trips_new_unique as n join trips_full as t using (id)
        where duration_s >= 3600 and not promo and n.price = t.price
    """,
        )
        == 0
    )


def test_f5_some_new_trips_are_free_by_mistake(db):
    free = value(
        db,
        """
        select count(*) from trips_new_unique as n join trips_full as t using (id)
        where n.price = 0 and not promo and duration_s > 0
    """,
    )
    assert 1 <= free <= 10


def test_f6_new_trips_have_no_other_differences(db):
    columns = "* exclude (user_id, price)"
    assert value(db, f"select count(*) from (select {columns} from trips_new except select {columns} from trips)") == 0
    assert (
        value(
            db,
            """
        select count(*) from trips_new join trips using (id)
        where trips_new.user_id != trips.user_id
    """,
        )
        == 0
    )
