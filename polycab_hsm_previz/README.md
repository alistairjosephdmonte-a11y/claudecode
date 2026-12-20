# POL HSM Film 01, V23: metric camera, product and lighting previz

Castless Blender reference for Seedance: one metric scene, one 696-frame timeline (29.00 s, 1080x1920, 24 fps CFR),
eleven locked shot cameras and a single Boolean light state that steps OFF to ON at frame 156.

## Deliverables

| Prompt item | File |
|---|---|
| A. Master scene | `scenes/POL_HSM_V23_METRIC_CAMERA_PREVIZ.blend` (collections ROOM, GLISS_MASTER, TINY_STAR, COVE, SWITCH, ACTOR_PROXIES, CAMERAS; shot markers F01-F11 bound to cameras; `STATE_MASTER_ONE_CLICK["master_on"]`) |
| A. Camera, product and state export | `deliverables/POL_HSM_V23_CAMERA_AND_LIGHT_STATE.json` |
| B. Castless Workbench plate | `deliverables/POL_HSM_V23_CASTLESS_WORKBENCH_PLATE_1080x1920_24fps.mp4` (696 frames; 564-695 black placeholder for the F12 slate) |
| C/D. Cycles lit shot proofs and QA stills | `deliverables/qa_cycles/f###_F##.png` for f000, f143, f155, f156, f157, f179, f200, f245, f282, f328, f375, f440, f500, f535 |
| D. Cutover comparison | `deliverables/POL_HSM_V23_QA_f155_vs_f156.jpg` and `..._stats.json` |
| D. Geometry QA | `deliverables/POL_HSM_V23_QA_geometry.json` |
| D. Contact sheet | `deliverables/POL_HSM_V23_QA_contact_sheet.jpg` (labels in margins only) |

## Rebuild

```bash
blender -b --factory-startup --python scripts/build_previz.py
BLENDER=blender WB_DIR=renders_tmp/workbench ./scripts/run_all.sh
blender -b scenes/POL_HSM_V23_METRIC_CAMERA_PREVIZ.blend --python scripts/qa_geometry.py
python3 scripts/qa_sheets.py deliverables/qa_cycles
```

## Light state

One master property and every product channel are keyed with CONSTANT interpolation at f0 = OFF, f155 = OFF,
f156 = ON, f563 = ON. The build re-evaluates every frame 0-563 and records zero mismatches in the JSON. Channels:
four Gliss spots, the Gliss COB emission, the Tiny Star tip emission, four cove strip proxies and the hidden cove
tape. Motion blur (180 deg) is used everywhere except F03 (f144-f179), so no shutter interval straddles the
cutover. The rocker travels f152-f155, latches at f156 and holds; there is no bounce or return.

## Adjustments to prompt coordinates

Both are recorded with reasons in the JSON `adjustments` list.

- **F03:** the camera keeps the prompt's sightline to the switch, moved in from 0.585 m to 0.42 m so the 86 mm plate fills the V23 insert at 45 mm.
- **F07:** the prompt's branch sample (1.48, 5.83, 1.48) is 0.53 m from the tree axis, outside a 1.3 m wide fir at that height. The sample sits on the real Tiny Star wire on the same bearing, and the camera moves by the same offset. The 90 mm framing and the 112 mm glide are unchanged.
- **Console:** the top is at 0.62 m so the F06 target (z 0.96) frames the garland, bow and lantern as in V23.

## Not supplied, so built as assumptions (verify before beauty)

- Only the prompt text and the V23 storyboard image were available. Not supplied:
  - ENV V12 and CHAR V07;
  - the P-64514 packshots and the catalogue PDF;
  - the Tiny Star reference images;
  - the END V05 slate.
- **Gliss:** the outer 74 x 90 mm envelope is exact. The inner lathe is approximate and matched to the storyboard's catalogue view:
  - a 20 mm rose-gold bowl;
  - a 12-facet silver cup;
  - the COB 28 mm above the aperture.

  Photometry is a 30 deg spot calibrated from nominal lumens (see the JSON). No IES file was supplied.
- **Tiny Star:** 72 LEDs / 13 m pitch. The tree carries 3 strings (39 m, 218 proxies) and the garland about 3 m. These are proxies and do not certify the SKU count.
- **Cove:** the soffit, lip, tape position and proxy power are proposed values, not site data.
- **Switch:** 86 mm plate, 52 x 64 mm rocker, ±2.6 deg travel. No physical sample was supplied.
- **Room dressing:** furniture, decor, skyline, kitchen and dining are blockout stand-ins placed to the prompt plan.
- **Workbench plate:** rendered with software GL in this environment, so stencil shadows are off and only cavity shading is used. It is a geometry and camera proof only, never an illumination proof.

## Hand-off notes

- **F12:** insert the approved END V05 PNG in the edit at frames 564-695. Nothing of it is rebuilt here.
- **Actors:** the stand-ins are hidden from every render. Kabir's path, the rise, the walk, the fingertip contact (f152-f155) and his return to the sofa during F04-F08 are keyed for blocking only.
