import datetime
from typing import Literal
from pydantic import BaseModel


class Tariff(BaseModel):
    day: float
    night: float
    day_start_hour: int = 6
    night_start_hour: int = 22


class CityConfig(BaseModel):
    regions: list[str | dict[str, str]]  # OpenStreetMap place queries
    timezone: str
    season_start: datetime.date
    season_end: datetime.date  # inclusive
    phone_mask: str
    persons_count: int
    name_origins: dict[str, int]  # shares of name groups from names.csv
    special_persons: dict[int, tuple[Literal['F', 'M'], str, str]]  # Easter eggs: person ID -> sex and name
    parking_count: int
    hotspots: dict[tuple[float, float], int]  # extra parking lots at popular places
    tariff: Tariff


CITY = CityConfig(
    regions=[f'Paris {n}{"er" if n == 1 else "e"} Arrondissement, Paris, France' for n in range(1, 12)],
    timezone='Europe/Paris',
    season_start=datetime.date(2023, 6, 1),
    season_end=datetime.date(2023, 8, 31),
    phone_mask='+3363998####',  # numbers reserved for fiction in France
    persons_count=1000,
    name_origins={
        'french': 50,
        'maghrebi': 15,
        'west_african': 10,
        'british': 7,
        'italian': 6,
        'spanish': 6,
        'german': 6,
    },
    special_persons={
        2: ('M', 'Danila', 'Katalkin'),
        100: ('M', 'Anton', 'Umny'),
        404: ('F', 'Anna', 'Karenina'),
        555: ('M', 'Pavel', 'Kousmichoff'),
        777: ('F', 'Masha', 'Medvedeva'),
    },
    parking_count=300,
    hotspots={
        (48.8584, 2.2945): 7,  # Eiffel Tower
        (48.8606, 2.3376): 5,  # Louvre
        (48.8809, 2.3553): 4,  # Gare du Nord
        (48.8532, 2.3692): 3,  # Bastille
        (48.8675, 2.3638): 3,  # Republique
    },
    tariff=Tariff(day=0.2, night=0.1)
)
