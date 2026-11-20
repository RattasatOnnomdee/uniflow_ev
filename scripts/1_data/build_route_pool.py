"""Build the route pool: every route the algorithms (GA / SA / PSO / ACO) may choose from.

Why a pool: designing routes stop by stop gives a huge search space where most routes cannot be
driven (wrong side of the road, U-turns). The pool holds only routes that can be driven, checked
once; the algorithms then choose which routes to run, how many trips and when (a route with 0
trips is not used). All 4 algorithms share the same pool, so the comparison is fair.

The pool:
  old     the 5 official routes 1A, 1B, 2, 3, 5 (so the result can never be worse than them)
  express zone-to-zone: pick up at 1-2 dorm stops next to each other, drop at 1-2 class stops of
          one building cluster, then drive back empty to the first pick-up stop (deadhead).
          A route with 1 pick-up and 1 drop is a direct (point-to-point) route.
Rules for express routes:
  - pick-up stops: the 6 dorm stops of data/config/dorm_stop.csv; two pick-ups only if they are
    at most PAIR_KM apart on foot (the same dorm area)
  - drop stops: the class stops of data/config/building_stop.csv, grouped in clusters
    (SC / LC / EGR); two drops only within one cluster
  - pick-ups use the normal-side dorm stop (where students wait first); drops may use either side
    of the road; the side and the order with the shortest loop are used
    (data/derived/osm_distance_km.json, shortest drivable road distance)
  - express buses stop only at their own stops (no stops in between)
  - kept only if it serves at least MIN_RIDERS first-class bus riders a week (data/clean/demand.csv)
    and its loop is at most MAX_LOOP_KM
  - dropped if a bigger route (same or more pick-ups and drops) takes at most SAME_MIN longer:
    the bigger one does the same job, so the algorithms do not waste time on near-copies

Output: data/derived/route_pool.json  -> same format as official_routes.json (name, path, legs, ...)
        data/derived/route_pool.csv   -> one row per route: type, stops, loop km, minutes, riders served

Run: python3 scripts/1_data/build_route_pool.py   (after scripts/1_data/build_demand.py)
"""
from itertools import combinations, permutations, product
from pathlib import Path
import json

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DERIVED = ROOT / "data" / "derived"
SPEED_KMH = 40.0
DWELL_S = 15
PAIR_KM = 0.45         # two pick-up stops must be this close (walking distance)
MIN_RIDERS = 30        # bus riders per week a route must be able to carry
MAX_LOOP_KM = 6.0
SAME_MIN = 0.5         # a bigger route this much slower (or less) replaces the smaller one

# side of the road: a stop and the stop across from it (either may be used)
SIDES = {
    # pick-ups: normal side only (students wait there first, see data/config/dorm_stop.csv)
    "Dorm": ["Dorm"], "Dorm_C1": ["Dorm_C1"], "Dorm_C2": ["Dorm_C2"], "Dorm_C5": ["Dorm_C5"],
    "Dorm_C9": ["Dorm_C9"], "Green": ["Green"],
    "SC1": ["SC1", "SC1_Opp"], "SC2_SC3": ["SC2_SC3", "SC2"], "Social": ["Social", "Station11"],
    "LC3": ["LC3", "LC3_Opp"], "LC4": ["LC4", "LC4_Opp"], "Lecture": ["Lecture", "Library_LC1"],
    "Engineering": ["Engineering", "Station8"], "Park": ["Park", "Park_Opp"],
}
CLUSTERS = {"SC": ["SC1", "SC2_SC3", "Social"], "LC": ["LC3", "LC4", "Lecture", "Park"], "EGR": ["Engineering"]}
# Park (อุทยานเรียนรู้ 100 ปี) = stop of the ปิยชาติ building, added 2026-11-20 (one statistics class), ~400 m from LC4
SHORT = {"Dorm": "B", "Dorm_C1": "C1", "Dorm_C2": "C2", "Dorm_C5": "C5", "Dorm_C9": "C9", "Green": "EFM",
         "SC1": "SC1", "SC2_SC3": "SC3", "Social": "SOC", "LC3": "LC3", "LC4": "LC4", "Lecture": "LC1",
         "Engineering": "EGR", "Park": "PARK"}


def loop_km(D, path):
    return sum(D[a][b] for a, b in zip(path, path[1:] + path[:1]))


def best_path(D, pickups, drops):
    """Order and road side with the shortest loop: pick-ups, then drops, then back to the start."""
    best = None
    for po in permutations(pickups):
        for do in permutations(drops):
            for sides in product(*[SIDES[s] for s in po + do]):
                km = loop_km(D, list(sides))
                if best is None or km < best[0]:
                    best = (km, list(sides), list(po), list(do))
    return best


def as_route(name, rtype, path, D, label, extra=None):
    legs = [{"from": a, "to": b, "km": round(D[a][b], 3)} for a, b in zip(path, path[1:] + path[:1])]
    km = sum(l["km"] for l in legs)
    minutes = km / SPEED_KMH * 60 + (len(path) - 1) * DWELL_S / 60
    return {"name": name, "type": rtype, "label": label, "path": path, "legs": legs,
            "loopKm": round(km, 3), "loopMin": round(minutes, 1), **(extra or {})}


def main():
    D = json.load(open(DERIVED / "osm_distance_km.json"))
    walk = lambda a, b: min(D[a][b], D[b][a])  # noqa: E731
    demand = pd.read_csv(ROOT / "data" / "clean" / "demand.csv", encoding="utf-8-sig", dtype=str)
    bus = demand[demand["mode"] == "bus"]
    od = bus.groupby(["home_stop", "dest_stop"]).size()          # riders per week
    origins = [s for s in ["Dorm", "Dorm_C1", "Dorm_C2", "Dorm_C5", "Dorm_C9", "Green"]]
    assert set(bus["home_stop"]) <= set(origins), set(bus["home_stop"]) - set(origins)
    assert set(bus["dest_stop"]) <= {s for c in CLUSTERS.values() for s in c}

    pickup_sets = [(o,) for o in origins] + [p for p in combinations(origins, 2) if walk(*p) <= PAIR_KM]
    drop_sets = [d for c in CLUSTERS.values() for k in (1, 2) for d in combinations(c, k)]

    pool = []
    for r in json.load(open(DERIVED / "official_routes.json")):
        pool.append(as_route(f"OLD-{r['name']}", "old", r["path"], D, f"สายเดิม {r['name']} ({r['colorName']})",
                             {"startTime": r["startTime"], "endTime": r["endTime"],
                              "headwayMin": r["headwayMin"]}))
    for pk, dr in product(pickup_sets, drop_sets):
        riders = int(sum(od.get((o, d), 0) for o in pk for d in dr))
        if riders < MIN_RIDERS:
            continue
        km, path, po, do = best_path(D, pk, dr)
        if km > MAX_LOOP_KM:
            continue
        rtype = "direct" if len(pk) == 1 and len(dr) == 1 else "express"
        name = f"X-{'+'.join(SHORT[s] for s in po)}>{'+'.join(SHORT[s] for s in do)}"
        label = " → ".join(SHORT[s] for s in po + do)
        pool.append(as_route(name, rtype, path, D, label,
                             {"pickups": po, "drops": do, "ridersPerWeek": riders}))

    # drop near-copies: a route whose job a bigger route does in about the same time
    def covers(big, small):
        return (big is not small and big["type"] != "old" and set(small["pickups"]) <= set(big["pickups"])
                and set(small["drops"]) <= set(big["drops"]) and big["loopMin"] <= small["loopMin"] + SAME_MIN)
    n_before = len(pool)
    pool = [r for r in pool if r["type"] == "old" or not any(covers(b, r) for b in pool)]
    print(f"dropped {n_before - len(pool)} near-copies")

    json.dump(pool, open(DERIVED / "route_pool.json", "w"), ensure_ascii=False, indent=1)
    table = pd.DataFrame([{"name": r["name"], "type": r["type"], "stops": " → ".join(r["path"]),
                           "loop_km": r["loopKm"], "loop_min": r["loopMin"],
                           "riders_per_week": r.get("ridersPerWeek", "")} for r in pool])
    table.to_csv(DERIVED / "route_pool.csv", index=False, encoding="utf-8-sig")

    pd.set_option("display.width", 200)
    print(table["type"].value_counts().to_string())
    print(table.to_string(index=False, max_colwidth=70))


if __name__ == "__main__":
    main()
