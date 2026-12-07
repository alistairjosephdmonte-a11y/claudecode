#!/bin/bash
# Steps 3-4 of the guide: room stills, then the walkthrough, then the videos. Resumable.
set -euo pipefail
cd "$(dirname "$0")/.."
Q=${1:-draft}
R() { xvfb-run -a blender -b output/house.blend -P scripts/render.py -- "$@" 2>&1 | grep -E "RENDER_OK|Error|Traceback" ; }
for f in G F; do R stills $f $Q output/stills; done
for f in G F; do R final $f $Q output/final_$f; done
bash scripts/make_video.sh
echo PIPELINE_DONE
