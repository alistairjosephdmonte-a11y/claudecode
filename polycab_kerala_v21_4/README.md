# POL Kerala Film 02 V21.4 — metric camera, product and lighting previz

Built from `Polycab_Final_Production_Assets.zip` (V21.4 JSON + prompt, V21.2 master storyboard). The client
references stay local in `refs/` (gitignored).

## Run

```bash
blender -b --factory-startup -P scripts/build_previz.py
blender -b scenes/POL_KERALA_V21_4_METRIC_CAMERA_PREVIZ.blend -P scripts/qa_geometry.py
blender -b scenes/POL_KERALA_V21_4_METRIC_CAMERA_PREVIZ.blend -P scripts/render_previz.py -- wb 0 515 <out>
blender -b scenes/POL_KERALA_V21_4_METRIC_CAMERA_PREVIZ.blend -P scripts/render_previz.py -- wbcam CAM_F03 132 191 <out>
blender -b scenes/POL_KERALA_V21_4_METRIC_CAMERA_PREVIZ.blend -P scripts/render_previz.py -- cy 0,168,300 <out> 64 50
```

All frame arguments are displayed zero-based frames; Blender frame = displayed + 1.

## What is in the scene

- One persistent metric site: drive, open gate leaves (fixed, unkeyed), granite piers, villa with veranda, four
  carved teak pillars, hipped terracotta roofs, upper malika, dark timber front gable, coconut palms, garden.
- Products: LED rope under lower and upper front eaves, two Vigaro twin-colour lights (upper yellow petals,
  lower blue teardrops), Tiny Star paired wire with stalked tips on pillars, gate piers, veranda swags, door
  garland and tree, one rattan gable star with tiny LEDs. Logo NOT modelled: `Vigaro_*_LOGO_TRACK_LOCATOR`
  marks where the genuine source wordmark is tracked in post.
- Walnut three-rocker switch right of the door; only the isolated right rocker is hinged.
- `STATE_MASTER_ONE_CLICK["master_on"]` plus every product channel keyed CONSTANT: f000-f167 OFF, f168 ON.
- Ten shot markers F01-F09 (+F10 end-artwork marker); 36 mm vertical-fit cameras.
- Actors are hidden blocking proxies (castless plates).

## Deliverables

- `POL_KERALA_V21_4_CASTLESS_WORKBENCH_PLATE_1080x1920_24fps.mp4` — 576 frames, F10 held black for the client art.
- `POL_KERALA_V21_4_F03_SOURCE_INSERT_f132-191_1080x1920.mp4` — the switch source take past the cut (press,
  f168 detent, hold, finger withdrawal, unobstructed ON hold), fingertip proxy visible.
- `qa_cycles/` stills and `POL_KERALA_V21_4_QA_f167_vs_f168.jpg`.
- `POL_KERALA_V21_4_CAMERA_AND_LIGHT_STATE.json`, `POL_KERALA_V21_4_QA_geometry.json`.

## Not verified

Every dimension is a storyboard proportion estimate (see `assumptions_unverified` in the JSON). The switch ON/OFF
direction and travel are placeholders until measured states are supplied.
