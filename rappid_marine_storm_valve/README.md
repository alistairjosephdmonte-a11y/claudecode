# RAPPID VALVES · Marine Storm Valve · "THE BACKFLOW CHALLENGE"

A 15-second product demonstration: 450 frames at 30 fps, 16:9, Cycles. It is built entirely from Blender Python in **Blender 5.2.4 LTS**, headless and CPU only.

> **Approval gate: NOT APPROVED.** The internal mechanism (disc, hinge, seat, spindle interaction) and the flow direction are **provisional**. RAPPID_CAD_01 and RAPPID_SECTION_01 were not supplied. This is a qualitative cinematic demonstration, not a validated CFD analysis or certified leakage test.

## What was supplied, and what was not

| Asset | Status | Consequence |
|---|---|---|
| RAPPID_PRODUCT_01 identity sheet (secondary) | Supplied | Used for silhouette, proportions and the blue colour, sRGB (35, 62, 190). |
| RAPPID_ORIGINAL_01 manufacturer photograph (primary) | **Not supplied** | Silhouette and colour approval is **pending**. See `deliverables/RAPPID_HERO_vs_SHEET.png`. |
| RAPPID_CAD_01 | **Not supplied** | Exterior is reconstructed in **normalised units**. No value in this project is an engineering dimension. |
| RAPPID_SECTION_01 | **Not supplied** | Internals are provisional; see below. |
| RAPPID_LOGO_01 | **Not supplied** | The end slate shows a **labelled placeholder frame** ("RAPPID VALVES — OFFICIAL LOGO ARTWORK PENDING") and the tagline. The logo was not redrawn. |
| Body marking artwork | **Not supplied** | No marking on the casting; none invented. |
| Approved voiceover | Not supplied, and not generated (per the brief) | `audio/RAPPID_SFX_GUIDE_15S.wav` is a restrained sound-design guide only. |

## Provisional mechanism (to replace with manufacturer data)

- **Flow direction (assumed):** the inlet is the **vertical connection** (top flange of the elbow). The outlet is the **horizontal connection** (left flange).
- **Swing check disc:**
  - It is hinged on a pin along Y, above the inlet seat inside the body chamber.
  - **Forward pressure** swings it toward the outlet, to a provisional 68° stop.
  - **Reverse pressure** returns it onto the seat ring.
- **Manual closing device:** the spindle tip stays raised at the bonnet underside. The handwheel and spindle **never move** (validated).
- **Where it lives:** all internal parts are in `03_PRODUCT_INTERNAL_COMPONENTS`. Disc travel is the single keyed rotation on `MSV_HINGE_01` (Y axis). `DISC_OPEN` and `HINGE` at the top of the internal section of `scripts/RAPPID_BUILD_01.py` are the values to replace.

## Shots

| Shot | Frames | Camera | Lens | What happens |
|---|---|---|---|---|
| 01 PRECISION_REVEALED | 1–90 | CAM_01_HERO | 70 mm f/5.6 | Three-quarter hero; 15° orbit with a slight dolly. |
| 02 FORWARD_FLOW | 91–180 | CAM_02_RIG | 50 mm f/8 | Valve in the transparent rig. The section reveal runs 111–130. The disc opens and forward flow builds from 131 and is steady by 150. |
| 03 THE_BACKFLOW_CHALLENGE | 181–270 | CAM_03_PRESSURE | 65 mm f/8 | Lateral track on the section. Flow decelerates to a stop by 240, then reverse flow builds; the disc starts to return. |
| 04 AUTOMATIC_PROTECTION | 271–360 | CAM_04_DISC_MACRO | 100 mm f/11 | Macro from downstream. The disc seats at 315 and reverse flow is arrested; hold to 360. |
| 05 RAPPID_BRAND_HERO | 361–450 | CAM_05_FINAL | 85 mm f/7.1 | Complete product left of centre. The tagline and logo placeholder fade in from 391. |

- **Product constants:** the product never moves, mirrors or rescales, and lighting is fixed for all shots.
- **Section reveal:** a hidden cutter box (`SECTION_CUTTER_01`) drives exact Booleans on the body, elbow, neck, flanges, bonnet and the front fasteners. The cut faces get `MAT_SECTION_CUT_FACE`. The stem housing and handwheel are never cut, so the exterior silhouette is kept.
- **Flow visualisation:** pale tracer particles, from geometry nodes on `FLOW_TRACERS` (no Mantaflow).
  - **Path:** the tracers ride `RIG_FLOW_DOMAIN`, the path through the vertical pipe, elbow, seat, chamber and horizontal pipe.
  - **Drive:** `FLOW_CONTROLLER` location X is the forward displacement and Y the reverse displacement, keyed per frame from the velocity tables in the build script.
  - **Constraints:**
    - Tracers cannot cross back past the seat.
    - Tracers in the disc's volume are pushed to its nearer face, so the closing disc carries water with it rather than passing through it.
  - **Water:** transparent volumes fill both pipes throughout.

## Deliverables

| File | Notes |
|---|---|
| `scenes/RAPPID_BLENDER_01.blend` | Master scene: collections `00`–`12` as in the brief, five cameras bound to five markers, final settings 3840×2160, Cycles 256 samples, EXR to `//../renders/final/`. |
| `scripts/RAPPID_BUILD_01.py` | Builds the whole scene from scratch. |
| `deliverables/RAPPID_PREVIS_01.mp4` | **640×360 previs**, Cycles 16 samples + denoise, motion blur 0.35, with the sound guide. |
| `deliverables/stills/RAPPID_SHOT_0{1..5}_*.png` | Reference stills, 1920×1080, 128 samples. |
| `deliverables/RAPPID_WIREFRAME_{FRONT,SIDE,TOP}.png`, `RAPPID_MATERIAL_PREVIEW.png` | Wireframe orthographic views and material swatches. |
| `deliverables/RAPPID_CAMERA_OVERVIEW.png`, `RAPPID_MECHANISM_PREVIEW.png`, `RAPPID_HERO_vs_SHEET.png` | Camera plan, disc states, silhouette comparison. |
| `reports/RAPPID_VALIDATION.md` | Measured checks: PASS / FAIL / PENDING. |
| `RAPPID_DEMO_15S_4K.mp4` | **Not rendered.** 4K at 256 samples needs a GPU farm; on this 4-core CPU it would take days. |

## Rebuild and render

```bash
blender -b --factory-startup --python scripts/RAPPID_BUILD_01.py
blender -b scenes/RAPPID_BLENDER_01.blend --python scripts/RAPPID_VALIDATE.py
python3 scripts/RAPPID_AUDIO.py
blender -b scenes/RAPPID_BLENDER_01.blend --python scripts/RAPPID_RENDER.py -- --range 1 450 --res 640 360 --samples 16 --out deliverables/previs_frames   # about 5 s/frame here
blender -b scenes/RAPPID_BLENDER_01.blend --python scripts/RAPPID_SHEETS.py
python3 scripts/RAPPID_POST.py
# final (after approval, on a GPU machine): --res 3840 2160 --samples 256 --exr --out renders/final
```
