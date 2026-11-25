"""Small cases that can be checked by hand.

World: one dorm stop A and one building X, 1.5 km apart -> 3 min driving at 30 km/h,
plus one 15-20 s stop at A, so a bus leaving 07:30 reaches X at 07:33.25-07:33.33.
A student wants a ride that reaches the building 5-10 min before class; this bus fits a class
starting between 07:38.33 and 07:43.25. We use 07:40 (460). If no ride is in that window the student
takes the latest ride that is still on time, and each minute waited beyond 10 min is counted in E.
Run:  python3 scripts/test_simulate.py
"""
import numpy as np

import simulate
from model import Data
from simulate import evaluate

# The cases below are worked out by hand with 30 km/h and 15-20 s stops on straight-line km (Data(...) here is
# built directly, so no road factor). The project's real values (model.py) are set back at the end.
_REAL = (simulate.SPEED, simulate.DWELL_S)
simulate.SPEED, simulate.DWELL_S = 30.0, (15, 20)

DIST = np.array([[0.0, 1.5], [1.5, 0.0]])
OK = 460                      # 07:40: the 07:30 bus arrives about 6.7 min before class


def world(n, start):
    """n students at A, all with first class at `start` (minutes) in X, on one day."""
    trips = [(np.zeros(n, dtype=int), np.ones(n, dtype=int), np.full(n, start))]
    return Data(["A", "X"], ["A"], ["X"], DIST, trips)


def route(*deps):
    return {"dorms": ["A"], "blds": ["X"], "deps": list(deps)}


def check(name, got, expect, tol=1e-9):
    ok = all(got[k] == v or abs(got[k] - v) < tol for k, v in expect.items())   # == also matches inf
    print(("PASS " if ok else "FAIL ") + name, {k: got[k] for k in expect}, "expected", expect)
    assert ok


# 1. 3 students, class 07:40: bus 07:30 arrives 07:33.3 (6.7 min early) -> nobody late, 1 bus
check("3 students on time", evaluate([route(450)], world(3, OK)), {"L": 0, "B": 1})

# 2. class 07:35: the only bus arrives 07:33.3, later than 07:35 - 5 min -> all 3 late
check("bus too late", evaluate([route(450)], world(3, 455)), {"L": 3, "B": 1})

# 3. class 08:00: the only bus arrives 07:33.3 = 26.7 min early. No ride in the 5-10 min window, so the
#    students take this one anyway: not late, but each waits 16.7 min too long -> E = 3 x 16.7 = 50 min
check("too early: not late, but waiting counted", evaluate([route(450)], world(3, 480)),
      {"L": 0, "B": 1, "E": 50.0}, tol=0.3)

# 4. 220 students need 7 buses, but a route has only 6 -> 210 seats, 10 late
check("max 6 buses per route", evaluate([route(450)], world(220, OK)), {"L": 10, "B": 6})

# 5. 40 students -> 2 buses (35 + 5), nobody late
check("2 buses for 40 students", evaluate([route(450)], world(40, OK)), {"L": 0, "B": 2})

# 6. departures 07:30 and 07:40, class 07:50: only the 07:40 bus (arrives 07:43.3) is in the window,
#    the 07:30 bus (07:33.3) is 16.7 min early -> not taken, but a listed departure always runs 1 bus.
#    The 07:30 bus is back at about 07:37, so at 07:40 all 6 buses of the route are free: 210 seats, 10 late.
check("only the bus in the window is used", evaluate([route(450, 460)], world(220, OK + 10)), {"L": 10, "B": 7})

# 7. fleet limit C6: 7 routes x 6 buses would be 42 > 30 buses
check("max 30 buses in total", evaluate([route(450) for _ in range(7)], world(1000, OK)), {"B": 30})

# 8. depot (C9): D -- X -- A on a line, D-X 1.5 km, X-A 1.5 km. The bus leaves D at 07:30, drives empty 3 km
#    (6 min) to A, stops 15-20 s, reaches X at 07:39.25-07:39.33.
#    class 07:46 -> 6.7 min early, on time;  class 07:44 -> 4.7 min early, late.
DEPOT_DIST = np.array([[0.0, 1.5, 3.0], [1.5, 0.0, 1.5], [3.0, 1.5, 0.0]])     # A, X, D


def depot_world(n, start):
    trips = [(np.zeros(n, dtype=int), np.ones(n, dtype=int), np.full(n, start))]
    return Data(["A", "X", "D"], ["A"], ["X"], DEPOT_DIST, trips, depot="D")


check("depot: on time", evaluate([route(450)], depot_world(3, 466)), {"L": 0, "B": 1})
check("depot: empty run makes it late", evaluate([route(450)], depot_world(3, 464)), {"L": 3, "B": 1})

# 9. distance term. Depot world D -- X -- A: one round = D->A 3 km + A->X 1.5 km + X->D 1.5 km = 6 km;
#    2 departures x 1 bus -> D = 12 km per day, and Z = l1 x L / N + l2 x (1 - D_min / D).
#    (D_min is the real campus bound, so f_D is negative in this toy world: only the formula is checked.)
r9 = evaluate([route(450, 460)], depot_world(3, 466))
check("km per day", r9, {"D": 12.0, "B": 2})
l1, l2 = simulate.LAMBDA
check("Z = l1 L/N + l2 (1 - D_min/D)", r9, {"Z": l1 * r9["L"] / 3 + l2 * (1 - simulate.D_MIN / 12.0)})

# 9b. D_min in model.py is the lower bound recomputed from the real data (270 rounds x shortest round).
from model import D_MIN, d_min, load_data
check("D_MIN matches the data", {"D_MIN": round(d_min(load_data()), 2)}, {"D_MIN": D_MIN})

# 10. road network: distances are one-way (D[i][j] != D[j][i]) and "no road" is inf, never 0.
#     A -> X 1.5 km, X -> A 2.5 km (a detour on the way back): one round = 4 km, 2 departures -> 8 km per day.
ONEWAY = np.array([[0.0, 1.5], [2.5, 0.0]])
r10 = evaluate([route(450, 460)], Data(["A", "X"], ["A"], ["X"], ONEWAY, world(3, OK).trips))
check("one-way distances", r10, {"D": 8.0, "L": 0})
NOROAD = np.array([[0.0, np.inf], [1.5, 0.0]])
r11 = evaluate([route(450)], Data(["A", "X"], ["A"], ["X"], NOROAD, world(3, OK).trips))
check("no road path -> rejected", r11, {"Z": float("inf"), "L": 3})

# 11. two buildings at the same bus stop (two buildings served by one stop): X and Y are 0 km apart, the bus stops once.
#     Time to Y = time to X, so a class at Y 07:40 is on time exactly like X.
SHARED = np.array([[0.0, 1.5, 1.5], [1.5, 0.0, 0.0], [1.5, 0.0, 0.0]])
t12 = simulate.route_times({"dorms": ["A"], "blds": ["X", "Y"], "deps": [450]},
                           Data(["A", "X", "Y"], ["A"], ["X", "Y"], SHARED, world(3, OK).trips), 20)[0]
check("shared stop: one stop, same time", {"dt": t12[2] - t12[1]}, {"dt": 0.0})

simulate.SPEED, simulate.DWELL_S = _REAL
print("all tests passed")
