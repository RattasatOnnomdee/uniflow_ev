"""Turn the best solution into a timetable people can read.

Layout (team choice 2026-11-23): one table per route, read left to right like the bus drives:
  one ROW per bus round (R1, R2, ...): a departure that sends 3 buses gives 3 rows, so the rows of all routes
  add up to B (bus rounds per day); one COLUMN per point in visiting order (depot, dorms, buildings, back to depot);
  cell = time the bus reaches that point (60 s stops, the middle of 50-70 s).
  "รถคันที่" = which bus does that round, labelled route-number (2-3 = bus 3 of route 2): each route's own 6 buses
  take turns in a fixed order 1, 2, ..., 6, 1, ... so drivers rest between rounds (team choice).
  A second table turns this around for drivers: one row per bus with all its rounds (route, leave - back).

Output: <results folder>/timetable.xlsx (one sheet per route) and timetable.csv (all routes, long format)
Run:  python3 scripts/timetable.py [results folder]
"""
import json
import sys
from pathlib import Path

import pandas as pd

from model import BUS_PER_ROUTE, DWELL_S, load_data
from simulate import SEEDS_FINAL, evaluate, route_times
from solution import to_text

ROOT = Path(__file__).resolve().parents[1]


def hhmm(m):
    m = int(round(m))
    return f"{m // 60:02d}:{m % 60:02d}"


def stops_of(route, data):
    """Column labels in visiting order, and minutes after leaving for each of them."""
    off, cycle = route_times(route, data, sum(DWELL_S) / 2)
    home = data.depot or route["dorms"][0]
    cols, mins = [], []
    if data.depot:
        cols.append(f"{data.depot} (ออก)")
        mins.append(0.0)
    for p in route["dorms"] + route["blds"]:
        cols.append(p)                                    # dorm or building: told apart by colour, not by text
        mins.append(off[data.idx[p]])
    cols.append(f"กลับ {home}")
    mins.append(cycle)
    return cols, mins


def assign_buses(sol, data, detail):
    """Give each bus round a bus label "route-number". Each route has its own buses (6) and they take turns in
    a fixed order 1, 2, ..., 6, 1, ...: bus 1 leaves 07:30, bus 2 07:40, ..., bus 6 08:20, bus 1 again 08:30,
    so each bus rests about 60 min - round trip between rounds. A busy departure takes the next buses in turn;
    a bus still on the road is skipped (the simulator never puts more than 6 of a route on the road).
    Returns {(route, departure time): [bus labels]} and the number of buses used."""
    deps = sorted(((t, k) for k, r in enumerate(sol, start=1) for t in r["deps"]))
    m = dict(zip(detail["deps"], detail["m"]))
    cycle = {k: stops_of(r, data)[1][-1] for k, r in enumerate(sol, start=1)}
    free_at = {k: [0.0] * BUS_PER_ROUTE for k in range(1, len(sol) + 1)}   # time each bus is back at the depot
    turn = {k: 0 for k in free_at}                        # whose turn is next
    out = {}
    for t, k in deps:
        take, i = [], turn[k]
        for _ in range(BUS_PER_ROUTE):
            if len(take) == m[(k, t)]:
                break
            if free_at[k][i] <= t:
                take.append(i)
            i = (i + 1) % BUS_PER_ROUTE
        turn[k] = i
        for b in take:
            free_at[k][b] = t + cycle[k]
        out[(k, t)] = [f"{k}-{b + 1}" for b in sorted(take)]
    used = {b for labels in out.values() for b in labels}
    return out, len(used)


def bus_duties(sol, data, bus_of):
    """The other view of the same plan, for drivers: bus number -> its rounds in time order.
    DataFrame: one row per bus, columns จำนวนรอบ and รอบ 1, รอบ 2, ... (cell = "สาย k hh:mm-hh:mm",
    leave the depot - back at the depot)."""
    cycle = {k: stops_of(r, data)[1][-1] for k, r in enumerate(sol, start=1)}
    duties = {}
    for (k, t), buses in bus_of.items():
        for b in buses:
            duties.setdefault(b, []).append((t, k))
    rows = {}
    for b in sorted(duties, key=lambda x: tuple(int(v) for v in str(x).split("-"))):
        trips = sorted(duties[b])
        rests = [t2 - (t1 + cycle[k1]) for (t1, k1), (t2, _) in zip(trips, trips[1:])]   # break at the depot
        rest = f"{min(rests):.0f}" if rests else "-"
        rows[b] = [len(trips), rest] + [f"สาย {k} {hhmm(t)}-{hhmm(t + cycle[k])}" for t, k in trips]
    width = max(len(v) for v in rows.values())
    t = pd.DataFrame([v + [""] * (width - len(v)) for v in rows.values()],
                     index=pd.Index(list(rows), name="รถคันที่"),
                     columns=["จำนวนรอบ", "พักสั้นสุด (นาที)"] + [f"รอบ {i}" for i in range(1, width - 1)])
    return t


def timetable(sol, data):
    """dict route number -> DataFrame: one row per bus round (R1, R2, ...), columns = round number, bus number,
    points in visiting order. Also returns the simulation detail."""
    detail = evaluate(sol, data, seeds=SEEDS_FINAL, detail=True)
    bus_of, _ = assign_buses(sol, data, detail)
    out = {}
    for k, r in enumerate(sol, start=1):
        cols, mins = stops_of(r, data)
        rows = [[n, b] + [hhmm(t + o) for o in mins]
                for n, t in enumerate(r["deps"], start=1) for b in bus_of[(k, t)]]
        out[k] = pd.DataFrame(rows, columns=["รอบที่", "รถคันที่"] + cols,
                              index=pd.Index([f"R{i}" for i in range(1, len(rows) + 1)], name="รถ-รอบ"))
    return out, detail


def main():
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results" / "experiment_depot_routing_only"
    runs = pd.read_csv(folder / "runs.csv")
    top = runs.sort_values("Z").iloc[0]
    sol = json.load(open(folder / "best.json"))[f"{top.algo}_{top.seed}"]
    data = load_data()

    tables, d = timetable(sol, data)
    print(f"best solution: {top.algo} seed {top.seed}\n{to_text(sol)}\n")
    print(f"Z {d['Z']:.3f} | late {d['late_rate']:.1%} | extra wait {d['early_min_per_trip']:.1f} min per trip | "
          f"{d['B']} bus rounds/day | {d['buses']} buses on the road at most\n")
    bus_of, _ = assign_buses(sol, data, d)
    duties = bus_duties(sol, data, bus_of)
    print(f"=== รถแต่ละคัน ({len(duties)} คัน) ===\n{duties.to_string()}\n")
    long = []
    with pd.ExcelWriter(folder / "timetable.xlsx") as xl:
        for k, t in tables.items():
            print(f"=== สาย {k} ({len(t)} คัน-รอบ) ===\n{t.head(8).to_string()}\n...\n")
            t.to_excel(xl, sheet_name=f"สาย {k}")
            long.append(t.reset_index().melt(id_vars=["รถ-รอบ", "รอบที่", "รถคันที่"], var_name="point",
                                             value_name="time").assign(route=k))
        duties.to_excel(xl, sheet_name="รถแต่ละคัน")
    pd.concat(long)[["route", "รถ-รอบ", "รอบที่", "รถคันที่", "point", "time"]].to_csv(folder / "timetable.csv", index=False)
    print(f"saved {folder / 'timetable.xlsx'}")


if __name__ == "__main__":
    main()
