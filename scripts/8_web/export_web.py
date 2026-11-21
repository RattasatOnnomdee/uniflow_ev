"""Export the results for the web app (scripts/web, Next.js) as JSON files in scripts/8_web/public/data/.

Timetable (step 5, ViaBus-style boards and driver run sheets) from the best method (ALGO, picked
  automatically by best_algo(): the lowest mean fitness C = 31 L + B on the test seeds):
  for every day the ALGO run with the fewest late students on the test seeds (then fewest buses, then km)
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
import os
import sys

import numpy as np
import pandas as pd

sys.path[:0] = [str(p) for p in sorted(Path(__file__).resolve().parents[1].glob("[0-9]_*")) if str(p) not in sys.path]   # step folders 1_data ... 8_web import each other
import encoding  # noqa: E402
import evaluate as ev  # noqa: E402
import fleet  # noqa: E402
import sim  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
# UNIFLOW_FITNESS=robust: export the schedules of the robust-fitness experiment (results/experiment_robust)
EXP = ROOT / "results" / ("experiment_robust" if os.environ.get("UNIFLOW_FITNESS") == "robust" else "experiment")
SENS = ROOT / "results" / "sensitivity"
OUT = Path(__file__).resolve().parent / "public" / "data"
ALGORITHMS = ["GA", "SA", "PSO", "ACO"]


def best_algo():
    """The algorithm the web shows: the lowest mean C = 31 L + B (fitness.py) over the 25 test
    measurements (5 runs x 5 test seeds), L = late students summed over the week, B = buses on the
    busiest day; ties -> fewer late, then fewer buses. UNIFLOW_WEB_ALGO=<name> overrides."""
    if os.environ.get("UNIFLOW_WEB_ALGO"):
        return os.environ["UNIFLOW_WEB_ALGO"]
    import fitness
    runs = pd.read_csv(EXP / "runs.csv", encoding="utf-8-sig")
    runs = runs[runs.method.isin(ALGORITHMS)]
    w = runs.groupby(["method", "run", "test_seed"]).agg(late=("late", "sum"), buses=("buses", "max")).reset_index()
    w["C"] = [fitness.fitness(l, b) for l, b in zip(w.late, w.buses)]
    m = w.groupby("method")[["C", "late", "buses"]].mean().sort_values(["C", "late", "buses"])
    print("best algorithm by mean C = 31 L + B on the test seeds:")
    print(m.round(1).to_string())
    return m.index[0]


ALGO = best_algo()
DORM_TH = {"Dorm": "หอเอเชียนเกมส์", "Dorm_C1": "หลังหอ C1", "Dorm_C2": "หอ C2", "Dorm_C5": "หอ C5", "Dorm_C9": "หอ C9",
           "Green": "โรงอาหาร Green"}


# Route names that stay the same every day (a route with the same stops has the same number and
# color on Monday and on Friday), so they can be printed on the bus and on the stop posters.
#   new routes: a number from FIRST_NUMBER, the most used route first (student feedback: codes such as
#               "C1+C5+C2→LC3" were hard to read); the label says where it goes and where it picks up;
#               color = the first class stop, so the color tells where the bus goes
#   old routes: their official number and color (1A red, 1B yellow, 2 green, 3 purple, 5 blue)
FIRST_NUMBER = 10
# display names that differ from data/raw/stops.csv (students did not know the stop behind dorm C1)
STOP_NAME_FIX = {"Dorm_C1": "หลังหอ C1 (ตลาดนัดอินเตอร์โซน)"}
DEST_COLOR = {"LC1": "#0a7c86", "LC3": "#8250df", "LC4": "#1f6feb", "SC1": "#1a7f37", "SC3": "#bf8700",
              "SOC": "#d1242f", "EGR": "#953800"}
OLD_COLOR = {"1A": "#cf222e", "1B": "#9a6700", "2": "#116329", "3": "#6639ba", "5": "#0550ae"}


def route_name(n, numbers):
    if n.startswith("OLD-"):
        return {"code": n[4:], "short": n[4:], "color": OLD_COLOR.get(n[4:], "#57606a")}
    picks, drops = n[2:].split(">")
    return {"code": numbers[n], "short": drops, "color": DEST_COLOR.get(drops.split("+")[0], "#57606a")}


def is_week():
    """True if the experiment used the "lines" encoding (one schedule for the whole week)."""
    return any((EXP / "schedules").glob(f"{ALGO}_week_run*.npy"))


def day_problem(day, run, riders):
    """The saved schedule of one day: .net, .riders, .day_index, .trips (either encoding)."""
    from types import SimpleNamespace
    net, trips = encoding.schedule(EXP, ALGO, day, run, riders)
    return SimpleNamespace(net=net, trips=trips, riders=riders[riders["day"] == day], day_index=ev.DAYS.index(day))


def route_numbers(best, riders):
    """Route id -> number, the same on every day: the route with the most trips in the week first.
    With the "lines" encoding (at most 5 lines, the same all week) the lines are numbered 1 .. 5."""
    count = {}
    for day in ev.DAYS:
        for name, _ in day_problem(day, best[day]["run"], riders).trips:
            if not name.startswith("OLD-"):
                count[name] = count.get(name, 0) + 1
    first = 1 if is_week() else FIRST_NUMBER
    return {n: str(first + k) for k, n in enumerate(sorted(count, key=lambda n: (-count[n], n)))}


def stops_meta():
    raw = pd.read_csv(ROOT / "data" / "raw" / "stops.csv", dtype=str).set_index("id")
    osm = json.load(open(ROOT / "data" / "derived" / "osm_stops.json"))
    out = {}
    for sid, s in osm.items():
        name = raw.name_th.get(sid) if sid in raw.index else None
        name = STOP_NAME_FIX.get(sid, name)
        out[sid] = {"name": name if isinstance(name, str) and name else sid, "lat": s["lat"], "lon": s["lon"]}
    return out


def best_runs(runs):
    r = runs[runs.method == ALGO].groupby(["day", "run"]).agg(
        late=("late", "mean"), buses=("buses", "max"), km=("vehicle_km", "mean")).reset_index()
    if is_week():         # the lines are the same every day: one run for the whole week
        w = r.groupby("run").agg(late=("late", "sum"), buses=("buses", "max"), km=("km", "sum"))
        run = w.sort_values(["late", "buses", "km"]).index[0]
        return {d: g[g.run == run].iloc[0] for d, g in r.groupby("day")}
    return {d: g.sort_values(["late", "buses", "km"]).iloc[0] for d, g in r.groupby("day")}


def export_day(day, run, riders, stops, numbers):
    p = day_problem(day, run, riders)
    trips = sorted(p.trips, key=lambda t: t[1])            # same order as sim.simulate's trip index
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
        routes.append({"id": n, **route_name(n, numbers),
                       "path": R["path"], "km": round(R["loop_km"], 2),
                       "old": n.startswith("OLD"),
                       "label": f"สายเดิม {n[4:]} (เส้นทางเดิมทั้งสาย)"
                       if n.startswith("OLD") else
                       "ไป " + ", ".join(stops[s]["name"] for s in dict.fromkeys(drops)) + " · รับที่ " +
                       ", ".join(DORM_TH[s] for s in dict.fromkeys(picks))})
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
    numbers = route_numbers(best, riders)
    days = []
    for i, day in enumerate(ev.DAYS):
        d = export_day(day, best[day]["run"], riders, stops, numbers)
        json.dump(d, open(OUT / f"day{i}.json", "w"), ensure_ascii=False)
        s = d["stats"]
        print(f"{day} run{d['run']}: {len(d['routes'])} routes, {len(d['trips'])} trips, {s['buses']} buses "
              f"(eval max {s['buses_eval_max']}), late {s['late_mean']:.1f}/{s['riders']}, km {s['km']:.0f}")
        days.append({"index": i, "day": day, "run": d["run"], **s, "routes": len(d["routes"]),
                     "trips": len(d["trips"])})
    t1 = pd.read_csv(EXP / "table1_summary.csv", encoding="utf-8-sig").rename(columns={"Unnamed: 0": "metric"}) if (EXP / "table1_summary.csv").exists() else None
    meta = {"algo": ALGO, "stops": stops, "depot": fleet.DEPOT, "days": days,
            "rule": "ห้ามออกจากป้ายก่อนเวลาในตาราง (รถที่มาถึงก่อนให้รอจนถึงเวลา)",
            "table1": t1.to_dict("records") if t1 is not None else [],
            "ontime": ontime_by_day(), "summary": summary_rows()}
    json.dump(meta, open(OUT / "meta.json", "w"), ensure_ascii=False)


def summary_rows():
    """The research page's main table, in whole numbers (feedback: people, not person-days; no km,
    because the old timetable runs all day while the new one only serves first classes)."""
    runs = pd.read_csv(EXP / "runs.csv", encoding="utf-8-sig")
    g = runs.groupby("method")
    late_day = g["late"].mean()                                            # people late per day
    pct = g["late"].sum() / g["student_days"].sum() * 100
    worst = runs.groupby(["method", "seed"])[["buses"]].max().groupby("method").mean()
    rows = [
        ("late_day", "ไปเรียนสาย (คน/วัน)", "เฉลี่ยต่อวัน", {m: round(v) for m, v in late_day.items()}),
        ("pct", "สายกี่ % ของคนที่มีเรียน", "ทั้งสัปดาห์", {m: round(v, 1) for m, v in pct.items()}),
        ("buses", "รถที่ต้องมี (คัน)", "วันที่ใช้รถมากที่สุด · รถ 1 คันวิ่งได้หลายสาย",
         {m: round(v) for m, v in worst["buses"].items()}),
    ]
    return [{"key": k, "label": a, "sub": b, "values": v} for k, a, b, v in rows]


def ontime_by_day():
    """Students on time per day (feedback: "how many make it, out of how many" is easier than late counts).
    total = students with a class that day (bus riders + walkers); on time = total - late, mean over
    the 5 runs x 5 test seeds (old timetable: the 5 test seeds)."""
    runs = pd.read_csv(EXP / "runs.csv", encoding="utf-8-sig")
    runs["on_time"] = runs["student_days"] - runs["late"]
    g = runs.groupby(["day", "method"]).agg(total=("student_days", "first"), on_time=("on_time", "mean"))
    out = []
    for day in ev.DAYS:
        d = g.loc[day]
        out.append({"day": day, "total": int(d["total"].iloc[0]),
                    "on_time": {m: round(float(v), 1) for m, v in d["on_time"].items()}})
    return out


def export_planner():
    """Data for the trip planner page (/planner): a student picks dorm + program + year and sees
    which bus to take to the first class of each weekday.

    classes  "program|year" -> {day: [every class of the day, by start time]}: the page takes the first
             time slot (as scripts/1_data/build_demand.py) of the courses the student did not untick
    dorms    dorm building -> home stop + stop across the road (data/config/dorm_stop.csv)
    walk_in  building -> minutes from its stop into the classroom (data/config/walk_in.csv)
    access   "home|alt|building" -> walk rule (<= WALK_KM: walk, no bus) and, for the bus, the
             boarding stops in the order sim.Network.options() tries them (own stop, across the
             road, then stops within ACCESS_KM) and the alighting stops (building stops or within
             EGRESS_KM) with the walking minutes. The page searches the day's trips with these.
    """
    import build_demand as bd
    net = encoding.shape_network()
    sessions = pd.read_csv(ROOT / "data" / "clean" / "class_sessions.csv", encoding="utf-8-sig", dtype=str)
    keys = ["program", "year", "day"]
    every = (sessions.drop_duplicates(keys + ["course_id", "building", "start_time"])
             .sort_values(keys + ["start_time", "course_id", "building"]))
    classes = {}
    for r in every.itertuples():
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
    # minutes from the building's stop into the classroom (web planner only; the simulator folds this
    # into MARGIN_MIN). Estimates the team can edit in data/config/walk_in.csv.
    wi_path = ROOT / "data" / "config" / "walk_in.csv"
    walk_in = ({r.building: float(r.walk_in_min) for r in pd.read_csv(wi_path, dtype={"building": str}).itertuples()}
               if wi_path.exists() else {})
    out = {"programs": programs, "classes": classes, "dorms": dorms, "access": access, "buildings": buildings,
           "walk_in": walk_in,
           "rules": {"margin": bd.MARGIN_MIN, "early": 3, "buffer": 5, "cap": sim.BUS_CAP, "walk_in": 5},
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
    the new timetables (ALGO) and the old routes, so buses on the map follow the roads."""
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
    """replay/<method>_<day>.json: one simulated morning (first test seed) of the new timetable (ALGO, file "new") and of the old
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
        p = day_problem(day, best[day]["run"], riders)
        new = sorted(p.trips, key=lambda t: t[1])
        for method, net, trips, first_out in (("new", p.net, new, True), ("old", old_net, old, False)):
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
