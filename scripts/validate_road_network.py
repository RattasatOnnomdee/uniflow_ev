"""Checks for the road-network distance model (tests 1-6). Writes results/road_network_validation/.

Run:  python3 scripts/validate_road_network.py [old_best.json]
      old_best.json = best solutions found with the previous distance model (default: the copy kept in
      results/road_network_validation/previous_model/), used for the feasibility and travel-time comparisons.
"""
import json
import math
import sys
import time
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd

import algorithms
import road_network as rnw
from model import BUS_PER_ROUTE, DEPS, DWELL_S, HEADWAY, SPEED, load_data
from simulate import SEEDS_FINAL, evaluate, route_feasible, route_loop_km, route_times
from solution import is_valid, problems, random_solution

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "road_network_validation"
OLD_BEST = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results" / "road_network_validation" / "previous_model" / "best.json"
OLD_ROAD_FACTOR = 1.35


def hhmm(m):
    return f"{int(m // 60):02d}:{int(m % 60):02d}"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    data = load_data()
    points = pd.read_csv(ROOT / "data" / "clean" / "points.csv").set_index("point_id")
    old_hav = pd.read_csv(ROOT / "data" / "clean" / "distance_km.csv", index_col=0)      # building centres
    rn = rnw.net()
    snaps = rnw.point_snaps(points.reset_index())
    ids = data.ids
    rep = []

    def say(*a):
        line = " ".join(str(x) for x in a)
        print(line)
        rep.append(line)

    say(f"graph: {len(rn.G)} nodes, {rn.G.number_of_edges()} directed edges, {rn.removed} removed "
        f"(access private/no, motorway/trunk); largest strongly connected part "
        f"{max(len(c) for c in nx.strongly_connected_components(rn.G))} of {len(rn.G)} nodes")

    # ---------------------------------------------------------------- test 1
    rows = []
    for a in ids:
        for b in ids:
            if a == b:
                continue
            pa, pb = points.loc[a], points.loc[b]
            hav = rnw.haversine_km((pa.stop_lat, pa.stop_lon), (pb.stop_lat, pb.stop_lon))
            road = data.dist[data.idx[a], data.idx[b]]
            rows.append(dict(From=a, To=b, from_stop=pa.stop_id, to_stop=pb.stop_id, haversine_km=round(hav, 3),
                             road_km=round(road, 3),
                             diff_pct=round((road - hav) / hav * 100, 1) if hav > 0 else None,
                             old_model_km=round(old_hav.at[a, b] * OLD_ROAD_FACTOR, 3)))
    t1 = pd.DataFrame(rows)
    t1.to_csv(OUT / "test1_distance_comparison.csv", index=False)
    pos = t1[t1.haversine_km > 0]
    asym = sum(abs(data.dist[i, j] - data.dist[j, i]) > 0.01 for i in range(len(ids)) for j in range(i + 1, len(ids)))
    say(f"\nTEST 1  {len(t1)} ordered pairs; road / straight line: median {np.median(pos.road_km / pos.haversine_km):.2f}x, "
        f"min {(pos.road_km / pos.haversine_km).min():.2f}x, max {(pos.road_km / pos.haversine_km).max():.2f}x; "
        f"pairs with D[i][j] != D[j][i]: {asym} of {len(ids) * (len(ids) - 1) // 2}; "
        f"unreachable: {int(np.isinf(data.dist).sum())}; shared stops (0 km, different points): "
        f"{', '.join(f'{r.From}-{r.To}' for r in t1[t1.road_km == 0].itertuples() if r.From < r.To)}")
    say("  largest detours (road vs straight line between the stops):")
    for r in pos.assign(ratio=pos.road_km / pos.haversine_km).nlargest(6, "ratio").itertuples():
        say(f"    {r.From} -> {r.To}: {r.haversine_km:.2f} km straight, {r.road_km:.2f} km road ({r.ratio:.1f}x)")

    # ---------------------------------------------------------------- test 2: LC2 and LC3
    say("\nTEST 2  LC2 and LC3")
    stops = rnw.stop_table()
    for b in ("LC2", "LC3"):
        p, s = points.loc[b], snaps[b]
        say(f"  {b}: building centre {p.lat:.6f},{p.lon:.6f}; bus stop {p.stop_id} {p.stop_lat:.6f},{p.stop_lon:.6f}; "
            f"road edge {s.u}->{s.v} ({s.road}, {s.highway}), {s.offset_m:.0f} m along a {s.length_m:.0f} m edge, "
            f"pin {s.snap_m:.1f} m from the road, stop on the {s.side} of the travel direction")
    say(f"  straight line between building centres {old_hav.at['LC2', 'LC3']:.3f} km "
        f"(old model {old_hav.at['LC2', 'LC3'] * OLD_ROAD_FACTOR:.3f} km road); "
        f"road network LC2 -> LC3 {data.dist[data.idx['LC2'], data.idx['LC3']]:.3f} km (LC2 has its own stop on the OSM "
        "service road behind the building, verified=no in data/raw/stops.csv; LC3 is on ถนนปรีดี พนมยงค์)")
    # the two sides of the road at LC3: what a bus must drive between them
    sides = {k: rn.snap_stop(k, stops.at[k, "lat"], stops.at[k, "lon"], stops.at[k, "road"]) for k in ("LC3", "LC3_Opp")}
    hav = rnw.haversine_km(*[(stops.at[k, "lat"], stops.at[k, "lon"]) for k in ("LC3", "LC3_Opp")])
    for a, b in (("LC3", "LC3_Opp"), ("LC3_Opp", "LC3")):
        d = rn.dist_m(sides[a], sides[b]) / 1000
        say(f"  across the road {a} -> {b}: straight line {hav * 1000:.0f} m, road {d:.3f} km; "
            f"route: {' > '.join(rn.path_roads(rn.path(sides[a], sides[b])))}")
    for a, b in (("LC3", "LC4"), ("LC4", "LC3"), ("LC1", "LC3")):
        sa, sb = snaps[a], snaps[b]
        say(f"  {a} -> {b}: road {data.dist[data.idx[a], data.idx[b]]:.3f} km via "
            f"{' > '.join(rn.path_roads(rn.path(sa, sb)))}")

    # ---------------------------------------------------------------- test 3: feasibility
    say("\nTEST 3  route feasibility on the road network")
    old_best = json.load(open(OLD_BEST)) if OLD_BEST.exists() else {}
    n_routes = sum(len(s) for s in old_best.values())
    bad = [(k, i) for k, s in old_best.items() for i, r in enumerate(s) if not route_feasible(r, data)]
    say(f"  best solutions of the previous experiment ({len(old_best)} solutions, {n_routes} routes): "
        f"{n_routes - len(bad)} feasible, {len(bad)} infeasible")
    rng = np.random.default_rng(0)
    rand = [random_solution(data, rng) for _ in range(1000)]
    say(f"  1000 random repaired solutions: {sum(is_valid(s, data) for s in rand)} valid "
        f"(including the road-path rule), {sum(all(route_feasible(r, data) for r in s) for s in rand)} drivable")
    sys.argv = sys.argv[:1]
    import old_timetable
    old_routes, _ = old_timetable.build_routes()
    for r in old_routes:
        say(f"  old route {r['name']}: {len(r['pos'])} stops, loop {r['loop_km']:.2f} km on the road network: drivable")
    probe = [{"dorms": ["Dorm"], "blds": ["LC3"], "deps": list(DEPS)}] * 5
    nan = data.dist.copy()
    nan[data.idx["Dorm"], data.idx["LC3"]] = np.inf
    data_cut = type(data)(data.ids, data.dorms, data.blds, nan, data.trips, data.depot)
    say(f"  artificial cut Dorm -> LC3 (check of the rule only): problems = "
        f"{[p for p in problems(probe, data_cut) if 'road' in p][:1]}, Z = {evaluate(probe, data_cut)['Z']}")

    # ---------------------------------------------------------------- test 4: travel time
    say("\nTEST 4  travel time before (building centres, straight line x 1.35) and after (bus stops, road network)")
    mid = sum(DWELL_S) / 2
    old_dist = old_hav.loc[ids, ids].to_numpy() * OLD_ROAD_FACTOR
    data_old = type(data)(data.ids, data.dorms, data.blds, old_dist, data.trips, data.depot)
    runs = pd.read_csv(OLD_BEST.parent / "runs.csv") if (OLD_BEST.parent / "runs.csv").exists() else None
    key = None
    if runs is not None and len(runs):
        r = runs.sort_values("Z").iloc[0]
        key = f"{r.algo}_{int(r.seed)}"
    rows = []
    if key in old_best:
        say(f"  solution {key} (best of the previous experiment)")
        for k, route in enumerate(old_best[key], 1):
            off_o, cyc_o = route_times(route, data_old, mid)
            off_n, cyc_n = route_times(route, data, mid)
            for p in route["dorms"] + route["blds"]:
                i = data.idx[p]
                rows.append(dict(route=k, point=p, before_min=round(off_o[i], 1), after_min=round(off_n[i], 1),
                                 change_min=round(off_n[i] - off_o[i], 1)))
            rows.append(dict(route=k, point="(back at depot)", before_min=round(cyc_o, 1), after_min=round(cyc_n, 1),
                             change_min=round(cyc_n - cyc_o, 1)))
            say(f"    route {k} {'>'.join(route['dorms'])} | {'>'.join(route['blds'])}: loop "
                f"{route_loop_km(route, data_old):.2f} -> {route_loop_km(route, data):.2f} km, "
                f"round trip {cyc_o:.1f} -> {cyc_n:.1f} min")
    pd.DataFrame(rows).to_csv(OUT / "test4_travel_time.csv", index=False)
    tt = t1.assign(before_min=(t1.old_model_km / SPEED * 60).round(1), after_min=(t1.road_km / SPEED * 60).round(1))
    tt[["From", "To", "before_min", "after_min"]].to_csv(OUT / "test4_pair_minutes.csv", index=False)
    say(f"  all pairs: driving minutes before {tt.before_min.mean():.1f} on average, after {tt.after_min.mean():.1f}")
    if key in old_best:
        ev_o, ev_n = evaluate(old_best[key], data_old, SEEDS_FINAL), evaluate(old_best[key], data, SEEDS_FINAL)
        say(f"  same solution simulated: late {ev_o['late_rate']:.1%} -> {ev_n['late_rate']:.1%}, "
            f"km/day {ev_o['D']:.0f} -> {ev_n['D']:.0f}, Z {ev_o['Z']:.3f} -> {ev_n['Z']:.3f} "
            "(Z after uses the new D_old)")

    # ---------------------------------------------------------------- test 5: algorithms
    say("\nTEST 5  every algorithm runs on the new matrix (budget 150, seed 0)")
    for name, fn in algorithms.ALGORITHMS.items():
        t0 = time.time()
        sol = fn(data, 150, 0)["best"]
        ev = evaluate(sol, data)
        say(f"  {name}: valid {is_valid(sol, data)}, drivable {all(route_feasible(r, data) for r in sol)}, "
            f"Z {ev['Z']:.4f}, late {ev['late_rate']:.1%}, {time.time() - t0:.0f} s")

    # ---------------------------------------------------------------- test 6: simulation
    say("\nTEST 6  simulation checks")
    sol = old_best.get(key) or rand[0]
    ev = evaluate(sol, data, SEEDS_FINAL, detail=True)
    by_route = {}
    for (k, t), mm in zip(ev["deps"], ev["m"]):
        by_route.setdefault(k, []).append((t, mm))
    for k, lst in sorted(by_route.items()):
        ts = sorted({t for t, _ in lst})
        gaps = set(np.diff(ts))
        say(f"  route {k}: {len(ts)} departures {hhmm(ts[0])}-{hhmm(ts[-1])}, gaps {sorted(int(g) for g in gaps)} min, "
            f"bus rounds {sum(m for _, m in lst)}, most buses on the road {ev['buses_per_route'][k]} "
            f"(limit {BUS_PER_ROUTE}), loop {route_loop_km(sol[k - 1], data):.2f} km")
    D_check = sum(mm * route_loop_km(sol[k - 1], data) for (k, _), mm in zip(ev["deps"], ev["m"]))
    say(f"  departures every {HEADWAY} min: {all(np.diff(sorted({t for k2, t in ev['deps'] if k2 == k})).tolist() == [HEADWAY] * (len(DEPS) - 1) for k in by_route)}; "
        f"max buses per route {max(ev['buses_per_route'].values())} <= {BUS_PER_ROUTE}: "
        f"{max(ev['buses_per_route'].values()) <= BUS_PER_ROUTE}; total buses {ev['buses']}")
    say(f"  late {ev['L']:.1f} of {data.N} trips ({ev['late_rate']:.1%}), extra wait {ev['early_min_per_trip']:.2f} "
        f"min per trip, bus rounds {ev['B']}, km/day {ev['D']:.1f} (= sum of buses x loop km: {D_check:.1f})")
    off, cyc = route_times(sol[0], data, mid)
    say("  route 1, 07:30 departure: " + ", ".join(f"{p} {hhmm(450 + off[data.idx[p]])}"
                                                    for p in sol[0]["dorms"] + sol[0]["blds"])
        + f", back at depot {hhmm(450 + cyc)}")

    (OUT / "report.txt").write_text("\n".join(rep) + "\n")
    print(f"\nsaved {OUT}")


if __name__ == "__main__":
    main()
