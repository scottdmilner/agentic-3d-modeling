#!/bin/sh
# One-time setup on a fresh macOS (Apple Silicon) checkout. Idempotent: re-running skips finished steps.
#
#   harness/bin/setup.sh            # venvs + upstream 3DCodeBench (patched) + benchmark data (~1.5 GB)
#   harness/bin/setup.sh --no-data  # skip the Hugging Face download (code paths and smoke test only)
#
# Needs: uv (https://docs.astral.sh/uv/), git, and Blender 5.0.0 at ~/Applications/Blender 5.0.0.app
# (or set BLENDER5_BIN to its executable). Installs nothing system-wide: everything goes into this
# directory (three venvs + external/3dcodebench) and uv's own cache.
set -e
cd "$(dirname "$0")/../.."
PROJECT="$(pwd)"
UPSTREAM=https://github.com/gaoypeng/3dcodebench
UPSTREAM_REV=42c7780ed3fcbd466f17f058f62e7996233777f7
BENCH=external/3dcodebench
HF_REPO=YipengGao/3DCodeBench   # formerly YipengGao/3DCode (HF redirects)
DATA=1
[ "$1" = "--no-data" ] && DATA=0

command -v uv >/dev/null || { echo "uv not found: https://docs.astral.sh/uv/getting-started/installation/" >&2; exit 1; }

echo "== 1/4 upstream 3DCodeBench @ 42c7780 + patches/3dcodebench.patch"
if [ ! -d "$BENCH/.git" ]; then
  mkdir -p external
  git clone -q "$UPSTREAM" "$BENCH"
  git -C "$BENCH" checkout -q -b cs329z-patches "$UPSTREAM_REV"
  git -C "$BENCH" apply "$PROJECT/patches/3dcodebench.patch"
else
  echo "   $BENCH exists, leaving it as is"
fi

echo "== 2/4 venvs from lockfiles"
[ -d .blender-venv ] || { uv venv -q -p 3.11.13 .blender-venv && uv pip install -q -p .blender-venv -r harness/blender-requirements.lock.txt; }
[ -d .vision-venv ] || { uv venv -q -p 3.12.13 .vision-venv && uv pip install -q -p .vision-venv -r harness/vision-requirements.lock.txt; }
[ -d "$BENCH/.venv" ] || { uv venv -q -p 3.12.13 "$BENCH/.venv" && uv pip install -q -p "$BENCH/.venv" -r harness/runner-requirements.lock.txt; }

echo "== 3/4 Blender 5.0.0 check"
harness/bin/blender5 -b --factory-startup --python-expr "import bpy, scipy, skimage, shapely; print('blender', bpy.app.version_string, 'deps ok')" 2>&1 | grep -E "deps ok|Error" || true

if [ "$DATA" = 1 ] && [ ! -d "$BENCH/data" ]; then
  echo "== 4/4 benchmark data from Hugging Face ($HF_REPO, ~1.5 GB)"
  DL="$PROJECT/external/_hf_download"
  HF="$BENCH/.venv/bin/hf"
  [ -x "$HF" ] || uv pip install -q -p "$BENCH/.venv" "huggingface_hub[cli]"
  # 212 eval factories + prompts
  "$HF" download "$HF_REPO" --repo-type dataset --include "3DCodeBench/*" --local-dir "$DL"
  mkdir -p "$BENCH/benchmark/categories"
  cp -R "$DL/3DCodeBench/"* "$BENCH/benchmark/categories/"
  # reference geometry + 4 renders per category (seed 000 = the eval instance)
  "$HF" download "$HF_REPO" --repo-type dataset --local-dir "$DL" \
    --include "3DCodeData/*_000/*_000_geo.glb" --include "3DCodeData/*_000/renders/Image_0[0-3]5.webp"
  "$BENCH/.venv/bin/python" harness/setup_3dcodebench_refs.py --download "$DL/3DCodeData" --bench "$BENCH" --move
  echo "   done; you can delete $DL"
else
  echo "== 4/4 benchmark data: skipped"
fi

echo
echo "Next: cp .env.example .env (add keys), then: python3 harness/smoke_test.py runs/smoke"
