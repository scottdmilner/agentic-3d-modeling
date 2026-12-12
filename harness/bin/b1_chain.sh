#!/bin/bash
# usage (on the worker): harness/bin/b1_chain.sh <config.yaml> <name> [instance ...]
# Fresh B1-protocol loop (no --init-from) -> score_dedup -> check_no_gt -> metrics_v2 (score_extra flow+fscore+merge).
# With no instances given, runs all 212 from harness/categories.csv. (apiref_chain.sh is the older, apiref-only version.)
source ~/CS329Z/env.sh
cd ~/CS329Z/project
export BLENDER5_THREADS=${BLENDER5_THREADS:-2} OMP_NUM_THREADS=1
CFG=$1; NAME=$2; shift 2
INSTS=("$@")
[ ${#INSTS[@]} -eq 0 ] && INSTS=($(tail -n +2 harness/categories.csv | cut -d, -f1))
echo "$(date -u +%FT%TZ) start loop $NAME (${#INSTS[@]} instances, $CFG)"
external/3dcodebench/.venv/bin/python harness/loop/run_loop.py --config "$CFG" --name "$NAME" --instances "${INSTS[@]}" --workers 6
R=$(ls -d runs/*_"$NAME" | tail -1)
echo "$(date -u +%FT%TZ) scoring $R"
python3 harness/score_dedup.py "$R" > "$R/score_dedup_stdout.log" 2>&1
python3 harness/check_no_gt.py "$R" > "$R/no_gt_check_stdout.log" 2>&1; echo "no-GT exit $?"
python3 harness/score_extra.py "$R" --workers 6 > "$R/score_extra_stdout.log" 2>&1; echo "score_extra exit $?"
echo "$(date -u +%FT%TZ) done $R"
