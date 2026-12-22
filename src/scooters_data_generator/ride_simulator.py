import datetime
import logging
import random
from collections.abc import Generator

from pydantic import BaseModel
from simpy import Environment, Event

from scooters_data_generator.city_utils import CityZone, get_node_distances
from scooters_data_generator.faker_providers.parking import Parking
from scooters_data_generator.faker_providers.person import Person
from scooters_data_generator.faker_providers.scooter import Scooter
from scooters_data_generator.planner import Ride, SimulationPlan

# Even an available scooter takes some time to choose, and without it the person checks the map again and again
SEARCH_INTERVAL_S = 10
# Slower than usual, because the distance is measured in a straight line
WALKING_SPEED_M_S = 1.2
# After a ride people do something else for a while, so they cannot appear in another part of the city at once
BREAK_AFTER_RIDE_S = 15 * 60


class RideDetails(BaseModel):
    id: int
    person_id: int
    scooter_id: int
    start_parking_id: int
    end_parking_id: int
    desired_start_datetime: datetime.datetime
    start_datetime: datetime.datetime
    end_datetime: datetime.datetime
    distance_m: float
    duration_s: int
    promo_code: bool


class CanceledRide(BaseModel):
    person_id: int
    start_parking_id: int
    start_datetime: datetime.datetime
    cancel_datetime: datetime.datetime


class SimulationState(BaseModel):
    start_datetime: datetime.datetime
    parking: dict[int, Parking]
    persons: dict[int, Person]
    scooters: dict[int, Scooter]
    ride_details: list[RideDetails] = []
    cancelled_rides: list[CanceledRide] = []


class RideSimulator:
    _env: Environment
    _state: SimulationState
    _distances: dict[tuple[int, int], float]
    _busy_persons: set[int]
    _random: random.Random
    _logger: logging.Logger

    def __init__(self):
        self._logger = logging.getLogger(type(self).__name__)

    def simulate_rides(self, plan: SimulationPlan, city_zone: CityZone) -> SimulationState:
        self._state = SimulationState(
            start_datetime=datetime.datetime.combine(plan.start_date, datetime.time()),
            parking={p.id: p for p in plan.parking},
            persons={p.id: p for p in plan.persons},
            scooters={s.id: s for p in plan.parking for s in p.scooters},
        )
        self._logger.info("Loaded %d parking, %d persons", len(plan.parking), len(plan.persons))
        self._distances = get_node_distances(city_zone.graph, {p.graph_node for p in plan.parking})
        self._busy_persons = set()
        self._random = random.Random(0)
        self._env = Environment()
        self._env.process(self._start_rides(plan.rides))
        season_length: datetime.timedelta = plan.end_date - plan.start_date + datetime.timedelta(days=1)
        self._env.run(until=season_length.total_seconds())
        return self._state

    def _start_rides(self, rides: list[Ride]) -> Generator[Event]:
        for ride in rides:
            yield self._env.timeout((ride.datetime - self._get_current_datetime()).total_seconds())
            # Nobody can ride two scooters at the same time
            if ride.person_id not in self._busy_persons:
                self._env.process(self._simulate_ride(ride))

    def _simulate_ride(self, ride: Ride) -> Generator[Event]:
        """The whole ride of a person: search for a scooter, trip and break"""
        self._busy_persons.add(ride.person_id)
        person: Person = self._state.persons[ride.person_id]
        desired_start_datetime: datetime.datetime = self._get_current_datetime()
        desired_parking: Parking = self._state.parking[ride.start_parking_id]
        start_parking: Parking | None = yield from self._find_parking_with_scooter(
            desired_parking, time_limit_s=person.find_available_time_limit_s
        )
        if start_parking is None:
            self._state.cancelled_rides.append(
                CanceledRide(
                    person_id=person.id,
                    start_parking_id=desired_parking.id,
                    start_datetime=desired_start_datetime,
                    cancel_datetime=self._get_current_datetime(),
                )
            )
        else:
            # The scooter is reserved while the person is walking to it
            scooter: Scooter = self._choose_scooter(start_parking.scooters)
            start_parking.scooters.remove(scooter)
            walk_distance_m: float = desired_parking.neighbors.get(start_parking.id, 0)
            yield self._env.timeout(int(walk_distance_m / WALKING_SPEED_M_S))
            end_parking: Parking = self._find_parking_for_scooter(self._state.parking[ride.end_parking_id])
            distance_m: float = self._distances[start_parking.graph_node, end_parking.graph_node]
            duration_s: int = int(distance_m / (ride.speed * 1000 / 3600))
            start_datetime: datetime.datetime = self._get_current_datetime()
            use_promo_code: bool = person.promo_codes > 0
            if use_promo_code:
                person.promo_codes -= 1
            self._state.ride_details.append(
                RideDetails(
                    id=len(self._state.ride_details) + 1,
                    person_id=person.id,
                    scooter_id=scooter.id,
                    start_parking_id=start_parking.id,
                    end_parking_id=end_parking.id,
                    desired_start_datetime=desired_start_datetime,
                    start_datetime=start_datetime,
                    end_datetime=start_datetime + datetime.timedelta(seconds=duration_s),
                    distance_m=distance_m,
                    duration_s=duration_s,
                    promo_code=use_promo_code,
                )
            )
            yield self._env.timeout(duration_s)
            scooter.distance_m += distance_m
            end_parking.scooters.append(scooter)
            yield self._env.timeout(BREAK_AFTER_RIDE_S)
        self._busy_persons.remove(person.id)

    def _find_parking_with_scooter(self, parking: Parking, time_limit_s: int) -> Generator[Event, None, Parking | None]:
        """Desired parking or the closest neighbor, None if no scooter appears until the person loses patience"""
        options: list[Parking] = [parking, *self._get_neighbors(parking)]
        deadline: float = self._env.now + time_limit_s
        while True:
            yield self._env.timeout(SEARCH_INTERVAL_S)
            for option in options:
                if option.scooters:
                    return option
            if self._env.now >= deadline:
                return None

    def _choose_scooter(self, scooters: list[Scooter]) -> Scooter:
        """People take popular models more often, but not always"""
        [scooter] = self._random.choices(scooters, weights=[s.popularity for s in scooters])
        return scooter

    def _find_parking_for_scooter(self, parking: Parking) -> Parking:
        """Desired parking or the closest neighbor with a free place, if there is one"""
        for option in [parking, *self._get_neighbors(parking)]:
            if len(option.scooters) < option.capacity:
                return option
        return parking

    def _get_neighbors(self, parking: Parking) -> list[Parking]:
        return [self._state.parking[parking_id] for parking_id in parking.neighbors]

    def _get_current_datetime(self) -> datetime.datetime:
        return self._state.start_datetime + datetime.timedelta(seconds=self._env.now)
