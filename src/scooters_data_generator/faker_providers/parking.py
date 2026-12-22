from faker.providers import BaseProvider
from pydantic import BaseModel

from scooters_data_generator.city_utils import ZoneParking
from scooters_data_generator.faker_providers.scooter import Scooter


class Parking(BaseModel):
    id: int
    coordinates: tuple[float, float]
    graph_node: int
    capacity: int
    scooters: list[Scooter]
    neighbors: dict[int, float]


class ParkingProvider(BaseProvider):
    def __init__(self, generator, zone_parking: list[ZoneParking]):
        super().__init__(generator)
        self._total_parking_num: int = len(zone_parking)
        self._available_parking = zone_parking.copy()

    def parking(self, capacity: int) -> Parking:
        if not self._available_parking:
            raise ValueError("No available coordinates left for new parking.")
        zone_parking: ZoneParking = self._available_parking.pop(self.random_int(0, len(self._available_parking) - 1))
        return Parking(
            id=zone_parking.id,
            coordinates=zone_parking.coordinates,
            graph_node=zone_parking.graph_node,
            capacity=capacity,
            scooters=[],
            neighbors=zone_parking.neighbors,
        )

    def total_parking_num(self) -> int:
        return self._total_parking_num
