#!/bin/bash
# usage (on the worker): harness/bin/apiref_chain.sh <name> [instance ...]
# Fresh B1+apiref loop (no --init-from: the reference changes the first creator call) -> score_dedup ->
# check_no_gt. With no instances given, runs all 212 from harness/categories.csv.
source ~/CS329Z/env.sh
cd ~/CS329Z/project
export BLENDER5_THREADS=${BLENDER5_THREADS:-2}
NAME=$1; shift
INSTS=("$@")
[ ${#INSTS[@]} -eq 0 ] && INSTS=($(tail -n +2 harness/categories.csv | cut -d, -f1))
echo "$(date -u +%FT%TZ) start loop $NAME (${#INSTS[@]} instances)"
external/3dcodebench/.venv/bin/python harness/loop/run_loop.py --config harness/loop/configs/B1_apiref.yaml \
    --name "$NAME" --instances "${INSTS[@]}" --workers 6
R=$(ls -d runs/*_"$NAME" | tail -1)
echo "$(date -u +%FT%TZ) scoring $R"
python3 harness/score_dedup.py "$R" > "$R/score_dedup_stdout.log" 2>&1
python3 harness/check_no_gt.py "$R" > "$R/no_gt_check_stdout.log" 2>&1; echo "no-GT exit $?"
echo "$(date -u +%FT%TZ) done $R"
