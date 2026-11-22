"""Simulation of one week of EV shuttle service on the simplified map.

A solution is a set of bus LINES; a line is an ordered list of points (dorm areas / buildings).
The timetable is FIXED (advisor, 2026-11-21): every line leaves its first point every HEADWAY_MIN
minutes from SERVICE_START to SERVICE_END, the same every day. So the algorithms only choose the
routes (which points, in which order); the routes are the same all 5 days.

Model (assumptions for the report):
  - Travel time = straight-line distance / SPEED_KMH (constant speed), plus DWELL_MIN at every stop.
  - A bus runs its line once (first point -> last point), then drives back empty to the first point.
    Passengers ride only forward on one run: from their dorm point to their building point, which
    must come later in the line's order (a line may pass a point twice, like the old routes). No transfers.
  - Buses a line needs = ceil(cycle time / headway) (cycle = one run + the drive back), so a longer
    line needs more buses. B = sum over lines; at most FLEET_MAX buses.
  - Capacity BUS_CAP per bus, checked on every leg of the run.
  - Sequential random (advisor): students are put in one at a time, in random order. Each picks at
    random one trip from every trip of every line that takes them from their dorm point to their
    building point on time (by the deadline) and at most EARLY_MAX_MIN early (no such trip: the
    latest on-time trip, else the first trip). If that bus is full on their part of the run, they
    take the next trip of the same line, and so on.
  - Late (binary, per student and day): reaches the building after the deadline, or no line goes
    from their dorm point to their building point, or every trip is full.

Randomness: `seed` (order and trip choices). During the search the seed is fixed (SIM_SEED), so a
solution always gets the same score and all algorithms are compared on the same random draws.
The final evaluation repeats the simulation with many seeds and with the students dealt to the dorm
buildings again (World(dorm_seed=...)), because the real data gives only the number per dorm.
"""
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
WEEKDAYS = ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์"]

SPEED_KMH = 30.0
DWELL_MIN = 0.5          # minutes a bus stops at each point
BUS_CAP = 30
FLEET_MAX = 30
HEADWAY_MIN = 10
SERVICE_START = 7 * 60   # first departure 07:00
SERVICE_END = 16 * 60 + 30   # last departure at or before 16:30
EARLY_MAX_MIN = 30       # students do not want to arrive more than this early
WALK_KM = 0.5            # same as scripts/1_data/build_demand.py
SIM_SEED = 2026


class World:
    """The fixed data of the problem: points, distances, and the bus riders of each day.

    dorm_seed: None = the dorms of data/clean/demand.csv; a number = deal the students to the dorm
    buildings again at random (each dorm keeps its number of students), then redo the walk rule."""

    def __init__(self, headway=HEADWAY_MIN, dorm_seed=None):
        pts = pd.read_csv(ROOT / "data" / "derived" / "points.csv", encoding="utf-8-sig")
        self.points = list(pts["place"])
        self.types = dict(zip(pts["place"], pts["type"]))
        D = pd.read_csv(ROOT / "data" / "derived" / "distance_km.csv", index_col=0, encoding="utf-8-sig")
        self.dist = D.loc[self.points, self.points].to_numpy()
        self.minutes = self.dist / SPEED_KMH * 60          # driving time between points
        self.headway = headway
        self.departures = np.arange(SERVICE_START, SERVICE_END + 1, headway)
        idx = {p: i for i, p in enumerate(self.points)}
        d = pd.read_csv(ROOT / "data" / "clean" / "demand.csv", encoding="utf-8-sig")
        if dorm_seed is not None:
            places = pd.read_csv(ROOT / "data" / "config" / "places.csv", dtype=str)
            member = {m: p for p, ms in zip(places["place"], places["members"]) for m in ms.split("|")}
            st = d.drop_duplicates("student_id")[["student_id", "dorm"]].sort_values("student_id")
            new = dict(zip(st["student_id"], np.random.default_rng(dorm_seed).permutation(st["dorm"].to_numpy())))
            d["dorm"] = d["student_id"].map(new)
            d["home"] = d["dorm"].map(member)
            d["dist_km"] = [D.at[h, b] for h, b in zip(d["home"], d["dest"])]
            d["mode"] = np.where(d["dist_km"] <= WALK_KM, "walk", "bus")
        bus = d[d["mode"] == "bus"]
        self.days = []
        for day in WEEKDAYS:
            q = bus[bus["day"] == day]
            self.days.append((q["home"].map(idx).to_numpy(), q["dest"].map(idx).to_numpy(),
                              q["deadline_min"].to_numpy()))
        self.riders = sum(len(h) for h, _, _ in self.days)

    def line_times(self, line):
        """Minutes from the departure at the first point to each point of the line, and the cycle time."""
        off = [0.0]
        for a, b in zip(line, line[1:]):
            off.append(off[-1] + DWELL_MIN + self.minutes[a, b])
        cycle = off[-1] + DWELL_MIN + self.minutes[line[-1], line[0]]
        return off, cycle

    def buses(self, lines):
        return sum(math.ceil(self.line_times(l)[1] / self.headway) for l in lines)


def simulate(world, lines, detail=False, seed=SIM_SEED):
    """lines: list of point-index lists (each with >= 2 distinct points).
    Returns late student-days, buses, trips, average load, and (detail) per-rider outcomes."""
    dep = world.departures
    n_dep = len(dep)
    info = []
    for l in lines:
        off, _ = world.line_times(l)
        pair = {}                                     # (from, to) -> first ride on the line, if any
        for i, a in enumerate(l):
            for j in range(i + 1, len(l)):
                if l[j] != a:
                    pair.setdefault((a, l[j]), (i, j))
        info.append({"pair": pair, "off": np.array(off)})
    choices = {}                                      # (from, to, deadline) -> (on-time trips, fallback)

    def trips_for(h, b, dl):
        key = (h, b, dl)
        if key not in choices:
            ok, fallback = [], None
            for li, inf in enumerate(info):
                if (h, b) not in inf["pair"]:
                    continue
                arr = dep + inf["off"][inf["pair"][(h, b)][1]]
                ok += [(li, int(k)) for k in np.nonzero((arr <= dl) & (arr >= dl - EARLY_MAX_MIN))[0]]
                on_time = np.nonzero(arr <= dl)[0]
                k = int(on_time[-1]) if len(on_time) else 0
                rank = (0, -arr[k]) if len(on_time) else (1, arr[k])
                if fallback is None or rank < fallback[0]:
                    fallback = (rank, li, k)
            choices[key] = (ok, None if fallback is None else fallback[1:])
        return choices[key]

    late_total, rows, max_loads = 0, [], []
    for di, (home, dest, deadline) in enumerate(world.days):
        rng = np.random.default_rng([seed, di])
        load = [np.zeros((n_dep, max(1, len(l) - 1)), dtype=int) for l in lines]
        fate = np.full(len(home), -1.0)               # arrival minute, -1 = never on a bus
        for r in rng.permutation(len(home)):          # put the students in one at a time, random order
            h, b, dl = home[r], dest[r], deadline[r]
            ok, fallback = trips_for(h, b, dl)
            if ok:
                li, k = ok[rng.integers(len(ok))]
            elif fallback is not None:
                li, k = fallback
            else:
                continue                              # no line serves this trip: late
            ph, pb = info[li]["pair"][(h, b)]
            L = load[li]
            while k < n_dep and L[k, ph:pb].max() >= BUS_CAP:
                k += 1                                # full: the next trip of the same line
            if k < n_dep:
                L[k, ph:pb] += 1
                fate[r] = dep[k] + info[li]["off"][pb]
        late = (fate < 0) | (fate > deadline)
        late_total += int(late.sum())
        for L in load:
            used = L.max(axis=1)
            max_loads += list(used[used > 0])
        if detail:
            rows.append(pd.DataFrame({"day": WEEKDAYS[di], "home": [world.points[i] for i in home],
                                      "dest": [world.points[i] for i in dest], "deadline_min": deadline,
                                      "arrival_min": np.where(fate < 0, np.nan, fate), "late": late}))
    out = {"late": late_total, "riders": world.riders, "buses": world.buses(lines),
           "trips": len(lines) * n_dep * len(world.days), "used_trips": len(max_loads),
           "occupancy": float(np.mean(max_loads) / BUS_CAP) if max_loads else 0.0}
    if detail:
        out["detail"] = pd.concat(rows, ignore_index=True)
    return out
