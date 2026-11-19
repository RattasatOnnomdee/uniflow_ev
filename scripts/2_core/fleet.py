"""Fleet size for a set of trips, with buses shared across routes (proposal 2).

A bus can run trip j after trip i if, after trip i ends, it can drive empty (deadhead) from the
end of trip i to the start of trip j and be there by j's departure. The fewest buses that run
every trip is a minimum path cover of this "can follow" graph (buses = trips - maximum matching;
Dilworth / Fulkerson). It is solved as an assignment problem (Hungarian method, scipy
linear_sum_assignment): each trip is followed by one next trip or ends its bus's day; ending a day
costs BUS_COST (one bus), following costs the empty km. So it finds the fewest buses first, then
the least empty driving among those. This is exact (not a heuristic). Each bus starts at the depot (Convention, the EV rest point),
cannot leave before FIRST_OUT, and drives back to the depot after its last trip; all empty
driving is counted in deadhead_km. The chains of trips are the run sheets for the drivers.

Used by evaluate.py for every method (old timetable, GA, SA, PSO, ACO).
"""
from collections import defaultdict

import numpy as np
from scipy.optimize import linear_sum_assignment

DEPOT = "Convention"
FIRST_OUT = 7 * 60        # no bus leaves the depot before 07:00
SPEED_KMH = 40.0
MIN_LAYOVER = 0.0         # minutes a bus needs between trips (besides driving)
BUS_COST = 1e5            # assignment cost of one more bus: far above any empty driving (km)
INFEASIBLE = 1e9


def plan_fleet(trips, dist, enforce_first_out=True):
    """trips: list of dicts with start_stop, end_stop, depart, end (minutes), km.

    Returns {"buses", "blocks" (list of trip-index lists, one per bus), "deadhead_km",
             "too_early" (trips a bus from the depot cannot reach in time)}.
    """
    n = len(trips)
    if n == 0:
        return {"buses": 0, "blocks": [], "deadhead_km": 0.0, "too_early": []}
    stops = sorted({t["start_stop"] for t in trips} | {t["end_stop"] for t in trips} | {DEPOT})
    sid = {s: k for k, s in enumerate(stops)}
    km = np.array([[dist[a][b] for b in stops] for a in stops])
    end_t = np.array([t["end"] for t in trips]); dep_t = np.array([t["depart"] for t in trips])
    e_s = np.array([sid[t["end_stop"]] for t in trips]); s_s = np.array([sid[t["start_stop"]] for t in trips])

    # cost[i, j]: bus runs trip j right after trip i (feasible: empty drive arrives in time)
    dh = km[e_s][:, s_s]                                              # km from end of i to start of j
    ok = end_t[:, None] + MIN_LAYOVER + dh / SPEED_KMH * 60 <= dep_t[None, :] + 1e-9
    np.fill_diagonal(ok, False)
    cost = np.where(ok, dh, INFEASIBLE)
    # or trip i is the bus's last trip: costs a whole bus (+ the drive back to the depot)
    last = np.full((n, n), INFEASIBLE)
    np.fill_diagonal(last, BUS_COST + km[e_s, sid[DEPOT]])
    rows, cols = linear_sum_assignment(np.hstack([cost, last]))
    nxt = {int(i): int(j) for i, j in zip(rows, cols) if j < n}
    has_prev = set(nxt.values())

    blocks, dead_km, too_early = [], 0.0, []
    for i in sorted((i for i in range(n) if i not in has_prev), key=lambda i: trips[i]["depart"]):
        chain = [i]
        while chain[-1] in nxt:
            chain.append(nxt[chain[-1]])
        first, last_t = trips[chain[0]], trips[chain[-1]]
        if FIRST_OUT + dist[DEPOT][first["start_stop"]] / SPEED_KMH * 60 > first["depart"] + 1e-9:
            too_early.append(chain[0])
        dead_km += dist[DEPOT][first["start_stop"]] + dist[last_t["end_stop"]][DEPOT]
        dead_km += sum(dist[trips[a]["end_stop"]][trips[b]["start_stop"]] for a, b in zip(chain, chain[1:]))
        blocks.append(chain)
    if not enforce_first_out:
        too_early = []
    return {"buses": len(blocks), "blocks": blocks, "deadhead_km": dead_km, "too_early": too_early}


def trips_from_log(net, trip_log):
    """sim.simulate()'s trip_log -> trip dicts for plan_fleet (actual times, loop returns to start)."""
    out = []
    for r in trip_log.itertuples():
        start = net.routes[r.route]["path"][0]
        out.append({"route": r.route, "start_stop": start, "end_stop": start,
                    "depart": float(r.depart), "end": float(r.end), "km": float(r.km)})
    return out


def run_sheets(trips, blocks, hhmm):
    """One row per bus x trip: bus number, order, route, departure, back at start."""
    rows = []
    for b, chain in enumerate(blocks, start=1):
        for k, i in enumerate(chain, start=1):
            t = trips[i]
            rows.append({"bus": b, "order": k, "route": t["route"], "from": t["start_stop"],
                         "depart": hhmm(t["depart"]), "back": hhmm(t["end"])})
    return rows


def per_route_buses(trips):
    """Buses if every route keeps its own buses (how the old system runs): interval partitioning."""
    import heapq
    by = defaultdict(list)
    for t in trips:
        by[t["route"]].append((t["depart"], t["end"]))
    total = 0
    for iv in by.values():
        free = []
        for dep, end in sorted(iv):
            if free and free[0] <= dep:
                heapq.heapreplace(free, end)
            else:
                heapq.heappush(free, end)
        total += len(free)
    return total
