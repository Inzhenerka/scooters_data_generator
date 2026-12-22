from scooters_data_generator.data_manager import DataManager
from scooters_data_generator.ride_simulator import SimulationState, Scooter
from scooters_data_generator.planner import SimulationPlan

dm = DataManager()
plan: SimulationPlan = dm.load_pickle('simulation_plan.pickle')
state: SimulationState = dm.load_pickle('sim_state.pickle')
scooters: list[Scooter] = []
for p in plan.parking:
    scooters.extend(p.scooters)
print(f'Scooters: {len(scooters)}')
parking = sorted(state.parking.values(), key=lambda x: len(x.scooters), reverse=False)
for p in parking:
    print(f'Parking {p.id} has {len(p.scooters)} scooters')
