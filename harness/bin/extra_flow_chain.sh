#!/bin/bash
# usage (on the worker): harness/bin/extra_flow_chain.sh <run_id> [<run_id> ...]
# Blender pass of the metrics_v2 suite (harness/mesh_flow.py) against light copies in runs/_extra_work/
# (scripts + render logs + per_instance.csv only). Fixtures first, then the ground truth (once), then each run.
source ~/CS329Z/env.sh
cd ~/CS329Z/project
export BLENDER5_THREADS=${BLENDER5_THREADS:-1}
echo "$(date -u +%FT%TZ) fixtures"
harness/bin/blender5 --background --factory-startup --python harness/tests/flow_fixtures.py 2>&1 | grep -E "^(FAIL|[0-9]+/)" || exit 1
GT=$(ls -d runs/*_flow_gt 2>/dev/null | tail -1)
if [ -z "$GT" ]; then
  GT=runs/$(date -u +%Y%m%dT%H%M%SZ)_flow_gt
  echo "$(date -u +%FT%TZ) ground truth -> $GT"
  mkdir -p $GT && echo "mesh_flow.py --ground-truth (metrics_v2 suite); made by harness/bin/extra_flow_chain.sh" > $GT/README.txt
  python3 harness/mesh_flow.py --ground-truth --out $GT --workers 6 > $GT/mesh_flow_stdout.log 2>&1
  tail -1 $GT/mesh_flow_stdout.log
fi
for R in "$@"; do
  echo "$(date -u +%FT%TZ) flow $R"
  python3 harness/score_extra.py runs/_extra_work/$R --steps flow --workers 6 || echo "FAILED $R"
done
echo "$(date -u +%FT%TZ) all done"
