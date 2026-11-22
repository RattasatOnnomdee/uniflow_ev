#!/usr/bin/env bash
# Run the whole pipeline in order. Usage: bash scripts/run_all.sh [first step, default 1]
set -euo pipefail
cd "$(dirname "$0")/.."
from=${1:-1}
step() { [ "$1" -ge "$from" ] && { echo "== step $1: $2"; shift 2; "$@"; } || true; }
step 1 "clean timetables"      python3 scripts/1_data/clean_sessions.py
step 2 "students and dorms"    python3 scripts/1_data/assign_dorms.py
step 3 "simplified map"        python3 scripts/1_data/build_map.py
step 4 "first-class trips"     python3 scripts/1_data/build_demand.py
step 5 "experiment (~4 h)"      python3 scripts/4_experiment/run_experiment.py --headways 10,5,3 --seeds 10 --workers 10
step 6 "replications"          python3 scripts/4_experiment/replicate.py --reps 30 --workers 10
step 7 "tables and figures"    python3 scripts/4_experiment/report.py
step 8 "notebook"              jupyter nbconvert --to notebook --execute --inplace notebooks/uniflow_ev.ipynb
