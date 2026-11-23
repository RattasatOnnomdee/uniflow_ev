"""Shared model data and constants for the new system.

Loads data/clean/ once and keeps everything the solution code and the simulator need:
point ids, distance matrix, and the first-class trips of every day.
"""
import math
import os
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"

# ---- problem constants (docs/problem_definition.md)
CAP = 35                      # seats per bus
FLEET = 30                    # buses in total (C6)
BUS_PER_ROUTE = 5             # buses per route at the same time (C7)
# Driving (team choice 2026-11-23, "make it realistic"): the times with straight lines, 30 km/h and 15-20 s stops
# were far too fast (two dorm stops in the same minute). Now:
ROAD_FACTOR = 1.35            # road km = straight-line km x 1.35 (measured on the OSM road map of the campus)
SPEED = 20.0                  # km/h average on campus (accelerating, braking, turns, speed bumps)
DWELL_S = (50, 70)            # seconds stopped at each stop (students getting on and off, about 2 s each)
R_MIN, R_MAX = 3, 5           # number of routes (C1)
K_MAX = 8                     # departures per route
T_FIRST = 7 * 60 + 30         # every route leaves at 07:30 (C2)
T_LAST = 16 * 60 + 20         # last possible departure (latest first class is 16:30)
GRID = 10                     # departures on a 10-minute grid
SLOTS = list(range(T_FIRST, T_LAST + 1, GRID))
LATE_MARGIN = 5               # late = arrive after class start - 5 min
EARLY_MAX = 10                # arriving more than 10 min before class is allowed but penalised (wait too long)
EARLY_COST = 0.5             # 1 hour of extra waiting counts as half a late student in Z
B_OLD = 204                   # bus rounds per day of the old timetable (scripts/old_timetable.py)
LAMBDA = (0.7, 0.3)           # weights of late rate and bus rounds: 1 bus round = about 12 late students
if os.environ.get("UNIFLOW_LAMBDA1"):          # set by run_experiment.py --lambda1 for the trade-off runs
    _l1 = float(os.environ["UNIFLOW_LAMBDA1"])
    LAMBDA = (_l1, round(1 - _l1, 6))

# ---- fixed-headway version (advisor's suggestion): every route leaves every HEADWAY minutes, 07:30-16:20.
# The algorithms then choose only the routes (which points, in which order); departures are not searched.
# With a 10-min headway and a ~15-min round trip, buses of 2 departures overlap, so 5 buses per route is too
# few for the 09:30 peak (20% late in a test) -> 10 buses per route in this version.
# Turn on with the environment variable UNIFLOW_HEADWAY=10 (run_experiment.py writes to experiment_headway_10/).
HEADWAY = int(os.environ.get("UNIFLOW_HEADWAY", 0)) or None
FIXED_DEPS = list(range(T_FIRST, T_LAST + 1, HEADWAY)) if HEADWAY else None
if HEADWAY:
    BUS_PER_ROUTE = 10

# ---- fixed-fleet version C (team choice 2026-11-23): 5 routes, each with its own 6 buses (30 = the whole fleet),
# 1 bus per departure (no extra buses sent together at peaks), departures on the 10-min grid chosen by the
# algorithm. To carry a peak the algorithm must spread departures, so up to 20 departures per route.
# Students may take an EARLIER bus that is still on time when theirs is full (EARLIER_IF_FULL), otherwise
# 1 bus per departure could never carry a peak (35% late in a test even with a bus every 10 min on every route).
# Turn on with UNIFLOW_FIXED_FLEET=6 (run_experiment.py writes to experiment_depot_fleet6_1bus/).
FIXED_FLEET = int(os.environ.get("UNIFLOW_FIXED_FLEET", 0)) or None
ONE_BUS_PER_DEP = bool(FIXED_FLEET)
EARLIER_IF_FULL = bool(FIXED_FLEET)
if FIXED_FLEET:
    R_MIN = R_MAX = 5
    BUS_PER_ROUTE = FIXED_FLEET
    K_MAX = 20

# ---- routing-only version D (team choice 2026-11-23, close to the advisor's suggestion): the timetable is fixed
# and the same for every algorithm (5 routes, 6 buses each, a departure every 10 min 07:30-16:20; usually 1 bus,
# a busy departure sends more of the ROUTE'S OWN idle buses (never more than 6 of that route on the road, none from
# other routes); full bus -> next bus),
# the algorithms choose only the routes (which dorms and buildings, in which order).
# The algorithm cannot change the departures, so the cost term of Z uses the distance driven instead:
#   Z = l1 * (L + 0.5 E/60) / N + l2 * D / D_OLD
#   D = road km driven per day (every departure: depot -> stops -> back to depot), D_OLD = road km per day of the
#   old timetable (204 rounds x loop length, scripts/old_timetable.py part 1).
# Turn on with UNIFLOW_ROUTING_ONLY=1 (run_experiment.py writes to experiment_depot_routing_only/).
ROUTING_ONLY = bool(os.environ.get("UNIFLOW_ROUTING_ONLY"))
D_OLD = round(1129.9 * ROAD_FACTOR, 1)   # = 1525.4 road km (1129.9 straight-line km, scripts/old_timetable.py)
if ROUTING_ONLY:
    HEADWAY = GRID
    FIXED_DEPS = list(range(T_FIRST, T_LAST + 1, HEADWAY))
    R_MIN = R_MAX = 5
    BUS_PER_ROUTE = 6
    ONE_BUS_PER_DEP = False                  # team choice: busy departures may send more of the route's own buses
    EARLIER_IF_FULL = False                  # team choice: if the bus is full, wait for the next (later) bus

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
