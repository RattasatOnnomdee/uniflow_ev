"""Random Search: the baseline every algorithm must beat (problem.RouteProblem).

Draws completely random solutions (problem.random) until the evaluation budget is used and keeps the
best. It has the same budget as GA / SA / PSO / ACO, so if an algorithm is not clearly better than
this, its search adds nothing over luck.
"""
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(p) for p in sorted(Path(__file__).resolve().parents[1].glob("[0-9]_*")) if str(p) not in sys.path]   # step folders import each other

from search_common import BUDGET, Counter


def run(problem, seed=0, budget=BUDGET):
    rng = np.random.default_rng(seed)
    c = Counter(problem, budget)
    tries = 0
    while not c.done and tries < 20 * budget:      # repeats are free (cache), so cap the tries
        tries += 1
        c.f(problem.random(rng))
    return c.result("RS")
