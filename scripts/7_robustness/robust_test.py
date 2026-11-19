"""Small test of two fixes for GA's lack of slack (docs 11.7), before the full rerun with 11 programs.

Variants (GA; then also SA, PSO, ACO for a fair comparison; same tuned parameters and 4,000-evaluation budget, algorithm seeds 1001-1002 like the
experiment's runs 1-2, 5 days x 2 runs):
  A  "current"   the experiment's saved GA schedules (search without the hold rule, 3 nominal seeds)
  B  "hold"      fix 1: search with the hold rule on (a bus never leaves a stop before its timetable
                 time, sim.HOLD = True), so the plan knows buses wait at stops
  C  "hold+robust" fix 1 + fix 2: the fitness also meets 2 changed conditions besides seeds 0-2:
                   seed 3 with 10% more students, seed 4 with buses 10% slower and 10% longer stops.
                 late = sum over the 5 checks (one more late student anywhere is still worse);
                 buses, km, waiting = from the 3 nominal seeds (the plan is run at nominal conditions).
Every schedule is then measured the same way: hold rule ON (the operating rule of the run sheets),
test seeds 101-105, under the sensitivity scenarios with the schedule kept (sensitivity.py part 1).

Run:  python3 scripts/7_robustness/robust_test.py --workers 10      -> results/robust_test/
"""
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import sys
import time

import numpy as np
import pandas as pd

sys.path[:0] = [str(p) for p in sorted(Path(__file__).resolve().parents[1].glob("[0-9]_*")) if str(p) not in sys.path]   # step folders 1_data ... 8_web import each other
import evaluate as ev  # noqa: E402
import sensitivity as sens  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "robust_test"
EXP = ROOT / "results" / "experiment"
RUNS = [1, 2]
STRESS = [(3, {"demand": 1.1}), (4, {"speed": 0.9, "dwell": 1.1})]     # (search seed, condition)
EVAL_SCEN = ["base", "demand-20", "demand+20", "speed-20", "speed+20", "dwell-20", "dwell+20", "worst"]


def make_problem(day, robust):
    import encoding as enc
    import fitness
    import sim
    riders, _ = ev.load_demand()

    class Robust(enc.DayProblem):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self.stress = []
            for seed, c in STRESS:
                R = sens.scale_demand(riders, c.get("demand", 1.0))
                self.stress.append((seed, c, R[R["day"] == self.day]))

        def fitness(self, x, seed=None):
            trips = self.decode(x)
            rs = [self.evaluate(x, s) for s in ev.SEARCH_SEEDS]
            late = sum(r["late"] for r in rs)
            for s, c, R in self.stress:
                sim.ACTUAL_SPEED, sim.ACTUAL_DWELL = c.get("speed", 1.0), c.get("dwell", 1.0)
                try:
                    late += ev.evaluate_day(self.net, trips, R, s, self.day_index)["late"]
                finally:
                    sim.ACTUAL_SPEED = sim.ACTUAL_DWELL = 1.0
            return fitness.fitness(late, max(r["buses"] for r in rs), float(np.mean([r["km"] for r in rs])),
                                   float(np.mean([r["wait_min"] for r in rs])), max(r["too_early"] for r in rs))

    return (Robust if robust else enc.DayProblem)(day, riders=riders)


ALGOS = ["GA", "SA", "PSO", "ACO"]


def search_job(algo, variant, day, run):
    import importlib
    import sim
    sim.HOLD = True
    P = make_problem(day, robust=(variant == "hold+robust"))
    t = time.time()
    mod, params = sens.REOPT_ALGOS[algo]
    res = importlib.import_module(mod).run(P, seed=1000 + run, **params)
    np.save(OUT / "schedules" / f"{algo}_{variant}_{day}_run{run}.npy", res["best_x"])
    return algo, variant, day, run, time.time() - t


def measure(algo, variant, day, run, x, problems, riders):
    import sim
    out = []
    P = problems[day]
    trips = P.decode(x)
    for scen in EVAL_SCEN:
        s = dict(sens.SCEN[scen], hold=True)
        sens.set_actual(s)
        R = sens.scale_demand(riders, s.get("demand", 1.0))
        Rd = R[R["day"] == day]
        plan = sim.plan_index(P.net, trips)
        for seed in ev.TEST_SEEDS:
            r = ev.evaluate_day(P.net, trips, Rd, seed, P.day_index, plan)
            out.append({"algo": algo, "variant": variant, "scenario": scen, "day": day, "run": run,
                        "test_seed": seed, "riders": r["riders"], "late": r["late"], "buses": r["buses"],
                        "km": r["km"]})
    sens.set_actual({})
    return out


def measure_all():
    """Every algorithm: 'current' = its experiment schedules (runs 1-2), 'hold+robust' = this test; GA also 'hold'."""
    import encoding as enc
    riders, _ = ev.load_demand()
    problems = {d: enc.DayProblem(d, riders=riders) for d in ev.DAYS}
    rows = []
    for algo in ALGOS:
        for d in ev.DAYS:
            for k in RUNS:
                rows += measure(algo, "current", d, k, np.load(EXP / "schedules" / f"{algo}_{d}_run{k}.npy"),
                                problems, riders)
                for v in ["hold", "hold+robust"]:
                    f = OUT / "schedules" / f"{algo}_{v}_{d}_run{k}.npy"
                    if f.exists():
                        rows += measure(algo, v, d, k, np.load(f), problems, riders)
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "runs.csv", index=False, encoding="utf-8-sig")
    g = ["algo", "variant", "scenario"]
    wk = df.groupby(g + ["run", "test_seed"]).agg(late=("late", "sum"), riders=("riders", "sum"),
                                                  km=("km", "sum")).reset_index()
    bus = df.groupby(g + ["run", "day"]).buses.max().reset_index()
    s = wk.groupby(g).agg(late_week=("late", "mean"), riders_week=("riders", "mean"),
                          km_day=("km", lambda v: v.mean() / 5)).reset_index()
    s = s.merge(bus.groupby(g).buses.mean().rename("buses_day").reset_index())
    s["late_pct"] = 100 * s.late_week / s.riders_week
    s.to_csv(OUT / "summary.csv", index=False, encoding="utf-8-sig")
    s["col"] = s.algo + " " + s.variant
    for v in ["late_week", "buses_day", "km_day"]:
        print(v)
        print(s.pivot(index="scenario", columns="col", values=v).reindex(EVAL_SCEN).round(1).to_string())
    return s


if __name__ == "__main__":
    a = sys.argv[1:]
    w = int(a[a.index("--workers") + 1]) if "--workers" in a else 10
    (OUT / "schedules").mkdir(parents=True, exist_ok=True)
    if "--measure" not in a:
        algos = a[a.index("--algos") + 1].split(",") if "--algos" in a else ALGOS
        jobs = [(al, "hold+robust", d, k) for al in algos for d in ev.DAYS for k in RUNS]
        jobs += [("GA", "hold", d, k) for d in ev.DAYS for k in RUNS]
        jobs = [j for j in jobs if not (OUT / "schedules" / f"{j[0]}_{j[1]}_{j[2]}_run{j[3]}.npy").exists()]
        t0 = time.time()
        with ProcessPoolExecutor(w) as pool:
            for i, f in enumerate(as_completed([pool.submit(search_job, *j) for j in jobs]), 1):
                al, v, d, k, secs = f.result()
                print(f"[{i}/{len(jobs)} {time.time() - t0:5.0f}s] {al:4s} {v:12s} {d} run{k} ({secs:.0f}s)", flush=True)
    measure_all()
