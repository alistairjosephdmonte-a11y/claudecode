# Floor plan → walkthrough (Blender only)

The "Floor Plan to Walkthrough with Claude" guide without Higgsfield: the house is rebuilt in Blender through the
Blender MCP, and the walkthrough is rendered in Blender along the camera path instead of with Seedance.

| Step | Here |
|---|---|
| 1. Rebuild the house | `plan.json` → `scripts/build_house.py` (run through the MCP) → `output/preview/plan-*.png` |
| 2. Camera line | `path` in `plan.json`, eye height 1.6 m, look-at targets per point |
| 3. Room stills | `stills` in `plan.json` → `output/stills/` (raw concrete, light pine, white linen) |
| 4. Walkthrough | `scripts/run_all.sh` → `output/walkthrough.mp4`, `rough.mp4`, `compare.mp4` |

## Current plan

Two-storey house from a marketing floor plan. Its printed dimensions contradict each other (30'×40' and 40'×40'
on the same sheet), so the model is scaled from the drawing: 40 ft (12.0 m) between exterior wall centrelines,
which makes it 8.4 m deep. Both floors use the same footprint. The two stairs on the drawing don't line up
between floors, so each floor gets its own stair and the walkthrough cuts between floors.

## Setup (Linux, headless)

```bash
curl -LO https://download.blender.org/release/Blender4.2/blender-4.2.3-linux-x64.tar.xz
tar xf blender-4.2.3-linux-x64.tar.xz && mv blender-4.2.3-linux-x64 /opt/blender && ln -s /opt/blender/blender /usr/local/bin/blender
apt-get install -y xvfb libegl1 libgl1-mesa-dri libxkbcommon0 libxi6 libxxf86vm1 libxfixes3 libxrender1 libsm6 bc ffmpeg
uv tool install mcp-for-blender            # MCP server
uvx mcp-for-blender install-addon          # or copy src/blender_mcp/bundled/addon.py into Blender's addons
claude mcp add -s user blender -e DISABLE_TELEMETRY=1 -- mcp-for-blender
```

The add-on will not serve from `blender -b`, so start Blender with a UI on a virtual display (X11, software GL):

```bash
GHOST_DISABLE_WAYLAND=1 XDG_RUNTIME_DIR=/tmp/xdg-runtime LIBGL_ALWAYS_SOFTWARE=1 xvfb-run -a blender
```

On a desktop with Blender installed, the guide's normal setup (`uvx mcp-for-blender setup`) is all you need,
and Eevee renders the walkthrough in minutes instead of Cycles on CPU.

## Rendering

```bash
scripts/run_all.sh draft    # 960x540, every other frame + motion interpolation, ~1 h on 4 CPU cores
scripts/run_all.sh final    # 1920x1080 every frame, many hours on CPU
```

Renders resume where they stopped. `output/house.blend` and the frame folders are regenerated, not committed.
