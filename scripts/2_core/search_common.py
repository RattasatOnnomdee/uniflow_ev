"""Shared by GA / SA / PSO / ACO: an evaluation budget, a cache, and the search history.

Every algorithm gets exactly BUDGET fitness evaluations per day (equal budget = fair comparison);
re-evaluating a schedule already seen is free (cache) and does not use the budget.
"""
import time

import numpy as np

BUDGET = 4000


class Counter:
    def __init__(self, problem, budget=BUDGET):
        self.problem, self.budget = problem, budget
        self.used, self.cache = 0, {}
        self.best_x, self.best_f = None, float("inf")
        self.history = []            # (evaluations used, best fitness so far)
        self.t0 = time.time()

    @property
    def done(self):
        return self.used >= self.budget

    def f(self, x):
        x = self.problem.clip(x)
        key = x.tobytes()
        if key not in self.cache:
            if self.done:
                return float("inf")
            self.cache[key] = self.problem.fitness(x)
            self.used += 1
            if self.cache[key] < self.best_f:
                self.best_f, self.best_x = self.cache[key], x.copy()
            self.history.append((self.used, self.best_f))
        return self.cache[key]

    def result(self, name):
        return {"algorithm": name, "best_x": self.best_x, "best_f": self.best_f, "evaluations": self.used,
                "seconds": round(time.time() - self.t0, 1), "history": np.array(self.history)}
