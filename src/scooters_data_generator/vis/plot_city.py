import folium
from networkx import MultiDiGraph
import osmnx as ox
from folium.plugins import MarkerCluster
from shapely.geometry import Polygon
from scooters_data_generator.city_utils import CityZone, ZoneParking


def plot_city_zone(city_zone: CityZone, file: str = 'city_zone.html'):
    zone_polygon: Polygon = city_zone.polygon
    parking: list[ZoneParking] = city_zone.parking

    print('Parking', len(parking))

    center = zone_polygon.centroid
    fm = folium.Map(location=(center.y, center.x), zoom_start=12)

    folium.Polygon(
        locations=[(lat, lon) for lon, lat in zone_polygon.exterior.coords], color='blue', fill=True, fill_color='cyan'
    ).add_to(fm)

    parking_cluster = MarkerCluster().add_to(fm)
    for p in parking:
        folium.Marker(p.coordinates, popup=str(p.id)).add_to(parking_cluster)

    fm.save(file)


def plot_city_graph(city_graph: MultiDiGraph, file: str = 'city_graph.png'):
    fig, _ = ox.plot_graph(city_graph, show=False, close=False)
    fig.savefig(file, dpi=300)
