"""How every schedule is scored (proposal 5): the same code for the baseline and all 4 algorithms.

Two sets of random numbers (common random numbers, see sim.make_passengers):
  SEARCH_SEEDS used while an algorithm searches: every candidate schedule meets the SAME students,
               so two candidates differ only because of the schedule (fast and fair). With several
               seeds the schedule must work for several sets of students (robust, but slower).
  TEST_SEEDS   used once on the final schedule of every method: 5 new sets of students the
               algorithm never saw, so a schedule cannot win by fitting one random draw.
Seeds are per (seed, day): every method sees the same students on the same day.

evaluate_day()      one schedule, one day, one seed -> L, B, K, E, F (fitness.py) [+ passengers]
evaluate_method()   one method's schedule for every day x test seed -> rows for report.py
"""
from pathlib import Path
import sys

import numpy as np
import pandas as pd

sys.path[:0] = [str(p) for p in sorted(Path(__file__).resolve().parents[1].glob("[0-9]_*")) if str(p) not in sys.path]   # step folders 1_data ... 8_web import each other
import fitness  # noqa: E402
import fleet  # noqa: E402
import sim  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DAYS = ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์"]
SEARCH_SEED = 0
SEARCH_SEEDS = [0, 1, 2]    # seeds the algorithms search with; chosen by scripts/5_tuning/tune.py rounds 1-3 (with the "shape"
                            # encoding: 0.58 late/day, 7.25 buses on the tuning seeds; 1 seed: 1.75-2.08 late)
TEST_SEEDS = [101, 102, 103, 104, 105]


def load_demand():
    d = pd.read_csv(ROOT / "data" / "clean" / "demand.csv", encoding="utf-8-sig", dtype=str)
    return d[d["mode"] == "bus"], d[d["mode"] == "walk"]


def evaluate_day(net, trips, riders_day, seed, day_index, plan=None, enforce_first_out=True,
                 keep_passengers=False, cap=None):
    """trips: list of (route, depart_min). Returns a dict of results (and passengers if asked)."""
    rng = np.random.default_rng([seed, day_index])
    pax = sim.make_passengers(net, riders_day, trips, rng, plan)
    trip_log, stop_log = sim.simulate(net, trips, pax, rng, cap)
    if trip_log.empty:                                  # no trips at all: everyone is late
        trip_log = pd.DataFrame(columns=["trip", "route", "depart", "end", "km"])
    tdicts = fleet.trips_from_log(net, trip_log)
    fl = fleet.plan_fleet(tdicts, net.dist, enforce_first_out)
    waits = [p["board_t"] - p["at_stop"] for p in pax if p["board_t"] is not None]
    res = {"late": sum(p["status"] != "on_time" for p in pax), "riders": len(pax),
           "buses": fl["buses"], "buses_per_route": fleet.per_route_buses(tdicts),
           "km": float(trip_log["km"].sum()) + fl["deadhead_km"], "deadhead_km": fl["deadhead_km"],
           "trips": len(trip_log), "wait_min": float(np.mean(waits)) if waits else 0.0,
           "ride_min": float(np.mean([p["alight_t"] - p["board_t"] for p in pax if p["board_t"] is not None]
                                     or [0.0])),
           "too_early": len(fl["too_early"])}
    # early arrival: minutes in the class building before class starts, for students on time
    early = [p["start"] - p["in_class"] for p in pax if p["status"] == "on_time" and p["in_class"] is not None]
    res["early_mean"] = float(np.mean(early)) if early else 0.0
    res["early_over30"] = float(np.mean([e > 30 for e in early])) if early else 0.0
    res["early_excess"] = float(sum(max(0.0, e - fitness.EARLY_FREE) for e in early))   # student-minutes
    res["fitness"] = fitness.fitness(res["late"], res["buses"], res["km"], res["wait_min"], res["too_early"])
    if keep_passengers:
        res["_pax"], res["_stop_log"], res["_fleet"], res["_trips"] = pax, stop_log, fl, tdicts
    return res


def evaluate_method(net, name, trips_by_day, riders, walkers, seeds=TEST_SEEDS, enforce_first_out=True,
                    on_day_result=None):
    """trips_by_day: {day: [(route, depart)]} (or one list used every day).
    Returns (runs rows, passenger rows) in the format report.py reads."""
    runs, rows = [], []
    for d, day in enumerate(DAYS):
        trips = trips_by_day[day] if isinstance(trips_by_day, dict) else trips_by_day
        plan = sim.plan_index(net, trips)
        riders_day = riders[riders["day"] == day]
        n_walk = int((walkers["day"] == day).sum())
        for seed in seeds:
            r = evaluate_day(net, trips, riders_day, seed, d, plan, enforce_first_out, keep_passengers=True)
            runs.append({"method": name, "day": day, "seed": seed, "riders": r["riders"],
                         "student_days": r["riders"] + n_walk, "late": r["late"], "buses": r["buses"],
                         "buses_per_route": r["buses_per_route"], "vehicle_km": r["km"],
                         "deadhead_km": r["deadhead_km"], "trips": r["trips"], "wait_min": r["wait_min"],
                         "ride_min": r["ride_min"], "too_early": r["too_early"], "fitness": r["fitness"]})
            for p in r["_pax"]:
                rows.append({"method": name, "seed": seed, "day": day, "student_id": p["student_id"],
                             "program": p["program"], "year": p["year"], "home_stop": p["home_stop"],
                             "board_stop": p["board_stop"], "building": p["building"], "start": p["start"],
                             "deadline": p["deadline"], "planned_bus": p["planned_bus"],
                             "at_stop": p["at_stop"], "board_t": p["board_t"], "route": p["route"],
                             "alight_stop": p["alight_stop"], "in_class": p["in_class"],
                             "late": p["status"] != "on_time", "late_cause": p["late_cause"]})
            if on_day_result:
                on_day_result(day, seed, r)
    return runs, rows
