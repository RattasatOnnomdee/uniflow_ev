"""Simulator: solution -> L (late), E (extra waiting), B (bus rounds per day), D (km per day), Z.

Steps (docs/problem_definition.md, sections 3-6):
  1. Times. Every bus leaves the depot (convention centre), drives empty to the route's first dorm stop, serves
     the route and drives empty back. Time to reach each point = road-network km / 20 km/h
     + 50-70 s at every stop before it (two buildings that share one bus stop, e.g. LC2 and LC3, back to back
     = one stop). Cycle time = to the last building + stop + empty run back to the depot.
     A route with a leg that has no road path is infeasible: Z = inf (rejected).
  2. Rides. For each (dorm stop, building) pair: every departure of every route that visits both.
  3. Buses per departure (m). With 60 s stops, each student counts 1/k on each of the k rides that
     reach the building 5-10 min before class (or 1 on the fallback ride below);
     m = ceil(most students on any weekday / 35), at least 1, limited by
     C7 (<= 6 buses of the route on the road: the route's own buses) and C6 (<= 30 in total). Same every day.
  4. Each day, each seed (Sequential Random):
       - the student wants a ride (any route) that reaches the building 5-10 min before class and picks
         one of them at random ("Sequential Random"); if there is none, the latest ride that still
         arrives by class start - 5 min (arriving earlier than wanted, but not late);
       - students board in order of that departure time (random order within the same time);
         if the departure is full they take the next ride;
       - late = arrive after class start - 5 min, or no ride at all;
       - early = minutes waited beyond 10 min before class (E, summed) and the number of such trips
         (soft constraint C8: reported next to Z, not inside it).
     Because every route visits all dorm stops before the buildings, the most people on a bus is when it
     leaves the last dorm stop, so capacity = 35 x m per departure.
  5. B = sum of m (per day), D = sum of m x round km (per day). L, E = mean over seeds over 5 days.
     Z = lambda1 * L / N + lambda2 * (1 - D_min / D)      both terms are shares in [0, 1], both minimised
     (D_min = 1062.72 km/day, a lower bound fixed from the data before searching, see model.py)
"""
import math

import numpy as np

from model import (BUS_PER_ROUTE, CAP, D_MIN, DWELL_S, EARLY_MAX, FLEET, LAMBDA, LATE_MARGIN,
                   SPEED)

SEEDS_SEARCH = (0, 1, 2)          # same seeds for every solution while searching
SEEDS_FINAL = tuple(range(10))    # final evaluation of the best solutions


def route_times(route, data, dwell_s):
    """Minutes from departure to each point of the route, and the cycle time.
    With a depot: the departure time is when the bus leaves the depot (ศูนย์ประชุม); it drives empty to the
    first dorm stop, serves the route, and drives empty back to the depot (C9). Without a depot (tests):
    the bus leaves from the first dorm stop and comes back to it."""
    seq = [data.idx[p] for p in route["dorms"] + route["blds"]]
    home = data.idx[data.depot] if data.depot else seq[0]
    lead = data.dist[home, seq[0]]                                   # empty run depot -> first dorm
    legs = np.array([data.dist[a, b] for a, b in zip(seq, seq[1:])])
    km = lead + np.concatenate([[0.0], np.cumsum(legs)])
    stop_no = np.cumsum(np.concatenate([[1], legs > 0])) - 1         # same bus stop back to back = one stop
    off = km / SPEED * 60 + stop_no * dwell_s / 60
    cycle = off[-1] + dwell_s / 60 + data.dist[seq[-1], home] / SPEED * 60
    return dict(zip(seq, off)), cycle


def route_feasible(route, data):
    """True if every leg depot -> dorms -> buildings -> depot has a road path."""
    seq = [data.idx[p] for p in route["dorms"] + route["blds"]]
    home = data.idx[data.depot] if data.depot else seq[0]
    path = [home] + seq + [home]
    return all(np.isfinite(data.dist[a, b]) for a, b in zip(path, path[1:]))


def route_loop_km(route, data):
    """km of one round: depot (or first dorm) -> dorms -> buildings -> back."""
    seq = [data.idx[p] for p in route["dorms"] + route["blds"]]
    home = data.idx[data.depot] if data.depot else seq[0]
    path = [home] + seq + [home]
    return float(sum(data.dist[a, b] for a, b in zip(path, path[1:])))


def build_rides(sol, data, dwell_s):
    """deps: list of (route, time, cycle). rides[(dorm, bld)] = arrays sorted by departure time."""
    deps, per_pair = [], {}
    for k, r in enumerate(sol):
        off, cycle = route_times(r, data, dwell_s)
        first = len(deps)
        deps += [(k, t, cycle) for t in r["deps"]]
        for h in r["dorms"]:
            for b in r["blds"]:
                key = (data.idx[h], data.idx[b])
                for j, t in enumerate(r["deps"]):
                    per_pair.setdefault(key, []).append((t + off[data.idx[h]], t + off[data.idx[b]], first + j))
    rides = {}
    for key, lst in per_pair.items():
        lst.sort()
        a = np.array(lst)
        rides[key] = (a[:, 0], a[:, 1], a[:, 2].astype(int))      # board time, arrive time, departure id
    return deps, rides


def options(day_trips, rides):
    """For each (dorm stop, building) pair of the day: its trips, its rides and, per trip,
       ok    rides that reach the building 5-10 min before class (the good window), and
       back  the latest ride that still arrives by class start - 5 min (used when no ride is in the window:
             the student arrives earlier than wanted, but is not late)."""
    h, b, s = day_trips
    pairs = h * 10_000 + b
    for key in np.unique(pairs):
        sel = np.where(pairs == key)[0]
        r = rides.get((key // 10_000, key % 10_000))
        if r is None:
            yield sel, None, None, None
            continue
        arrive = r[1][None, :]
        on_time = arrive <= (s[sel] - LATE_MARGIN)[:, None]
        ok = on_time & (arrive >= (s[sel] - EARLY_MAX)[:, None])
        latest = np.where(on_time, r[1][None, :], -np.inf)
        back = np.where(on_time.any(1), latest.argmax(1), -1)
        yield sel, r, ok, back                                       # ok: trips x rides


def choose(day_trips, rides, rng):
    """For each trip: index (into its pair's rides) of the ride the student wants.
       A ride in the 5-10 min window at random; if none, the latest ride that is still on time; -1 if none."""
    pick = np.full(len(day_trips[0]), -1)
    for sel, r, ok, back in options(day_trips, rides):
        if r is None:
            continue
        score = np.where(ok, rng.random(ok.shape), -1.0)
        pick[sel] = np.where(ok.any(1), score.argmax(1), back)
    return pick


def fleet(sol, data, deps, rides):
    """Buses per departure (m). Each student counts 1/k on each of the k rides in their 5-10 min window,
    or 1 on their fallback ride (the latest one still on time); worst weekday."""
    want = np.zeros(len(deps))
    for day in data.trips:
        count = np.zeros(len(deps))
        for sel, r, ok, back in options(day, rides):
            if r is None:
                continue
            k = ok.sum(1, keepdims=True)
            share = np.where(ok, 1 / np.maximum(k, 1), 0).sum(0)    # expected students per ride
            fall = back[(k[:, 0] == 0) & (back >= 0)]                # students with no ride in the window
            share += np.bincount(fall, minlength=len(share))
            np.add.at(count, r[2], share)
        want = np.maximum(want, count)

    m = np.zeros(len(deps), dtype=int)
    on_road = []                                   # (back time, route, buses)
    for i in sorted(range(len(deps)), key=lambda i: deps[i][1]):
        k, t, cycle = deps[i]
        on_road = [x for x in on_road if x[0] > t]
        used_total = sum(x[2] for x in on_road)
        used_route = sum(x[2] for x in on_road if x[1] == k)
        free = min(BUS_PER_ROUTE - used_route, FLEET - used_total)
        need = max(1, math.ceil(want[i] / CAP - 1e-9))
        m[i] = max(0, min(need, free))
        if m[i]:
            on_road.append((t + cycle, k, m[i]))
    return m, want


def evaluate(sol, data, seeds=SEEDS_SEARCH, detail=False):
    """Run the simulation. Returns dict with L, B, Z (and more when detail=True)."""
    bad = [k + 1 for k, r in enumerate(sol) if not route_feasible(r, data)]
    if bad:                                   # no road path on some leg: reject (never count it as 0 km)
        return {"L": float(data.N), "late_rate": 1.0, "f_D": 1.0, "E": 0.0, "early_min_per_trip": 0.0,
                "early_rate": 0.0, "B": 0,
                "D": float("inf"), "Z": float("inf"), "infeasible_routes": bad, "feasible": False,
                "wait_mean_min": None, "wait_max_min": None, "skipped_departures": None,
                "buses": 0, "rounds_per_bus": 0, "seat_use": 0}
    mid = sum(DWELL_S) / 2
    deps, rides = build_rides(sol, data, mid)
    m, want = fleet(sol, data, deps, rides)
    B = int(m.sum())

    lates, earlies, early_n, riders = [], [], [], 0
    wait_sum, wait_n, wait_max = 0.0, 0, 0.0          # minutes at the building before class (reporting only)
    for seed in seeds:
        rng = np.random.default_rng(seed)
        dwell = rng.uniform(*DWELL_S)
        deps_s, rides_s = build_rides(sol, data, dwell)
        late, early, n_early = 0, 0.0, 0
        for day in data.trips:
            n = len(day[0])
            pick = choose(day, rides_s, rng)
            seats = m * CAP
            key = np.where(pick >= 0, [rides_s[(h, b)][0][p] if p >= 0 else 0
                                       for h, b, p in zip(day[0], day[1], pick)], np.inf)
            order = np.lexsort((rng.random(n), key))           # by wanted board time, random ties
            for i in order:
                p = pick[i]
                if p < 0:
                    late += 1
                    continue
                board, arrive, dep = rides_s[(day[0][i], day[1][i])]
                while p < len(dep) and seats[dep[p]] == 0:      # full -> next ride
                    p += 1
                if p == len(dep):
                    late += 1
                    continue
                seats[dep[p]] -= 1
                riders += 1
                wait = day[2][i] - arrive[p]                     # minutes before class
                if wait >= 0:
                    wait_sum, wait_n, wait_max = wait_sum + wait, wait_n + 1, max(wait_max, wait)
                if wait < LATE_MARGIN:
                    late += 1
                elif wait > EARLY_MAX:
                    early += wait - EARLY_MAX                    # extra waiting beyond 10 min (reported, C8)
                    n_early += 1
        lates.append(late)
        earlies.append(early)
        early_n.append(n_early)

    L = float(np.mean(lates))
    E = float(np.mean(earlies))                                  # extra waiting minutes over 5 days
    l1, l2 = LAMBDA
    loop = [route_loop_km(r, data) for r in sol]
    D = float(sum(mm * loop[k] for (k, _, _), mm in zip(deps, m)))   # km driven per day, empty runs included
    f_late, f_D = L / data.N, 1 - D_MIN / D                      # both in [0, 1], both minimised
    Z = l1 * f_late + l2 * f_D
    out = {"L": L, "late_rate": f_late, "f_D": f_D, "E": E, "early_min_per_trip": E / data.N,
           "early_rate": float(np.mean(early_n)) / data.N, "B": B, "D": D, "Z": Z,
           # reporting only (not in Z): wait at the building before class, departures that got no bus
           "wait_mean_min": round(wait_sum / max(1, wait_n), 2), "wait_max_min": round(float(wait_max), 1),
           "skipped_departures": int((m == 0).sum()), "feasible": True}
    if detail:
        def peak(route=None):                                  # most buses on the road at the same time
            ev = sorted([(t, mm) for (kk, t, c), mm in zip(deps, m) if route in (None, kk)] +
                        [(t + c, -mm) for (kk, t, c), mm in zip(deps, m) if route in (None, kk)])
            now = best = 0
            for _, dm in ev:                                   # a bus back at time t can leave again at t
                now += dm
                best = max(best, now)
            return best
        buses = peak()
        out.update(late_runs=lates, m=m.tolist(), want=want.astype(int).tolist(),
                   deps=[(k + 1, int(t)) for k, t, _ in deps],
                   cycle_min={k + 1: round(float(c), 1) for k, _, c in deps},
                   buses_per_route={k + 1: int(peak(k)) for k in range(len(sol))}, buses=int(buses),
                   rounds_per_bus=round(B / max(1, buses), 1),
                   seat_use=round(riders / len(seeds) / len(data.trips) / max(1, B * CAP), 3))
    return out
