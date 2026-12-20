# POL HSM Film 01, V25 luxury twilight lighting lock: metric camera, product and lighting previz

This is a castless Blender reference for Seedance. It is one metric scene with one 696-frame timeline (29.00 s, 1080 × 1920, 24 fps CFR) and eleven locked shot cameras. A single Boolean light state steps from OFF to ON at frame 156.

**What V25 contains:**
- **Geometry and cameras:** V23.
- **Switch:** the V24 correction, a single undivided rigid maintained rocker.
- **Ambient:** the V25 early twilight.

V23 is in git history (commits `f0930ab` and `3b191e0`). The V23 JSON outputs stay in `deliverables/` for comparison.

## Deliverables

| Prompt item | File |
|---|---|
| A. Master scene | `scenes/POL_HSM_V25_METRIC_CAMERA_PREVIZ.blend`, rebuilt from `scripts/build_previz.py` in about 20 s. See the notes below. |
| A. Camera, product and state export | `deliverables/POL_HSM_V25_CAMERA_AND_LIGHT_STATE.json` |
| B. Castless Workbench plate | `deliverables/POL_HSM_V25_CASTLESS_WORKBENCH_PLATE_1080x1920_24fps.mp4` |
| C. Controlled F03 insert (36 frames, f144–f179) | `deliverables/POL_HSM_V25_F03_CONTROLLED_INSERT_f144-179_1080x1920.mp4` |
| C. F03 pass proof | `deliverables/POL_HSM_V25_F03_PASS_PROOF.jpg` and `POL_HSM_V25_F03_PASS_STATS.json` |
| C/D. Cycles lit QA stills | `deliverables/qa_cycles/f###_F##.png`, for f000, f143, f155, f156, f157, f179, f200, f245, f282, f328, f375, f440, f500 and f535 |
| D. Cutover comparison | `deliverables/POL_HSM_V25_QA_f155_vs_f156.jpg` and `..._stats.json` |
| D. Geometry QA | `deliverables/POL_HSM_V25_QA_geometry.json` |
| D. Contact sheet | `deliverables/POL_HSM_V25_QA_contact_sheet.jpg`. Labels are in the margins only. |

**Scene file contents:**
- Collections: ROOM, GLISS_MASTER, TINY_STAR, COVE, SWITCH, ACTOR_PROXIES and CAMERAS.
- Shot markers F01–F11 are bound to their cameras.
- `STATE_MASTER_ONE_CLICK["master_on"]` is the Boolean state S.

**Workbench plate:**
- 696 frames.
- f564–f695 are black placeholders for the F12 slate, which is inserted in the edit.
- It is a geometry and camera proof only, never an illumination proof.

## What changed from V23

**Twilight ambient: +0.85 stop.**
- **Applied to:** the sky emission (2.2 → 3.97), the world strength (0.30 → 0.54) and the glazing bounce light (120 → 216 W).
- **Locked:** exposure 0, no white balance, and the AgX Medium High Contrast look. All of these are fixed for every frame, including f155/f156.
- **Basis:** a visual calibration against the V25 board, targeting 0.7–1 stop brighter. It is not a measured value.

**F03 corrected physical insert.**
- The camera is the locked V25 coordinate (4.23, 4.82, 1.21). It sits 0.585 m from the plate at 45 mm and keeps the adjacent pillar spill in frame. V23 had moved it in to 0.42 m.
- The insert is rendered as two passes with the light state forced OFF and ON. The rocker keeps its animated pose in both, and there is no motion blur.
- The edit takes the OFF pass for f144–f155 and the ON pass for f156–f179. It is a binary per-frame selection, not a dissolve.
- Frames whose castless content is identical are rendered once and held:
  - f144–f151 (rocker at rest OFF);
  - f157–f179 (rocker latched ON).

  With a fixed seed and no motion blur, a fresh render of any of those frames would be identical. `POL_HSM_V25_F03_PASS_STATS.json` records the selection per frame.
- No hand is rendered. The hand comes from a practical plate or a controlled CG alignment.

**Rocker action (unchanged from V23):**
- one rigid hinge;
- travel f152–f155, then latch at f156 and hold to f563;
- no bounce, spring-back or second press.

## Light state

- **Keys:** one master property plus every product channel, all with CONSTANT interpolation:
  - f0 = OFF;
  - f155 = OFF;
  - f156 = ON;
  - f563 = ON.
- **Verification:** the build re-evaluates every frame 0–563 and records zero mismatches.
- **Channels:**
  - the four Gliss spots;
  - the Gliss COB emission;
  - the Tiny Star tip emission;
  - the four cove strip proxies;
  - the hidden cove tape.
- **Motion blur:** 180°, except on F03 (f144–f179), so no shutter interval straddles the cutover.

## Geometry QA (scripts/qa_geometry.py)

| Check | Result |
|---|---|
| Spot lights | Exactly 4 |
| Gliss objects | 4, all sharing one mesh (`GLISS_12W_P64514_MASTER`), each 0.074 × 0.074 × 0.090 m |
| Emitters at f000 | Only the sky plate |
| Emitters at f563 | Only product channels |
| Cove tape visible to any camera | 0 of 164 tape sample points, from every camera, first and last frame |
| Fan blade tip to nearest Gliss | 1.88 m |
| Aperture to tree topper | 0.612 m |
| Nominal 30° footprint at the topper | 0.328 m |

## Adjustments to prompt coordinates

These are recorded with reasons in the JSON `adjustments` list.

- **F07:** the prompt's branch sample (1.48, 5.83, 1.48) is 0.53 m from the tree axis, outside a 1.3 m wide fir at that height. The sample was moved onto the real Tiny Star wire on the same bearing, and the camera moved by the same offset. The 90 mm framing and the 112 mm glide are unchanged.
- **Console:** the top is at 0.62 m so the F06 target (z 0.96) frames the garland, bow and lantern as in V23.

## Not supplied, so built as assumptions (verify before beauty)

**Supplied inputs:** only the V25 prompt text and the V25 storyboard image.

**Not supplied:**
- ENV V12 and CHAR V07;
- the P-64514 packshots and `led_catalogue_2024.pdf`;
- the Tiny Star R1_1_1 and YELLOW references;
- the END V05 slate.

**Gliss:**
- The outer 74 × 90 mm envelope is exact.
- The inner lathe is approximate, matched to the storyboard's catalogue view: a 20 mm rose-gold bowl, a 12-facet silver cup, and the COB 28 mm above the aperture.
- Photometry is a 30° spot calibrated from nominal lumens (960 lm, estimated). No IES file was supplied.

**Other assumptions:**
- **Tiny Star:** 72 LEDs / 13 m pitch. These are proxies and do not certify the SKU count.
- **Cove:** the soffit, lip, tape position and proxy power are proposed values, not site data.
- **Switch:** 86 mm plate, 52 × 64 mm rocker, ±2.6° travel. No physical sample was supplied.
- **Room dressing:** furniture, decor, skyline, kitchen and dining are blockout stand-ins placed to the prompt plan.

## Hand-off notes

- **F12:** insert the approved END V05 PNG in the edit at frames 564–695. Nothing of it is rebuilt here.
- **F03:** insert the 36-frame clip as rendered. Do not regenerate or reinterpret it with Seedance.
- **Actors:** the stand-ins are hidden from every render. Kabir's path, the rise, the walk, the fingertip contact (f152–f155) and his return to the sofa during F04–F08 are keyed for blocking only.

## Rebuild

```bash
B=/path/to/blender   # built with Blender 5.2.4, headless
$B -b --factory-startup --python scripts/build_previz.py
$B -b scenes/POL_HSM_V25_METRIC_CAMERA_PREVIZ.blend --python scripts/qa_geometry.py
BLENDER=$B ./scripts/run_all.sh    # F03 passes -> QA stills + sheets -> Workbench plate (xvfb-run)
```
