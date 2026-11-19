"""Export the results for the web app (scripts/web, Next.js) as JSON files in scripts/8_web/public/data/.

Timetable (step 5, ViaBus-style boards and driver run sheets) from the best method (GA):
  for every day the GA run with the fewest late students on the test seeds (then fewest buses, then km)
  is decoded into trips (route, departure). For each trip:
    times    planned time at every stop of the route (sim.planned_times: 40 km/h, 15 s per stop),
             the time printed on the boards; operating rule: a bus never leaves a stop before it
    end      the LATEST time the trip was back at its first stop over the 5 test seeds (real boarding
             times), so the run sheets below still work on a busy day
    riders   mean students boarding at each stop over the 5 test seeds
  run sheets: fleet.plan_fleet on these trips (fewest buses, then least empty driving), one chain of
  trips per bus, starting and ending at the depot (Convention).
Sensitivity (section 11.5): results/sensitivity/summary.csv and pairwise.csv as JSON.

Run:  python3 scripts/8_web/export_web.py            (after run_experiment.py and sensitivity.py --summary)
"""
from pathlib import Path
import json
import sys

import numpy as np
import pandas as pd

sys.path[:0] = [str(p) for p in sorted(Path(__file__).resolve().parents[1].glob("[0-9]_*")) if str(p) not in sys.path]   # step folders 1_data ... 8_web import each other
import encoding  # noqa: E402
import evaluate as ev  # noqa: E402
import fleet  # noqa: E402
import sim  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
EXP = ROOT / "results" / "experiment"
SENS = ROOT / "results" / "sensitivity"
OUT = Path(__file__).resolve().parent / "public" / "data"
ALGO = "GA"
DORM_TH = {"Dorm": "หอใน", "Dorm_C1": "หอ C1", "Dorm_C2": "หอ C2", "Dorm_C5": "หอ C5", "Dorm_C9": "หอ C9",
           "Green": "Green"}


# Route names that stay the same every day (a route with the same stops has the same name and
# color on Monday and on Friday), so they can be printed on the bus and on the stop posters.
#   new routes: "<pick-up dorms>→<class stops>" from the route id, e.g. S-C5+C2>LC4 -> "C5+C2→LC4";
#               color = the first class stop, so the color tells where the bus goes
#   old routes: their official number and color (1A red, 1B yellow, 2 green, 3 purple, 5 blue)
DEST_COLOR = {"LC1": "#0a7c86", "LC3": "#8250df", "LC4": "#1f6feb", "SC1": "#1a7f37", "SC3": "#bf8700",
              "SOC": "#d1242f", "EGR": "#953800"}
OLD_COLOR = {"1A": "#cf222e", "1B": "#9a6700", "2": "#116329", "3": "#6639ba", "5": "#0550ae"}


def route_name(n):
    if n.startswith("OLD-"):
        return {"code": n[4:], "short": n[4:], "color": OLD_COLOR.get(n[4:], "#57606a")}
    picks, drops = n[2:].split(">")
    return {"code": f"{picks}→{drops}", "short": drops, "color": DEST_COLOR.get(drops.split("+")[0], "#57606a")}


def stops_meta():
    raw = pd.read_csv(ROOT / "data" / "raw" / "stops.csv", dtype=str).set_index("id")
    osm = json.load(open(ROOT / "data" / "derived" / "osm_stops.json"))
    out = {}
    for sid, s in osm.items():
        name = raw.name_th.get(sid) if sid in raw.index else None
        out[sid] = {"name": name if isinstance(name, str) and name else sid, "lat": s["lat"], "lon": s["lon"]}
    return out


def best_runs(runs):
    r = runs[runs.method == ALGO].groupby(["day", "run"]).agg(
        late=("late", "mean"), buses=("buses", "max"), km=("vehicle_km", "mean")).reset_index()
    return {d: g.sort_values(["late", "buses", "km"]).iloc[0] for d, g in r.groupby("day")}


def export_day(day, run, riders, stops):
    p = encoding.DayProblem(day, riders=riders)
    x = np.load(EXP / "schedules" / f"{ALGO}_{day}_run{int(run)}.npy")
    trips = sorted(p.decode(x), key=lambda t: t[1])            # same order as sim.simulate's trip index
    ends = np.zeros(len(trips))
    board = [dict() for _ in trips]
    late, buses_eval, km_eval = [], [], []
    for seed in ev.TEST_SEEDS:
        r = ev.evaluate_day(p.net, trips, p.riders, seed, p.day_index, keep_passengers=True)
        late.append(r["late"]); buses_eval.append(r["buses"]); km_eval.append(r["km"])
        tl = pd.DataFrame(r["_trips"])
        ends = np.maximum(ends, tl["end"].to_numpy())
        for row in r["_stop_log"].itertuples():
            board[row.trip][int(row.seq)] = board[row.trip].get(int(row.seq), 0) + row.on / len(ev.TEST_SEEDS)

    names = sorted({t[0] for t in trips}, key=lambda n: (min(d for r, d in trips if r == n), n))   # ties: by name (stable codes)
    routes = []
    for k, n in enumerate(names):
        R = p.net.routes[n]
        picks = [s for s in R["path"] if s in DORM_TH]
        drops = [s for s in R["path"] if s not in DORM_TH and s not in sim.NO_PASSENGER_STOPS]
        routes.append({"id": n, **route_name(n),
                       "path": R["path"], "km": round(R["loop_km"], 2),
                       "old": n.startswith("OLD"),
                       "label": f"สายเดิม {n[4:]} (เส้นทางเดิมทั้งสาย)"
                       if n.startswith("OLD") else
                       " + ".join(DORM_TH[s] for s in dict.fromkeys(picks)) + " → " +
                       ", ".join(stops[s]["name"] for s in dict.fromkeys(drops))})
    code = {r["id"]: r["code"] for r in routes}

    tdicts, out_trips = [], []
    for i, (name, dep) in enumerate(trips):
        R = p.net.routes[name]
        times = sim.planned_times(R, dep)
        tdicts.append({"route": name, "start_stop": R["path"][0], "end_stop": R["path"][0],
                       "depart": dep, "end": float(ends[i]), "km": R["loop_km"]})
        out_trips.append({"id": i, "route": name, "code": code[name], "depart": round(dep, 2),
                          "times": [round(float(v), 2) for v in times],
                          "end": round(float(ends[i]), 2),
                          "riders": [round(board[i].get(j, 0.0), 1) for j in range(len(R["path"]))]})
    fl = fleet.plan_fleet(tdicts, p.net.dist)
    buses = []
    for b, chain in enumerate(fl["blocks"], start=1):
        first, last = tdicts[chain[0]], tdicts[chain[-1]]
        out_min = first["depart"] - p.net.dist[fleet.DEPOT][first["start_stop"]] / fleet.SPEED_KMH * 60
        back_min = last["end"] + p.net.dist[last["end_stop"]][fleet.DEPOT] / fleet.SPEED_KMH * 60
        for i in chain:
            out_trips[i]["bus"] = b
        buses.append({"bus": b, "trips": chain, "leave_depot": round(out_min, 2), "back_depot": round(back_min, 2)})
    return {"day": day, "run": int(run), "routes": routes, "trips": out_trips, "buses": buses,
            "stats": {"late_mean": float(np.mean(late)), "riders": int(len(p.riders)),
                      "buses": len(buses), "buses_eval_max": int(max(buses_eval)),
                      "km": float(np.mean(km_eval)), "deadhead_km": round(fl["deadhead_km"], 1)}}


def export_timetable():
    stops = stops_meta()
    runs = pd.read_csv(EXP / "runs.csv")
    riders, _ = ev.load_demand()
    best = best_runs(runs)
    days = []
    for i, day in enumerate(ev.DAYS):
        d = export_day(day, best[day]["run"], riders, stops)
        json.dump(d, open(OUT / f"day{i}.json", "w"), ensure_ascii=False)
        s = d["stats"]
        print(f"{day} run{d['run']}: {len(d['routes'])} routes, {len(d['trips'])} trips, {s['buses']} buses "
              f"(eval max {s['buses_eval_max']}), late {s['late_mean']:.1f}/{s['riders']}, km {s['km']:.0f}")
        days.append({"index": i, "day": day, "run": d["run"], **s, "routes": len(d["routes"]),
                     "trips": len(d["trips"])})
    t1 = pd.read_csv(EXP / "table1_summary.csv", encoding="utf-8-sig").rename(columns={"Unnamed: 0": "metric"}) if (EXP / "table1_summary.csv").exists() else None
    meta = {"algo": ALGO, "stops": stops, "depot": fleet.DEPOT, "days": days,
            "rule": "ห้ามออกจากป้ายก่อนเวลาในตาราง (รถที่มาถึงก่อนให้รอจนถึงเวลา)",
            "table1": t1.to_dict("records") if t1 is not None else []}
    json.dump(meta, open(OUT / "meta.json", "w"), ensure_ascii=False)


def export_planner():
    """Data for the trip planner page (/planner): a student picks dorm + program + year and sees
    which bus to take to the first class of each weekday.

    classes  "program|year" -> {day: [first-class options]}: the first time slot of the day with
             every parallel course (the same rule as scripts/1_data/build_demand.py)
    dorms    dorm building -> home stop + stop across the road (data/config/dorm_stop.csv)
    access   "home|alt|building" -> walk rule (<= WALK_KM: walk, no bus) and, for the bus, the
             boarding stops in the order sim.Network.options() tries them (own stop, across the
             road, then stops within ACCESS_KM) and the alighting stops (building stops or within
             EGRESS_KM) with the walking minutes. The page searches the day's trips with these.
    """
    import build_demand as bd
    net = encoding.shape_network()
    sessions = pd.read_csv(ROOT / "data" / "clean" / "class_sessions.csv", encoding="utf-8-sig", dtype=str)
    keys = ["program", "year", "day"]
    sessions["first"] = sessions.groupby(keys)["start_time"].transform("min")
    first = (sessions[sessions["start_time"] == sessions["first"]]
             .drop_duplicates(keys + ["course_id", "building"]).sort_values(keys + ["course_id", "building"]))
    classes = {}
    for r in first.itertuples():
        classes.setdefault(f"{r.program}|{r.year}", {}).setdefault(r.day, []).append(
            {"course": r.course_id, "start": sim.to_min(r.start_time), "end": sim.to_min(r.end_time),
             "building": r.building})
    programs = {}
    for k in classes:
        p, y = k.split("|")
        programs.setdefault(p, []).append(y)
    programs = [{"name": p, "years": sorted(ys, key=int)} for p, ys in sorted(programs.items())]

    students = pd.read_csv(ROOT / "data" / "clean" / "students.csv", encoding="utf-8-sig", dtype=str)
    ds = pd.read_csv(ROOT / "data" / "config" / "dorm_stop.csv", dtype=str).fillna("")
    ds = ds[ds["dorm"].isin(set(students["dorm"]))].sort_values("dorm")
    dorms = [{"id": r.dorm, "zone": r.zone, "home": r.home_stop, "alt": r.alt_stop} for r in ds.itertuples()]

    def walk(a, b):
        return round(sim.walk_min(net.walk_km(a, b)), 1)

    usable = [s for s in net.dist if s not in sim.NO_PASSENGER_STOPS]
    access = {}
    for home, alt in {(d["home"], d["alt"]) for d in dorms}:
        near = sorted((net.walk_km(home, s), s) for s in usable if net.walk_km(home, s) <= sim.ACCESS_KM)
        order = [home] + ([alt] if alt else []) + [s for _, s in near if s not in (home, alt)]
        board = [{"stop": o, "walk": walk(home, o) if o != home else 0.0} for o in order]
        for b, bstops in net.building_stops.items():
            origins = [home] + ([alt] if alt else [])
            wk = min(net.dist[o][x] for o in origins for x in bstops)        # as build_demand.walk_km
            main = bstops[0]
            alight = {s: walk(s, main) for s in usable if s in bstops or net.walk_km(s, main) <= sim.EGRESS_KM}
            access[f"{home}|{alt}|{b}"] = {"walk_km": round(wk, 3), "walk": bool(wk <= bd.WALK_KM),
                                           "walk_min": round(wk / bd.WALK_KMH * 60, 1),
                                           "board": board, "alight": alight}
    buildings = {b: s[0] for b, s in net.building_stops.items() if b != "UNKNOWN"}   # class building -> its stop
    out = {"programs": programs, "classes": classes, "dorms": dorms, "access": access, "buildings": buildings,
           "rules": {"margin": bd.MARGIN_MIN, "early": 3, "buffer": 5, "cap": sim.BUS_CAP},
           "pending": sorted(set(students.loc[students["has_timetable"] != "True", "program"]))}
    json.dump(out, open(OUT / "planner.json", "w"), ensure_ascii=False)
    print(f"planner: {len(programs)} programs, {len(classes)} program-years, {len(dorms)} dorms, "
          f"{len(access)} dorm x building pairs")


def _road_graph():
    """Drivable roads of the campus (data/map, OpenStreetMap) -> (graph, node coords, edge shapes)."""
    import networkx as nx
    G = nx.read_graphml(ROOT / "data" / "map" / "tu_rangsit_drive.graphml")
    xy = {n: (float(d["x"]), float(d["y"])) for n, d in G.nodes(data=True)}

    def shape(u, v, d):
        g = d.get("geometry")
        if g and g.startswith("LINESTRING"):
            return [tuple(map(float, p.split())) for p in g[g.index("(") + 1:g.rindex(")")].split(",")]
        return [xy[u], xy[v]]

    for u, v, k, d in G.edges(keys=True, data=True):
        d["w"] = float(d.get("length", 1.0))
    return G, xy, shape


def export_map():
    """map.json: the road network (background) and the road shape of every stop-to-stop leg used by
    the GA timetables and the old routes, so buses on the map follow the roads."""
    import networkx as nx
    G, xy, shape = _road_graph()
    stops = json.load(open(ROOT / "data" / "derived" / "osm_stops.json"))
    nearest = {s: min(xy, key=lambda n: (xy[n][0] - v["lon"]) ** 2 + (xy[n][1] - v["lat"]) ** 2)
               for s, v in stops.items()}
    pairs = set()
    for i in range(len(ev.DAYS)):
        for r in json.load(open(OUT / f"day{i}.json"))["routes"]:
            p = r["path"]
            pairs |= {(p[k], p[(k + 1) % len(p)]) for k in range(len(p))}
    for r in json.load(open(ROOT / "data" / "derived" / "official_routes.json")):
        p = r["path"]
        pairs |= {(p[k], p[(k + 1) % len(p)]) for k in range(len(p))}
    rnd = lambda pt: [round(pt[0], 6), round(pt[1], 6)]   # noqa: E731
    legs, missing = {}, 0
    for a, b in sorted(pairs):
        pts = [(stops[a]["lon"], stops[a]["lat"])]
        try:
            nodes = nx.shortest_path(G, nearest[a], nearest[b], weight="w")
            for u, v in zip(nodes, nodes[1:]):
                d = min(G[u][v].values(), key=lambda e: e["w"])
                s = shape(u, v, d)
                if s[0] != xy[u]:
                    s = s[::-1]
                pts += s
        except nx.NetworkXNoPath:
            missing += 1
        pts.append((stops[b]["lon"], stops[b]["lat"]))
        legs[f"{a}|{b}"] = [rnd(p) for p in pts]
    roads = []
    seen = set()
    for u, v, k, d in G.edges(keys=True, data=True):
        if (v, u) in seen:
            continue
        seen.add((u, v))
        roads.append([rnd(p) for p in shape(u, v, d)])
    json.dump({"legs": legs, "roads": roads}, open(OUT / "map.json", "w"), separators=(",", ":"))
    print(f"map: {len(legs)} legs ({missing} without a road path, drawn straight), {len(roads)} road pieces")


def export_replay():
    """replay/<method>_<day>.json: one simulated morning (first test seed) of GA and of the old
    timetable (old-mid), for the map's replay mode. Per trip: its stops with arrive / leave time,
    students on / off and the load; per student: stop, when they reach it, when they board, late."""
    sys.path.insert(0, str(ROOT / "scripts" / "4_baseline"))
    import run_baseline as rb
    rp = OUT / "replay"
    rp.mkdir(exist_ok=True)
    riders, _ = ev.load_demand()
    best = best_runs(pd.read_csv(EXP / "runs.csv"))
    old_routes = json.load(open(ROOT / "data" / "derived" / "official_routes.json"))
    old_net = sim.Network(old_routes)
    old = rb.old_trips(old_routes, rb.METHODS[rb.MAIN])
    seed = ev.TEST_SEEDS[0]
    for i, day in enumerate(ev.DAYS):
        p = encoding.DayProblem(day, riders=riders)
        ga = sorted(p.decode(np.load(EXP / "schedules" / f"{ALGO}_{day}_run{int(best[day]['run'])}.npy")),
                    key=lambda t: t[1])
        for method, net, trips, first_out in (("GA", p.net, ga, True), ("old", old_net, old, False)):
            r = ev.evaluate_day(net, trips, p.riders, seed, i, enforce_first_out=first_out, keep_passengers=True)
            pax = r["_pax"]
            t0 = min(x["at_stop"] for x in pax if x["at_stop"] is not None) - 10
            t1 = max(x["start"] for x in pax) + 5
            sl = r["_stop_log"]
            ordered = sorted(trips, key=lambda x: x[1])
            out_trips = []
            for k, g in sl.groupby("trip"):
                route, dep = ordered[k]
                g = g.sort_values("seq")
                R = net.routes[route]
                if dep > t1 or g["time"].max() + 5 < t0:
                    continue
                arrive = g["time"].to_numpy()
                n = (g["on"] + g["off"]).to_numpy()
                dwell = np.where(g["seq"].to_numpy() == 0, 0.0,
                                 np.minimum(sim.DWELL_BASE_S + sim.DWELL_PER_PAX_S * n, sim.DWELL_MAX_S) / 60)
                end = arrive[-1] + dwell[-1] + R["legs"][-1] / sim.SPEED_KMH * 60
                out_trips.append({"route": route, "path": R["path"],
                                  "arrive": [round(float(x), 2) for x in arrive],
                                  "leave": [round(float(x), 2) for x in arrive + dwell], "end": round(float(end), 2),
                                  "on": g["on"].astype(int).tolist(), "off": g["off"].astype(int).tolist(),
                                  "load": g["load"].astype(int).tolist()})
            students = [[x["board_stop"], round(x["at_stop"], 2),
                         None if x["board_t"] is None else round(x["board_t"], 2),
                         round(x["deadline"], 2), x["status"] != "on_time"]
                        for x in pax if x["board_stop"]]
            no_route = sum(1 for x in pax if not x["board_stop"])
            data = {"method": method, "day": day, "seed": seed, "t0": round(t0, 1), "t1": round(t1, 1),
                    "riders": len(pax), "late": r["late"], "no_route": no_route, "buses": r["buses"],
                    "wait_min": round(r["wait_min"], 2), "ride_min": round(r["ride_min"], 2),
                    "trips": out_trips, "students": students}
            json.dump(data, open(rp / f"{method}_{i}.json", "w"), ensure_ascii=False, separators=(",", ":"))
            print(f"replay {method} {day}: {len(out_trips)} trips, {len(students)} students, late {r['late']}, "
                  f"window {sim.hhmm(t0)}-{sim.hhmm(t1)}")


def export_sensitivity():
    files = {"summary": SENS / "summary.csv", "pairwise": SENS / "pairwise.csv"}
    out = {k: pd.read_csv(f, encoding="utf-8-sig").replace({np.nan: None}).to_dict("records")
           for k, f in files.items() if f.exists()}
    json.dump(out, open(OUT / "sensitivity.json", "w"), ensure_ascii=False)
    print("sensitivity:", {k: len(v) for k, v in out.items()})


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    if what in ("all", "timetable"):
        export_timetable()
    if what in ("all", "sensitivity"):
        export_sensitivity()
    if what in ("all", "planner"):
        export_planner()
    if what in ("all", "map"):
        export_map()
    if what in ("all", "replay"):
        export_replay()
