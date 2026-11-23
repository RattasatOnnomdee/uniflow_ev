"""Solution format shared by every algorithm.

A solution is a list of 3-5 routes. Each route is a dict:
    {"dorms": [dorm stop ids in visiting order],
     "blds":  [building ids in visiting order],     # the bus visits all dorms first, then the buildings
     "deps":  [departure times, minutes after midnight, sorted]}
Example:
    {"dorms": ["Dorm", "Dorm_C1"], "blds": ["LC5", "LC4", "SC3"], "deps": [450, 530, 620, 780]}

Rules (C1-C4 in docs/problem_definition.md):
    C1  3 <= number of routes <= 5
    C2  departures on the 10-minute grid between 07:30 and 16:20, first one at 07:30, at most K_MAX
    C3  every building is on at least one route
    C4  every dorm stop is on at least one route
    and every route has at least one dorm stop and one building, no point twice in the same route.
"""
import copy

import numpy as np

from model import FIXED_DEPS, GRID, K_MAX, R_MAX, R_MIN, SLOTS, T_FIRST, T_LAST


def route_km(route, data):
    """Length of dorms -> buildings path (km), without the empty run back."""
    seq = [data.idx[p] for p in route["dorms"] + route["blds"]]
    return float(sum(data.dist[a, b] for a, b in zip(seq, seq[1:])))


def problems(sol, data):
    """List of broken rules (empty list = valid solution)."""
    out = []
    if not R_MIN <= len(sol) <= R_MAX:
        out.append(f"C1: {len(sol)} routes")
    for k, r in enumerate(sol):
        if not r["dorms"] or not r["blds"]:
            out.append(f"route {k}: needs at least one dorm stop and one building")
        if len(set(r["dorms"])) != len(r["dorms"]) or len(set(r["blds"])) != len(r["blds"]):
            out.append(f"route {k}: point repeated")
        if any(p not in data.dorms for p in r["dorms"]) or any(p not in data.blds for p in r["blds"]):
            out.append(f"route {k}: unknown point")
        d = r["deps"]
        if FIXED_DEPS:                                   # fixed-headway version: departures are given
            if d != FIXED_DEPS:
                out.append(f"C2: route {k} departures must be every 10 min")
        elif not d or d[0] != T_FIRST or d != sorted(set(d)) or len(d) > K_MAX \
                or any(t not in SLOTS for t in d):
            out.append(f"C2: route {k} departures {d}")
    covered = {p for r in sol for p in r["blds"]}
    out += [f"C3: {b} has no route" for b in data.blds if b not in covered]
    covered = {p for r in sol for p in r["dorms"]}
    out += [f"C4: {h} has no route" for h in data.dorms if h not in covered]
    return out


def is_valid(sol, data):
    return not problems(sol, data)


def _cheapest_insert(sol, p, part, data):
    """Put point p into the route/position that adds the least distance."""
    best = None
    for k, r in enumerate(sol):
        for pos in range(len(r[part]) + 1):
            trial = dict(r)
            trial[part] = r[part][:pos] + [p] + r[part][pos:]
            extra = route_km(trial, data) - route_km(r, data)
            if best is None or extra < best[0]:
                best = (extra, k, pos)
    _, k, pos = best
    sol[k][part].insert(pos, p)


def fix_deps(deps, rng):
    """Snap to the grid, keep 07:30, drop duplicates, at most K_MAX (extra ones dropped at random)."""
    if FIXED_DEPS:                                       # fixed-headway version: always the same departures
        return list(FIXED_DEPS)
    snapped = {min(max(T_FIRST + GRID * round((t - T_FIRST) / GRID), T_FIRST), T_LAST) for t in deps}
    snapped.add(T_FIRST)
    rest = sorted(snapped - {T_FIRST})
    if len(rest) > K_MAX - 1:
        rest = sorted(rng.choice(rest, K_MAX - 1, replace=False).tolist())
    return [T_FIRST] + [int(t) for t in rest]


def repair(sol, data, rng):
    """Return a valid copy of sol, changing as little as possible."""
    sol = copy.deepcopy(sol)
    # C1: number of routes
    while len(sol) > R_MAX:
        sol.pop(int(rng.integers(len(sol))))
    while len(sol) < R_MIN:
        sol.append({"dorms": [str(rng.choice(data.dorms))], "blds": [str(rng.choice(data.blds))], "deps": [T_FIRST]})
    # each route: known points, no repeats, at least one dorm and one building
    for r in sol:
        r["dorms"] = list(dict.fromkeys(p for p in r["dorms"] if p in data.dorms))
        r["blds"] = list(dict.fromkeys(p for p in r["blds"] if p in data.blds))
        if not r["dorms"]:
            r["dorms"] = [str(rng.choice(data.dorms))]
        if not r["blds"]:
            r["blds"] = [str(rng.choice(data.blds))]
        r["deps"] = fix_deps(r["deps"], rng)
    # C3, C4: every point on some route, inserted where it adds the least distance
    for part, pts in (("dorms", data.dorms), ("blds", data.blds)):
        for p in pts:
            if not any(p in r[part] for r in sol):
                _cheapest_insert(sol, p, part, data)
    return sol


def random_solution(data, rng):
    """Random valid solution: random route count, points spread over routes, random departures."""
    R = int(rng.integers(R_MIN, R_MAX + 1))
    sol = [{"dorms": [], "blds": [], "deps": []} for _ in range(R)]
    for part, pts in (("dorms", data.dorms), ("blds", data.blds)):
        pts = list(rng.permutation(pts))
        for i, p in enumerate(pts):                    # every point once, spread round-robin
            sol[i % R][part].append(str(p))
        for r in sol:                                  # some points also on a second route
            for p in pts:
                if p not in r[part] and rng.random() < 0.15:
                    r[part].insert(int(rng.integers(len(r[part]) + 1)), str(p))
    for r in sol:
        k = int(rng.integers(1, K_MAX + 1))
        r["deps"] = [T_FIRST] + sorted(rng.choice(SLOTS[1:], k - 1, replace=False).tolist())
    return repair(sol, data, rng)


def to_text(sol):
    """Readable one-line-per-route description."""
    lines = []
    for k, r in enumerate(sol):
        deps = ", ".join(f"{t // 60:02d}:{t % 60:02d}" for t in r["deps"])
        lines.append(f"route {k + 1}: {' -> '.join(r['dorms'])} | {' -> '.join(r['blds'])}   departs {deps}")
    return "\n".join(lines)
