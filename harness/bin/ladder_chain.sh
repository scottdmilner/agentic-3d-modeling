#!/bin/bash
# usage (on the worker): OPENROUTER_API_KEY=... harness/bin/ladder_chain.sh <config> <name> <instances-file> [init-from-run]
# Topology ladder run (OpenRouter route): loop -> score_dedup -> check_no_gt -> metrics_v2 (score_extra).
source ~/CS329Z/env.sh
cd ~/CS329Z/project
export BLENDER5_THREADS=1 OMP_NUM_THREADS=1
CFG=$1; NAME=$2; LIST=$3; SRC=$4
INSTS=($(grep -v '^#' "$LIST"))
echo "$(date -u +%FT%TZ) start loop $NAME (${#INSTS[@]} instances, $CFG${SRC:+, init-from $SRC})"
external/3dcodebench/.venv/bin/python -u harness/loop/run_loop.py --config "$CFG" --name "$NAME" --instances "${INSTS[@]}" --workers 4 ${SRC:+--init-from $SRC}
unset OPENROUTER_API_KEY
R=$(ls -d runs/*_"$NAME" | tail -1)
echo "$(date -u +%FT%TZ) scoring $R"
python3 harness/score_dedup.py "$R" ${SRC:+--from $SRC} > "$R/score_dedup_stdout.log" 2>&1
python3 harness/check_no_gt.py "$R" > "$R/no_gt_check_stdout.log" 2>&1; echo "no-GT exit $?"
python3 harness/score_extra.py "$R" --workers 4 > "$R/score_extra_stdout.log" 2>&1; echo "score_extra exit $?"
echo "$(date -u +%FT%TZ) done $R"
