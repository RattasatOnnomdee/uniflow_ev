"""Shared model data and constants for the new system.

Loads data/clean/ once and keeps everything the solution code and the simulator need:
point ids, distance matrix, and the first-class trips of every day.
"""
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"

# ---- problem constants (docs/problem_definition.md)
# The model (team choice 2026-11-23, close to the advisor's suggestion): the timetable and the fleet are fixed and
# the same for every algorithm, and the algorithms choose only the ROUTES (which dorm stops and buildings, in which
# order). 5 routes, each with its own 6 buses; every route leaves the depot every 10 min 07:30-16:20; a departure
# usually sends 1 bus, a busy one sends more of that route's own idle buses; a full bus -> wait for the next one.
CAP = 35                      # seats per bus
FLEET = 30                    # buses in total, fixed (C6): 5 routes x 6 buses
BUS_PER_ROUTE = 6             # each route's own buses, fixed (C7); never more than 6 of a route on the road
R_MIN = R_MAX = 5             # number of routes (C1)
# Driving (team choice 2026-11-23, "make it realistic"): straight lines, 30 km/h and 15-20 s stops were far too fast.
# Distances are road-network km between the bus stops (scripts/road_network.py -> data/clean/road_distance_km.csv,
# 2026-11-24); before that: straight-line km between building centres x 1.35.
SPEED = 20.0                  # km/h average on campus (accelerating, braking, turns, speed bumps)
DWELL_S = (50, 70)            # seconds stopped at each stop (students getting on and off, about 2 s each)
T_FIRST = 7 * 60 + 30         # first departure 07:30
T_LAST = 16 * 60 + 20         # last departure 16:20 (latest first class is 16:30)
HEADWAY = 10                  # a departure every 10 minutes (C2)
DEPS = list(range(T_FIRST, T_LAST + 1, HEADWAY))   # 54 departures, the same for every route and every solution
LATE_MARGIN = 5               # late = arrive after class start - 5 min
EARLY_MAX = 10                # arriving more than 10 min before class: soft constraint C8, REPORTED, not in Z
LAMBDA = (0.5, 0.5)           # equal weights of the two 0-1 terms (advisor 2026-11-24: "0.5 is cleaner")
# Z = l1 * f_late + l2 * f_D, both terms in [0, 1], both minimised (advisor feedback 2026-11-24):
#   f_late = L / N               share of first-class trips that arrive late (L = late trips, N = all trips)
#   f_D    = 1 - D_MIN / D       D = road km driven per day (every bus round: depot -> stops -> back to depot)
#   D_MIN  = a lower bound on D, fixed from the data BEFORE any search (so the scale does not depend on results):
#            54 departures x 5 routes, each sending at least 1 bus on the shortest round that exists
#            (depot -> one dorm stop -> one building -> depot = 3.936 km, Green -> LC1) = 270 x 3.936 km.
#            model.d_min(data) recomputes it; test_simulate.py checks the constant.
# Before 2026-11-25: Z = 0.7 (L + 0.5 E/60)/N + 0.3 D/D_OLD (mixed units: trips + minutes; D/D_OLD not bounded).
D_MIN = 1062.72
# D_OLD = road km per day of the old timetable = 204 rounds x loop length on the same road network
#         (scripts/old_timetable.py part 1). Kept for comparison only, not in Z.
D_OLD = 1485.2

DAYS = ["mon", "tue", "wed", "thu", "fri"]


@dataclass
class Data:
    ids: list                         # point ids, index = position in dist
    dorms: list                       # dorm stop ids
    blds: list                        # building ids
    dist: np.ndarray                  # road km from i to j (not symmetric; inf = no road path)
    trips: list                       # per day: (dorm idx array, bld idx array, class start array)
    depot: str = None                 # where every route starts and ends (None = start at the first dorm stop)
    idx: dict = field(init=False)
    N: int = field(init=False)        # first-class trips over 5 days
    B_min: int = field(init=False)    # ceil(busiest day / CAP)

    def __post_init__(self):
        self.idx = {p: i for i, p in enumerate(self.ids)}
        per_day = [len(t[0]) for t in self.trips]
        self.N = sum(per_day)
        self.B_min = math.ceil(max(per_day) / CAP) if per_day else 0


def load_data():
    points = pd.read_csv(CLEAN / "points.csv")
    dist = pd.read_csv(CLEAN / "road_distance_km.csv", index_col=0)   # built once by scripts/build_data.py
    ids = list(points["point_id"])
    dist = dist.loc[ids, ids].to_numpy(dtype=float)
    dorms = list(points.loc[points["type"] == "dorm", "point_id"])
    blds = list(points.loc[points["type"] == "building", "point_id"])
    depot = next(iter(points.loc[points["type"] == "depot", "point_id"]), None)
    idx = {p: i for i, p in enumerate(ids)}

    sched = pd.read_csv(CLEAN / "schedule.csv").set_index("subject_id")
    stud = pd.read_csv(CLEAN / "students.csv")
    start = sched["start_time"].map(lambda s: int(s[:2]) * 60 + int(s[3:5]))
    trips = []
    for d in DAYS:
        t = stud[["stop", d]].dropna()
        b = t[d].map(sched["building"])
        keep = b.isin(blds)                       # first classes outside the 9 buildings are not counted
        trips.append((t.loc[keep, "stop"].map(idx).to_numpy(),
                      b[keep].map(idx).to_numpy(),
                      t.loc[keep, d].map(start).to_numpy()))
    return Data(ids, dorms, blds, dist, trips, depot)


def d_min(data):
    """Lower bound of road km per day (D_MIN): every departure of every route with one bus on the shortest round."""
    h = data.idx[data.depot]
    shortest = min(data.dist[h, data.idx[a]] + data.dist[data.idx[a], data.idx[b]] + data.dist[data.idx[b], h]
                   for a in data.dorms for b in data.blds)
    return len(DEPS) * R_MIN * float(shortest)
