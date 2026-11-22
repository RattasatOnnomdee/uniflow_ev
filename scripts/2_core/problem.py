"""The optimisation problem the 4 algorithms (GA / SA / PSO / ACO) solve: choose the bus routes.

Encoding (a whole-number vector, the interface the algorithms in scripts/3_algorithms use):
  K_LINES lines x SLOTS genes. Gene = a point index 0..P-1, or P = "skip".
  A line visits its points in slot order; a repeated point is skipped (first visit kept).
  A line with fewer than 2 points is not used, so the algorithm also chooses how many lines run.
  Example (P = 10): [1, 9, 3, 10, 10] -> Dorm_C -> EGR -> SC  (slots 4 and 5 skipped)
The timetable is fixed (sim.py: every line every HEADWAY_MIN minutes), so only the routes change.

Objective (advisor, 2026-11-21): both goals on the same 0-1 scale, weighted, times 100:
  F = 100 * ( LAMBDA_LATE * L / L_MAX  +  LAMBDA_BUS * B / FLEET_MAX )  + PENALTY * max(0, B - FLEET_MAX)
  L      late student-days in the week          L_MAX  every bus rider late (all student-days)
  B      buses the routes need                  FLEET_MAX  30 buses
  Lower is better. The constraint B <= 30 is enforced by the penalty (one bus over costs more than
  any solution that keeps the rule can cost, which is at most 100).
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(p) for p in sorted(Path(__file__).resolve().parents[1].glob("[0-9]_*")) if str(p) not in sys.path]

import sim  # noqa: E402
from build_map import km  # noqa: E402

K_LINES = 5
SLOTS = 5
LAMBDA_LATE = 0.5
LAMBDA_BUS = 0.5
PENALTY = 100.0
OLD_SNAP_KM = 0.12      # an old stop within this distance of a point counts as that point


class RouteProblem:
    def __init__(self, world=None, lam_late=LAMBDA_LATE, lam_bus=LAMBDA_BUS, k_lines=K_LINES, slots=SLOTS):
        self.world = world or sim.World()
        self.lam_late, self.lam_bus = lam_late, lam_bus
        P = len(self.world.points)
        self.skip = P
        self.size, self.group = k_lines * slots, slots
        self.lo = np.zeros(self.size, dtype=int)
        self.hi = np.full(self.size, P, dtype=int)

    def random(self, rng):
        return rng.integers(self.lo, self.hi + 1)

    def clip(self, x):
        return np.clip(np.rint(x), self.lo, self.hi).astype(int)

    def decode(self, x):
        lines = []
        for g in range(self.size // self.group):
            line = []
            for v in x[g * self.group:(g + 1) * self.group]:
                if v != self.skip and v not in line:
                    line.append(int(v))
            if len(line) >= 2:
                lines.append(line)
        return lines

    def score(self, r):
        w = self.world
        return (100 * (self.lam_late * r["late"] / w.riders + self.lam_bus * r["buses"] / sim.FLEET_MAX)
                + PENALTY * max(0, r["buses"] - sim.FLEET_MAX))

    def evaluate(self, x, detail=False):
        r = sim.simulate(self.world, self.decode(self.clip(x)), detail=detail)
        r["F"] = self.score(r)
        return r

    def fitness(self, x):
        return self.evaluate(x)["F"]

    def describe(self, x):
        return [" -> ".join(self.world.points[p] for p in l) for l in self.decode(self.clip(x))]


def old_lines(world):
    """The 5 official routes (1A, 1B, 2, 3, 5) on the simplified map, from the stop lists printed on
    the route cards (data/raw/routes.json): a printed stop becomes a point if one of its real stops
    (data/raw/stops.csv) is that point's stop in data/config/places.csv or within OLD_SNAP_KM of it; repeats in a row are merged; a route that goes
    back the same way also gets its stops in reverse. Used as the baseline, with the same fixed
    timetable as the new routes."""
    import pandas as pd
    raw = json.load(open(sim.ROOT / "data" / "raw" / "routes.json"))
    st = pd.read_csv(sim.ROOT / "data" / "raw" / "stops.csv")
    coord = {r.id: (r.lat, r.lon) for r in st.itertuples()}
    pts = pd.read_csv(sim.ROOT / "data" / "derived" / "points.csv", encoding="utf-8-sig")
    idx = {p: i for i, p in enumerate(world.points)}

    places = pd.read_csv(sim.ROOT / "data" / "config" / "places.csv", dtype=str)
    own = {sid: pl for pl, cs in zip(places["place"], places["coord_stops"]) for sid in cs.split("|")}

    def place_of(ids):
        for i in ids:                       # a real stop used for a point's position is that point
            if i in own:
                return idx[own[i]]
        best = min((km(coord[i], (p.lat, p.lon)), p.place) for i in ids if i in coord for p in pts.itertuples())
        return idx[best[1]] if best[0] <= OLD_SNAP_KM else None

    out = {}
    for r in raw["routes"]:
        seq = []
        stops = list(r["stops"])
        if r.get("return_same_way"):
            stops += stops[-2::-1]
        for s in stops:
            if isinstance(s, dict):
                ids = [s["via"]] if isinstance(s["via"], str) else []
            else:
                ids = raw["groups"].get(s, [])
            p = place_of(ids) if ids else None
            if p is not None and (not seq or seq[-1] != p):
                seq.append(p)
        out[r["name"]] = seq
    return out
