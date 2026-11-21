"""Fitness (cost) of a schedule — lower is better. Team decision 2026-11-20:

    C = 31*L + B        subject to  B <= 30 (the buses the university has)

  L  late student-days (binary per student and day: late or not late)
  B  buses needed (busiest day; buses shared across lines, fleet.py)

Why 31: B is at most 30, so one more late student (31) always costs more than every bus together.
So the order is strict: first no one late, then fewest buses. Every algorithm minimises C directly
(GA uses tournament selection, so it needs no 1/(1+C) transform).

The constraint is enforced, not just written down: a schedule that needs more than 30 buses, or has
a trip no bus can reach from the depot after 07:00 (X), gets PENALTY per bus over / per such trip,
which is more than any schedule that keeps the rules can cost (31 x every student-day x 3 seeds).

km and waiting time are measured and reported, but are not part of the goal.
The weights of the earlier version (1e9 L + 1e6 B + 100 km + wait) gave the same order of L and B.
"""
FLEET_MAX = 30
W_LATE = 31.0       # > FLEET_MAX: one late student outweighs all buses
W_BUS = 1.0
PENALTY = 1e6       # per bus above FLEET_MAX and per trip that breaks the 07:00 depot rule


# Robust variant (encoding.FITNESS = "robust", results/experiment_robust): also counts arriving too early.
#   + W_EARLY * (student-minutes in the building more than EARLY_FREE minutes before class)
# Order: late > buses > (early, km) > wait. Early per day < 2e5 student-minutes -> < 4e5 < W_BUS, so it
# never buys a bus; 1 km of driving = 50 student-minutes of early arrival (a trade-off, not a strict order).
EARLY_FREE = 15
W_EARLY = 2.0


def fitness(late, buses, km=0.0, wait_min=0.0, too_early=0):
    """C = 31 L + B (+ PENALTY for breaking B <= 30 or the depot rule). km and wait_min are accepted so
    callers need not change, but they are not part of the goal."""
    return W_LATE * late + W_BUS * buses + PENALTY * (max(0, buses - FLEET_MAX) + too_early)


def compare(r):
    """The same order as a tuple: (rules broken, late, buses)."""
    return (r["too_early"] + max(0, r["buses"] - FLEET_MAX), r["late"], r["buses"])


def fitness_robust(late, buses, km, wait_min, too_early, early_excess):
    """Not used any more (the robust experiment was dropped); kept so old scripts still import."""
    return fitness(late, buses, km, wait_min, too_early) + W_EARLY * early_excess
