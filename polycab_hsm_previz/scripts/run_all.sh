#!/usr/bin/env bash
# V25 render chain (4-core CPU): F03 controlled insert passes -> Cycles QA stills -> sheets -> Workbench plate.
set -euo pipefail
cd "$(dirname "$0")/.."
B=${BLENDER:-blender}
S=scenes/POL_HSM_V25_METRIC_CAMERA_PREVIZ.blend
T=${TMP_DIR:-renders_tmp}
SP=${SAMPLES:-64}
D=deliverables
"$B" -b "$S" --python scripts/render_previz.py -- pass off 151,152,153,154,155,156 $T/f03_pass $SP 2>&1 | grep -E "^PASS|Error"
"$B" -b "$S" --python scripts/render_previz.py -- pass on 155,156 $T/f03_pass $SP 2>&1 | grep -E "^PASS|Error"
python3 scripts/compose_f03.py $T/f03_pass $T/f03_seq
ffmpeg -y -loglevel error -framerate 24 -start_number 0 -i "$T/f03_seq/frame_%02d.png" -frames:v 36 \
  -c:v libx264 -preset slow -crf 10 -pix_fmt yuv420p -movflags +faststart $D/POL_HSM_V25_F03_CONTROLLED_INSERT_f144-179_1080x1920.mp4
echo "F03_INSERT_DONE"
"$B" -b "$S" --python scripts/render_previz.py -- cy 0,143,155,156,157,179,200,245,282,328,375,440,500,535 \
  $D/qa_cycles $SP 2>&1 | grep -E "^CY|Error"
python3 scripts/qa_sheets.py $D/qa_cycles
echo "QA_STILLS_DONE"
WB=$T/workbench
xvfb-run -a -s "-screen 0 1280x1024x24" "$B" -b "$S" --python scripts/render_previz.py -- wb 0 563 "$WB" 2>&1 \
  | grep -E "^WB|Error" | awk 'NR%48==0 || /Error/'
ffmpeg -y -loglevel error -framerate 24 -start_number 0 -i "$WB/frame_%04d.png" \
  -vf "tpad=stop=132:stop_mode=add:color=black,format=yuv420p" -r 24 -c:v libx264 -preset slow -crf 18 \
  -movflags +faststart $D/POL_HSM_V25_CASTLESS_WORKBENCH_PLATE_1080x1920_24fps.mp4
echo "ALL_DONE"
