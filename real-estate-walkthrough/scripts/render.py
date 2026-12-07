"""Render jobs for house.blend.

blender -b output/house.blend -P scripts/render.py -- <job> <floor> <quality> <out_dir>
  job:     preview | stills | rough | final
  floor:   G | F
  quality: draft | final
Animation jobs skip frames that already exist, so an interrupted render resumes.
"""
import os
import sys

import bpy

job, floor, quality, out = sys.argv[sys.argv.index("--") + 1:][:4]
sc = bpy.context.scene

ALL = ("Site", "G", "G_only", "G_upper", "F", "F_only", "Roof", "Lights_G", "Lights_F", "Overlay_G", "Overlay_F")
if job == "preview":
    visible = {"G": {"Site", "G", "G_only", "Overlay_G"}, "F": {"F", "F_only", "Overlay_F"}}[floor]
elif floor == "G":
    visible = {"Site", "G", "G_only", "G_upper", "F", "Roof", "Lights_G"}
else:
    visible = {"Site", "G", "F", "F_only", "Roof", "Lights_F"}
for name in ALL:
    bpy.data.collections[name].hide_render = name not in visible

r = sc.render
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "RGB"
r.resolution_percentage = 100
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.view_settings.exposure = 0.35


def workbench():
    r.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light = "STUDIO"
    sh.color_type = "MATERIAL"
    sh.show_shadows = True
    sh.show_cavity = True
    sh.cavity_type = "WORLD"
    sc.display.shadow_focus = 0.4
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.0


def cycles(samples):
    r.engine = "CYCLES"
    cy = sc.cycles
    cy.device = "CPU"
    cy.samples = samples
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.03
    cy.use_denoising = True
    cy.denoiser = "OPENIMAGEDENOISE"
    cy.max_bounces = 6
    cy.diffuse_bounces = 3
    cy.glossy_bounces = 2
    cy.transmission_bounces = 4
    cy.transparent_max_bounces = 8
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.blur_glossy = 1.0
    cy.sample_clamp_indirect = 8.0
    r.use_persistent_data = True


def res(w, h):
    r.resolution_x, r.resolution_y = w, h


os.makedirs(out, exist_ok=True)
draft = quality == "draft"

if job == "preview":
    workbench()
    res(1600, 1200)
    sc.camera = bpy.data.objects[f"Plan_{floor}"]
    sc.frame_set(1)
    r.filepath = os.path.join(out, f"plan-{floor}.png")
    bpy.ops.render.render(write_still=True)

elif job == "stills":
    cycles(48 if draft else 160)
    res(*((1280, 720) if draft else (1920, 1080)))
    cams = sorted((o for o in bpy.data.objects if o.name.startswith(f"Still_{floor}_")), key=lambda o: o["order"])
    for cam in cams:
        sc.camera = cam
        r.filepath = os.path.join(out, f"{floor}{cam['order'] + 1}-{cam.name.split('_', 2)[2]}.png")
        bpy.ops.render.render(write_still=True)

else:
    cam = bpy.data.objects[f"Walk_{floor}"]
    sc.camera = cam
    sc.frame_start, sc.frame_end = 1, cam["frames"]
    if job == "rough":
        workbench()
        res(960, 540)
    else:
        cycles(12 if draft else 64)
        res(*((960, 540) if draft else (1920, 1080)))
        if draft:
            sc.cycles.max_bounces = 4
            sc.cycles.diffuse_bounces = 2
            sc.cycles.adaptive_threshold = 0.05
            sc.frame_step = 2  # every other frame; make_video.sh interpolates back to 24 fps
    r.filepath = os.path.join(out, "")
    r.use_overwrite = False
    r.use_placeholder = True
    bpy.ops.render.render(animation=True)

print("RENDER_OK", job, floor, quality, out)
