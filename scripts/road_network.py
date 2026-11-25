"""Road-network distances between bus stops (replaces straight-line x 1.35).

Source: data/map/tu_rangsit_drive.graphml, the OpenStreetMap "drive" network of the campus saved with OSMnx
(footways, paths, pedestrian streets and cycleways are not in it). Edges a shuttle may not use are removed:
access = private / no, and motorway / trunk roads (outside campus).

Every stop is snapped onto a DIRECTED road edge, not onto a node:
  - the nearest edge within MAX_SNAP_M metres of the stop pin; if stops.csv gives the stop's road name,
    only edges of that road are used (so a stop is not snapped onto a side lane or car-park road nearby);
  - Thailand drives on the LEFT, so a stop on the left of the edge direction u->v is served by buses driving
    u->v. Stops on opposite sides of a two-way road therefore sit on opposite directed edges and a bus needs
    a real way round (turning at a junction) to get from one to the other;
  - on a one-way road the only direction is used whatever the side (recorded as "right of one-way").
Distance a -> b (metres):
  same directed edge and b further along: offset_b - offset_a
  otherwise: (rest of a's edge) + shortest path (edge "length") from a's edge end to b's edge start + offset_b
D[a][b] is not assumed equal to D[b][a]. No path -> inf (never 0).
Turn restrictions are not in the graph: a bus may turn back at any junction or dead end, not mid-road.

Run:  python3 scripts/road_network.py     (builds data/clean/stop_mapping.csv and road_distance_km.csv,
                                           then prints the checks)
"""
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import networkx as nx
import numpy as np
import osmnx as ox
import pandas as pd
from pyproj import Transformer
from shapely.geometry import LineString, Point
from shapely.ops import substring

ROOT = Path(__file__).resolve().parents[1]
GRAPH = ROOT / "data" / "map" / "tu_rangsit_drive.graphml"
RAW, CLEAN = ROOT / "data" / "raw", ROOT / "data" / "clean"
MAX_SNAP_M = 30.0                 # a stop pin further than this from any usable road is reported, not used
LEFT_HAND_TRAFFIC = True          # Thailand
BAD_ACCESS = {"private", "no"}
BAD_HIGHWAY = {"motorway", "motorway_link", "trunk", "trunk_link"}


def _as_list(v):
    return v if isinstance(v, list) else [v]


@dataclass(frozen=True)
class Snap:
    stop: str
    u: int
    v: int
    key: int
    offset_m: float               # metres from u along the edge to the stop
    length_m: float               # edge length
    snap_m: float                 # pin -> road
    side: str                     # "left" / "right" of the travel direction u -> v
    road: str
    highway: str
    oneway: bool
    lat: float
    lon: float


class RoadNet:
    def __init__(self, path=GRAPH):
        G = ox.load_graphml(path)
        drop = [(u, v, k) for u, v, k, d in G.edges(keys=True, data=True)
                if set(map(str, _as_list(d.get("access")))) & BAD_ACCESS
                or set(map(str, _as_list(d.get("highway")))) & BAD_HIGHWAY]
        G.remove_edges_from(drop)
        G.remove_nodes_from([n for n in list(G) if G.degree(n) == 0])
        self.removed = len(drop)
        self.G = G
        Gp = ox.project_graph(G)
        self.crs = Gp.graph["crs"]
        self.edges = ox.graph_to_gdfs(Gp, nodes=False, fill_edge_geometry=True)
        self.to_xy = Transformer.from_crs("EPSG:4326", self.crs, always_xy=True)
        self._sp = {}

    # ------------------------------------------------------------ snapping
    def candidates(self, lat, lon, road=None):
        """Directed edges near the pin: (distance m, u, v, key, offset along edge m, side)."""
        p = Point(*self.to_xy.transform(lon, lat))
        d = self.edges.distance(p)
        near = d[d <= MAX_SNAP_M]
        if road and isinstance(road, str) and not road.startswith("@"):
            named = [i for i in near.index
                     if any(str(n).strip() == road.strip() for n in _as_list(self.edges.at[i, "name"]))]
            if named:
                near = near.loc[named]
        out = []
        for (u, v, k), dist in near.sort_values().items():
            g = self.edges.at[(u, v, k), "geometry"]
            t = g.project(p)
            a, b = g.interpolate(max(t - 1, 0)), g.interpolate(min(t + 1, g.length))
            cross = (b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x)
            length = float(self.G.edges[u, v, k]["length"])
            out.append((float(dist), u, v, k, t / g.length * length if g.length else 0.0,
                        "left" if cross > 0 else "right"))
        return out

    def _snap_from(self, stop, lat, lon, c):
        dist, u, v, k, off, side = c
        e = self.G.edges[u, v, k]
        return Snap(stop, u, v, k, off, float(e["length"]), dist, side,
                    "|".join(map(str, _as_list(e.get("name", "")))).replace("nan", ""),
                    "|".join(map(str, _as_list(e.get("highway")))), bool(e.get("oneway")), lat, lon)

    def snap_stop(self, stop, lat, lon, road=None):
        """The directed edge a bus serving this stop drives on (left-hand traffic), or None if too far."""
        cands = self.candidates(lat, lon, road)
        if not cands:
            return None
        best = cands[0][0]
        same_way = [c for c in cands if c[0] <= best + 0.5]          # both directions of the nearest road
        kerb = "left" if LEFT_HAND_TRAFFIC else "right"
        pick = next((c for c in same_way if c[5] == kerb), None)
        if pick is None:                                             # only one direction: a one-way road
            pick = same_way[0]
        return self._snap_from(stop, lat, lon, pick)

    def snap_any_direction(self, stop, lat, lon, road=None):
        """Both directions of the nearest road (for route shape points that are not stops)."""
        cands = self.candidates(lat, lon, road)
        if not cands:
            return []
        best = cands[0][0]
        return [self._snap_from(stop, lat, lon, c) for c in cands if c[0] <= best + 0.5]

    # ------------------------------------------------------------ distances
    def _from(self, node):
        if node not in self._sp:
            self._sp[node] = nx.single_source_dijkstra_path_length(self.G, node, weight="length")
        return self._sp[node]

    def dist_m(self, a: Snap, b: Snap):
        if (a.u, a.v, a.key) == (b.u, b.v, b.key) and b.offset_m >= a.offset_m - 1e-6:
            return b.offset_m - a.offset_m
        mid = self._from(a.v).get(b.u)
        if mid is None:
            return math.inf
        return (a.length_m - a.offset_m) + mid + b.offset_m

    def path(self, a: Snap, b: Snap):
        """Road nodes driven from a to b (for checking by hand)."""
        if (a.u, a.v, a.key) == (b.u, b.v, b.key) and b.offset_m >= a.offset_m:
            return [a.u, a.v]
        return [a.u] + nx.shortest_path(self.G, a.v, b.u, weight="length") + [b.v]

    def edge_geom(self, u, v, key=None):
        """Shape of the directed road edge u -> v as (lon, lat), drawn from u to v (shortest parallel edge if no key)."""
        d = self.G.edges[u, v, key] if key is not None else min(self.G[u][v].values(), key=lambda e: e["length"])
        if "geometry" in d:
            return d["geometry"]
        return LineString([(self.G.nodes[u]["x"], self.G.nodes[u]["y"]), (self.G.nodes[v]["x"], self.G.nodes[v]["y"])])

    def leg_lonlat(self, a: Snap, b: Snap):
        """(lon, lat) points of the road driven from stop a to stop b, same rule as dist_m (for drawing maps)."""
        ga, fa = self.edge_geom(a.u, a.v, a.key), (a.offset_m / a.length_m if a.length_m else 0)
        gb, fb = self.edge_geom(b.u, b.v, b.key), (b.offset_m / b.length_m if b.length_m else 0)
        if (a.u, a.v, a.key) == (b.u, b.v, b.key) and b.offset_m >= a.offset_m:
            return list(substring(ga, fa, fb, normalized=True).coords)
        pts = list(substring(ga, fa, 1, normalized=True).coords)
        nodes = nx.shortest_path(self.G, a.v, b.u, weight="length")
        for x, y in zip(nodes, nodes[1:]):
            pts += list(self.edge_geom(x, y).coords)
        return pts + list(substring(gb, 0, fb, normalized=True).coords)

    def path_roads(self, nodes):
        """Road names along a node path, consecutive repeats merged."""
        out = []
        for x, y in zip(nodes, nodes[1:]):
            e = min(self.G[x][y].values(), key=lambda d: d["length"])
            n = "|".join(map(str, _as_list(e.get("name", "(no name)")))).replace("nan", "(no name)")
            n = f"{n} [{e.get('highway')}]"
            if not out or out[-1] != n:
                out.append(n)
        return out


@lru_cache(maxsize=1)
def net():
    return RoadNet()


def stop_table():
    return pd.read_csv(RAW / "stops.csv").set_index("id")


def point_snaps(points=None):
    """Snap of every model point (dorm stops, buildings' bus stops, depot) from points.csv."""
    points = pd.read_csv(CLEAN / "points.csv") if points is None else points
    stops, rn = stop_table(), net()
    out = {}
    for r in points.itertuples():
        road = stops.at[r.stop_id, "road"] if r.stop_id in stops.index else None
        s = rn.snap_stop(r.stop_id, r.stop_lat, r.stop_lon, road if isinstance(road, str) else None)
        out[r.point_id] = s
    return out


def build(points=None):
    """Write data/clean/stop_mapping.csv and road_distance_km.csv. Returns (mapping, km matrix)."""
    points = pd.read_csv(CLEAN / "points.csv") if points is None else points
    snaps = point_snaps(points)
    missing = [p for p, s in snaps.items() if s is None]
    if missing:
        raise SystemExit(f"stops further than {MAX_SNAP_M} m from any usable road: {missing} (need checking)")
    rn = net()
    rows = []
    for p, s in snaps.items():
        rows.append(dict(point_id=p, stop_id=s.stop, stop_lat=s.lat, stop_lon=s.lon, edge_u=s.u, edge_v=s.v,
                         edge_key=s.key, road=s.road, highway=s.highway, oneway=s.oneway, side=s.side,
                         snap_m=round(s.snap_m, 1), offset_m=round(s.offset_m, 1), edge_length_m=round(s.length_m, 1)))
    mapping = pd.DataFrame(rows)
    ids = list(points["point_id"])
    km = pd.DataFrame([[rn.dist_m(snaps[a], snaps[b]) / 1000 if a != b else 0.0 for b in ids] for a in ids],
                      index=ids, columns=ids).round(4)
    mapping.to_csv(CLEAN / "stop_mapping.csv", index=False)
    km.to_csv(CLEAN / "road_distance_km.csv")
    return mapping, km


def haversine_km(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(h))


if __name__ == "__main__":
    rn = net()
    print(f"graph: {len(rn.G)} nodes, {rn.G.number_of_edges()} directed edges "
          f"({rn.removed} removed: access private/no or motorway/trunk); "
          f"strongly connected: {nx.is_strongly_connected(rn.G)}")
    mapping, km = build()
    print(mapping.to_string(index=False))
    print("\nroad km (row -> column):")
    print(km.round(2).to_string())
    print("unreachable pairs:", int(np.isinf(km.to_numpy()).sum()))
