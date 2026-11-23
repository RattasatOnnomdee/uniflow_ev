"""Turn the best solution into a timetable people can read.

Layout (team choice 2026-11-23): one table per route, read left to right like the bus drives:
  one ROW per bus round (R1, R2, ...): a departure that sends 3 buses gives 3 rows, so the rows of all routes
  add up to B (bus rounds per day); one COLUMN per point in visiting order (depot, dorms, buildings, back to depot);
  cell = time the bus reaches that point (17.5 s stops, the middle of 15-20 s).
  "รถคันที่" = which physical bus does that round: the lowest-numbered bus that is back at the depot takes the
  next round of any route; the number of buses it needs equals the simulator's count.
  A second table turns this around for drivers: one row per bus with all its rounds (route, leave - back).
Fixed-headway results (54 departures a day) use a short version instead: rows = minutes after leaving,
first bus, last bus, minutes past each hour; plus the list of departures that send more than 1 bus.

Output: <results folder>/timetable.xlsx (one sheet per route) and timetable.csv (all routes, long format)
Run:  python3 scripts/timetable.py [results folder]
"""
import json
import os
import re
import sys
from pathlib import Path

if len(sys.argv) > 1 and (m := re.search(r"headway_(\d+)", Path(sys.argv[1]).name)):
    os.environ["UNIFLOW_HEADWAY"] = m.group(1)        # fixed-headway results: set before model.py is imported
if len(sys.argv) > 1 and (m := re.search(r"fleet(\d+)", Path(sys.argv[1]).name)):
    os.environ["UNIFLOW_FIXED_FLEET"] = m.group(1)    # fixed-fleet results (version C)
if len(sys.argv) > 1 and "routing_only" in Path(sys.argv[1]).name:
    os.environ["UNIFLOW_ROUTING_ONLY"] = "1"          # routing-only results (version D)

import pandas as pd                                     # noqa: E402

from model import BUS_PER_ROUTE, DWELL_S, FIXED_DEPS, FIXED_FLEET, HEADWAY, ROUTING_ONLY, load_data  # noqa: E402
from simulate import SEEDS_FINAL, evaluate, route_times  # noqa: E402
from solution import to_text  # noqa: E402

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


def assign_buses(sol, data, detail, per_route=None):
    """Give each bus round a bus number. Departures in time order; each takes the lowest-numbered buses that are
    back at the depot, or a new bus if none is free. Any rule that reuses a free bus needs the same number of
    buses (the most rounds on the road at the same time); lowest number first keeps each driver's day simple.
    Versions C, D: each route's own buses take turns in a fixed order 1, 2, ..., 6, 1, ... (drivers rest).
    per_route (default: on in versions C and D, where every route owns its 6 buses): each route has its own
    buses, labelled "route-number" (e.g. "2-3" = bus 3 of route 2), and never uses another route's bus.
    Returns {(route, departure time): [bus labels]} and the number of buses used."""
    if per_route is None:
        per_route = bool(ROUTING_ONLY or FIXED_FLEET)
    deps = sorted(((t, k) for k, r in enumerate(sol, start=1) for t in r["deps"]))
    m = dict(zip(detail["deps"], detail["m"]))
    cycle = {k: stops_of(r, data)[1][-1] for k, r in enumerate(sol, start=1)}
    n_needed = {}                                         # most buses of each route on the road at once
    for k, r in enumerate(sol, start=1):
        ev = sorted([(t, m[(k, t)]) for t in r["deps"]] + [(t + cycle[k], -m[(k, t)]) for t in r["deps"]])
        now = best = 0
        for _, dm in ev:                                  # a bus back at time t can leave again at t
            now += dm
            best = max(best, now)
        n_needed[k] = max(1, best)
    pools, out = {}, {}                                   # pool -> free_at list (free_at[i] = time bus i+1 is back)
    turn = {}                                             # per route: the bus whose turn is next (rotation)
    for t, k in deps:
        if per_route:
            # versions C, D (team choice 2026-11-23): each route rotates its buses 1 -> 2 -> ... -> n -> 1 in a fixed
            # order, so every driver gets a break between rounds instead of 1-2 buses doing every round.
            # n = all buses of the route (6): bus 1 leaves 07:30, bus 2 07:40, ..., bus 6 08:20, bus 1 again 08:30,
            # so each bus rests about 60 min - round trip between rounds. A bus still on the road is skipped.
            free_at = pools.setdefault(k, [0] * max(BUS_PER_ROUTE, n_needed[k]))
            take, i = [], turn.get(k, 0)
            for _ in range(len(free_at)):
                if len(take) == m[(k, t)]:
                    break
                if free_at[i] <= t:
                    take.append(i)
                i = (i + 1) % len(free_at)
            turn[k] = i
        else:
            free_at = pools.setdefault(0, [])
            ready = [i for i, f in enumerate(free_at) if f <= t]      # already in number order
            take = ready[:m[(k, t)]]
            while len(take) < m[(k, t)]:                  # not enough buses back yet -> a new bus
                free_at.append(0)
                take.append(len(free_at) - 1)
        for i in take:
            free_at[i] = t + cycle[k]
        out[(k, t)] = [f"{k}-{i + 1}" if per_route else i + 1 for i in sorted(take)]
    return out, sum(len(p) for p in pools.values())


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


def compact(sol, data, detail):
    """Fixed-headway version: 54 rows a route is too long, so show one row per fact instead:
    minutes after leaving, first bus, last bus, minutes past the hour; plus the buses per departure."""
    buses = dict(zip(detail["deps"], detail["m"]))
    out = {}
    for k, r in enumerate(sol, start=1):
        cols, mins = stops_of(r, data)
        deps = r["deps"]
        t = pd.DataFrame([[round(o) for o in mins],
                          [hhmm(deps[0] + o) for o in mins],
                          [hhmm(deps[-1] + o) for o in mins],
                          [", ".join(f":{x:02d}" for x in sorted({int(round(d + o)) % 60 for d in deps})) for o in mins]],
                         columns=cols, index=["นาทีหลังออก", "รถคันแรก", "รถคันสุดท้าย", "รถมาทุกนาทีที่"])
        m = pd.Series({hhmm(d): buses[(k, d)] for d in deps}, name="จำนวนคัน")
        out[k] = (t, m)
    return out


def main():
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results" / "experiment_depot_free_departures"
    runs = pd.read_csv(folder / "runs.csv")
    top = runs.sort_values("Z").iloc[0]
    sol = json.load(open(folder / "best.json"))[f"{top.algo}_{top.seed}"]
    data = load_data()

    tables, d = timetable(sol, data)
    print(f"best solution: {top.algo} seed {top.seed}\n{to_text(sol)}\n")
    print(f"Z {d['Z']:.3f} | late {d['late_rate']:.1%} | extra wait {d['early_min_per_trip']:.1f} min per trip | "
          f"{d['B']} bus rounds/day | {d['buses']} buses, {d['rounds_per_bus']} rounds each\n")
    bus_of, _ = assign_buses(sol, data, d)
    duties = bus_duties(sol, data, bus_of)
    print(f"=== รถแต่ละคัน ({len(duties)} คัน) ===\n{duties.to_string()}\n")
    long = []
    small = compact(sol, data, d) if FIXED_DEPS else {}
    with pd.ExcelWriter(folder / "timetable.xlsx") as xl:
        for k, t in tables.items():
            if FIXED_DEPS:
                short, m = small[k]
                print(f"=== สาย {k}: ออกทุก {HEADWAY} นาที {hhmm(FIXED_DEPS[0])}-{hhmm(FIXED_DEPS[-1])} ===\n"
                      f"{short.to_string()}\nจำนวนคันต่อรอบ (เฉพาะรอบที่มากกว่า 1 คัน): "
                      f"{', '.join(f'{a} {b} คัน' for a, b in m.items() if b > 1) or '-'}\n")
                short.to_excel(xl, sheet_name=f"สาย {k} (ย่อ)")
                m.to_frame().T.to_excel(xl, sheet_name=f"สาย {k} (ย่อ)", startrow=len(short) + 2)
            else:
                print(f"=== สาย {k} ===\n{t.to_string()}\n")
            t.to_excel(xl, sheet_name=f"สาย {k}")
            long.append(t.reset_index().melt(id_vars=["รถ-รอบ", "รอบที่", "รถคันที่"], var_name="point",
                                             value_name="time").assign(route=k))
        duties.to_excel(xl, sheet_name="รถแต่ละคัน")
    pd.concat(long)[["route", "รถ-รอบ", "รอบที่", "รถคันที่", "point", "time"]].to_csv(folder / "timetable.csv", index=False)
    print(f"saved {folder / 'timetable.xlsx'}")


if __name__ == "__main__":
    main()
