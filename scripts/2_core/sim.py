"""Discrete-event simulation of the EV shuttle for the first-class-of-the-day trips.

Used by the baseline (old routes) and later by GA / SA / PSO / ACO: a schedule is just a list of
trips (route name, departure minute); simulate() returns who is late and how many buses it needs.

Model (write these in the report as assumptions):
  - A trip runs the route's stop path once, from path[0] back to path[0]; passengers ride only
    to stops ahead in the same trip (no riding into the next loop), no transfers.
  - Bus speed SPEED_KMH (fixed); the bus stops at every stop on its path (the official rule),
    dwell = DWELL_BASE_S + DWELL_PER_PAX_S x (boarding + alighting), at most DWELL_MAX_S
    (15 s with nobody, 45 s when 30 people get on or off).
  - Planned timetable: the time a trip is due at each stop at SPEED_KMH with DWELL_BASE_S per stop.
  - Capacity BUS_CAP; waiting passengers board first come, first served.
  - Students know the planned timetable: each picks the latest trip that is due to get them to
    class at least U(BUFFER_MIN) minutes before their deadline (people keep different safety
    buffers), and reaches the stop U(BUS_EARLY_MIN) minutes before that trip is due. They then
    get on the first bus that comes and goes to their class (if it is full, they wait for the next).
  - Each student-day needs to reach the class building U(MARGIN_MIN) minutes before class starts.
  - Boarding stop: the dorm's normal-side stop if a route goes from it to the class building;
    otherwise the stop across the road; otherwise the nearest stop within ACCESS_KM that has one
    (walking time added). Getting off: the class building's stops, or any stop within EGRESS_KM of
    it (walking time added); the student picks the one that gets them to class soonest.
  - Late (binary): reach the class building after that deadline, or never get on a bus,
    or no route serves the trip at all.
  - Buses: each route keeps its own buses; buses needed = most trips of that route on the road
    at the same time (interval partitioning). Only the science dorm students are passengers.
"""
from collections import deque
from pathlib import Path
import heapq
import json

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]

BUS_CAP = 30
SPEED_KMH = 40.0
DWELL_BASE_S = 15
DWELL_PER_PAX_S = 1
DWELL_MAX_S = 45
# what really happens vs the plan (scripts/7_robustness/sensitivity.py): the timetable is planned with SPEED_KMH and
# DWELL_BASE_S, but on the road the bus runs at SPEED_KMH x ACTUAL_SPEED and dwells x ACTUAL_DWELL. 1 = as planned.
ACTUAL_SPEED = 1.0
ACTUAL_DWELL = 1.0
HOLD = False   # operating rule "never leave a stop before its timetable time" (a bus that is early waits)
WALK_KMH = 4.5
ACCESS_KM = 0.5          # farthest a student walks to a stop other than their own
EGRESS_KM = 0.5          # farthest a student walks from the stop they get off at to the class stop
BUS_EARLY_MIN = (2.0, 5.0)   # student reaches the stop 2-5 minutes before their planned bus
MARGIN_MIN = (0.0, 5.0)      # must be at the class building 0-5 minutes before class starts
BUFFER_MIN = (0.0, 10.0)     # extra safety time each student keeps when picking a bus

# why a student-day was late (see late_cause())
CAUSES = {
    "no_route": "no route from the dorm area to the class building",
    "no_bus_in_time": "no planned bus gets there in time (timetable gap)",
    "bus_full": "the planned bus was full; the next bus was too late",
    "bus_slow": "on the planned bus but it ran behind the planned time (boarding / dwell)",
}
NO_PASSENGER_STOPS = {"Rest3", "Depot"}


def walk_min(km):
    return km / WALK_KMH * 60


class Network:
    """Routes (stop paths + leg km) and the walking distances between stops."""

    def __init__(self, routes):
        self.dist = json.load(open(ROOT / "data" / "derived" / "osm_distance_km.json"))
        self.routes = {r["name"]: self.prep(r) for r in routes}
        bstop = pd.read_csv(ROOT / "data" / "config" / "building_stop.csv", dtype=str).fillna("")
        self.building_stops = {r.building: [r.dest_stop] + [s for s in r.dest_alt_stops.split("|") if s]
                               for r in bstop.itertuples()}
        self._options = {}

    @staticmethod
    def prep(r):
        """Route dict (pool format) -> the form the simulator uses."""
        path, legs = r["path"], [l["km"] for l in r["legs"]]
        assert len(legs) == len(path), f"route {r['name']}: one leg per stop (last leg returns to start)"
        # next_pos[i][stop] = first position j > i of that stop on the path
        next_pos, seen = [None] * len(path), {}
        for i in range(len(path) - 1, -1, -1):
            next_pos[i] = dict(seen)
            if path[i] not in NO_PASSENGER_STOPS:
                seen[path[i]] = i
        cum = np.concatenate([[0.0], np.cumsum(legs)])
        return {"path": path, "legs": legs, "cum_km": cum, "next_pos": next_pos, "loop_km": float(cum[-1])}

    def view(self, prepped):
        """A network with only the given routes ({name: prep(route)}), sharing this one's map data.
        Used by the "lines" encoding: students plan only with the lines that really run."""
        v = object.__new__(Network)
        v.dist, v.building_stops, v.routes, v._options = self.dist, self.building_stops, dict(prepped), {}
        if not hasattr(self, "_near"):
            self._near = {}
        v._near = self._near
        return v

    def walk_km(self, a, b):
        return min(self.dist[a][b], self.dist[b][a])

    def building_stops_of_stop(self, main):
        """Stops a student going to the class stop `main` may get off at (its own side, across
        the road, or within EGRESS_KM on foot) - the same rule options() uses."""
        if not hasattr(self, "_near"):
            self._near = {}
        if main not in self._near:
            alts = {s for v in self.building_stops.values() if v[0] == main for s in v}
            self._near[main] = {s for s in self.dist if s not in NO_PASSENGER_STOPS
                                and (s in alts or s == main or self.walk_km(s, main) <= EGRESS_KM)}
        return self._near[main]

    def reachable(self, o, d):
        return any(o in r["path"] and any(d in r["next_pos"][i] for i, s in enumerate(r["path"]) if s == o)
                   for r in self.routes.values())

    def options(self, home, alt, building):
        """(boarding stop, access walk min, {alighting stop: egress walk min}) or None if no route."""
        key = (home, alt, building)
        if key not in self._options:
            main = self.building_stops[building][0]
            dests = {s: walk_min(self.walk_km(s, main)) for s in self.dist
                     if s not in NO_PASSENGER_STOPS and (s in self.building_stops[building]
                                                         or self.walk_km(s, main) <= EGRESS_KM)}
            near = sorted((self.walk_km(home, s), s) for s in self.dist
                          if s not in NO_PASSENGER_STOPS and self.walk_km(home, s) <= ACCESS_KM)
            order = [home] + ([alt] if alt else []) + [s for _, s in near if s not in (home, alt)]
            self._options[key] = None
            for o in order:
                ok = {d: w for d, w in dests.items() if d != o and self.reachable(o, d)}
                if ok:
                    self._options[key] = (o, walk_min(self.walk_km(home, o)) if o != home else 0.0, ok)
                    break
        return self._options[key]


def to_min(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def planned_times(route, depart, dwell_s=None):
    """When a trip leaving at `depart` is due at each position of its path (and back at the start)."""
    dwell_s = DWELL_BASE_S if dwell_s is None else dwell_s
    legs_min = np.asarray(route["legs"]) / SPEED_KMH * 60
    t = depart + np.concatenate([[0.0], np.cumsum(legs_min)])
    t[1:] += np.arange(0, len(t) - 1) * dwell_s / 60  # dwell at every stop passed before (not the start)
    return t


def plan_index(net, trips):
    """stop -> list of (due time at stop, {alight stop: due time there}) over every trip."""
    idx = {}
    for route_name, dep in trips:
        R = net.routes[route_name]
        times = planned_times(R, dep)
        for i, stop in enumerate(R["path"]):
            if stop in NO_PASSENGER_STOPS:
                continue
            idx.setdefault(stop, []).append((times[i], {d: times[j] for d, j in R["next_pos"][i].items()},
                                             (route_name, dep)))
    for v in idx.values():
        v.sort(key=lambda x: x[0])
    return idx


_ROWS = {}   # id(demand table) -> (table, rows as plain tuples): read the pandas table once, not per call


def _rows(demand_day):
    hit = _ROWS.get(id(demand_day))
    if hit is None or hit[0] is not demand_day:
        rows = [(r.student_id, r.program, r.year, r.home_stop, r.alt_stop if isinstance(r.alt_stop, str) else "",
                 r.building, to_min(r.start_time)) for r in demand_day.itertuples()]
        hit = _ROWS[id(demand_day)] = (demand_day, rows)
    return hit[1]


def make_passengers(net, demand_day, trips, rng, plan=None):
    """Bus riders of one day -> passenger dicts; each picks a planned bus and reaches the stop before it."""
    plan = plan or plan_index(net, trips)
    rows = _rows(demand_day)
    # always draw the same 3 numbers per student-day, so every schedule sees the same students
    # (common random numbers: differences between methods come from the schedule only).
    # One call for all students gives exactly the numbers of 3 calls per student, in the same order.
    U = rng.uniform([MARGIN_MIN[0], BUFFER_MIN[0], BUS_EARLY_MIN[0]],
                    [MARGIN_MIN[1], BUFFER_MIN[1], BUS_EARLY_MIN[1]], size=(len(rows), 3))
    due_cache = {}   # students with the same boarding stop and class stops see the same buses
    pax = []
    for (sid, program, year, home, alt, building, start), (u_margin, u_buffer, u_early) in zip(rows, U):
        deadline = start - u_margin
        opt = net.options(home, alt, building)
        p = {"student_id": sid, "program": program, "year": year, "home_stop": home,
             "building": building, "start": start, "deadline": deadline, "planned_bus": None,
             "board_stop": None, "at_stop": None, "dests": None, "route": None, "board_t": None,
             "alight_stop": None, "alight_t": None, "in_class": None, "status": "no_route"}
        if opt:
            o, access, dests = opt
            due = due_cache.get(id(opt))
            if due is None:
                due = due_cache[id(opt)] = [
                    (t_o, min(t_d + dests[d] for d, t_d in arr.items() if d in dests), key)
                    for t_o, arr, key in plan.get(o, []) if any(d in dests for d in arr)]
            if due:
                fits = [x for x in due if x[1] <= deadline - u_buffer] or \
                       [x for x in due if x[1] <= deadline]          # no bus with the buffer: drop it
                bus, _, key = max(fits) if fits else min(due)       # none fits: take the first bus
                p.update(board_stop=o, dests=dests, planned_bus=bus, planned_trip=key,
                         status="not_picked_up", plan_fits=bool(fits),
                         at_stop=bus - u_early)
                p["leave"] = p["at_stop"] - access
        pax.append(p)
    return pax


def simulate(net, trips, pax, rng, cap=None):
    """trips: list of (route, depart_min). Mutates pax; returns (trip_log, stop_log).
    cap: seats a bus may fill (default BUS_CAP); the robust search plans with fewer (encoding.SEARCH_CAP)."""
    cap = cap or BUS_CAP
    waiting_src = {}
    for i, p in enumerate(pax):
        if p["board_stop"]:
            waiting_src.setdefault(p["board_stop"], []).append((p["at_stop"], i))
    for s in waiting_src:
        waiting_src[s].sort()
    src_ptr = {s: 0 for s in waiting_src}
    present = {s: deque() for s in waiting_src}

    events, trip_state = [], []
    for k, (route, dep) in enumerate(sorted(trips, key=lambda x: x[1])):
        speed = SPEED_KMH * ACTUAL_SPEED
        trip_state.append({"route": route, "depart": dep, "speed": speed, "onboard": {}, "load": 0,
                           "max_load": 0, "boarded": 0,
                           "plan": planned_times(net.routes[route], dep) if HOLD else None})
        heapq.heappush(events, (dep, k, 0))

    stop_log = []
    while events:
        t, k, i = heapq.heappop(events)
        tr = trip_state[k]
        R = net.routes[tr["route"]]
        path = R["path"]
        if i == len(path):                                  # back at the start: trip over
            tr["end"] = t
            continue
        stop = path[i]
        n_off = len(tr["onboard"].pop(i, []))
        tr["load"] -= n_off
        n_on = 0
        if stop in present and stop not in NO_PASSENGER_STOPS:
            src, ptr = waiting_src[stop], src_ptr[stop]
            while ptr < len(src) and src[ptr][0] <= t:
                present[stop].append(src[ptr][1]); ptr += 1
            src_ptr[stop] = ptr
            keep = deque()
            nxt = R["next_pos"][i]
            while present[stop]:
                j = present[stop].popleft()
                p = pax[j]
                best = None
                for d, egress in p["dests"].items():
                    if d in nxt:
                        pos = nxt[d]
                        eta = t + (R["cum_km"][pos] - R["cum_km"][i]) / tr["speed"] * 60 + egress
                        if best is None or eta < best[0]:
                            best = (eta, pos, d)
                if best is None or tr["load"] >= cap:
                    keep.append(j)
                    continue
                p.update(route=tr["route"], board_t=t, alight_stop=best[2], status="riding", trip=k,
                         boarded_trip=(tr["route"], tr["depart"]))
                p["_pos"] = best[1]
                tr["onboard"].setdefault(best[1], []).append(j)
                tr["load"] += 1; tr["boarded"] += 1; n_on += 1
            present[stop] = keep
        tr["max_load"] = max(tr["max_load"], tr["load"])
        dwell = 0.0 if i == 0 else ACTUAL_DWELL * min(DWELL_BASE_S + DWELL_PER_PAX_S * (n_on + n_off), DWELL_MAX_S) / 60
        stop_log.append((k, tr["route"], i, stop, t, n_on, n_off, tr["load"]))
        t_leave = t + dwell
        if tr["plan"] is not None:
            t_leave = max(t_leave, tr["plan"][i])           # early bus waits for its timetable time
        heapq.heappush(events, (t_leave + R["legs"][i] / tr["speed"] * 60, k, i + 1))

    # alight times from the stop log
    arrive_at = {(k, i): t for k, _, i, _, t, *_ in stop_log}
    for p in pax:
        if p["status"] == "riding":
            p["alight_t"] = arrive_at[(p["trip"], p["_pos"])]
            p["in_class"] = p["alight_t"] + p["dests"][p["alight_stop"]]
            p["status"] = "on_time" if p["in_class"] <= p["deadline"] else "late"
    for p in pax:
        p["late_cause"] = late_cause(p)
    trip_log = pd.DataFrame([{"trip": k, "route": s["route"], "depart": s["depart"], "end": s["end"],
                              "speed_kmh": round(s["speed"], 1), "boarded": s["boarded"],
                              "max_load": s["max_load"], "km": net.routes[s["route"]]["loop_km"]}
                             for k, s in enumerate(trip_state)])
    stop_log = pd.DataFrame(stop_log, columns=["trip", "route", "seq", "stop", "time", "on", "off", "load"])
    return trip_log, stop_log


def late_cause(p):
    """One reason per late student-day (None if on time); keys of CAUSES."""
    if p["status"] == "on_time":
        return None
    if p["status"] == "no_route":
        return "no_route"
    if not p.get("plan_fits", True):
        return "no_bus_in_time"
    got = p.get("boarded_trip")
    if got and got[1] < p["planned_trip"][1]:           # caught an earlier bus that was running late
        return "bus_slow"
    if got != p["planned_trip"]:                        # did not get on the planned bus
        return "bus_full"
    return "bus_slow"


def buses_needed(trip_log):
    """Per route: most trips on the road at once (a bus is free again when its trip ends)."""
    out = {}
    for route, g in trip_log.groupby("route"):
        free, n = [], 0
        for dep, end in sorted(zip(g["depart"], g["end"])):
            if free and free[0] <= dep:
                heapq.heapreplace(free, end)
            else:
                heapq.heappush(free, end); n += 1
        out[route] = n
    return out


def hhmm(m):
    m = int(round(m))
    return f"{m // 60:02d}:{m % 60:02d}"
