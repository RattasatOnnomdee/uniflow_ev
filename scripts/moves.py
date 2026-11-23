"""Small changes to a solution ("moves"), shared by every algorithm.

Each move returns a NEW solution (the input is not changed) that has been repaired, so it is always valid.

  swap_order      swap two dorm stops or two buildings inside one route       (route order)
  move_point      take a point out of one route and put it into another route
  add_point       add a point to one more route (a point may be on several routes)
  drop_point      remove a point from a route if another route still covers it
The timetable and the number of routes are fixed, so there are no moves for them.
"""
import copy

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


MOVES = [swap_order, move_point, add_point, drop_point]
WEIGHTS = [3, 2, 1, 1]                         # how often each move is used


def random_move(sol, data, rng):
    p = [w / sum(WEIGHTS) for w in WEIGHTS]
    move = MOVES[int(rng.choice(len(MOVES), p=p))]
    return move(sol, data, rng)
