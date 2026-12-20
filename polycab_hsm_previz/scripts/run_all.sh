#!/usr/bin/env bash
# Full previz render chain: Workbench plate -> MP4 (with F12 placeholder), then Cycles QA / shot-proof stills.
set -euo pipefail
cd "$(dirname "$0")/.."
B=${BLENDER:-blender}
S=scenes/POL_HSM_V23_METRIC_CAMERA_PREVIZ.blend
WB=${WB_DIR:-renders_tmp/workbench}
"$B" -b "$S" --python scripts/render_previz.py -- wb 0 563 "$WB" 2>&1 | grep -E "^WB|Error" | awk 'NR%24==0 || /Error/'
ffmpeg -y -loglevel error -framerate 24 -start_number 0 -i "$WB/frame_%04d.png" \
  -vf "tpad=stop=132:stop_mode=add:color=black,format=yuv420p" -r 24 -c:v libx264 -preset slow -crf 18 \
  -movflags +faststart deliverables/POL_HSM_V23_CASTLESS_WORKBENCH_PLATE_1080x1920_24fps.mp4
echo "WB_MP4_DONE"
"$B" -b "$S" --python scripts/render_previz.py -- cy 0,143,155,156,157,179,200,245,282,328,375,440,500,535 \
  deliverables/qa_cycles ${SAMPLES:-64} 2>&1 | grep -E "^CY|Error"
echo "ALL_DONE"
