"""Encoding of a solution for system B (the algorithms set every trip), one day at a time.

Why one day at a time: each day has its own timetable and the buses start again every morning,
so the 5 days are independent problems (buses needed = the busiest day).

Two encodings (MODE):

"shape" (default) - the algorithm DESIGNS the routes as well as the timetable.
  For every class slot of the day there are K "bus lines" (K = number of (home stop, class stop)
  pairs of the slot, between K_MIN and K_MAX). Each line has 4 genes:
    shape  which stops the line serves: an index into the slot's list of route shapes
           = the 5 old routes + every (pick-up set, drop set) allowed by the route rules below
    n      number of trips                                  0..N_MAX   (0 = line not used)
    delta  the last trip leaves its first stop this many
           minutes before the class starts                  DELTA_MIN..DELTA_MAX
    h      minutes between trips                            H_MIN..H_MAX
  Route rules (the same as scripts/1_data/build_route_pool.py, so every shape can be driven):
    pick-ups: 1-3 dorm stops (normal side), all within PAIR_KM of each other on foot
    drops:    1-3 stops of ONE building cluster (SC / LC / EGR) that have students in this slot
    order and road side: the shortest loop; the bus then drives back empty (deadhead)
  Shapes are sorted by drop set, then pick-up set, so neighbouring indices are similar routes
  (PSO moves an index a little and gets a similar route).

"pool" - the first version: the routes are fixed; for every class slot the TOP_K routes of
  data/derived/route_pool.json (set cover of the slot's pairs, then the most riders) each get
  (n, delta, h). Kept to show what designing the routes adds.

Trip k (k = 0..n-1) leaves at  start - delta - k*h.  A trip a bus cannot reach from the depot
after 07:00 is moved to the earliest time it can.

All genes are whole numbers inside [lo, hi]; every algorithm works on the same vector, so the
comparison between GA / SA / PSO / ACO is fair (PSO moves in real numbers and rounds).
`group` = genes per line (4 or 3): crossover and similar operators keep a line's genes together.
"""
from functools import lru_cache
from itertools import combinations
from pathlib import Path
import json
import sys

import numpy as np

sys.path[:0] = [str(p) for p in sorted(Path(__file__).resolve().parents[1].glob("[0-9]_*")) if str(p) not in sys.path]   # step folders 1_data ... 8_web import each other
import build_route_pool as brp  # noqa: E402
import evaluate as ev  # noqa: E402
import fitness  # noqa: E402
import fleet  # noqa: E402
import sim  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
MODE = "shape"                 # chosen by scripts/5_tuning/tune.py round 3 (fewer buses than "pool", and it designs the routes)
TOP_K = 8                      # "pool" mode: candidate routes per class slot
K_MIN, K_MAX = 3, 10           # "shape" mode: bus lines per class slot
N_MAX, DELTA_MIN, DELTA_MAX, H_MIN, H_MAX = 6, 10, 50, 2, 10
DORM_STOPS = ["Dorm", "Dorm_C1", "Dorm_C2", "Dorm_C5", "Dorm_C9", "Green"]


def load_pool():
    return json.load(open(ROOT / "data" / "derived" / "route_pool.json"))


@lru_cache(maxsize=1)
def all_shapes():
    """Every route shape the rules allow: {name: route dict} (pool format)."""
    D = json.load(open(ROOT / "data" / "derived" / "osm_distance_km.json"))
    walk = lambda a, b: min(D[a][b], D[b][a])  # noqa: E731
    pickups = [p for k in (1, 2, 3) for p in combinations(DORM_STOPS, k)
               if all(walk(a, b) <= brp.PAIR_KM for a, b in combinations(p, 2))]
    drops = [d for c in brp.CLUSTERS.values() for k in (1, 2, 3) for d in combinations(c, k)]
    out = {}
    for d in drops:
        for p in pickups:
            km, path, po, do = brp.best_path(D, p, d)
            if km > brp.MAX_LOOP_KM:
                continue
            name = f"S-{'+'.join(brp.SHORT[s] for s in po)}>{'+'.join(brp.SHORT[s] for s in do)}"
            out[name] = brp.as_route(name, "shape", path, D, " → ".join(brp.SHORT[s] for s in po + do),
                                     {"pickups": po, "drops": do})
    return out


def shape_network():
    """Network with the old routes and every allowed shape."""
    old = [r for r in load_pool() if r["type"] == "old"]
    return sim.Network(old + list(all_shapes().values()))


class DayProblem:
    """The optimisation problem of one weekday."""

    def __init__(self, day, net=None, riders=None, top_k=TOP_K, mode=None, k_max=K_MAX):
        self.day, self.mode = day, mode or MODE
        self.day_index = ev.DAYS.index(day)
        self.net = net or (shape_network() if self.mode == "shape" else sim.Network(load_pool()))
        if riders is None:
            riders, _ = ev.load_demand()
        self.riders = riders[riders["day"] == day]
        self.slots = sorted(self.riders["start_time"].unique())
        self.lines = []                       # (slot start minute, [route names this line may use])
        for s in self.slots:
            od = self.riders[self.riders["start_time"] == s].groupby(["home_stop", "dest_stop"]).size()
            if self.mode == "shape":
                shapes = self._shapes(od)
                k = int(np.clip(len(od), K_MIN, k_max))
                self.lines += [(sim.to_min(s), shapes)] * k
            else:
                self.lines += [(sim.to_min(s), [name]) for name in self._candidates(od, top_k)]
        self.group = 4 if self.mode == "shape" else 3
        lo, hi = [], []
        for _, names in self.lines:
            if self.mode == "shape":
                lo += [0, 0, DELTA_MIN, H_MIN]; hi += [len(names) - 1, N_MAX, DELTA_MAX, H_MAX]
            else:
                lo += [0, DELTA_MIN, H_MIN]; hi += [N_MAX, DELTA_MAX, H_MAX]
        self.lo, self.hi = np.array(lo), np.array(hi)
        self.size = len(lo)
        # earliest departure from each route's first stop (bus leaves the depot at 07:00)
        self.earliest = {name: fleet.FIRST_OUT + self.net.dist[fleet.DEPOT][r["path"][0]] / fleet.SPEED_KMH * 60
                         for name, r in self.net.routes.items()}

    @property
    def cands(self):                          # kept for older scripts: (slot, first route) per line
        return [(s, names[0]) for s, names in self.lines]

    # ----- route choices of a class slot --------------------------------------------------------
    def _shapes(self, od):
        """Old routes + every shape whose drop stops all have students in this slot, sorted so that
        neighbouring indices are similar (same drops, then pick-ups)."""
        dests = set(od.index.get_level_values(1))
        shapes = [n for n, r in all_shapes().items() if set(r["drops"]) <= dests]
        shapes.sort(key=lambda n: (sorted(all_shapes()[n]["drops"]), sorted(all_shapes()[n]["pickups"])))
        old = [n for n, r in self.net.routes.items() if n.startswith("OLD-")]
        return old + shapes

    def _covers(self, name, od):
        """The (home stop, class stop) pairs of a slot this route can carry directly."""
        r = self.net.routes[name]
        out = set()
        for (o, d) in od.index:
            for i, s in enumerate(r["path"]):
                if s == o and any(x in r["next_pos"][i] for x in self.net.building_stops_of_stop(d)):
                    out.add((o, d))
                    break
        return out

    def _candidates(self, od, top_k):
        """"pool" mode. Routes for one class slot: first make sure EVERY (home stop, class stop) pair
        has a route (greedy set cover, biggest uncovered group first), then fill up to top_k with the
        routes that carry the most riders. Without the cover step, small groups (e.g. 3 students from
        C9 to SC) may have no route at all and are late whatever the algorithm does."""
        covers = {name: self._covers(name, od) for name in self.net.routes}
        riders = lambda pairs: int(sum(od[p] for p in pairs))  # noqa: E731
        chosen, left = [], set(od.index)
        while left:
            name = max(covers, key=lambda k: (riders(covers[k] & left), riders(covers[k])))
            if not covers[name] & left:
                break                                   # no route serves what is left
            chosen.append(name)
            left -= covers[name]
        for name in sorted(covers, key=lambda k: riders(covers[k]), reverse=True):
            if len(chosen) >= max(top_k, len(chosen)) or riders(covers[name]) == 0:
                break
            if name not in chosen:
                chosen.append(name)
        return chosen

    # ----- vector <-> schedule --------------------------------------------------------------------
    def clip(self, x):
        return np.clip(np.rint(x), self.lo, self.hi).astype(int)

    def random(self, rng):
        return rng.integers(self.lo, self.hi + 1)

    def _line(self, x, g):
        """(route name, n, delta, h) of line g."""
        start, names = self.lines[g]
        if self.mode == "shape":
            sh, n, delta, h = x[4 * g: 4 * g + 4]
            return names[sh], n, delta, h
        n, delta, h = x[3 * g: 3 * g + 3]
        return names[0], n, delta, h

    def decode(self, x):
        """genes -> list of (route, depart minute)."""
        x = self.clip(x)
        trips = []
        for g, (start, _) in enumerate(self.lines):
            name, n, delta, h = self._line(x, g)
            for k in range(n):
                trips.append((name, float(max(start - delta - k * h, self.earliest[name]))))
        return trips

    def evaluate(self, x, seed=ev.SEARCH_SEED, keep_passengers=False):
        trips = self.decode(x)
        return ev.evaluate_day(self.net, trips, self.riders, seed, self.day_index,
                               keep_passengers=keep_passengers)

    def fitness(self, x, seed=None):
        """Fitness over the search seeds (ev.SEARCH_SEEDS): late students summed over the seeds,
        buses = the most any seed needs, km and waiting averaged. More than one seed makes the
        schedule robust: it must work for several sets of students, not fit one random draw."""
        seeds = [seed] if seed is not None else ev.SEARCH_SEEDS
        rs = [self.evaluate(x, s) for s in seeds]
        late = sum(r["late"] for r in rs)
        buses = max(r["buses"] for r in rs)
        km = float(np.mean([r["km"] for r in rs]))
        wait = float(np.mean([r["wait_min"] for r in rs]))
        return fitness.fitness(late, buses, km, wait, max(r["too_early"] for r in rs))

    def describe(self, x):
        """Readable list of the chosen (slot, route, trips) for checking a solution."""
        x = self.clip(x)
        rows = []
        for g, (start, _) in enumerate(self.lines):
            name, n, delta, h = self._line(x, g)
            if n:
                rows.append({"slot": sim.hhmm(start), "route": name,
                             "stops": " → ".join(self.net.routes[name]["path"]), "trips": int(n),
                             "last_departs": sim.hhmm(start - delta), "every_min": int(h)})
        return rows
