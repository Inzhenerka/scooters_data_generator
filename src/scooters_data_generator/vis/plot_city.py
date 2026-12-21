import folium
from networkx import MultiDiGraph
import osmnx as ox
from folium.plugins import MarkerCluster
from shapely.geometry import Point, Polygon
from scooters_data_generator.city_utils import CityZone, ZoneParking


def get_city_center(city_zone: CityZone) -> Point:
    return city_zone.polygon.centroid


def plot_city_zone(city_zone: CityZone, file: str = 'city_zone.html'):
    zone_polygon: Polygon = city_zone.polygon
    parking: list[ZoneParking] = city_zone.parking

    print('Parking', len(parking))

    fm = folium.Map(location=zone_polygon.centroid.coords[0], zoom_start=12)

    folium.Polygon(
        locations=list(zone_polygon.exterior.coords), color='blue', fill=True, fill_color='cyan'
    ).add_to(fm)

    parking_cluster = MarkerCluster().add_to(fm)
    for p in parking:
        folium.Marker(p.coordinates, popup=str(p.id)).add_to(parking_cluster)

    fm.save(file)


def plot_city_graph(city_graph: MultiDiGraph, file: str = 'city_graph.png'):
    fig, ax = ox.plot_graph(city_graph, show=False, close=False)
    fig.savefig(file, dpi=300)
