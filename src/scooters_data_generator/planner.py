import datetime
import logging
from collections.abc import Collection

from faker import Faker
from pydantic import BaseModel

from scooters_data_generator.faker_providers.parking import Parking
from scooters_data_generator.faker_providers.person import Person
from scooters_data_generator.faker_providers.weather import WeatherCondition
from scooters_data_generator.settings import RidesConfig


class DailyWeather(BaseModel):
    date: datetime.date
    condition: WeatherCondition


class Ride(BaseModel):
    person_id: int
    datetime: datetime.datetime
    start_parking_id: int
    end_parking_id: int
    speed: float  # km/h


class SimulationPlan(BaseModel):
    start_date: datetime.date
    end_date: datetime.date
    persons: list[Person]
    weather: list[DailyWeather]
    rides: list[Ride]
    parking: list[Parking]


class Planner:
    _fake: Faker
    _config: RidesConfig
    _logger: logging.Logger

    def __init__(self, fake: Faker, config: RidesConfig):
        self._fake = fake
        self._config = config
        self._logger = logging.getLogger(type(self).__name__)

    def plan_simulation(
        self,
        start_date: datetime.date,
        end_date: datetime.date,
        persons_count: int,
        parking_capacity: int,
        scooters_count: int,
        holidays: Collection[datetime.date] = (),
        festive_nights: Collection[datetime.date] = (),
    ) -> SimulationPlan:
        # Every stage has its own random sequence, so a change in one of them does not affect the independent ones
        self._logger.info("Planning parking")
        self._fake.seed_instance("parking")
        parking: list[Parking] = self.plan_parking(capacity=parking_capacity, scooters_count=scooters_count)
        self._logger.info("Planning persons")
        self._fake.seed_instance("persons")
        persons: list[Person] = self.plan_persons(
            parking=parking, season_start=start_date, season_end=end_date, count=persons_count
        )
        self._logger.info("Planning weather")
        self._fake.seed_instance("weather")
        weather: list[DailyWeather] = self.plan_weather(start_date=start_date, end_date=end_date)
        self._logger.info("Planning rides")
        self._fake.seed_instance("rides")
        rides: list[Ride] = self.plan_rides(
            persons=persons, historical_weather=weather, parking=parking, holidays=holidays
        )
        self._fake.seed_instance("festive rides")
        rides += self.plan_festive_rides(
            persons=persons, historical_weather=weather, parking=parking, festive_nights=festive_nights
        )
        rides.sort(key=lambda r: r.datetime)
        return SimulationPlan(
            start_date=start_date, end_date=end_date, persons=persons, weather=weather, rides=rides, parking=parking
        )

    def plan_persons(
        self, parking: list[Parking], season_start: datetime.date, season_end: datetime.date, count: int
    ) -> list[Person]:
        return [
            self._fake.person(parking=parking, season_start=season_start, season_end=season_end) for _ in range(count)
        ]

    def plan_parking(self, capacity: int, scooters_count: int) -> list[Parking]:
        parking: list[Parking] = [self._fake.parking(capacity) for _ in range(self._fake.total_parking_num())]
        places: list[Parking] = [p for p in parking for _ in range(capacity)]
        for p in self._fake.random.sample(places, scooters_count):
            p.scooters.append(self._fake.scooter())
        return parking

    def plan_weather(self, start_date: datetime.date, end_date: datetime.date) -> list[DailyWeather]:
        weather: list[DailyWeather] = []
        for day in range((end_date - start_date).days + 1):
            date: datetime.date = start_date + datetime.timedelta(days=day)
            condition: WeatherCondition = self._fake.weather()
            weather.append(DailyWeather(date=date, condition=condition))
        return weather

    def plan_rides(
        self,
        persons: list[Person],
        historical_weather: list[DailyWeather],
        parking: list[Parking],
        holidays: Collection[datetime.date] = (),
    ) -> list[Ride]:
        rides: list[Ride] = []
        for weather in historical_weather:
            date: datetime.date = weather.date
            weather_condition: WeatherCondition = weather.condition
            is_day_off: bool = date.weekday() >= 5 or date in holidays
            # A night continues after midnight, so the weekend nights start on Friday and Saturday
            is_weekend_night: bool = date.weekday() in (4, 5)
            end_hour: int = self._config.weekend_end_hour if is_weekend_night else self._config.weekday_end_hour
            for person in persons:
                if not person.is_active(date):
                    continue
                if is_day_off:
                    trip_chance: int = person.occasional_weekend_trip_chance
                    work_chance: int = person.work_trip_chance * self._config.weekend_work_chance // 100
                else:
                    trip_chance = person.occasional_workday_trip_chance
                    work_chance = person.work_trip_chance
                if self._fake.boolean(chance_of_getting_true=trip_chance) and not self._check_skip_trip(
                    person, weather_condition
                ):
                    dt: datetime.datetime = self._fake.datetime_within_day(date, end_hour=end_hour)
                    self._add_ride(rides, person, dt, parking)
                if self._fake.boolean(chance_of_getting_true=work_chance):
                    dt_work: datetime.datetime = self._fake.datetime_near(
                        self._datetime_from_hour(date, person.work_start_hour), std_seconds=self._config.work_trip_std_s
                    )
                    dt_home: datetime.datetime = self._fake.datetime_near(
                        self._datetime_from_hour(date, person.work_end_hour), std_seconds=self._config.work_trip_std_s
                    )
                    if not self._check_skip_trip(person, weather_condition):
                        self._add_ride(rides, person, dt_work, parking, person.home_parking_id, person.work_parking_id)
                    if not self._check_skip_trip(person, weather_condition):
                        self._add_ride(rides, person, dt_home, parking, person.work_parking_id, person.home_parking_id)
        return rides

    def plan_festive_rides(
        self,
        persons: list[Person],
        historical_weather: list[DailyWeather],
        parking: list[Parking],
        festive_nights: Collection[datetime.date],
    ) -> list[Ride]:
        """Additional late trips for fun"""
        rides: list[Ride] = []
        for weather in historical_weather:
            if weather.date not in festive_nights:
                continue
            for person in persons:
                if (
                    person.is_active(weather.date)
                    and self._fake.boolean(chance_of_getting_true=person.occasional_workday_trip_chance)
                    and not self._check_skip_trip(person, weather.condition)
                ):
                    dt: datetime.datetime = self._fake.datetime_within_day(
                        weather.date, start_hour=20, peak_hour=23, end_hour=self._config.weekend_end_hour
                    )
                    self._add_ride(rides, person, dt, parking)
        return rides

    def _add_ride(
        self,
        rides: list[Ride],
        person: Person,
        dt: datetime.datetime,
        parking: list[Parking],
        start_parking_id: int | None = None,
        end_parking_id: int | None = None,
    ):
        if start_parking_id is None:
            start_parking_id = self._fake.random_element(parking).id
        if end_parking_id is None:
            end_parking_id = self._fake.random_element(parking).id
        rides.append(
            Ride(
                person_id=person.id,
                datetime=dt,
                start_parking_id=start_parking_id,
                end_parking_id=end_parking_id,
                speed=person.speed_average * self._fake.random.gauss(mu=1, sigma=self._config.speed_std / 100),
            )
        )

    def _check_skip_trip(self, person: Person, weather: WeatherCondition) -> bool:
        if weather == WeatherCondition.RAIN:
            skip_trip_chance: int = self._config.rain_skip_chance
        else:
            skip_trip_chance = person.skip_trip_chance
        return self._fake.boolean(chance_of_getting_true=skip_trip_chance)

    @staticmethod
    def _datetime_from_hour(date: datetime.date, hour: float) -> datetime.datetime:
        return datetime.datetime.combine(date, datetime.datetime.min.time()) + datetime.timedelta(hours=hour)
