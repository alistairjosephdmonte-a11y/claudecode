#!/bin/bash
# Assemble walkthrough.mp4 (Cycles), rough.mp4 (Workbench) and compare.mp4 (side by side) from rendered frames.
set -euo pipefail
cd "$(dirname "$0")/../output"
FONT=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf
enc="-c:v libx264 -pix_fmt yuv420p -crf 18 -preset slow -movflags +faststart"

for f in G F; do
  ffmpeg -loglevel error -y -framerate 24 -pattern_type glob -i "rough_$f/*.png" $enc "rough_$f.mp4"
  # Draft finals render every other frame: play them at 12 fps and motion-interpolate to 24.
  n=$(ls final_$f/*.png | wc -l); total=$(ls rough_$f/*.png | wc -l)
  if [ "$n" -lt "$total" ]; then
    ffmpeg -loglevel error -y -framerate 12 -pattern_type glob -i "final_$f/*.png" \
      -vf "minterpolate=fps=24:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1" $enc "final_$f.mp4"
  else
    ffmpeg -loglevel error -y -framerate 24 -pattern_type glob -i "final_$f/*.png" $enc "final_$f.mp4"
  fi
done

join() { # $1 out, $2 ground clip, $3 first-floor clip: fade through black between floors
  d=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$2")
  ffmpeg -loglevel error -y -i "$2" -i "$3" -filter_complex \
    "[0:v]fade=t=out:st=$(echo "$d-0.5" | bc):d=0.5[a];[1:v]fade=t=in:st=0:d=0.5[b];[a][b]concat=n=2:v=1[v]" \
    -map "[v]" $enc "$1"
}
join walkthrough.mp4 final_G.mp4 final_F.mp4
join rough.mp4 rough_G.mp4 rough_F.mp4

ffmpeg -loglevel error -y -i rough.mp4 -i walkthrough.mp4 -filter_complex \
  "[0:v]scale=960:540,drawtext=fontfile=$FONT:text='Blender camera move (rough)':x=20:y=20:fontsize=26:fontcolor=white:box=1:boxcolor=black@0.5[a];\
   [1:v]scale=960:540,drawtext=fontfile=$FONT:text='Final walkthrough':x=20:y=20:fontsize=26:fontcolor=white:box=1:boxcolor=black@0.5[b];\
   [a][b]hstack" $enc compare.mp4
rm -f rough_G.mp4 rough_F.mp4 final_G.mp4 final_F.mp4
ls -lh walkthrough.mp4 rough.mp4 compare.mp4
