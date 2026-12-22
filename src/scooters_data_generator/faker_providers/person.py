import datetime
import math
from collections import OrderedDict
from typing import Literal

import pandas as pd
from faker.providers import BaseProvider
from pydantic import BaseModel

from scooters_data_generator.faker_providers.parking import Parking
from scooters_data_generator.settings import PersonsConfig


class Person(BaseModel):
    id: int
    sex: Literal["F", "M"]
    birth_date: datetime.date
    first_name: str
    last_name: str
    phone: str
    promo_codes: int
    home_parking_id: int | None
    work_parking_id: int | None
    work_start_hour: float
    work_end_hour: float
    work_trip_chance: int  # 0 for those who do not commute
    occasional_workday_trip_chance: int
    occasional_weekend_trip_chance: int
    skip_trip_chance: int
    find_available_time_limit_s: int
    speed_average: float
    joined_on: datetime.date
    vacation_start: datetime.date
    vacation_end: datetime.date

    def is_active(self, date: datetime.date) -> bool:
        return self.joined_on <= date and not self.vacation_start <= date <= self.vacation_end


class PersonProvider(BaseProvider):
    def __init__(self, generator, names: pd.DataFrame, config: PersonsConfig):
        super().__init__(generator)
        self._person_id: int = 1
        self._names: dict[tuple[str, str], list[str]] = names.groupby(["origin", "kind"])["name"].apply(list).to_dict()
        self._name_origins: OrderedDict[str, int] = OrderedDict(config.name_origins)
        self._config: PersonsConfig = config

    def person(self, parking: list[Parking], season_start: datetime.date, season_end: datetime.date) -> Person:
        sex: Literal["F", "M"] = self.random_element(["F", "M"])
        origin: str = self.random_elements(self._name_origins, length=1, use_weighting=True)[0]
        first_name: str = self.random_element(self._names[origin, "male" if sex == "M" else "female"])
        last_name: str = self.random_element(self._names[origin, "last"])
        # Replaced after the random choice, so that other persons do not depend on the special ones
        if self._person_id in self._config.special:
            sex, first_name, last_name = self._config.special[self._person_id]
        is_teenager: bool = self.generator.boolean(chance_of_getting_true=self._config.teenager_chance)
        age: int = self.random_int(14, 17) if is_teenager else self._age(18, 99)
        # The age in the profile is not always true
        claimed_age: int = max(age, 18)
        if self.generator.boolean(chance_of_getting_true=self._config.joker_chance):
            claimed_age = self.random_int(98, 100)
        if 18 <= age < 65 and self.generator.boolean(chance_of_getting_true=self._config.commuter_chance):
            work_trip_chance: int = self.random_int(30, 100)
            home: Parking = self.random_element(parking)
            # Nobody needs a scooter to get to work nearby
            work: Parking = self.random_element([p for p in parking if p.id != home.id and p.id not in home.neighbors])
            home_parking_id: int | None = home.id
            work_parking_id: int | None = work.id
        else:
            work_trip_chance = 0
            home_parking_id = None
            work_parking_id = None
        # Most people rarely ride for fun, and a few do it almost every day
        occasional_trip_chance: float = self.generator.random.lognormvariate(
            mu=math.log(self._config.occasional_trip_chance), sigma=1.1
        )
        if is_teenager:
            occasional_trip_chance *= 2  # school holidays
        season_days: int = (season_end - season_start).days
        is_newcomer: bool = self.generator.boolean(chance_of_getting_true=self._config.newcomer_chance)
        joined_day: int = self.random_int(0, season_days // 2) if is_newcomer else 0
        # Vacations are most frequent in the last third of the season, in August
        vacation_day: int = int(self.generator.random.gauss(mu=season_days * 0.7, sigma=season_days * 0.2))
        vacation_start: datetime.date = season_start + datetime.timedelta(days=vacation_day)
        person_id = self._person_id
        self._person_id += 1
        return Person(
            id=person_id,
            sex=sex,
            birth_date=self._birth_date(claimed_age, season_start),
            first_name=first_name,
            last_name=last_name,
            phone=self.generator.unique.numerify(self._config.phone_mask),
            promo_codes=self.random_int(0, 3),
            home_parking_id=home_parking_id,
            work_parking_id=work_parking_id,
            # Some people start early to have trips before 7:00 on the first day of the season
            work_start_hour=round(self.generator.random.triangular(6.5, 10, 8.5), 2),
            work_end_hour=round(self.generator.random.triangular(16, 20, 18), 2),
            work_trip_chance=work_trip_chance,
            occasional_workday_trip_chance=min(int(occasional_trip_chance), 100),
            occasional_weekend_trip_chance=min(int(occasional_trip_chance * 1.6), 100),
            skip_trip_chance=self.randomize_nb_elements(10),
            find_available_time_limit_s=self.random_int(0, 10 * 60),
            speed_average=self.random_int(700, 1500) / 100 * (1 - (age - 18) / 200),  # older people ride slower
            joined_on=season_start + datetime.timedelta(days=joined_day),
            vacation_start=vacation_start,
            vacation_end=vacation_start + datetime.timedelta(days=self.random_int(7, 21)),
        )

    def _birth_date(self, age: int, season_start: datetime.date) -> datetime.date:
        """Random birthday of a person who reaches the age in the year of the season"""
        birth_year: int = season_start.year - age
        # The service is available from 18, so the youngest users have their birthday before the season
        last_date = season_start.replace(year=birth_year) if age == 18 else datetime.date(birth_year, 12, 31)
        # Without a time zone the result depends on the settings of the computer
        first_date = datetime.date(birth_year, 1, 1)
        return self.generator.date_time_between_dates(first_date, last_date, tzinfo=datetime.UTC).date()

    def _age(self, age_min: int, age_max: int) -> int:
        """Most people are 20-40 years old, and the number of older ones gradually decreases"""
        return min(age_min + int(self.generator.random.gammavariate(alpha=2, beta=8)), age_max)
