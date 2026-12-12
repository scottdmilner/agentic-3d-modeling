#!/bin/bash
# usage (on the worker): harness/bin/extra_fscore_chain.sh <run_id> ...   F-score pass of metrics_v2, runs in parallel
source ~/CS329Z/env.sh
cd ~/CS329Z/project
export OMP_NUM_THREADS=1
for R in "$@"; do
  (python3 harness/score_extra.py runs/$R --steps fscore > runs/_launch_logs/extra_fscore_$R.log 2>&1 && echo "$(date -u +%FT%TZ) ok $R" || echo "$(date -u +%FT%TZ) FAILED $R") &
done
wait
echo "$(date -u +%FT%TZ) all done"
