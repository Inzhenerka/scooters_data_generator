import datetime
import logging
from collections.abc import Sequence
from enum import IntEnum
from importlib.metadata import version
from typing import Literal
from zoneinfo import ZoneInfo

import pandas as pd
from faker import Faker
from pydantic import BaseModel

from scooters_data_generator.data_manager import DataManager
from scooters_data_generator.planner import DailyWeather, SimulationPlan
from scooters_data_generator.ride_simulator import SimulationState
from scooters_data_generator.settings import Tariff


class Trip(BaseModel):
    id: int
    user_id: int
    scooter_hw_id: str
    started_at: datetime.datetime
    finished_at: datetime.datetime
    start_lat: float
    start_lon: float
    finish_lat: float
    finish_lon: float
    distance: float
    price: int


class Payment(BaseModel):
    id: int
    trip_id: int
    price: int
    tariff: int
    promo: bool


class User(BaseModel):
    id: int
    first_name: str
    last_name: str | None
    phone: str
    sex: Literal["F", "M"] | None
    birth_date: datetime.date


class EventType(IntEnum):
    START_SEARCH = 0
    BOOK_SCOOTER = 1
    RELEASE_SCOOTER = 2
    CANCEL_SEARCH = 3


class Event(BaseModel):
    user_id: int
    timestamp: datetime.datetime
    type_id: int


class DatasetBuilder:
    _data_manager: DataManager
    _fake: Faker
    _timezone: ZoneInfo
    _logger: logging.Logger

    def __init__(self, data_manager: DataManager, fake: Faker, timezone: str):
        self._data_manager = data_manager
        self._fake = fake
        self._timezone = ZoneInfo(timezone)
        self._logger = logging.getLogger(type(self).__name__)

    def prepare_data(self, state_file: str, plan_file: str, tariff: Tariff):
        self._logger.info("Loading state from %s", state_file)
        state: SimulationState = self._data_manager.load_pickle(state_file)
        self._logger.info("Loading plan from %s", plan_file)
        plan: SimulationPlan = self._data_manager.load_pickle(plan_file)
        self._logger.info("Preparing trips and payments")
        trips, payments = self._prepare_trips_and_payments(state, tariff=tariff)
        self._dump_models_to_parquet(trips, "trips.parquet")
        self._dump_models_to_parquet(payments, "payments.parquet")
        self._logger.info("Preparing users")
        users: list[User] = self._prepare_users(state)
        self._dump_models_to_parquet(users, "users.parquet")
        self._logger.info("Preparing events")
        events: list[Event] = self._prepare_events(state)
        self._dump_models_to_parquet(events, "events.parquet")
        self._logger.info("Preparing database")
        self._data_manager.dump_duckdb(
            {"trips": "trips.parquet", "users": "users.parquet", "events": "events.parquet"},
            schema="scooters_raw",
            file_name="scooters.duckdb",
        )
        self._logger.info("Preparing weather")
        self._dump_weather(plan.weather)
        self._data_manager.dump_text(version("scooters_data_generator") + "\n", "version.txt")

    def _prepare_trips_and_payments(self, state: SimulationState, tariff: Tariff) -> tuple[list[Trip], list[Payment]]:
        trips: list[Trip] = []
        payments: list[Payment] = []
        for r in state.ride_details:
            trip_start_hour: int = r.start_datetime.hour
            if tariff.day_start_hour <= trip_start_hour < tariff.night_start_hour:
                tariff_price: float = tariff.day
            else:
                tariff_price = tariff.night
            if r.promo_code:
                price: int = 0
            else:
                price = int(r.duration_s / 60 * tariff_price * 100)
            trip = Trip(
                id=r.id,
                user_id=r.person_id,
                scooter_hw_id=state.scooters[r.scooter_id].hardware_id,
                started_at=r.start_datetime.replace(tzinfo=self._timezone),
                finished_at=r.end_datetime.replace(tzinfo=self._timezone),
                start_lat=state.parking[r.start_parking_id].coordinates[0],
                start_lon=state.parking[r.start_parking_id].coordinates[1],
                finish_lat=state.parking[r.end_parking_id].coordinates[0],
                finish_lon=state.parking[r.end_parking_id].coordinates[1],
                distance=r.distance_m,
                price=price,
            )
            payment = Payment(
                id=len(payments) + 1, trip_id=r.id, price=price, tariff=round(tariff_price * 100), promo=r.promo_code
            )
            trips.append(trip)
            payments.append(payment)
        return trips, payments

    def _prepare_users(self, state: SimulationState) -> list[User]:
        users: list[User] = []
        for p in state.persons.values():
            sex: Literal["F", "M"] | None = p.sex if self._fake.boolean(chance_of_getting_true=90) else None
            last_name: str | None = p.last_name if self._fake.boolean(chance_of_getting_true=60) else None
            user = User(
                id=p.id, first_name=p.first_name, last_name=last_name, phone=p.phone, sex=sex, birth_date=p.birth_date
            )
            users.append(user)
        return users

    def _prepare_events(self, state: SimulationState) -> list[Event]:
        events: list[Event] = []
        for r in state.ride_details:
            events.append(
                Event(
                    user_id=r.person_id,
                    timestamp=self._to_utc(r.desired_start_datetime),
                    type_id=EventType.START_SEARCH,
                )
            )
            events.append(
                Event(user_id=r.person_id, timestamp=self._to_utc(r.start_datetime), type_id=EventType.BOOK_SCOOTER)
            )
            events.append(
                Event(user_id=r.person_id, timestamp=self._to_utc(r.end_datetime), type_id=EventType.RELEASE_SCOOTER)
            )
        for cr in state.cancelled_rides:
            events.append(
                Event(user_id=cr.person_id, timestamp=self._to_utc(cr.start_datetime), type_id=EventType.START_SEARCH)
            )
            events.append(
                Event(user_id=cr.person_id, timestamp=self._to_utc(cr.cancel_datetime), type_id=EventType.CANCEL_SEARCH)
            )
        # Introduce duplicates
        num_duplicates: int = int(len(events) * 0.05)
        events_to_duplicate = self._fake.random.choices(events, k=num_duplicates)
        events.extend(events_to_duplicate)
        return sorted(events, key=lambda e: e.timestamp)

    def _to_utc(self, local_datetime: datetime.datetime) -> datetime.datetime:
        return local_datetime.replace(tzinfo=self._timezone).astimezone(datetime.UTC).replace(tzinfo=None)

    def _dump_weather(self, weather: list[DailyWeather]):
        df = pd.DataFrame([w.model_dump() for w in weather])
        self._data_manager.dump_json(df, "weather.json")

    def _dump_models_to_parquet(self, data: Sequence[BaseModel], file_name: str):
        data_dict: list[dict] = [d.model_dump() for d in data]
        df = pd.DataFrame(data_dict)
        self._data_manager.dump_parquet(df, file_name)
