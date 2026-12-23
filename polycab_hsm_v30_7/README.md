# POL HSM Film 01 V30.7 — metric camera, product and lighting previz

Built from `Polycab_Final_Production_Assets.zip` (V30.7 JSON + prompt, V30.4 master storyboard, archived V23
prompt). The V23 metric scene (`../polycab_hsm_previz`, commit f4e9deb) is the starting point; V30.7 overrides
are listed in the JSON under `v30_7_overrides_applied`. Client references stay local in `refs/` (gitignored).

## Run

```bash
blender -b --factory-startup -P scripts/build_previz.py
blender -b scenes/POL_HSM_V30_7_METRIC_CAMERA_PREVIZ.blend -P scripts/qa_geometry.py
blender -b scenes/POL_HSM_V30_7_METRIC_CAMERA_PREVIZ.blend -P scripts/render_previz.py -- wb 0 563 <out>
blender -b scenes/POL_HSM_V30_7_METRIC_CAMERA_PREVIZ.blend -P scripts/render_previz.py -- cy 155,156 <out> 64 50
```

Frame arguments are displayed zero-based frames; Blender frame = displayed + 1.

## V30.7 changes over V23

- Blender frame = displayed + 1 for every key, marker and render range.
- Gliss COB and spots 3000 K (V23 was 6500 K). Four fixed Gliss, G3 over the tree, rectangular tray unchanged.
- Aerofame-style 1200 mm fan: bulbous canopy, contoured stem, white collar band, champagne-gold motor with black
  seam, black underside disc with rose-gold rim, eight black non-emissive indicator lenses, three broad
  rounded-tip blades with rose-gold root inlays. 0 RPM, unkeyed, not on the master switch.
- Walnut plate with three matte rockers; only the isolated right rocker is hinged and latches ON at f156.
- Fingertip proxy follows the V30.7 switch timing (contact f152-155, hold f157-163, withdraw f164-171).
- F09 re-staged as a 28 mm wide reveal from the entrance axis: whole fan and all four Gliss in frame with margins
  (checked in `POL_HSM_V30_7_QA_geometry.json` → `f09_framing`).

## Deliverables

- `POL_HSM_V30_7_CASTLESS_WORKBENCH_PLATE_1080x1920_24fps.mp4` — 696 frames, F12 held black for the slate.
- `qa_cycles/` stills, `POL_HSM_V30_7_QA_f155_vs_f156.jpg`, contact sheet.
- `POL_HSM_V30_7_CAMERA_AND_LIGHT_STATE.json`, `POL_HSM_V30_7_QA_geometry.json`.

## Not verified

Product shapes are matched by eye to the storyboard strip (no packshots, CAD or measured switch states were in the
zip). See `assumptions_unverified` in the JSON.
