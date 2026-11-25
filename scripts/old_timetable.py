"""Reference numbers from the OLD official EV timetable (5 routes), used in the objective.

Source of the timetable: the official route cards in docs/reference/route_cards/
(Thammasat Sustainability / life@thammasat rangsit), typed into data/raw/routes.json:
each route's stops, weekday service hours (start, end) and printed headway range ("รถออกทุกๆ").

Part 1  B_old  = bus rounds per day between 07:30 and 18:00.
        Only needs start time and headway: departures are start, start + h, start + 2h, ...
        h = middle of the printed range (e.g. 15-20 min -> 17.5 min). No distance or speed involved.

Part 2  late rate of the old timetable, simulated on the same students (data/clean/).
        Same rules as the new model: road-network distance (scripts/road_network.py), 20 km/h, 50-70 s at each stop,
        35 seats, 1 bus per departure. A student wants a ride that reaches the building 5-10 min before
        class (one at random); if none, the latest ride still on time. Late = arrive after class start - 5 min
        or no ride; minutes waited beyond 10 min are summed (E). Full bus -> next bus. Old stops are not at our buildings, so students walk (5 km/h, straight line)
        to any old stop within 500 m of their dorm stop / class building.
        Random per run: headway inside the printed range, stop time, ride choice, boarding order. 10 runs (seed 0-9).

What-if: a fixed number of buses per route (team question 2026-11-23)
        python3 scripts/old_timetable.py 6
        Each old route keeps its stops and service hours, but has 6 buses that loop all day without a break,
        evenly spaced, so the headway = round-trip time / 6 (instead of the printed headway).
        Round trip = route length (road network, back to the first stop) at 20 km/h + 50-70 s at every stop.
        Part 1 then counts the bus rounds of that timetable, part 2 simulates it with the same rules.

Run:  python3 scripts/old_timetable.py            (printed headways, the reference numbers)
      python3 scripts/old_timetable.py <buses>    (what-if: <buses> buses looping on every route)
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import road_network

ROOT = Path(__file__).resolve().parents[1]
RAW, CLEAN = ROOT / "data" / "raw", ROOT / "data" / "clean"
W0, W1 = 7 * 60 + 30, 18 * 60          # 07:30-18:00
SPEED, WALK, CAP, WALK_MAX_KM = 20.0, 5.0, 35, 0.5     # same driving as the new model (scripts/model.py)
# driving km = road network (scripts/road_network.py); walking stays straight line at 5 km/h
LATE_MARGIN, EARLY_MAX = 5, 10            # on time = reach the building 5-10 min before class
DWELL_S = (50, 70)
RUNS = 10
FLEET = int(sys.argv[1]) if len(sys.argv) > 1 else None     # what-if: buses looping on each route
DAYS = ["mon", "tue", "wed", "thu", "fri"]


def tmin(s):
    return int(s[:2]) * 60 + int(s[3:5])


def hhmm(m):
    m = round(m * 2) / 2
    return f"{int(m // 60):02d}:{int(m % 60):02d}" + (".5" if m % 1 else "")


def hav(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(h))


ROUTES = json.load(open(RAW / "routes.json"))


# ---------------------------------------------------------------- part 1: B_old

def departures(start, end, hw):
    out, t = [], start
    while t <= end:
        out.append(t)
        t += hw
    return out


def cycle_min(route, dwell_min):
    """Round trip of one bus: along the route and back to the first stop, plus a stop at every stop."""
    return route["loop_km"] / SPEED * 60 + len(route["pos"]) * dwell_min


def headway(route, raw, dwell_min, rng=None):
    """Printed headway (middle of the range, or random inside it), or round trip / FLEET in the what-if."""
    if FLEET:
        return cycle_min(route, dwell_min) / FLEET
    lo, hi = raw
    return (lo + hi) / 2 if rng is None else int(rng.integers(lo, hi + 1))


def part1():
    rows = []
    routes = build_routes()[0]
    for r, b in zip(ROUTES["routes"], routes):
        lo, hi = r["headway_min"]
        hw = headway(b, r["headway_min"], sum(DWELL_S) / 2 / 60)
        deps = [t for t in departures(tmin(r["start"]), tmin(r["end"]), hw) if W0 <= t < W1]
        rows.append(dict(route=r["name"], service=f'{r["start"]}-{r["end"]}', printed=f"{lo}-{hi}",
                         loop_km=round(b["loop_km"], 2), cycle_min=round(cycle_min(b, sum(DWELL_S) / 2 / 60), 1), headway_used=round(hw, 1), first=hhmm(deps[0]), last=hhmm(deps[-1]), rounds=len(deps)))
    t = pd.DataFrame(rows)
    print("PART 1  bus rounds per day 07:30-18:00 " +
          (f"(what-if: {FLEET} buses looping per route, headway = round trip / {FLEET})" if FLEET
           else "(headway = middle of printed range)"))
    print(t.to_string(index=False))
    print(f"B_old = {t['rounds'].sum()}")
    print(f"D_old = sum(rounds x loop_km) = {(t['rounds'] * t['loop_km']).sum():.1f} road km per day\n")
    return t


# ---------------------------------------------------------------- part 2: late rate

def build_routes():
    """Old routes on the road network. A route-card place with several stops (e.g. both sides of the road) uses
    the member the bus reaches first from the previous point (the stop on its side of the road); shape points
    ("via") keep the bus on the road the team traced on the map."""
    stops = pd.read_csv(RAW / "stops.csv").set_index("id")
    coord = {i: (r.lat, r.lon) for i, r in stops.iterrows()}
    groups = ROUTES["groups"]
    rn = road_network.net()

    def stop_snap(sid):
        r = stops.loc[sid]
        return rn.snap_stop(sid, r.lat, r.lon, r.road if isinstance(r.road, str) else None)

    def options(e):
        """(stop id or None, list of possible snaps)"""
        if isinstance(e, dict):
            v = e["via"]
            if isinstance(v, str):
                return None, [stop_snap(v)]
            return None, rn.snap_any_direction("via", v[0], v[1])
        return "stop", [stop_snap(m) for m in (groups[e] if e in groups else [e])]

    out = []
    for r in ROUTES["routes"]:
        seq = list(r["stops"])
        if r.get("return_same_way"):          # START -> END, then back the same way
            back = [e for e in r["stops"] if not (isinstance(e, dict) and e.get("outbound_only"))][::-1][1:]
            seq = seq + back[:-1] + list(r.get("return_via_end", [])) + back[-1:]
        snaps, km = [], [0.0]
        for e in seq:
            kind, opts = options(e)
            opts = [o for o in opts if o is not None]
            if not opts:
                raise SystemExit(f"route {r['name']}: {e} is not near a usable road")
            if snaps:
                legs = [rn.dist_m(snaps[-1][1], o) for o in opts]
                o = opts[int(np.argmin(legs))]
                km.append(km[-1] + min(legs) / 1000)
            else:
                o = opts[0]
            snaps.append((kind, o))
        # (stop id, km from start, number of stops before it)
        pos, n = [], 0
        for (kind, sn), d in zip(snaps, km):
            if kind:
                pos.append((sn.stop, d, n))
                n += 1
        stop_snaps = [sn for kind, sn in snaps if kind]
        loop_km = km[-1] + rn.dist_m(snaps[-1][1], snaps[0][1]) / 1000
        if not math.isfinite(loop_km):
            raise SystemExit(f"route {r['name']}: no road path for the full loop")
        out.append(dict(name=r["name"], start=tmin(r["start"]), end=tmin(r["end"]), hw=r["headway_min"], pos=pos,
                        coord=[coord[sn.stop] for sn in stop_snaps], loop_km=loop_km,
                        snaps=[sn for _, sn in snaps]))           # every point driven through (for maps)
    return out, coord


def load_trips():
    points = pd.read_csv(CLEAN / "points.csv").set_index("point_id")
    sched = pd.read_csv(CLEAN / "schedule.csv").set_index("subject_id")
    stud = pd.read_csv(CLEAN / "students.csv")
    trips = []
    for _, s in stud.iterrows():
        for d, col in enumerate(DAYS):
            sid = s[col]
            if pd.isna(sid) or sched.at[sid, "building"] not in points.index:
                continue
            trips.append((d, s["stop"], sched.at[sid, "building"], tmin(sched.at[sid, "start_time"])))
    pcoord = {p: (r.lat, r.lon) for p, r in points.iterrows()}
    return trips, pcoord


def run(seed, routes, near, trips):
    rng = np.random.default_rng(seed)
    dwell = rng.uniform(*DWELL_S) / 60
    buses = []                                   # (route index, departure time)
    for k, r in enumerate(routes):
        hw = headway(r, r["hw"], dwell, rng)
        buses += [(k, t) for t in departures(r["start"], r["end"], hw)]

    def at(k, t0, p):                            # time the bus reaches stop p of route k
        _, km, n = routes[k]["pos"][p]
        return t0 + km / SPEED * 60 + n * dwell

    opts = {}                                    # (dorm stop, building) -> rides sorted by board time
    for o, b in {(o, b) for _, o, b, _ in trips}:
        lst = []
        for bus, (k, t0) in enumerate(buses):
            pos = routes[k]["pos"]
            for i, (si, _, _) in enumerate(pos):
                if si not in near[o]:
                    continue
                for j in range(i + 1, len(pos)):
                    sj = pos[j][0]
                    if sj in near[b]:
                        lst.append((at(k, t0, i) - near[o][si], at(k, t0, j) + near[b][sj], bus, i, j))
        opts[(o, b)] = sorted(lst)

    late, early = 0, 0.0
    for d in range(5):
        load = {}
        todo = []
        for n in rng.permutation(len(trips)):
            dd, o, b, s = trips[n]
            if dd != d:
                continue
            lst = opts[(o, b)]
            ok = [i for i, x in enumerate(lst) if s - EARLY_MAX <= x[1] <= s - LATE_MARGIN]   # 5-10 min early
            on_time = [i for i, x in enumerate(lst) if x[1] <= s - LATE_MARGIN]
            if ok:
                first = int(rng.choice(ok))                                    # random ride in the window
            elif on_time:
                first = max(on_time, key=lambda i: lst[i][1])                  # latest ride still on time
            else:
                first = None
            todo.append((lst[first][0] if first is not None else 1e9, n, first))
        for _, n, first in sorted(todo):
            s, lst = trips[n][3], opts[trips[n][1:3]]
            got = next((x for x in (lst[first:] if first is not None else [])
                        if all(load.get((x[2], g), 0) < CAP for g in range(x[3], x[4]))), None)
            if got is None:
                late += 1
                continue
            for g in range(got[3], got[4]):
                load[(got[2], g)] = load.get((got[2], g), 0) + 1
            if got[1] > s - LATE_MARGIN:
                late += 1
            elif s - got[1] > EARLY_MAX:
                early += s - got[1] - EARLY_MAX          # minutes waited beyond 10 min before class
    return late, early


def part2():
    routes, coord = build_routes()
    trips, pcoord = load_trips()
    near = {p: {s: hav(c, coord[s]) / WALK * 60 for s in coord if hav(c, coord[s]) <= WALK_MAX_KM}
            for p, c in pcoord.items()}
    n = len(trips)
    rows = []
    print(f"PART 2  late rate of the old timetable, N = {n} first-class trips, {RUNS} runs")
    for seed in range(RUNS):
        late, early = run(seed, routes, near, trips)
        rows.append(dict(seed=seed, late=late, late_rate=late / n, E=early, early_min_per_trip=early / n))
        print(f"  seed {seed}: late {late:5d}  rate {late / n:.3f}  extra wait {early / n:5.1f} min per trip")
    r = pd.DataFrame(rows)
    print(f"late rate: mean {r.late_rate.mean():.3f}  sd {r.late_rate.std():.3f}  "
          f"min {r.late_rate.min():.3f}  max {r.late_rate.max():.3f}")
    print(f"extra wait beyond 10 min: mean {r.early_min_per_trip.mean():.2f} min per trip")
    return r


if __name__ == "__main__":
    part1()
    part2()
