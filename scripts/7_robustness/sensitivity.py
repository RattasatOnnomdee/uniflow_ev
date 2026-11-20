"""Sensitivity test +-20% (number of students, bus speed, dwell time) with the best algorithm (GA).

Two questions, two parts:
  fixed   "What if reality differs from what we planned?"  The schedules from the final experiment
          (every algorithm: 5 days x 5 runs, and the old timetable old-mid) are kept as they are; only the
          conditions on the road change. The timetable students read is still the planned one
          (40 km/h, 15 s dwell), the bus really runs at 40 x f km/h / dwells x f (sim.ACTUAL_*), and
          the number of students changes (they were not in the plan).
  reopt   "What would the system need if we knew the new conditions?"  GA is run again with the
          new conditions in the plan (5 days x 3 runs, algorithm seeds 1001-1003 as in the
          experiment), so we see how many buses / km the design needs. Every main algorithm (GA, SA,
          PSO, ACO) is re-run the same way, so the comparison under new conditions is fair too.
Both are measured on the test seeds 101-105.

Scenarios: one factor at a time, -20% and +20%, plus "worst" (all three bad at once).
  demand   students x f: -20% drops a random 20% of the students (all their days), +20% adds copies of
           a random 20% (same dorm, same timetable). Fixed random choice (DEMAND_SEED), same for all methods.
  speed    bus speed x f (also the empty runs between trips)
  dwell    dwell time per stop x f (15 s + 1 s per passenger, at most 45 s, all x f)
  hold     a faster bus reaches stops BEFORE the timetable and leaves students behind; "hold" adds the
           usual operating rule that a bus never leaves a stop before its timetable time

Output: results/sensitivity/ fixed_runs.csv, reopt_runs.csv, summary.csv, fig_sensitivity.png
Run: python3 scripts/7_robustness/sensitivity.py --fixed      (a few minutes)
     python3 scripts/7_robustness/sensitivity.py --reopt [--workers 10] [--algos GA,SA,PSO,ACO]   (GA ~1.5 h on 10 cores;
                                                     ACO, PSO, SA together ~4-5 h)
     python3 scripts/7_robustness/sensitivity.py --summary
"""
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import json
import sys
import time

import numpy as np
import pandas as pd

sys.path[:0] = [str(p) for p in sorted(Path(__file__).resolve().parents[1].glob("[0-9]_*")) if str(p) not in sys.path]   # step folders 1_data ... 8_web import each other
import evaluate as ev  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "sensitivity"
EXP = ROOT / "results" / "experiment"
SCEN = {"base": {}, "demand-20": {"demand": 0.8}, "demand+20": {"demand": 1.2},
        "speed-20": {"speed": 0.8}, "speed+20": {"speed": 1.2},
        "dwell-20": {"dwell": 0.8}, "dwell+20": {"dwell": 1.2},
        "worst": {"demand": 1.2, "speed": 0.8, "dwell": 1.2},
        "speed+20 hold": {"speed": 1.2, "hold": True}, "dwell-20 hold": {"dwell": 0.8, "hold": True}}
# "hold" (fixed part only): drivers never leave a stop before its timetable time (sim.HOLD)
FIXED_RUNS = [1, 2, 3, 4, 5]
FIXED_ALGOS = ["GA", "SA", "PSO", "ACO"]   # fixed part: every algorithm's saved schedules
REOPT_RUNS = [1, 2, 3]
RUN_SEED = 1000
DEMAND_SEED = 7


def scale_demand(riders, f):
    """Students x f (whole students: all their days together)."""
    if f == 1:
        return riders
    rng = np.random.default_rng(DEMAND_SEED)
    ids = np.array(sorted(riders["student_id"].unique()))
    k = int(round(abs(f - 1) * len(ids)))
    pick = set(rng.choice(ids, k, replace=False))
    if f < 1:
        return riders[~riders["student_id"].isin(pick)]
    extra = riders[riders["student_id"].isin(pick)].copy()
    extra["student_id"] = extra["student_id"] + "_c"
    return pd.concat([riders, extra], ignore_index=True)


def set_actual(s):
    """Fixed schedule: the plan stays at 40 km/h, 15 s; the road does not."""
    import fleet
    import sim
    sim.ACTUAL_SPEED = s.get("speed", 1.0)
    sim.ACTUAL_DWELL = s.get("dwell", 1.0)
    sim.HOLD = s.get("hold", False)
    fleet.SPEED_KMH = 40.0 * s.get("speed", 1.0)


def set_planned(s):
    """Re-optimise: the planner knows the new speed and dwell (and the road matches the plan)."""
    import fleet
    import sim
    f, d = s.get("speed", 1.0), s.get("dwell", 1.0)
    sim.SPEED_KMH = fleet.SPEED_KMH = 40.0 * f
    sim.DWELL_BASE_S, sim.DWELL_PER_PAX_S, sim.DWELL_MAX_S = 15 * d, 1 * d, 45 * d
    sim.ACTUAL_SPEED = sim.ACTUAL_DWELL = 1.0


def row(scen, method, day, run, seed, r, part):
    return {"part": part, "scenario": scen, "method": method, "day": day, "run": run, "test_seed": seed,
            "riders": r["riders"], "late": r["late"], "buses": r["buses"], "km": r["km"],
            "trips": r["trips"], "wait_min": r["wait_min"]}


def fixed_job(scen):
    import encoding as enc
    import run_baseline as rb
    import sim
    riders, _ = ev.load_demand()
    # decode with the planned demand; nets[...] = the lines of that schedule ("lines" encoding)
    algos = FIXED_ALGOS
    sched = {(a, d, k): enc.schedule(EXP, a, d, k, riders)
             for a in algos for d in ev.DAYS for k in FIXED_RUNS}
    trips = {key: v[1] for key, v in sched.items()}
    nets = {key: v[0] for key, v in sched.items()}
    routes = json.load(open(ROOT / "data" / "derived" / "official_routes.json"))
    old_net = sim.Network(routes)
    old = rb.old_trips(routes, rb.METHODS["old-mid"])
    s = SCEN[scen]
    set_actual(s)
    R = scale_demand(riders, s.get("demand", 1.0))
    out = []
    for i, d in enumerate(ev.DAYS):
        Rd = R[R["day"] == d]
        for a in algos:
            for k in FIXED_RUNS:
                net, tr = nets[(a, d, k)], trips[(a, d, k)]
                plan = sim.plan_index(net, tr)
                for seed in ev.TEST_SEEDS:
                    out.append(row(scen, a, d, k, seed, ev.evaluate_day(net, tr, Rd, seed, i, plan), "fixed"))
        plan = sim.plan_index(old_net, old)
        for seed in ev.TEST_SEEDS:
            out.append(row(scen, "old-mid", d, 0, seed,
                           ev.evaluate_day(old_net, old, Rd, seed, i, plan, enforce_first_out=False), "fixed"))
    return out


REOPT_ALGOS = {"GA": ("ga", {}), "SA": ("sa", {}), "PSO": ("pso", {}), "ACO": ("aco", {})}  # as run_experiment.py


def reopt_job(scen, day, run, algo="GA", **extra):
    import importlib
    import encoding as enc
    import sim
    s = SCEN[scen]
    set_planned(s)
    riders, _ = ev.load_demand()
    R = scale_demand(riders, s.get("demand", 1.0))
    P = enc.DayProblem(day, riders=R)
    t = time.time()
    mod, params = REOPT_ALGOS[algo]
    res = importlib.import_module(mod).run(P, seed=RUN_SEED + run, **params, **extra)
    trips = P.decode(res["best_x"])
    plan = sim.plan_index(P.net, trips)
    out = [row(scen, algo, day, run, seed, ev.evaluate_day(P.net, trips, P.riders, seed, P.day_index, plan), "reopt")
           for seed in ev.TEST_SEEDS]
    np.save(OUT / "schedules" / f"{algo}_{scen}_{day}_run{run}.npy", res["best_x"])
    return out, time.time() - t


def run_fixed(workers):
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    with ProcessPoolExecutor(workers) as pool:
        for f in as_completed([pool.submit(fixed_job, s) for s in SCEN]):
            r = f.result()
            rows += r
            print(f"fixed {r[0]['scenario']} done", flush=True)
    pd.DataFrame(rows).to_csv(OUT / "fixed_runs.csv", index=False, encoding="utf-8-sig")


def run_reopt(workers, algos=("GA",)):
    """GA results go to reopt_runs.csv, the other algorithms to reopt_runs_<algo>.csv."""
    (OUT / "schedules").mkdir(parents=True, exist_ok=True)
    order = ["worst", "demand+20", "speed-20", "dwell+20", "demand-20", "speed+20", "dwell-20"]   # slow first
    jobs = [(s, d, r, a) for a in algos for s in order for d in ev.DAYS for r in REOPT_RUNS]
    name = "reopt_runs.csv" if list(algos) == ["GA"] else f"reopt_runs_{'_'.join(algos)}.csv"
    rows, t0 = [], time.time()
    if (OUT / name).exists():                       # resume: keep finished jobs, run only the missing ones
        old = pd.read_csv(OUT / name, encoding="utf-8-sig")
        done = set(zip(old.scenario, old.day, old.run.astype(int), old.method))
        rows = old.to_dict("records")
        jobs = [j for j in jobs if j not in done]
        print(f"resume: {len(done)} jobs already done, {len(jobs)} to run", flush=True)
    with ProcessPoolExecutor(workers) as pool:
        futs = {pool.submit(reopt_job, *j): j for j in jobs}
        for k, f in enumerate(as_completed(futs), 1):
            r, secs = f.result()
            rows += r
            s, d, run, a = futs[f]
            print(f"[{k}/{len(jobs)} {time.time() - t0:6.0f}s] {a:4s} {s:10s} {d} run{run}: "
                  f"late {np.mean([x['late'] for x in r]):.1f} buses {r[0]['buses']} ({secs:.0f}s)", flush=True)
            pd.DataFrame(rows).to_csv(OUT / name, index=False, encoding="utf-8-sig")


def summary():
    fx = pd.read_csv(OUT / "fixed_runs.csv", encoding="utf-8-sig")
    fx["run"] = fx["run"].astype(int)
    parts = [fx]
    files = sorted(OUT.glob("reopt_runs*.csv"))
    if files:
        ro = pd.concat([pd.read_csv(f, encoding="utf-8-sig") for f in files], ignore_index=True)
        # "base" of the re-optimised part = the experiment's own runs 1-3 (same conditions, same seeds)
        base = fx[(fx.scenario == "base") & fx.method.isin(ro.method.unique()) & fx.run.isin(REOPT_RUNS)].assign(part="reopt")
        parts.append(pd.concat([base, ro], ignore_index=True))
    df = pd.concat(parts, ignore_index=True)
    df["label"] = np.where(df.method == "old-mid", "old-mid (fixed)", df.method + " " + df.part)
    # per (label, scenario, run, seed): week totals; buses = busiest day
    wk = df.groupby(["label", "scenario", "run", "test_seed"]).agg(
        late=("late", "sum"), riders=("riders", "sum"), km=("km", "sum")).reset_index()
    bus = df.groupby(["label", "scenario", "run", "day"]).buses.max().reset_index()
    bmax = bus.groupby(["label", "scenario", "run"]).buses.max().rename("buses_max")
    bmean = bus.groupby(["label", "scenario", "run"]).buses.mean().rename("buses_day")
    s = wk.groupby(["label", "scenario"]).agg(late_week=("late", "mean"), late_sd=("late", "std"),
                                              n=("late", "size"), riders_week=("riders", "mean"),
                                              km_day=("km", lambda v: v.mean() / 5)).reset_index()
    s["late_ci95"] = 1.96 * s.late_sd / np.sqrt(s.n)
    s["late_pct"] = 100 * s.late_week / s.riders_week
    b = pd.concat([bmax, bmean], axis=1).groupby(["label", "scenario"]).mean().reset_index()
    s = s.merge(b, on=["label", "scenario"]).drop(columns=["late_sd"])
    s["scenario"] = pd.Categorical(s.scenario, list(SCEN), ordered=True)
    s = s.sort_values(["label", "scenario"])
    s.to_csv(OUT / "summary.csv", index=False, encoding="utf-8-sig")
    pd.set_option("display.width", 200)
    print(s.round(2).to_string(index=False))
    plot(s)


def plot(s):
    """fig_sensitivity.png: top = part 1 (schedule kept), bottom = part 2 (re-planned);
    left = late (% of student-days, log scale), right = buses per day."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    colors = {"old-mid": "#8c959f", "GA": "#1f6feb", "SA": "#1a7f37", "PSO": "#bf8700", "ACO": "#d1242f"}
    fig, ax = plt.subplots(2, 2, figsize=(12, 7.2))
    for row, (part, labels) in enumerate([
            ("part 1: schedule kept (planned at 40 km/h, 15 s)",
             ["old-mid (fixed)"] + [a + " fixed" for a in FIXED_ALGOS]),
            ("part 2: re-planned for the new conditions", [a + " reopt" for a in REOPT_ALGOS])]):
        labels = [l for l in labels if l in set(s.label)]
        if not labels:                  # part 2 not run yet
            for a in ax[row]:
                a.set_visible(False)
            continue
        scen = [c for c in SCEN if c in set(s[s.label.isin(labels)].scenario)]
        w, x = 0.8 / len(labels), np.arange(len(scen))
        for j, l in enumerate(labels):
            d = s[s.label == l].set_index("scenario").reindex(scen)
            name = l.split(" ")[0]
            ax[row, 0].bar(x + j * w, d.late_pct, w, label=name, color=colors[name])
            ax[row, 1].bar(x + j * w, d.buses_day, w, label=name, color=colors[name])
        for a, t in zip(ax[row], ["late (% of student-days)", "buses per day"]):
            a.set_xticks(x + w * (len(labels) - 1) / 2, scen, rotation=30, ha="right")
            a.set_title(f"{t} - {part}", fontsize=9)
            a.grid(axis="y", alpha=0.3)
        ax[row, 0].set_yscale("symlog", linthresh=0.1)
        ax[row, 1].legend(fontsize=8, ncol=3)
    if not ax[1, 0].get_visible():          # only part 1: drop the empty bottom row
        fig.delaxes(ax[1, 0]); fig.delaxes(ax[1, 1])
        for a in ax[0]:
            a.set_position(a.get_subplotspec().get_gridspec()[0:2, 0 if a is ax[0, 0] else 1].get_position(fig))
        fig.set_size_inches(12, 4.2)
    fig.tight_layout()
    fig.savefig(OUT / "fig_sensitivity.png", dpi=150)


def pairwise_tests():
    """Wilcoxon signed-rank between every pair of algorithms, per part and scenario, Holm-corrected over the
    pairs of that (part, scenario, metric), the same test as the main experiment (compare_algos.py):
    late paired by (day, run, test seed), buses and km by (day, run). -> pairwise.csv"""
    from itertools import combinations
    from scipy.stats import wilcoxon
    from compare_algos import holm
    fx = pd.read_csv(OUT / "fixed_runs.csv", encoding="utf-8-sig")
    files = sorted(OUT.glob("reopt_runs*.csv"))
    parts = [fx[fx.method != "old-mid"]]
    if files:                                       # part 2 may not be run yet
        ro = pd.concat([pd.read_csv(f, encoding="utf-8-sig") for f in files], ignore_index=True)
        base = fx[(fx.scenario == "base") & fx.method.isin(ro.method.unique()) & fx.run.isin(REOPT_RUNS)].assign(part="reopt")
        parts += [base, ro]
    df = pd.concat(parts, ignore_index=True)
    out = []
    for (part, scen), g in df.groupby(["part", "scenario"]):
        methods = [m for m in ["GA", "SA", "PSO", "ACO"] if m in set(g.method)]
        for metric, keys in [("late", ["day", "run", "test_seed"]), ("buses", ["day", "run"]), ("km", ["day", "run"])]:
            t = g.groupby(keys + ["method"])[metric].mean().unstack("method")
            rows = []
            for a, b in combinations(methods, 2):
                x = t[[a, b]].dropna()
                d = x[a] - x[b]
                p = 1.0 if (d == 0).all() else wilcoxon(x[a], x[b], zero_method="zsplit").pvalue
                rows.append({"part": part, "scenario": scen, "metric": metric, "a": a, "b": b, "n": len(x),
                             "mean_a": x[a].mean(), "mean_b": x[b].mean(), "p": p})
            if rows:
                adj = holm([r["p"] for r in rows])
                for r, q in zip(rows, adj):
                    r["p_holm"] = q
                    r["better"] = (r["a"] if r["mean_a"] < r["mean_b"] else r["b"]) if q < 0.05 else None
                out += rows
    res = pd.DataFrame(out)
    res.to_csv(OUT / "pairwise.csv", index=False, encoding="utf-8-sig")
    # short view: for each part x scenario, which algorithm has no significantly better rival on late,
    # and among those, the fewest buses
    print(res.groupby(["part", "metric"]).apply(lambda v: (v.p_holm < 0.05).mean()).rename("share significant"))
    return res


if __name__ == "__main__":
    a = sys.argv[1:]
    w = int(a[a.index("--workers") + 1]) if "--workers" in a else 10
    if "--fixed" in a:
        run_fixed(min(w, len(SCEN)))
    if "--reopt" in a:
        run_reopt(w, a[a.index("--algos") + 1].split(",") if "--algos" in a else ["GA"])
    if "--summary" in a or "--fixed" in a or "--reopt" in a:
        summary()
        pairwise_tests()
