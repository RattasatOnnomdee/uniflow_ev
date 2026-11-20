"""Fitness of one schedule on one day (proposal 4) — lower is better.

Lexicographic order, written as one number so every algorithm (also SA, which needs a difference)
can use it:

    F = W_LATE*L + W_BUS*B + W_KM*K + W_WAIT*E + W_OVER*max(0, B - FLEET_MAX) + W_BAD*X

  L  late student-days (binary per student: late or not late)        most important
  B  buses needed (shared across routes, fleet.py)
  K  vehicle-km of the day, passenger trips + empty (deadhead) driving
  E  mean waiting time at the stop (minutes)                           least important
  X  trips no bus can reach from the depot after 07:00 (should be 0)

The weights keep the order strict for the sizes in this project:
  B <= 30 buses      -> W_BUS*B  <= 3e7   < W_LATE  (1 late student always costs more than any fleet)
  K <  10,000 km     -> W_KM*K   <  1e6   = W_BUS   (1 bus always costs more than any distance)
  E <  100 minutes   -> W_WAIT*E <  100   = W_KM    (1 km always costs more than the waiting time)
So: first no one late, then fewest buses, then shortest driving, then shortest waiting.

compare() gives the same order as a tuple, to check a result by hand.
"""
FLEET_MAX = 30
W_LATE = 1e9
W_BUS = 1e6
W_KM = 100.0
W_WAIT = 1.0
W_OVER = 1e10      # each bus above the 30 available
W_BAD = 1e12       # each trip that breaks the 07:00 depot rule


# Robust variant (encoding.FITNESS = "robust", results/experiment_robust): also counts arriving too early.
#   + W_EARLY * (student-minutes in the building more than EARLY_FREE minutes before class)
# Order: late > buses > (early, km) > wait. Early per day < 2e5 student-minutes -> < 4e5 < W_BUS, so it
# never buys a bus; 1 km of driving = 50 student-minutes of early arrival (a trade-off, not a strict order).
EARLY_FREE = 15
W_EARLY = 2.0


def fitness(late, buses, km, wait_min, too_early=0):
    return (W_LATE * late + W_BUS * buses + W_KM * km + W_WAIT * wait_min
            + W_OVER * max(0, buses - FLEET_MAX) + W_BAD * too_early)


def compare(r):
    """The same order as a tuple: (rule broken, buses over 30, late, buses, km, wait)."""
    return (r["too_early"], max(0, r["buses"] - FLEET_MAX), r["late"], r["buses"],
            round(r["km"], 3), round(r["wait_min"], 3))


def fitness_robust(late, buses, km, wait_min, too_early, early_excess):
    return fitness(late, buses, km, wait_min, too_early) + W_EARLY * early_excess
