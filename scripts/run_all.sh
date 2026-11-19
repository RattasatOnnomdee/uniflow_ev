#!/usr/bin/env bash
# Uniflow EV: run the whole pipeline in order (folders 1_ ... 8_ = steps).
# Run from anywhere:  bash scripts/run_all.sh            (all steps, ~12-15 h on 10 cores)
#                     bash scripts/run_all.sh 6           (start from step 6)
# Step 5 (tuning) is skipped: the chosen values are already the defaults in the code.
set -euo pipefail
cd "$(dirname "$0")/.."
FROM=${1:-1}
W=${WORKERS:-10}
PY="python3 -W ignore"
step() { [ "$1" -ge "$FROM" ]; }

if step 1; then echo "== 1 data";        $PY scripts/1_data/clean_sessions.py; $PY scripts/1_data/assign_dorms.py
                                          $PY scripts/1_data/build_demand.py;   $PY scripts/1_data/build_route_pool.py; fi
# 2_core and 3_algorithms are libraries (imported by the steps below), nothing to run
if step 4; then echo "== 4 baseline";    $PY scripts/4_baseline/run_baseline.py; fi
if step 6; then echo "== 6 experiment";  $PY scripts/6_experiment/run_experiment.py --workers "$W"   # ~2-3 h
                                          $PY scripts/6_experiment/compare_algos.py GA; fi
if step 7; then echo "== 7 robustness";  $PY scripts/7_robustness/sensitivity.py --fixed                                  # ~10 min
                                          $PY scripts/7_robustness/sensitivity.py --reopt --workers "$W"                   # GA ~80 min
                                          $PY scripts/7_robustness/sensitivity.py --reopt --workers "$W" --algos ACO,PSO,SA  # ~4.5 h
                                          $PY scripts/7_robustness/sensitivity.py --summary; fi
if step 8; then echo "== 8 web data";    $PY scripts/8_web/export_web.py; fi
echo "done. web: cd scripts/8_web && npm run dev"
