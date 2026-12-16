"""Turn the downloaded crystal drum chandelier into the meshes the interior builder hangs in the 1 Kanal hall (render/models/).

    unzip "3d model assets/chailder.zip" into a folder of its own, then
    blender -b --factory-startup --disable-autoexec <that folder>/chailder/chandelier1.blend \
        --python scripts/prep-chandelier-model.py [-- --look <folder for before/after pictures>]

The source is a free CGTrader model under its Royalty Free licence (checked by the maintainer on 2026-12-16), saved in
Blender 3.4. It carries no text or logo. It is modelled at 26 cm across and
1.85 million triangles, most of them in 128 crystal rods of about 3,100 triangles each and 120 chain links. Each part is
thinned by its own factor (Decimate, collapse) to about 200,000 triangles in all. That is invisible at the
hall's distances and keeps the renders quick and clean. The sharp edges the model marks with its 30 degree Auto Smooth
are split, so the builder's all-smooth shading keeps them crisp.

The parts are saved by material: glass (the crystals), metal (frame, chains, caps and beads, which the builder finishes in
the house's own metal) and glow (the light disc under the drum's top plate). The frame used: x and y centred on the
chandelier's axis, z up from the tip of the lowest crystal, metres at the model's own size. The builder scales it.
render/models/1-kanal/chandelier.json records the overall size and the drum's height range, where the light sits.
Run only in Blender. It reads the source and never saves it.
"""
import json
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "render", "models", "1-kanal")
# how much of each part to keep
KEEP = {"Cube.002": 0.11, "Torus.003": 0.25, "Cylinder": 0.4, "Cylinder.001": 0.5, "Cylinder.002": 0.5, "Cylinder.003": 1.0}
GROUP = {"Material.001": "glass", "Material.002": "metal", "Material.003": "metal", "Material.005": "glow"}
DRUM = "Cylinder"  # the drum's band: the light goes at its middle
SHARP = 0.5236  # 30 degrees, the model's own Auto Smooth angle


def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    return a[a.index("--look") + 1] if "--look" in a else None


def look(folder, tag):
    """A Workbench close-up of the whole model from the side, to compare before and after thinning."""
    scene = bpy.context.scene
    objs = [o for o in scene.objects if o.type == "MESH"]
    lo = Vector(map(min, *[o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]))
    hi = Vector(map(max, *[o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]))
    centre, span = (lo + hi) / 2, max(hi - lo)
    cam = bpy.data.objects.get("look") or bpy.data.objects.new("look", bpy.data.cameras.new("look"))
    if cam.name not in scene.collection.objects:
        scene.collection.objects.link(cam)
    scene.camera = cam
    cam.location = centre + Vector((0.9, 0.35, 0.12)).normalized() * span * 1.7
    cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light, scene.display.shading.show_cavity = "STUDIO", True
    scene.render.resolution_x = scene.render.resolution_y = 1100
    scene.render.filepath = os.path.join(folder, f"chandelier-{tag}.png")
    bpy.ops.render.render(write_still=True)


def main():
    folder = args()
    if folder:
        os.makedirs(folder, exist_ok=True)
        look(folder, "before")
    tor = bpy.data.objects["Torus.003"].modifiers.get("Subdivision")
    if tor:
        tor.levels = 0  # the links are round enough without it; the decimation below thins them further
    for name, ratio in KEEP.items():
        ob = bpy.data.objects[name]
        if ratio < 1:
            d = ob.modifiers.new("thin", "DECIMATE")
            d.ratio, d.use_collapse_triangulate = ratio, True
        ob.modifiers.new("crisp", "EDGE_SPLIT").split_angle = SHARP
        t = ob.modifiers.new("tris", "TRIANGULATE")
        t.keep_custom_normals = False
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    if folder:
        look(folder, "after")

    parts = {g: ([], []) for g in set(GROUP.values())}
    counts = {g: 0 for g in parts}
    drum = None
    for ob in bpy.context.scene.objects:
        if ob.type != "MESH" or ob.hide_render:
            continue
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.transform(ev.matrix_world)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
        bm.verts.index_update()
        co = np.array([v.co[:] for v in bm.verts], dtype=np.float64)
        if ob.name == DRUM:
            drum = (float(co[:, 2].min()), float(co[:, 2].max()))
        # each material's faces with the object's own vertices: a split edge's two copies stay two vertices
        by = {}
        for f in bm.faces:
            slot = ob.material_slots[f.material_index].material if f.material_index < len(ob.material_slots) else None
            by.setdefault(GROUP.get(slot.name if slot else "", "metal"), []).append([v.index for v in f.verts])
        for group, tris in by.items():
            tris = np.array(tris)
            used, local = np.unique(tris, return_inverse=True)
            verts, faces = parts[group]
            base = sum(len(x) for x in verts)
            verts.append(co[used])
            faces.append(local.reshape(-1, 3) + base)
            counts[group] += len(tris)
        bm.free()
        ev.to_mesh_clear()

    allv = np.concatenate([x for verts, _ in parts.values() for x in verts])
    centre = np.array([(allv[:, 0].min() + allv[:, 0].max()) / 2, (allv[:, 1].min() + allv[:, 1].max()) / 2, allv[:, 2].min()])
    os.makedirs(OUT, exist_ok=True)
    for group, (verts, faces) in parts.items():
        v = np.concatenate(verts) - centre
        f = np.concatenate(faces)
        lo, size = v.min(0), np.ptp(v, axis=0)
        q = np.round((v - lo) / size * 65535).astype(np.uint16)
        path = os.path.join(OUT, f"chandelier-{group}.npz")
        np.savez_compressed(path, verts=q, lo=lo, size=size, faces=f.astype(np.uint32))
        print(f"{path}: {os.path.getsize(path) / 1e6:.2f} MB, {len(v):,} vertices, {len(f):,} triangles")
    size = np.ptp(allv - centre, axis=0)
    meta = {"source": "CGTrader item 5723329, Royalty Free licence", "size": [round(float(s), 4) for s in size],
            "drum": [round(drum[0] - centre[2], 4), round(drum[1] - centre[2], 4)], "triangles": counts}
    with open(os.path.join(OUT, "chandelier.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(meta, fh, indent=2)
        fh.write("\n")
    print(json.dumps(meta))


main()
