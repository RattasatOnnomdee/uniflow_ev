"""Baseline experiment: the 5 old routes (1A, 1B, 2, 3, 5) on their official timetable.

sim.py is the simulator (the rules of the system, any schedule); this file is one experiment:
it builds the old timetable, runs it through sim.py for every day and seed, and saves the results
in the shared format that report.py turns into tables and charts (GA / SA / PSO / ACO do the same).

Old timetable: each route leaves its start every headway minutes from its first to its last
departure (data/derived/official_routes.json, from the route cards in docs/reference/route_cards/). The cards print
only service hours and a headway range (no exact departure times), so four methods:
  old-best  = shortest printed headway        old-mid = middle of the range (main baseline)
  old-worst = longest printed headway         old-30bus = the same 5 routes with all 30 buses
                                                          (split by cycle time, headway = cycle / buses)
Each method: 5 weekdays x the 5 test seeds of evaluate.py (the same students every method sees).
Buses: shared across routes (fleet.py); buses_per_route = if each route keeps its own buses.

Output (results/baseline/): runs.csv, passengers.csv (shared format, see report.py),
        table1..3, vs_old-mid_by_day.csv, fig_*.png (from report.py),
        late_by_*.csv (old-mid: late split by start / stop / building / program),
        timetable_old-mid_mon.csv (old-mid, first test seed, Monday: when each trip is at each stop),
        runsheet_old-mid_mon.csv (the same day: which trips each bus runs).

Run: python3 scripts/4_baseline/run_baseline.py   (after scripts/1_data/build_demand.py)
"""
from pathlib import Path
import json
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
sys.path[:0] = [str(p) for p in sorted(Path(__file__).resolve().parents[1].glob("[0-9]_*")) if str(p) not in sys.path]   # step folders 1_data ... 8_web import each other
import evaluate  # noqa: E402
import fleet  # noqa: E402
import report  # noqa: E402
import sim  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "baseline"
SEEDS = evaluate.TEST_SEEDS
DAYS = report.DAYS
METHODS = {"old-best": 0.0, "old-mid": 0.5, "old-worst": 1.0, "old-30bus": None}  # place in headway range
MAIN = "old-mid"
FLEET = 30
FLEET_DWELL_S = 30


def fleet_headways(net, routes, fleet=FLEET):
    """Split `fleet` buses over the routes by cycle time (largest remainder) -> headway per route."""
    # cycle at an average dwell (30 s per stop): the 30 buses are about all in use
    cycle = {r["name"]: sim.planned_times(net.routes[r["name"]], 0.0, FLEET_DWELL_S)[-1] for r in routes}
    share = {k: fleet * c / sum(cycle.values()) for k, c in cycle.items()}
    n = {k: int(v) for k, v in share.items()}
    for k in sorted(share, key=lambda k: share[k] - n[k], reverse=True)[:fleet - sum(n.values())]:
        n[k] += 1
    return {k: cycle[k] / n[k] for k in cycle}, n


def old_trips(routes, where, headways=None):
    trips = []
    for r in routes:
        lo, hi = r["headwayMin"]
        h = headways[r["name"]] if headways else lo + (hi - lo) * where
        t = r["startTime"]
        while t <= r["endTime"]:
            trips.append((r["name"], float(t)))
            t += h
    return trips


def run_method(net, name, trips, riders, walkers, timetable_out=None):
    """Score one schedule with evaluate.py (test seeds, shared fleet) -> (runs rows, passenger rows)."""
    def save_timetable(day, seed, r):
        if timetable_out and day == DAYS[0] and seed == evaluate.TEST_SEEDS[0]:
            sl = r["_stop_log"]
            sl.assign(time=sl["time"].map(sim.hhmm)).to_csv(timetable_out, index=False, encoding="utf-8-sig")
            sheet = fleet.run_sheets(r["_trips"], r["_fleet"]["blocks"], sim.hhmm)
            pd.DataFrame(sheet).to_csv(str(timetable_out).replace("timetable_", "runsheet_"),
                                       index=False, encoding="utf-8-sig")
    # the old routes leave before 07:00 (06:40 / 06:50), so the 07:00 depot rule is not applied to them
    return evaluate.evaluate_method(net, name, trips, riders, walkers, enforce_first_out=False,
                                    on_day_result=save_timetable)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    routes = json.load(open(ROOT / "data" / "derived" / "official_routes.json"))
    net = sim.Network(routes)
    demand = pd.read_csv(ROOT / "data" / "clean" / "demand.csv", encoding="utf-8-sig", dtype=str)
    walkers, riders = demand[demand["mode"] == "walk"], demand[demand["mode"] == "bus"]

    hw30, n30 = fleet_headways(net, routes)
    print("old-30bus buses per route:", n30, "headway min:", {k: round(float(v), 1) for k, v in hw30.items()})
    runs, rows = [], []
    for name, where in METHODS.items():
        trips = old_trips(routes, where, hw30 if where is None else None)
        r, p = run_method(net, name, trips, riders, walkers,
                          OUT / f"timetable_{name}_mon.csv" if name == MAIN else None)
        runs += r; rows += p
    pd.DataFrame(runs).to_csv(OUT / "runs.csv", index=False, encoding="utf-8-sig")
    pax = pd.DataFrame(rows)
    pax.to_csv(OUT / "passengers.csv", index=False, encoding="utf-8-sig")

    # extra detail for the main baseline
    m = pax[pax["method"] == MAIN]
    for col in ["start", "board_stop", "building", "program"]:
        g = m.groupby(col)["late"].agg(riders="size", late="sum") / len(SEEDS)
        g["late_pct"] = (100 * g["late"] / g["riders"]).round(1)
        if col == "start":
            g.index = [sim.hhmm(x) for x in g.index]
        g.round(1).to_csv(OUT / f"late_by_{col}.csv", encoding="utf-8-sig")
    for old in ["summary.csv", "passengers_mid.csv", "timetable_mid_mon.csv", "late_by_home_stop.csv",
                "late_by_day.csv"]:
        (OUT / old).unlink(missing_ok=True)                  # files from the earlier version

    t1, t2, t3 = report.report(OUT, ref=MAIN)
    pd.set_option("display.width", 220)
    print("\nTABLE 1 (per week, mean ± 95% CI over seeds)\n", t1.to_string())
    print("\nTABLE 2 (late students per day)\n", t2.to_string())
    print("\nTABLE 3 (late student-days per week by cause)\n", t3.to_string())
    print("\nvs", MAIN, "\n", pd.read_csv(OUT / f"vs_{MAIN}_by_day.csv").to_string(index=False))


if __name__ == "__main__":
    main()
