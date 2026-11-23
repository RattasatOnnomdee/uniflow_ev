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
FLEET = 30                    # buses in total (C6)
BUS_PER_ROUTE = 6             # each route's own buses (C7); never more than 6 of a route on the road
R_MIN = R_MAX = 5             # number of routes (C1)
# Driving (team choice 2026-11-23, "make it realistic"): straight lines, 30 km/h and 15-20 s stops were far too fast
ROAD_FACTOR = 1.35            # road km = straight-line km x 1.35 (measured on the OSM road map of the campus)
SPEED = 20.0                  # km/h average on campus (accelerating, braking, turns, speed bumps)
DWELL_S = (50, 70)            # seconds stopped at each stop (students getting on and off, about 2 s each)
T_FIRST = 7 * 60 + 30         # first departure 07:30
T_LAST = 16 * 60 + 20         # last departure 16:20 (latest first class is 16:30)
HEADWAY = 10                  # a departure every 10 minutes (C2)
DEPS = list(range(T_FIRST, T_LAST + 1, HEADWAY))   # 54 departures, the same for every route and every solution
LATE_MARGIN = 5               # late = arrive after class start - 5 min
EARLY_MAX = 10                # arriving more than 10 min before class is allowed but penalised (wait too long)
EARLY_COST = 0.5              # 1 hour of extra waiting counts as half a late student in Z
LAMBDA = (0.7, 0.3)           # weights of the student term and the distance term (1 km a day = about 1.8 late)
# Z = l1 * (L + 0.5 E/60) / N + l2 * D / D_OLD
#   D = road km driven per day (every bus round: depot -> stops -> back to depot)
#   D_OLD = road km per day of the old timetable = 204 rounds x loop length (scripts/old_timetable.py part 1)
D_OLD = round(1129.9 * ROAD_FACTOR, 1)   # = 1525.4 road km (1129.9 straight-line km)

DAYS = ["mon", "tue", "wed", "thu", "fri"]


@dataclass
class Data:
    ids: list                         # point ids, index = position in dist
    dorms: list                       # dorm stop ids
    blds: list                        # building ids
    dist: np.ndarray                  # km, dist[i, j]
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
    dist = pd.read_csv(CLEAN / "distance_km.csv", index_col=0)
    ids = list(points["point_id"])
    dist = dist.loc[ids, ids].to_numpy() * ROAD_FACTOR   # straight-line km -> road km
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
