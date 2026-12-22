from faker.providers import BaseProvider
from pydantic import BaseModel


class Scooter(BaseModel):
    id: int
    hardware_id: str
    popularity: int
    distance_m: float


class ScooterProvider(BaseProvider):
    def __init__(self, generator, popularity: dict[str, int]):
        super().__init__(generator)
        self.popularity = popularity  # by hardware id
        self.scooter_id: int = 1

    def scooter(self) -> Scooter:
        hardware_id = self.random_element(list(self.popularity))
        mileage = self.generator.random.uniform(0, 100)
        scooter_id: int = self.scooter_id
        self.scooter_id += 1
        return Scooter(
            id=scooter_id, hardware_id=hardware_id, popularity=self.popularity[hardware_id], distance_m=mileage
        )
