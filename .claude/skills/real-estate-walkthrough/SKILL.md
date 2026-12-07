---
name: real-estate-walkthrough
description: Turn a floor plan image into a Blender model, room stills and a walkthrough video, using the Blender MCP and headless Blender (no Higgsfield or AI video). Use when the user shares a floor plan, asks to rebuild a house or apartment in Blender, wants interior renders, room stills, a camera path, or a property walkthrough video.
---

# Floor plan → Blender walkthrough

Project code lives in `real-estate-walkthrough/` at the repo root. Follow the four steps; show the user the
output of each before moving on.

## 0. Blender + MCP running

```bash
pgrep -f /opt/blender/blender || ~/.local/share/blender-mcp/start-blender.sh > ~/.local/share/blender-mcp/blender.log &
```
The MCP add-on must listen on `localhost:9876` (it refuses `blender -b`, so Blender runs on Xvfb). If Blender is
not installed, see `real-estate-walkthrough/README.md` → Setup. Use the `blender` MCP tools when the session has
them; otherwise `scripts/mcp_exec.py` sends the same `execute_code` command to the add-on.

## 1. Rebuild the house — write `plan.json`, build, preview

Write a plan file in **source-image pixel coordinates** (schema: see the existing `plan.json`):
- Measure exterior walls by thresholding dark pixels (row/column sums), then make gridded zoomed crops of each
  floor and read interior walls, door/window centres and widths, and furniture off the grid.
- Scale from the exterior walls; printed dimensions on marketing plans are often inconsistent, so say which one
  you trusted. Multi-storey plans: each floor gets a `y_map` onto the shared footprint.
- Doors/windows: `at` is a point on a wall centreline; the build snaps it to the nearest wall.
- Furniture local frame: width on x, depth on y, front faces −y; `rot` is degrees counter-clockwise.

Build through the MCP, then render the top-down previews and check them against the plan:
```bash
D=$PWD/real-estate-walkthrough
printf 'PLAN_PATH="%s/plan.json"\nBLEND_OUT="%s/output/house.blend"\nexec(compile(open("%s/scripts/build_house.py").read(),"b","exec"))\n' $D $D $D | python3 $D/scripts/mcp_exec.py
for f in G F; do xvfb-run -a blender -b $D/output/house.blend -P $D/scripts/render.py -- preview $f draft $D/output/preview; done
```

## 2. Camera line

`path` per floor: `[x, y, look_x, look_y]` points. The camera walks a Catmull-Rom curve through x,y at 1.6 m eye
height, eases in and out, and turns toward each look point. Render `rough` (Workbench, fast) and check a contact
sheet of frames before spending CPU on Cycles. If the user drew a line on the plan, trace its points in pixels.

## 3. Room stills

`stills`: one `{name, from, to}` per room, camera at 1.35 m, verticals kept straight. Every surface uses the same
three materials (raw concrete walls, light pine floors and joinery, white linen textiles), so rooms match.

## 4. Walkthrough

```bash
real-estate-walkthrough/scripts/run_all.sh draft   # stills + Cycles walkthrough + videos, resumable
```
Outputs in `real-estate-walkthrough/output/`: `stills/`, `walkthrough.mp4`, `rough.mp4`, and `compare.mp4`
(rough camera move next to the final, the guide's alignment check). On a 4-core CPU, draft is about 9 s a frame
at 960×540, rendered every other frame and motion-interpolated to 24 fps. `final` quality is 1080p at every
frame: hours, not minutes. Eevee is not usable here (software OpenGL takes over 10 minutes a frame).

Gotchas: never `read_factory_settings` through the MCP (it unloads the add-on); coplanar faces render black in
Cycles, so the furniture builder grows each part slightly.
