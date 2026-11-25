"""The algorithms compared in this project, all on the same solution format and the same simulator.

Every algorithm gets the same budget = number of different solutions it may evaluate,
and returns the best solution it found and its history (best Z after each evaluation).

  SA   simulated annealing: one move at a time, sometimes accept a worse solution
  GA   genetic algorithm: population, tournament selection, route crossover, mutation by moves
  PSO  particle swarm: each particle copies routes from its own best and from the swarm best
  ACO  ant colony: ants build routes point by point using pheromone on edges
"""
import copy
import math

import numpy as np

from model import DEPS, R_MIN
from moves import random_move
from simulate import evaluate
from solution import random_solution, repair


class Budget:
    """Counts evaluations, remembers the best solution and the history of the best Z."""

    def __init__(self, data, n):
        self.data, self.n = data, n
        self.cache, self.history, self.archive = {}, [], []
        self.best, self.best_z = None, math.inf

    def left(self):
        return len(self.history) < self.n

    def z(self, sol):
        key = repr(sol)
        if key not in self.cache:                     # same solution again: free, not counted
            if not self.left():
                return math.inf
            ev = evaluate(sol, self.data)
            z = ev["Z"]
            self.cache[key] = z
            self.archive.append(dict(eval=len(self.history) + 1, Z=z, late_rate=ev["late_rate"],
                                     early_rate=ev["early_rate"], early_min_per_trip=ev["early_min_per_trip"],
                                     km=ev["D"], B=ev["B"]))
            if z < self.best_z:
                self.best, self.best_z = copy.deepcopy(sol), z
            self.history.append(self.best_z)
        return self.cache[key]

    def result(self, name):
        return {"algo": name, "best": self.best, "Z": self.best_z, "history": self.history,
                "archive": self.archive}


# ---------------------------------------------------------------- SA

SA_T0 = 0.0144         # fallback only: a solution worse by 0.01 is accepted with probability 0.5 (lambda = 0.7)
SA_T_END_RATIO = 1 / 100
SA_CALIBRATE = 20      # moves tried from the start solution to set T0 (they count in the budget)


def sa_start_temperature(cur, cur_z, B, data, rng):
    """T0 from data, so SA behaves the same whatever the scale of Z (e.g. other lambda weights):
    the median worsening among SA_CALIBRATE random moves is accepted with probability 0.5 at the start
    (the rule behind the old fixed value). Returns T0 and the best solution seen."""
    worse = []
    for _ in range(SA_CALIBRATE):
        if not B.left():
            break
        new = random_move(cur, data, rng)
        z = B.z(new)
        if math.isfinite(z) and z > cur_z:
            worse.append(z - cur_z)
        if z < cur_z:
            cur, cur_z = new, z
    t0 = float(np.median(worse)) / math.log(2) if worse else SA_T0
    return t0, cur, cur_z


def simulated_annealing(data, budget, seed):
    rng, B = np.random.default_rng(seed), Budget(data, budget)
    cur = random_solution(data, rng)
    cur_z = B.z(cur)
    t0, cur, cur_z = sa_start_temperature(cur, cur_z, B, data, rng)
    steps = 0
    while B.left():
        T = t0 * SA_T_END_RATIO ** (len(B.history) / budget)             # geometric cooling t0 -> t0 / 100
        new = random_move(cur, data, rng)
        new_z = B.z(new)
        if new_z <= cur_z or rng.random() < math.exp(-(new_z - cur_z) / T):
            cur, cur_z = new, new_z
        steps += 1
        if steps > 20 * budget:                       # safety: stuck on cached solutions
            break
    return B.result("SA")


# ---------------------------------------------------------------- shared setup
# Fair comparison (advisor 2026-11-24): every population algorithm uses the SAME population size, and every
# algorithm (SA included) gets the SAME budget of unique evaluated solutions. SA works on one solution at a time.
POP = 30

# ---------------------------------------------------------------- GA

GA_POP, GA_TOUR, GA_ELITE, GA_PCROSS, GA_PMUT = POP, 3, 2, 0.9, 0.7


def crossover(a, b, data, rng):
    """Child = 5 whole routes picked at random from both parents' 10 routes, then repaired."""
    pool = [copy.deepcopy(r) for r in a + b]
    pick = rng.choice(len(pool), R_MIN, replace=False)
    return repair([pool[i] for i in pick], data, rng)


def genetic_algorithm(data, budget, seed):
    rng, B = np.random.default_rng(seed), Budget(data, budget)
    pop = [random_solution(data, rng) for _ in range(GA_POP)]
    fit = [B.z(s) for s in pop]

    def tournament():
        i = rng.choice(len(pop), GA_TOUR, replace=False)
        return pop[min(i, key=lambda j: fit[j])]

    stall = 0
    while B.left() and stall < 50:
        order = np.argsort(fit)
        children = [pop[i] for i in order[:GA_ELITE]]                 # elitism
        before = len(B.history)
        while len(children) < GA_POP and B.left():
            child = crossover(tournament(), tournament(), data, rng) if rng.random() < GA_PCROSS \
                else copy.deepcopy(tournament())
            if rng.random() < GA_PMUT:
                child = random_move(child, data, rng)
            children.append(child)
        pop = children
        fit = [B.z(s) for s in pop]
        stall = stall + 1 if len(B.history) == before else 0
    return B.result("GA")


# ---------------------------------------------------------------- PSO

PSO_SWARM, PSO_W, PSO_C1, PSO_C2 = POP, 0.6, 0.4, 0.4          # swarm was 20 before 2026-11-25


def particle_swarm(data, budget, seed):
    """Discrete PSO. A particle's "velocity" is a list of changes applied to its position:
       with probability C1 copy one route from its personal best (pbest),
       with probability C2 copy one route from the swarm best (gbest),
       with probability W make one random move (inertia / exploration)."""
    rng, B = np.random.default_rng(seed), Budget(data, budget)
    x = [random_solution(data, rng) for _ in range(PSO_SWARM)]
    fx = [B.z(s) for s in x]
    pbest, pz = [copy.deepcopy(s) for s in x], list(fx)
    g = int(np.argmin(pz))

    def copy_route(sol, guide):
        s = copy.deepcopy(sol)
        s[int(rng.integers(len(s)))] = copy.deepcopy(guide[int(rng.integers(len(guide)))])
        return repair(s, data, rng)

    stall = 0
    while B.left() and stall < 50:
        before = len(B.history)
        for i in range(PSO_SWARM):
            new = x[i]
            changed = False
            if rng.random() < PSO_C1:
                new, changed = copy_route(new, pbest[i]), True
            if rng.random() < PSO_C2:
                new, changed = copy_route(new, pbest[g]), True
            if rng.random() < PSO_W or not changed:
                new = random_move(new, data, rng)
            x[i], fx[i] = new, B.z(new)
            if fx[i] < pz[i]:
                pbest[i], pz[i] = copy.deepcopy(new), fx[i]
                if pz[i] < pz[g]:
                    g = i
            if not B.left():
                break
        stall = stall + 1 if len(B.history) == before else 0
    return B.result("PSO")


# ---------------------------------------------------------------- ACO

ACO_ANTS, ACO_ALPHA, ACO_BETA, ACO_RHO = POP, 1.0, 2.0, 0.1      # ants were 20 before 2026-11-25


def ant_colony(data, budget, seed):
    """Each ant builds a whole solution of 5 routes: each route starts at a dorm stop, then chooses the next
       point with probability ~ pheromone(i->j)^alpha * (1/distance)^beta; dorm stops first, then buildings,
       then END. Departures are fixed (DEPS). Missing points are added by repair. After each round the pheromone evaporates (rho)
       and the round's best ant and the overall best ant add pheromone on what they used."""
    rng, B = np.random.default_rng(seed), Budget(data, budget)
    n = len(data.ids)
    END = n                                           # extra node: "finish the route"
    dorm_i = [data.idx[p] for p in data.dorms]
    bld_i = [data.idx[p] for p in data.blds]
    eta = np.ones((n + 1, n + 1))
    eta[:n, :n] = 1 / (data.dist + 0.05)              # closer = more attractive
    eta[:, END] = 1 / data.dist[(data.dist > 0) & np.isfinite(data.dist)].mean()
    tau = np.ones((n + 1, n + 1))                     # pheromone on edges (row n = start of a route)

    def pick(cands, frm):
        w = tau[frm, cands] ** ACO_ALPHA * eta[frm, cands] ** ACO_BETA
        if not w.sum() > 0:                           # every candidate unreachable by road: pick any, repair/Z rejects
            w = np.ones(len(cands))
        return cands[int(rng.choice(len(cands), p=w / w.sum()))]

    def build():
        sol = []
        for _ in range(R_MIN):
            cur, seq = n, []                          # row n = "route start"
            cur = pick(np.array(dorm_i), n); seq.append(cur)
            while True:                               # more dorm stops, or move on to buildings
                cands = [h for h in dorm_i if h not in seq] + bld_i
                cur = pick(np.array(cands), cur); seq.append(cur)
                if cur in bld_i:
                    break
            while True:                               # more buildings, or END
                cands = [b for b in bld_i if b not in seq] + [END]
                cur = pick(np.array(cands), cur)
                if cur == END:
                    break
                seq.append(cur)
            sol.append({"dorms": [data.ids[i] for i in seq if i in dorm_i],
                        "blds": [data.ids[i] for i in seq if i in bld_i], "deps": list(DEPS)})
        return repair(sol, data, rng)

    def deposit(sol, amount):
        for r in sol:
            seq = [n] + [data.idx[p] for p in r["dorms"] + r["blds"]] + [END]
            for a, b in zip(seq, seq[1:]):
                tau[a, b] += amount

    stall = 0
    while B.left() and stall < 50:
        before = len(B.history)
        ants = [build() for _ in range(ACO_ANTS)]
        zs = [B.z(s) for s in ants]
        best = ants[int(np.argmin(zs))]
        tau *= 1 - ACO_RHO
        deposit(best, 1.0)
        if B.best is not None:
            deposit(B.best, 1.0)
        stall = stall + 1 if len(B.history) == before else 0
    return B.result("ACO")


ALGORITHMS = {"SA": simulated_annealing, "GA": genetic_algorithm, "PSO": particle_swarm, "ACO": ant_colony}
