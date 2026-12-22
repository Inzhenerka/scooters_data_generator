from collections import OrderedDict
from typing import Literal
import math
import datetime
import pandas as pd
from faker.providers import BaseProvider
from pydantic import BaseModel
from scooters_data_generator.faker_providers.parking import Parking


class Person(BaseModel):
    id: int
    sex: Literal['F', 'M']
    birth_date: datetime.date
    first_name: str
    last_name: str
    phone: str
    promo_codes: int
    work_trips: bool
    home_parking_id: int | None
    work_parking_id: int | None
    work_start_hour: float
    work_end_hour: float
    occasional_workday_trip_chance: int
    occasional_weekend_trip_chance: int
    skip_trip_chance: int
    find_available_time_limit_s: int
    speed_average: float


class PersonProvider(BaseProvider):

    def __init__(
            self,
            generator,
            names: pd.DataFrame,
            name_origins: dict[str, int],
            special_persons: dict[int, tuple[Literal['F', 'M'], str, str]],
            phone_mask: str
    ):
        super().__init__(generator)
        self._person_id: int = 1
        self._names: dict[tuple[str, str], list[str]] = names.groupby(['origin', 'kind'])['name'].apply(list).to_dict()
        self._name_origins: OrderedDict[str, int] = OrderedDict(name_origins)
        self._special_persons = special_persons
        self._phone_mask: str = phone_mask

    def person(self, parking: list[Parking], base_year: int) -> Person:
        sex: Literal['F', 'M'] = self.random_element(['F', 'M'])
        origin: str = self.random_elements(self._name_origins, length=1, use_weighting=True)[0]
        first_name: str = self.random_element(self._names[origin, 'male' if sex == 'M' else 'female'])
        last_name: str = self.random_element(self._names[origin, 'last'])
        # Replaced after the random choice, so that other persons do not depend on the special ones
        if self._person_id in self._special_persons:
            sex, first_name, last_name = self._special_persons[self._person_id]
        work_trips: bool = self.generator.boolean(chance_of_getting_true=30)
        if work_trips:
            work_parking_id: int | None = self.random_element(parking).id
            home_parking_id: int | None = self.random_element(parking).id
        else:
            work_parking_id = None
            home_parking_id = None
        age: int = self._age(18, 99)
        birth_date: datetime.date = self._birth_date(age, base_year)
        person_id = self._person_id
        self._person_id += 1
        return Person(
            id=person_id,
            sex=sex,
            birth_date=birth_date,
            first_name=first_name,
            last_name=last_name,
            phone=self.generator.unique.numerify(self._phone_mask),
            promo_codes=self.random_int(0, 3),
            work_trips=work_trips,
            home_parking_id=home_parking_id,
            work_parking_id=work_parking_id,
            work_start_hour=self.random_int(800, 1000) / 100,
            work_end_hour=self.random_int(1700, 1900) / 100,
            occasional_workday_trip_chance=self.randomize_nb_elements(10),
            occasional_weekend_trip_chance=self.random_int(0, 20),
            skip_trip_chance=self.randomize_nb_elements(10),
            find_available_time_limit_s=self.random_int(0, 10 * 60),
            speed_average=self.random_int(500, 1500) / 100
        )

    def _birth_date(self, age: int, base_year: int) -> datetime.date:
        date: datetime.date = self.generator.date_object(end_datetime=datetime.datetime(base_year, 1, 1))
        return date - datetime.timedelta(days=(date.year - base_year + age) * 365)

    def _age(self, age_min: int, age_max: int) -> int:
        p = math.exp(-self.generator.random.uniform(0, 5))
        # Map this probability linearly to the age range
        age: int = int(p * (age_max - age_min + 1) + age_min)
        # Return the age, ensuring it falls within the desired range
        return max(min(age, age_max), age_min)
