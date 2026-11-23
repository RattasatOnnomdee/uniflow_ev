"""Small changes to a solution ("moves"), shared by every algorithm.

Each move returns a NEW solution (the input is not changed) that has been repaired, so it is always valid.

  swap_order      swap two dorm stops or two buildings inside one route       (route order)
  move_point      take a point out of one route and put it into another route
  add_point       add a point to one more route (a point may be on several routes)
  drop_point      remove a point from a route if another route still covers it
  shift_dep       move one departure 10 or 20 minutes earlier or later         (timetable)
  add_dep         add one departure on the 10-minute grid
  drop_dep        remove one departure (not 07:30)
  add_route       add a new route (if fewer than 5)
  drop_route      remove a route (if more than 3)
"""
import copy

from model import FIXED_DEPS, GRID, K_MAX, R_MAX, R_MIN, SLOTS, T_FIRST, T_LAST
from solution import repair

PARTS = ("dorms", "blds")


def _pick_route(sol, rng, min_len=1, part=None):
    ok = [k for k, r in enumerate(sol) if part is None or len(r[part]) >= min_len]
    return int(rng.choice(ok)) if ok else None


def swap_order(sol, data, rng):
    s = copy.deepcopy(sol)
    part = PARTS[int(rng.integers(2))]
    k = _pick_route(s, rng, 2, part)
    if k is None:
        return repair(s, data, rng)
    i, j = rng.choice(len(s[k][part]), 2, replace=False)
    s[k][part][i], s[k][part][j] = s[k][part][j], s[k][part][i]
    return repair(s, data, rng)


def move_point(sol, data, rng):
    s = copy.deepcopy(sol)
    part = PARTS[int(rng.integers(2))]
    a = _pick_route(s, rng, 1, part)
    b = int(rng.integers(len(s)))
    if a is None or a == b:
        return repair(s, data, rng)
    p = s[a][part].pop(int(rng.integers(len(s[a][part]))))
    if p not in s[b][part]:
        s[b][part].insert(int(rng.integers(len(s[b][part]) + 1)), p)
    return repair(s, data, rng)          # repair puts p back somewhere if a route became empty / p uncovered


def add_point(sol, data, rng):
    s = copy.deepcopy(sol)
    part = PARTS[int(rng.integers(2))]
    k = int(rng.integers(len(s)))
    pool = [p for p in (data.dorms if part == "dorms" else data.blds) if p not in s[k][part]]
    if pool:
        s[k][part].insert(int(rng.integers(len(s[k][part]) + 1)), str(rng.choice(pool)))
    return repair(s, data, rng)


def drop_point(sol, data, rng):
    s = copy.deepcopy(sol)
    part = PARTS[int(rng.integers(2))]
    k = _pick_route(s, rng, 2, part)
    if k is not None:
        s[k][part].pop(int(rng.integers(len(s[k][part]))))
    return repair(s, data, rng)          # repair adds it back if no other route has it


def shift_dep(sol, data, rng):
    s = copy.deepcopy(sol)
    k = _pick_route(s, rng, 2, "deps")
    if k is not None:
        i = int(rng.integers(1, len(s[k]["deps"])))
        s[k]["deps"][i] = min(max(s[k]["deps"][i] + int(rng.choice([-2, -1, 1, 2])) * GRID, T_FIRST + GRID), T_LAST)
        s[k]["deps"] = sorted(s[k]["deps"])
    return repair(s, data, rng)


def add_dep(sol, data, rng):
    s = copy.deepcopy(sol)
    k = int(rng.integers(len(s)))
    free = [t for t in SLOTS if t not in s[k]["deps"]]
    if free and len(s[k]["deps"]) < K_MAX:
        s[k]["deps"] = sorted(s[k]["deps"] + [int(rng.choice(free))])
    return repair(s, data, rng)


def drop_dep(sol, data, rng):
    s = copy.deepcopy(sol)
    k = _pick_route(s, rng, 2, "deps")
    if k is not None:
        s[k]["deps"].pop(int(rng.integers(1, len(s[k]["deps"]))))
    return repair(s, data, rng)


def add_route(sol, data, rng):
    s = copy.deepcopy(sol)
    if len(s) < R_MAX:
        s.append({"dorms": [str(rng.choice(data.dorms))], "blds": [str(rng.choice(data.blds))],
                  "deps": [T_FIRST] + sorted(rng.choice(SLOTS[1:], 2, replace=False).tolist())})
    return repair(s, data, rng)


def drop_route(sol, data, rng):
    s = copy.deepcopy(sol)
    if len(s) > R_MIN:
        s.pop(int(rng.integers(len(s))))
    return repair(s, data, rng)          # points only on the removed route are re-inserted elsewhere


MOVES = [swap_order, move_point, add_point, drop_point, shift_dep, add_dep, drop_dep, add_route, drop_route]
WEIGHTS = [3, 2, 1, 1, 3, 1, 1, 0.5, 0.5]     # how often each move is used
if FIXED_DEPS:                                 # fixed-headway version: departures are not searched
    WEIGHTS = [w if m not in (shift_dep, add_dep, drop_dep) else 0 for m, w in zip(MOVES, WEIGHTS)]


def random_move(sol, data, rng):
    p = [w / sum(WEIGHTS) for w in WEIGHTS]
    move = MOVES[int(rng.choice(len(MOVES), p=p))]
    return move(sol, data, rng)
