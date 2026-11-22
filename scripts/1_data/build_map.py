"""Build the simplified map: one point per place (3 dorm areas + 7 class buildings) and the
straight-line distance between every pair of points.

Simplification (advisor, 2026-11-21): 1 building = 1 stop, distances are straight lines, no road
network, no road sides. The real road network stays in data/map/ for future work.

Input : data/config/places.csv      place, type (dorm/building), members, coord_stops
        data/raw/stops.csv           coordinates of the real bus stops (from ViaBus + Google Maps)
Output: data/derived/points.csv      place, type, lat, lon
        data/derived/distance_km.csv straight-line distance matrix (km)
        results/map.png              the 10 points on a 2D picture

Run: python3 scripts/1_data/build_map.py
"""
from pathlib import Path
import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DERIVED = ROOT / "data" / "derived"
RESULTS = ROOT / "results"


def km(a, b):
    """Great-circle (haversine) distance in km between two (lat, lon) points."""
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def main():
    places = pd.read_csv(ROOT / "data" / "config" / "places.csv", dtype=str).fillna("")
    raw = pd.read_csv(ROOT / "data" / "raw" / "stops.csv")
    stops = {r.id: {"lat": r.lat, "lon": r.lon} for r in raw.itertuples()}
    DERIVED.mkdir(parents=True, exist_ok=True)
    rows = []
    for _, p in places.iterrows():
        cs = p["coord_stops"].split("|")
        rows.append({"place": p["place"], "type": p["type"],
                     "lat": round(sum(stops[s]["lat"] for s in cs) / len(cs), 6),
                     "lon": round(sum(stops[s]["lon"] for s in cs) / len(cs), 6)})
    pts = pd.DataFrame(rows)
    pts.to_csv(DERIVED / "points.csv", index=False, encoding="utf-8-sig")

    xy = list(zip(pts["lat"], pts["lon"]))
    D = pd.DataFrame([[round(km(a, b), 3) for b in xy] for a in xy], index=pts["place"], columns=pts["place"])
    D.to_csv(DERIVED / "distance_km.csv", encoding="utf-8-sig")
    print(f"{len(pts)} points ({(pts['type'] == 'dorm').sum()} dorm areas, {(pts['type'] == 'building').sum()} buildings)")
    print(D.round(2).to_string())

    RESULTS.mkdir(exist_ok=True)
    fig, ax = plt.subplots(figsize=(7, 5))
    for t, c, m in (("dorm", "#1f77b4", "s"), ("building", "#d62728", "o")):
        q = pts[pts["type"] == t]
        ax.scatter(q["lon"], q["lat"], c=c, marker=m, s=80, label=t, zorder=3)
        for _, r in q.iterrows():
            ax.annotate(r["place"], (r["lon"], r["lat"]), xytext=(5, 5), textcoords="offset points", fontsize=9)
    ax.set_xlabel("longitude"); ax.set_ylabel("latitude"); ax.set_aspect(1 / math.cos(math.radians(14.07)))
    ax.set_title("Simplified map: 1 point per dorm area / building"); ax.legend(); ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(RESULTS / "map.png", dpi=150)


if __name__ == "__main__":
    main()
