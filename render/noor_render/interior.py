"""The inside of a design: finished, unfurnished rooms built from the same export as the outside.

Everything here is derived from the design data (room outlines, wall pieces, openings, slabs) and a committed
configuration file, render/shots/<slug>-interior.json. Nothing is hand-modelled and there is no furniture path.

How a finished room is made. The exterior pipeline already gives every wall a brick core and a 12 mm plaster skin
on both faces, so the room's finished face is the wall's centreline moved in by half its thickness plus that skin.
On top of it this module lays thin overlay objects, which keeps the structure and the exterior untouched:

    paint panels   one per exported wall piece, so openings stay open and reveals are separate
    skirting       along every full-height piece
    floor          the room's outline, minus any hole in its slab (the stairwell)
    ceiling        the underside of the slab above, minus its holes; a dropped edge with a cove light for rooms that
                   have room for one; downlights
    trim           window and door reveals, sills, casings, door leaves and handles
    structure      beams and columns standing in the room, finished like the walls

Units are metres, plot coordinates, z up from the road, as the rest of the pipeline after loader.py.
"""

import json
import math
import os
from types import SimpleNamespace

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

from . import appliances, fitout, geometry, joinery, materials, spiral, style, wallclip, wallpaper
from .util import aabb, add_bevel, boxes_mesh, collection, mesh_object, offset_polygon, point_in_polygon, prism_object

SHOTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "shots")
SKIN = geometry.SKIN
EYE = 1.55  # camera height above the finished floor, m
FLOOR_T = 0.012  # floor finish thickness, m
SKIRT_H = 0.07
FRAME_SETBACK = 0.06  # how far a glazing frame sits behind the wall's outer face (facade.py)
FRAME_DEPTH = 0.07
FRAME_W = 0.05  # its face width (facade.FRAME)
OPEN_TYPES = {"opening"}
GLAZED = {"window", "sliding-door"}


class InteriorError(Exception):
    pass


# run.py --pendant key=value: test overrides of the configuration's `pendant`, such as a short drop for a look at a
# chandelier on its own
PENDANT = {}


def load_config(slug):
    path = os.path.join(SHOTS, f"{slug}-interior.json")
    if not os.path.exists(path):
        raise InteriorError(f"No interior configuration for design '{slug}': {path}")
    with open(path, encoding="utf-8") as f:
        cfg = json.load(f)
    if PENDANT:
        cfg["pendant"] = dict(cfg.get("pendant") or {}, **PENDANT)
    return cfg


# ---------------------------------------------------------------- small helpers
def v2(p):
    return Vector((p[0], p[1]))


def fbox(origin, u, n, s0, s1, o0, o1, z0, z1):
    """Box spanning s0..s1 along u and o0..o1 along n from a 2D origin, z0..z1."""
    pts = [origin + u * s0 + n * o0, origin + u * s1 + n * o0, origin + u * s1 + n * o1, origin + u * s0 + n * o1]
    return [(p.x, p.y, z0) for p in pts] + [(p.x, p.y, z1) for p in pts]


def model_mesh(file, mat):
    """A mesh saved by a prep script under render/models/ (quantised vertices and triangles), smooth shaded."""
    path = os.path.join(MODELS, file)
    if not os.path.exists(path):
        raise InteriorError(f"interior: model {file} is not in render/models/")
    with np.load(path) as d:
        verts = (d["lo"] + d["verts"] / 65535.0 * d["size"]).astype(np.float32)
        faces = d["faces"].astype(np.int32)
    me = bpy.data.meshes.new(os.path.splitext(os.path.basename(file))[0])
    me.vertices.add(len(verts))
    me.vertices.foreach_set("co", verts.ravel())
    me.loops.add(faces.size)
    me.loops.foreach_set("vertex_index", faces.ravel())
    me.polygons.add(len(faces))
    me.polygons.foreach_set("loop_start", np.arange(0, faces.size, 3, dtype=np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(faces), dtype=bool))
    me.update(calc_edges=True)
    me.materials.append(mat)
    return me


def solid(name, boxes, mat, col, bevel=0.0, **props):
    """Boxes as one object, with outward normals whatever the winding of the corners given."""
    verts, faces = boxes_mesh(boxes)
    obj = mesh_object(name, verts, faces, mat, col, **props)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    if bevel:
        add_bevel(obj, bevel)
    return obj


def cylinders(name, items, mat, col):
    """Cylinders (start point, unit axis, radius, length) as one object, smooth round their sides with softened rims."""
    bm = bmesh.new()
    for p, axis, r, length in items:
        turn = Vector((0, 0, 1)).rotation_difference(axis).to_matrix().to_4x4()
        made = bmesh.ops.create_cone(bm, cap_ends=True, segments=40, radius1=r, radius2=r, depth=length,
                                     matrix=Matrix.Translation(p + axis * (length / 2)) @ turn)
        rims = [e for e in {e for v in made["verts"] for e in v.link_edges} if any(len(f.verts) > 4 for f in e.link_faces)]
        bmesh.ops.bevel(bm, geom=rims, offset=min(0.0015, length * 0.3, r * 0.3), segments=2, profile=0.5, affect="EDGES")
    for f in bm.faces:
        f.smooth = len(f.verts) <= 4
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    obj = bpy.data.objects.new(name, me)
    obj["role"] = "interior"
    col.objects.link(obj)
    return obj


def annuli(name, items, mat, col, segments=48):
    """Flat rings (centre x, y, inner radius, outer radius, z0, z1) as one object, smooth round their sides."""
    verts, faces = [], []
    for cx, cy, r0, r1, z0, z1 in items:
        k = len(verts)
        for i in range(segments):
            c, d = math.cos(2 * math.pi * i / segments), math.sin(2 * math.pi * i / segments)
            verts += [(cx + r * c, cy + r * d, z) for r, z in ((r1, z0), (r1, z1), (r0, z1), (r0, z0))]
        for i in range(segments):
            a, b = k + 4 * i, k + 4 * ((i + 1) % segments)
            faces += [(a + j, b + j, b + (j + 1) % 4, a + (j + 1) % 4) for j in range(4)]
    obj = mesh_object(name, verts, faces, mat, col, role="interior")
    for f in obj.data.polygons:
        f.use_smooth = abs(f.normal.z) < 0.5
    return obj


def apply_modifiers(obj):
    """Bake an object's modifiers into its mesh."""
    dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(obj.evaluated_get(dg))
    old = obj.data
    new.materials.clear()
    for m in old.materials:
        new.materials.append(m)
    obj.modifiers.clear()
    obj.data = new
    bpy.data.meshes.remove(old)


def cut(obj, polys, z0, z1):
    """Subtract vertical prisms over `polys` (plan polygons) from an object."""
    from .util import ccw
    cutters = []
    tmp = collection("interior-cutters")
    for i, poly in enumerate(polys):
        c = prism_object(f"cutter-{i}", ccw(poly), [], z0, z1, obj.data.materials[0], tmp, bevel=False)
        cutters.append(c)
        mod = obj.modifiers.new(f"cut-{i}", "BOOLEAN")
        mod.operation, mod.solver, mod.object = "DIFFERENCE", "EXACT", c
    apply_modifiers(obj)
    for c in cutters:
        bpy.data.objects.remove(c)


def line_hit(p1, d1, p2, d2):
    den = d1.x * d2.y - d1.y * d2.x
    if abs(den) < 1e-9:
        return p2.copy()
    t = ((p2.x - p1.x) * d2.y - (p2.y - p1.y) * d2.x) / den
    return p1 + d1 * t


def dist_to_line(pt, p, u):
    d = pt - p
    return abs(d.x * u.y - d.y * u.x)


def inside(pt, ring):
    return point_in_polygon((pt.x, pt.y), [(p.x, p.y) for p in ring] if isinstance(ring[0], Vector) else ring)


# ---------------------------------------------------------------- materials
def _veins(nt, vec, color, vein, strength, scale=0.9, sharp=0.012):
    """Soft stone veining: thin distorted diagonal bands, tinted toward `vein`, mixed over the base colour."""
    scale, sharp = scale * 2.2, min(sharp, 0.012)
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type, wave.bands_direction, wave.wave_profile = "BANDS", "DIAGONAL", "SIN"
    wave.inputs["Scale"].default_value = scale
    wave.inputs["Distortion"].default_value = 4.0
    wave.inputs["Detail"].default_value = 5.0
    wave.inputs["Detail Scale"].default_value = 2.2
    wave.inputs["Detail Roughness"].default_value = 0.7
    nt.links.new(vec, wave.inputs["Vector"])
    # distance from the band's centre line, turned into a thin line that is `strength` strong on it and zero off it
    off = nt.nodes.new("ShaderNodeMath")
    off.operation = "SUBTRACT"
    off.inputs[1].default_value = 0.5
    nt.links.new(wave.outputs["Fac"], off.inputs[0])
    dist = nt.nodes.new("ShaderNodeMath")
    dist.operation = "ABSOLUTE"
    nt.links.new(off.outputs[0], dist.inputs[0])
    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.inputs["From Min"].default_value, ramp.inputs["From Max"].default_value = 0.0, sharp * 5
    ramp.inputs["To Min"].default_value, ramp.inputs["To Max"].default_value = strength, 0.0
    nt.links.new(dist.outputs[0], ramp.inputs["Value"])
    # a second, broad cloud so the veins fade in and out rather than running edge to edge
    cloud = nt.nodes.new("ShaderNodeTexNoise")
    cloud.inputs["Scale"].default_value = 1.1
    cloud.inputs["Detail"].default_value = 3.0
    nt.links.new(vec, cloud.inputs["Vector"])
    fade = nt.nodes.new("ShaderNodeMapRange")  # veins thin out in places but never vanish entirely
    fade.inputs["From Min"].default_value, fade.inputs["From Max"].default_value = 0.35, 0.6
    fade.inputs["To Min"].default_value, fade.inputs["To Max"].default_value = 0.25, 1.0
    nt.links.new(cloud.outputs["Fac"], fade.inputs["Value"])
    gate = nt.nodes.new("ShaderNodeMath")
    gate.operation = "MULTIPLY"
    nt.links.new(ramp.outputs["Result"], gate.inputs[0])
    nt.links.new(fade.outputs["Result"], gate.inputs[1])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type, mix.blend_type = "RGBA", "MIX"
    nt.links.new(gate.outputs[0], mix.inputs["Factor"])
    nt.links.new(color, mix.inputs["A"])
    mix.inputs["B"].default_value = (*vein, 1)
    return mix.outputs["Result"]


def _wash(nt, vec, color, amount):
    """Limewash: slow cloudy lightness changes with a finer mottling, so a wall is never one flat tone."""
    big = nt.nodes.new("ShaderNodeTexNoise")
    big.inputs["Scale"].default_value = 0.9
    big.inputs["Detail"].default_value = 6.0
    big.inputs["Distortion"].default_value = 0.5
    nt.links.new(vec, big.inputs["Vector"])
    fine = nt.nodes.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 7.0
    fine.inputs["Detail"].default_value = 8.0
    nt.links.new(vec, fine.inputs["Vector"])
    both = nt.nodes.new("ShaderNodeMix")
    both.data_type = "FLOAT"
    both.inputs["Factor"].default_value = 0.35
    nt.links.new(big.outputs["Fac"], both.inputs["A"])
    nt.links.new(fine.outputs["Fac"], both.inputs["B"])
    return _scale_colour(nt, color, both.outputs["Result"], 0.35, 0.65, 1 - amount, 1 + amount * 0.5), fine


def _scale_colour(nt, color, value, lo, hi, scale_lo, scale_hi):
    """Multiply a colour by a grey that follows `value` (remapped lo..hi onto scale_lo..scale_hi)."""
    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.inputs["From Min"].default_value, ramp.inputs["From Max"].default_value = lo, hi
    ramp.inputs["To Min"].default_value, ramp.inputs["To Max"].default_value = scale_lo, scale_hi
    nt.links.new(value, ramp.inputs["Value"])
    grey = nt.nodes.new("ShaderNodeCombineXYZ")
    for axis in "XYZ":
        nt.links.new(ramp.outputs["Result"], grey.inputs[axis])
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    nt.links.new(color, mul.inputs["A"])
    nt.links.new(grey.outputs[0], mul.inputs["B"])
    return mul.outputs["Result"]


def plain(name, color, rough=0.8, bump=0.0, spec=0.5, emission=None, coat=0.0, wash=0.0, metal=0.0):
    mat, nt, bsdf = materials._new(name)
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    if metal:
        bsdf.inputs["Metallic"].default_value = metal
    if wash:
        coord = nt.nodes.new("ShaderNodeTexCoord")
        base = nt.nodes.new("ShaderNodeRGB")
        base.outputs[0].default_value = (*color, 1)
        out, fine = _wash(nt, coord.outputs["Object"], base.outputs[0], wash)
        nt.links.new(out, bsdf.inputs["Base Color"])
        # the fine mottling also breathes through the roughness and a whisper of bump
        rr = nt.nodes.new("ShaderNodeMapRange")
        rr.inputs["To Min"].default_value, rr.inputs["To Max"].default_value = max(0.0, rough - 0.12), min(1.0, rough + 0.06)
        nt.links.new(fine.outputs["Fac"], rr.inputs["Value"])
        nt.links.new(rr.outputs["Result"], bsdf.inputs["Roughness"])
        b = nt.nodes.new("ShaderNodeBump")
        b.inputs["Strength"].default_value = bump or 0.04
        b.inputs["Distance"].default_value = 0.002
        nt.links.new(fine.outputs["Fac"], b.inputs["Height"])
        nt.links.new(b.outputs["Normal"], bsdf.inputs["Normal"])
        bump = 0.0
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Specular IOR Level"].default_value = spec
    if coat:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.2
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission[0], 1)
        bsdf.inputs["Emission Strength"].default_value = emission[1]
    if bump:
        coord = nt.nodes.new("ShaderNodeTexCoord")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 260.0
        noise.inputs["Detail"].default_value = 6
        nt.links.new(coord.outputs["Object"], noise.inputs["Vector"])
        b = nt.nodes.new("ShaderNodeBump")
        b.inputs["Strength"].default_value = bump
        b.inputs["Distance"].default_value = 0.002
        nt.links.new(noise.outputs["Fac"], b.inputs["Height"])
        nt.links.new(b.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def tile_material(name, a, b, grout, size, rough=0.14, grout_size=0.004, vein=None, vein_strength=0.5):
    """Large-format porcelain: two close tones, a hairline grout, soft reflections, optional stone veining."""
    mat, nt, bsdf = materials._new(name)
    coord = nt.nodes.new("ShaderNodeTexCoord")
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.0
    brick.squash = 1.0
    brick.inputs["Color1"].default_value = (*a, 1)
    brick.inputs["Color2"].default_value = (*b, 1)
    brick.inputs["Mortar"].default_value = (*grout, 1)
    brick.inputs["Mortar Size"].default_value = grout_size
    brick.inputs["Mortar Smooth"].default_value = 0.1
    brick.inputs["Bias"].default_value = 0.0
    brick.inputs["Brick Width"].default_value = size[0]
    brick.inputs["Row Height"].default_value = size[1]
    nt.links.new(coord.outputs["Object"], brick.inputs["Vector"])
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 1.6
    noise.inputs["Detail"].default_value = 8
    noise.inputs["Distortion"].default_value = 0.6
    nt.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
    mix.inputs["Factor"].default_value = 0.25
    nt.links.new(brick.outputs["Color"], mix.inputs["A"])
    nt.links.new(noise.outputs["Color"], mix.inputs["B"])
    colour = mix.outputs["Result"]
    if vein:
        colour = _veins(nt, coord.outputs["Object"], colour, vein, vein_strength)
    nt.links.new(colour, bsdf.inputs["Base Color"])
    r = nt.nodes.new("ShaderNodeMapRange")
    r.inputs["To Min"].default_value, r.inputs["To Max"].default_value = rough, 0.7
    nt.links.new(brick.outputs["Fac"], r.inputs["Value"])
    nt.links.new(r.outputs["Result"], bsdf.inputs["Roughness"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.6
    return mat


TEXTURES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "textures")
MODELS = os.path.join(os.path.dirname(TEXTURES), "models")


def _sock(sockets, name):
    """The enabled socket of that name: a Mix node carries one A and one B per data type, only one of them live."""
    for s in sockets:
        if s.name == name and getattr(s, "enabled", True):
            return s
    return sockets[name]


def slab_image_material(name, spec, project):
    """A finish laid from a photo of the real tile (render/textures/), one image per slab.

    `project` is "xy" for a floor, "wall" for wall slabs (along whichever horizontal axis the wall faces, and up in
    z), or "box" for a continuous stone with no joints (stair treads, their noses and the landing).
    spec keys: file (under render/textures/), size (the slab, m), texSize (the ground one image covers, m; default the
    slab), offset (true: the image is seamless and each slab starts it at a random point; false: the image fills the slab
    exactly), flip (each slab mirrors the image at random across and/or along, as real slabs differ), grout (colour),
    groutSize (m), rough, gain (a colour multiplier, a number or linear RGB, to tune without re-preparing the image),
    origin ([along, up] for a wall, [x, y] for a floor, plan metres: where a joint falls; default the plan's origin)."""
    path = os.path.join(TEXTURES, spec["file"])
    if not os.path.exists(path):
        raise InteriorError(f"interior: tile texture {spec['file']} is not in render/textures/")
    mat, nt, bsdf = materials._new(name)
    img_node = nt.nodes.new("ShaderNodeTexImage")
    img_node.image = bpy.data.images.load(path, check_existing=True)
    img_node.interpolation = "Cubic"
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(coord.outputs["Object"], sep.inputs[0])

    def math(op, a, b=None, c=None):
        m = nt.nodes.new("ShaderNodeMath")
        m.operation = op
        for i, v in enumerate((a, b, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                m.inputs[i].default_value = v
            else:
                nt.links.new(v, m.inputs[i])
        return m.outputs[0]

    gain = spec.get("gain", 1.0)
    gain = (gain, gain, gain) if isinstance(gain, (int, float)) else tuple(gain)
    rough = spec.get("rough", 0.2)
    tex = spec.get("texSize") or spec.get("size") or [1.0, 1.0]
    if project == "box":
        # one continuous stone: the image repeats seamlessly, projected from whichever side a face looks to
        img_node.projection, img_node.projection_blend, img_node.extension = "BOX", 0.2, "REPEAT"
        scale = nt.nodes.new("ShaderNodeVectorMath")
        scale.operation = "MULTIPLY"
        scale.inputs[1].default_value = (1 / tex[0], 1 / tex[1], 1 / tex[0])
        nt.links.new(coord.outputs["Object"], scale.inputs[0])
        nt.links.new(scale.outputs[0], img_node.inputs["Vector"])
        tint = nt.nodes.new("ShaderNodeMix")
        tint.data_type, tint.blend_type = "RGBA", "MULTIPLY"
        _sock(tint.inputs, "Factor").default_value = 1.0
        nt.links.new(img_node.outputs["Color"], _sock(tint.inputs, "A"))
        _sock(tint.inputs, "B").default_value = (*gain, 1)
        nt.links.new(_sock(tint.outputs, "Result"), bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Specular IOR Level"].default_value = 0.6
        return mat

    if project == "xy":
        pu, pv = sep.outputs["X"], sep.outputs["Y"]
    else:
        # a wall facing along x runs along y: take y there, x elsewhere, and z up the wall
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        nsep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(geo.outputs["Normal"], nsep.inputs[0])
        facing_x = math("GREATER_THAN", math("ABSOLUTE", nsep.outputs["X"]), 0.5)
        pu = math("MULTIPLY_ADD", math("SUBTRACT", sep.outputs["Y"], sep.outputs["X"]), facing_x, sep.outputs["X"])
        pv = sep.outputs["Z"]
    if spec.get("origin"):
        pu, pv = math("SUBTRACT", pu, spec["origin"][0]), math("SUBTRACT", pv, spec["origin"][1])
    size = spec["size"]
    wrap = spec.get("offset", False)
    img_node.extension = "REPEAT" if wrap else "EXTEND"
    # the slab a point lies in, and where in it (0..1 each way)
    fu, fv = math("DIVIDE", pu, size[0]), math("DIVIDE", pv, size[1])
    cu, cv = math("FLOOR", fu), math("FLOOR", fv)
    lu, lv = math("SUBTRACT", fu, cu), math("SUBTRACT", fv, cv)

    def rand(seed):
        cell = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(cu, cell.inputs["X"])
        nt.links.new(cv, cell.inputs["Y"])
        cell.inputs["Z"].default_value = seed
        wn = nt.nodes.new("ShaderNodeTexWhiteNoise")
        wn.noise_dimensions = "3D"
        nt.links.new(cell.outputs[0], wn.inputs["Vector"])
        rs = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(wn.outputs["Color"], rs.inputs[0])
        return rs.outputs["X"], rs.outputs["Y"], rs.outputs["Z"]

    r1, r2, r3 = rand(0.37)
    if spec.get("flip", True):
        for_u, for_v = math("GREATER_THAN", r1, 0.5), math("GREATER_THAN", r2, 0.5)
        # l' = l + f(1 - 2l): mirrored where f is 1
        lu = math("MULTIPLY_ADD", lu, math("MULTIPLY_ADD", for_u, -2.0, 1.0), for_u)
        lv = math("MULTIPLY_ADD", lv, math("MULTIPLY_ADD", for_v, -2.0, 1.0), for_v)
    tu = math("MULTIPLY", lu, size[0] / tex[0])
    tv = math("MULTIPLY", lv, size[1] / tex[1])
    if wrap:
        s1, s2, _ = rand(5.71)
        tu, tv = math("ADD", tu, s1), math("ADD", tv, s2)
    uv = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(tu, uv.inputs["X"])
    nt.links.new(tv, uv.inputs["Y"])
    nt.links.new(uv.outputs[0], img_node.inputs["Vector"])
    # a hairline joint: the distance to the slab's nearest edge, in metres
    du = math("MULTIPLY", math("MINIMUM", lu, math("SUBTRACT", 1.0, lu)), size[0])
    dv = math("MULTIPLY", math("MINIMUM", lv, math("SUBTRACT", 1.0, lv)), size[1])
    g = spec.get("groutSize", 0.003)
    edge = nt.nodes.new("ShaderNodeMapRange")
    edge.inputs["From Min"].default_value, edge.inputs["From Max"].default_value = g * 0.3, g * 0.6
    edge.inputs["To Min"].default_value, edge.inputs["To Max"].default_value = 0.0, 1.0
    nt.links.new(math("MINIMUM", du, dv), edge.inputs["Value"])
    face = edge.outputs["Result"]  # 1 on the slab, 0 in the joint
    tint = nt.nodes.new("ShaderNodeMix")
    tint.data_type, tint.blend_type = "RGBA", "MULTIPLY"
    _sock(tint.inputs, "Factor").default_value = 1.0
    nt.links.new(img_node.outputs["Color"], _sock(tint.inputs, "A"))
    _sock(tint.inputs, "B").default_value = (*gain, 1)
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    nt.links.new(face, _sock(mix.inputs, "Factor"))
    _sock(mix.inputs, "A").default_value = (*spec.get("grout", (0.2, 0.19, 0.18)), 1)
    nt.links.new(_sock(tint.outputs, "Result"), _sock(mix.inputs, "B"))
    nt.links.new(_sock(mix.outputs, "Result"), bsdf.inputs["Base Color"])
    r = nt.nodes.new("ShaderNodeMapRange")
    r.inputs["To Min"].default_value, r.inputs["To Max"].default_value = 0.7, rough
    nt.links.new(face, r.inputs["Value"])
    nt.links.new(r.outputs["Result"], bsdf.inputs["Roughness"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.4, 0.001
    nt.links.new(face, bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.6
    return mat


def wood_floor_material(name, a, b, rough=0.38, plank=(2.0, 0.19)):
    """Wide engineered-oak planks: each board its own tone, long grain streaks, a satin lacquer."""
    mat, nt, bsdf = materials._new(name)
    coord = nt.nodes.new("ShaderNodeTexCoord")
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset, brick.offset_frequency, brick.squash = 0.37, 2, 1.0
    brick.inputs["Color1"].default_value = (*a, 1)
    brick.inputs["Color2"].default_value = (*b, 1)
    brick.inputs["Mortar"].default_value = (a[0] * 0.35, a[1] * 0.35, a[2] * 0.35, 1)
    brick.inputs["Mortar Size"].default_value = 0.0015
    brick.inputs["Mortar Smooth"].default_value = 0.2
    brick.inputs["Bias"].default_value = 0.0
    brick.inputs["Brick Width"].default_value, brick.inputs["Row Height"].default_value = plank
    nt.links.new(coord.outputs["Object"], brick.inputs["Vector"])
    stretch = nt.nodes.new("ShaderNodeMapping")
    stretch.inputs["Scale"].default_value = (1.2, 55.0, 55.0)  # grain runs along the board (x)
    nt.links.new(coord.outputs["Object"], stretch.inputs["Vector"])
    grain = nt.nodes.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value = 1.0
    grain.inputs["Detail"].default_value = 7.0
    grain.inputs["Distortion"].default_value = 0.4
    nt.links.new(stretch.outputs[0], grain.inputs["Vector"])
    shaded = _scale_colour(nt, brick.outputs["Color"], grain.outputs["Fac"], 0.3, 0.7, 0.78, 1.08)
    nt.links.new(shaded, bsdf.inputs["Base Color"])
    r = nt.nodes.new("ShaderNodeMapRange")
    r.inputs["To Min"].default_value, r.inputs["To Max"].default_value = rough, 0.75
    nt.links.new(brick.outputs["Fac"], r.inputs["Value"])
    nt.links.new(r.outputs["Result"], bsdf.inputs["Roughness"])
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value, b.inputs["Distance"].default_value = 0.12, 0.001
    nt.links.new(grain.outputs["Fac"], b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Coat Weight"].default_value = 0.2
    bsdf.inputs["Coat Roughness"].default_value = 0.25
    return mat


def marble_material(name, base, vein, rough=0.1, strength=0.85):
    """Polished ivory stone with bold grey-gold veins, for counters and splashbacks."""
    mat, nt, bsdf = materials._new(name)
    coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.0, 1.0, 1.0)
    nt.links.new(coord.outputs["Object"], mapping.inputs["Vector"])
    start = nt.nodes.new("ShaderNodeRGB")
    start.outputs[0].default_value = (*base, 1)
    colour = _veins(nt, mapping.outputs[0], start.outputs[0], vein, strength, scale=1.6, sharp=0.05)
    nt.links.new(colour, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Specular IOR Level"].default_value = 0.7
    bsdf.inputs["Coat Weight"].default_value = 0.3
    bsdf.inputs["Coat Roughness"].default_value = 0.08
    return mat


def fabric_material(name, color, rough=0.9, weave=90.0):
    """A woven linen wallcovering: fine crossing threads, a soft sheen and tiny slubs, with a gentle bump."""
    mat, nt, bsdf = materials._new(name)
    coord = nt.nodes.new("ShaderNodeTexCoord")
    warp = nt.nodes.new("ShaderNodeMapping")
    warp.inputs["Scale"].default_value = (weave, weave, 2.0)  # threads running up the wall
    nt.links.new(coord.outputs["Object"], warp.inputs["Vector"])
    weft = nt.nodes.new("ShaderNodeMapping")
    weft.inputs["Scale"].default_value = (2.0, 2.0, weave)  # and across it
    nt.links.new(coord.outputs["Object"], weft.inputs["Vector"])
    a = nt.nodes.new("ShaderNodeTexNoise")
    a.inputs["Scale"].default_value, a.inputs["Detail"].default_value = 1.0, 3.0
    nt.links.new(warp.outputs[0], a.inputs["Vector"])
    b = nt.nodes.new("ShaderNodeTexNoise")
    b.inputs["Scale"].default_value, b.inputs["Detail"].default_value = 1.0, 3.0
    nt.links.new(weft.outputs[0], b.inputs["Vector"])
    both = nt.nodes.new("ShaderNodeMath")
    both.operation = "ADD"
    nt.links.new(a.outputs["Fac"], both.inputs[0])
    nt.links.new(b.outputs["Fac"], both.inputs[1])
    base = nt.nodes.new("ShaderNodeRGB")
    base.outputs[0].default_value = (*color, 1)
    shaded = _scale_colour(nt, base.outputs[0], both.outputs[0], 0.6, 1.4, 0.8, 1.15)
    nt.links.new(shaded, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Sheen Weight"].default_value = 0.35
    bsdf.inputs["Sheen Roughness"].default_value = 0.4
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.35, 0.002
    nt.links.new(both.outputs[0], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def wall_tile_material(name, a, b, grout, size, rough=0.2, vein=None, vein_strength=0.45):
    """Wall tile: the brick pattern runs along whichever horizontal axis the wall faces, and up in z."""
    mat, nt, bsdf = materials._new(name)
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(coord.outputs["Object"], sep.inputs[0])
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    nsep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Normal"], nsep.inputs[0])
    absx = nt.nodes.new("ShaderNodeMath")
    absx.operation = "ABSOLUTE"
    nt.links.new(nsep.outputs["X"], absx.inputs[0])
    facing_x = nt.nodes.new("ShaderNodeMath")
    facing_x.operation = "GREATER_THAN"
    facing_x.inputs[1].default_value = 0.5
    nt.links.new(absx.outputs[0], facing_x.inputs[0])
    on_x = nt.nodes.new("ShaderNodeCombineXYZ")  # a wall facing along x runs along y
    nt.links.new(sep.outputs["Y"], on_x.inputs["X"])
    nt.links.new(sep.outputs["Z"], on_x.inputs["Y"])
    on_y = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(sep.outputs["X"], on_y.inputs["X"])
    nt.links.new(sep.outputs["Z"], on_y.inputs["Y"])
    vec = nt.nodes.new("ShaderNodeMix")
    vec.data_type = "VECTOR"
    nt.links.new(facing_x.outputs[0], vec.inputs["Factor"])
    nt.links.new(on_y.outputs[0], vec.inputs["A"])
    nt.links.new(on_x.outputs[0], vec.inputs["B"])
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.0
    brick.squash = 1.0
    brick.inputs["Color1"].default_value = (*a, 1)
    brick.inputs["Color2"].default_value = (*b, 1)
    brick.inputs["Mortar"].default_value = (*grout, 1)
    brick.inputs["Mortar Size"].default_value = 0.003
    brick.inputs["Mortar Smooth"].default_value = 0.1
    brick.inputs["Brick Width"].default_value = size[0]
    brick.inputs["Row Height"].default_value = size[1]
    nt.links.new(vec.outputs["Result"], brick.inputs["Vector"])
    colour = brick.outputs["Color"]
    if vein:
        colour = _veins(nt, coord.outputs["Object"], colour, vein, vein_strength, scale=1.2)
    nt.links.new(colour, bsdf.inputs["Base Color"])
    r = nt.nodes.new("ShaderNodeMapRange")
    r.inputs["To Min"].default_value, r.inputs["To Max"].default_value = rough, 0.7
    nt.links.new(brick.outputs["Fac"], r.inputs["Value"])
    nt.links.new(r.outputs["Result"], bsdf.inputs["Roughness"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.6
    return mat


def veneer_material(name, a, b, rough=0.42, coat=0.12):
    """Flush timber veneer for doors, panelling and joinery: a long vertical grain, a slow drift between two tones and
    a satin finish."""
    mat, nt, bsdf = materials._new(name)
    coord = nt.nodes.new("ShaderNodeTexCoord")
    stretch = nt.nodes.new("ShaderNodeMapping")
    stretch.inputs["Scale"].default_value = (60.0, 60.0, 1.4)  # grain runs up the panel (z)
    nt.links.new(coord.outputs["Object"], stretch.inputs["Vector"])
    grain = nt.nodes.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value = 1.0
    grain.inputs["Detail"].default_value = 7.0
    grain.inputs["Distortion"].default_value = 0.5
    nt.links.new(stretch.outputs[0], grain.inputs["Vector"])
    drift = nt.nodes.new("ShaderNodeTexNoise")
    drift.inputs["Scale"].default_value = 0.7
    drift.inputs["Detail"].default_value = 2.0
    nt.links.new(coord.outputs["Object"], drift.inputs["Vector"])
    tone = nt.nodes.new("ShaderNodeMix")
    tone.data_type = "RGBA"
    nt.links.new(drift.outputs["Fac"], tone.inputs["Factor"])
    tone.inputs["A"].default_value = (*a, 1)
    tone.inputs["B"].default_value = (*b, 1)
    shaded = _scale_colour(nt, tone.outputs["Result"], grain.outputs["Fac"], 0.3, 0.7, 0.8, 1.08)
    nt.links.new(shaded, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Specular IOR Level"].default_value = 0.45
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Coat Roughness"].default_value = 0.3
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.08, 0.001
    nt.links.new(grain.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def travertine_material(name, a, b, pore, rough=0.42):
    """Vein-cut travertine: soft horizontal strata in two warm tones, and small dark pores stretched along them."""
    mat, nt, bsdf = materials._new(name)
    coord = nt.nodes.new("ShaderNodeTexCoord")
    # irregular strata: noise stretched hard along the bed, so bands vary in width and fade in and out (a wave
    # texture repeats at one pitch and reads as fluting); a broader, softer layer drifts the tone between cuts
    def streaks(stretch, scale, detail):
        m = nt.nodes.new("ShaderNodeMapping")
        m.inputs["Scale"].default_value = stretch
        nt.links.new(coord.outputs["Object"], m.inputs["Vector"])
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = 0.62
        nt.links.new(m.outputs[0], n.inputs["Vector"])
        return n
    strata = streaks((0.06, 0.06, 7.0), 3.0, 10.0)
    fine = streaks((0.2, 0.2, 2.0), 1.4, 4.0)
    both = nt.nodes.new("ShaderNodeMix")
    both.data_type = "FLOAT"
    both.inputs["Factor"].default_value = 0.35
    nt.links.new(strata.outputs["Fac"], both.inputs["A"])
    nt.links.new(fine.outputs["Fac"], both.inputs["B"])
    # noise sits around 0.5: stretch it so both tones actually show
    contrast = nt.nodes.new("ShaderNodeMapRange")
    contrast.inputs["From Min"].default_value, contrast.inputs["From Max"].default_value = 0.36, 0.64
    nt.links.new(both.outputs["Result"], contrast.inputs["Value"])
    tone = nt.nodes.new("ShaderNodeMix")
    tone.data_type = "RGBA"
    nt.links.new(contrast.outputs["Result"], tone.inputs["Factor"])
    tone.inputs["A"].default_value = (*a, 1)
    tone.inputs["B"].default_value = (*b, 1)
    # pores: small cells, flattened so they run with the strata
    squash = nt.nodes.new("ShaderNodeMapping")
    squash.inputs["Scale"].default_value = (1.0, 1.0, 4.0)
    nt.links.new(coord.outputs["Object"], squash.inputs["Vector"])
    cells = nt.nodes.new("ShaderNodeTexVoronoi")
    cells.inputs["Scale"].default_value = 26.0
    nt.links.new(squash.outputs[0], cells.inputs["Vector"])
    holes = nt.nodes.new("ShaderNodeMapRange")
    holes.inputs["From Min"].default_value, holes.inputs["From Max"].default_value = 0.0, 0.07
    holes.inputs["To Min"].default_value, holes.inputs["To Max"].default_value = 0.7, 0.0
    nt.links.new(cells.outputs["Distance"], holes.inputs["Value"])
    dark = nt.nodes.new("ShaderNodeMix")
    dark.data_type = "RGBA"
    nt.links.new(holes.outputs["Result"], dark.inputs["Factor"])
    nt.links.new(tone.outputs["Result"], dark.inputs["A"])
    dark.inputs["B"].default_value = (*pore, 1)
    nt.links.new(dark.outputs["Result"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Specular IOR Level"].default_value = 0.5
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.25, 0.002
    bump.invert = True
    nt.links.new(holes.outputs["Result"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


class Palette:
    """The materials a finished room uses, made once per run from the config's palette."""

    def __init__(self, cfg):
        p = cfg["palette"]
        self.cfg = p
        self.wall_tiles_cfg = cfg.get("wallTiles", {})
        self.wall = plain("paint-wall", p["wall"], 0.88, bump=0.05, spec=0.3, wash=p.get("wash", 0.07))
        self.ceiling = plain("paint-ceiling", p["ceiling"], 0.95, bump=0.02, spec=0.2, wash=0.02)
        self.trim = plain("paint-trim", p["trim"], 0.4, spec=0.5)
        # a slim dark skirting reads as a shadow line at the foot of the wall
        self.skirt = plain("skirting", p.get("skirting", [0.1, 0.09, 0.08]), 0.45, spec=0.4)
        self._named = {}
        metal = p.get("metal")  # one metal for every handle, rail, tap and trim; brass unless the palette names another
        if metal:
            self.brass = plain("metal-finish", metal["color"], metal.get("rough", 0.35), spec=0.6, metal=1.0)
        else:
            self.brass = plain("brass", p.get("brass", [0.86, 0.62, 0.3]), 0.26, spec=0.8, metal=1.0)
        self.led = plain("ceiling-led", (1, 0.7, 0.4), 0.5, emission=(tuple(p["cove"]), p.get("coveGlow", 10.0)))
        self.downlight = plain("downlight", (1, 0.9, 0.8), 0.4, emission=(tuple(p["downlight"]), p.get("downlightGlow", 40.0)))
        self.dark = plain("backer-dark", (0.06, 0.055, 0.05), 0.7)
        self.metal = self.brass  # door levers
        self.door = self.named(p.get("door", "walnut"))
        self.stone = materials.get("travertine")
        self.slat = self.named(p.get("slat", "walnut"))
        self.base = plain("cabinet-base", p.get("base", [0.055, 0.05, 0.046]), 0.42, spec=0.5)  # matte charcoal-bronze
        self.upper = self.named(p.get("upper", "walnut"))
        self.vanity = self.named(p.get("vanity", "walnut"))
        self.wardrobe = self.named(p.get("wardrobe", "oak-fluted"))
        m = p.get("marble", {})
        self.counter = marble_material("counter-marble", m.get("base", [0.84, 0.81, 0.76]), m.get("vein", [0.42, 0.37, 0.31]))
        self.ceramic = plain("ceramic", [0.9, 0.9, 0.88], 0.12, spec=0.6, coat=0.4)
        self.steel = self.brass  # taps and rails
        self.basin = plain("basin-steel", [0.7, 0.68, 0.64], 0.22, spec=0.8, metal=1.0)  # brushed steel sink bowl
        self.fabric = fabric_material("wallcovering", p.get("fabric", [0.5, 0.43, 0.36]))
        self.feature_stone = marble_material("feature-stone", p.get("featureStone", [0.64, 0.59, 0.52]), [0.33, 0.28, 0.23],
                                             rough=0.2, strength=0.6)
        self.mirror = plain("mirror", [0.8, 0.8, 0.8], 0.02, spec=1.0, metal=1.0)
        self.glass = materials.get("glass-clear")
        t = p.get("stairTread")
        if t and t.get("kind") == "image":  # a photo of the real stone, laid continuous (no joints) on treads and landing
            self.stair_tread = slab_image_material("stair-tread", t, t.get("project", "box"))
        elif t:
            self.stair_tread = tile_material("stair-tread", t["a"], t["b"], t["grout"], t["size"], t.get("rough", 0.2),
                                             vein=t.get("vein"), vein_strength=t.get("veinStrength", 0.4))
        else:
            self.stair_tread = tile_material("stair-tread", [0.56, 0.5, 0.43], [0.6, 0.54, 0.47], [0.25, 0.22, 0.19], [1.2, 0.3], 0.2,
                                             vein=[0.4, 0.35, 0.29], vein_strength=0.4)
        self._floors = {}
        self._wall_tiles = {}
        self._paints = {}
        self._papers = {}

    def named(self, key):
        """A material by name: a veneer or stone defined in the palette (`woods`, `stones`), else a texture tag."""
        if key not in self._named:
            wood = self.cfg.get("woods", {}).get(key)
            stone = self.cfg.get("stones", {}).get(key)
            paint = self.cfg.get("paints", {}).get(key)  # a plain lacquer or metal
            if paint:
                self._named[key] = plain(f"paint-{key}", paint["color"], paint.get("rough", 0.4), spec=paint.get("spec", 0.5),
                                         coat=paint.get("coat", 0.0), metal=paint.get("metal", 0.0))
            elif stone and stone.get("kind") == "image":  # a photo of the stone, laid continuous
                self._named[key] = slab_image_material(f"stone-{key}", stone, stone.get("project", "box"))
            elif wood:
                self._named[key] = veneer_material(f"veneer-{key}", wood["a"], wood["b"], wood.get("rough", 0.42), wood.get("coat", 0.12))
            elif stone and stone.get("kind") == "travertine":
                self._named[key] = travertine_material(f"stone-{key}", stone["a"], stone["b"], stone["pore"], stone.get("rough", 0.42))
            elif stone:
                self._named[key] = marble_material(f"stone-{key}", stone["base"], stone["vein"], stone.get("rough", 0.2),
                                                   stone.get("strength", 0.6))
            else:
                self._named[key] = materials.get(key)
        return self._named[key]

    def wall_for(self, room):
        """The finish of a room's walls as (panels, plain): `plain` paints the reveals, casings, returns and panelling, which
        a pattern must not wrap round. With no `wall` in the room's spec both are the palette's one wall colour, as before.
        `wall` is a paint colour (linear RGB), or {"paper": key} for a wallpaper from the palette's `papers`."""
        w = room.spec.get("wall")
        if w is None:
            return self.wall, self.wall
        if isinstance(w, dict):
            cfg = self.cfg["papers"][w["paper"]]
            key = f"{room.level['id']}/{room.id}"
            if key not in self._papers:
                axes = [(abs(e.u.x) < 1e-6) or (abs(e.u.y) < 1e-6) for e in room.edges]
                if not all(axes):
                    raise ValueError(f"interior: room {room.id} has a wallpaper but walls that are not on an axis")
                origin = (min(e.A.x for e in room.edges), min(e.A.y for e in room.edges))
                plain_mat = self._paints.setdefault(("paper", w["paper"]), plain(f"paint-{w['paper']}", cfg["ground"], 0.88, bump=0.05,
                                                                                spec=0.3, wash=self.cfg.get("wash", 0.07)))
                self._papers[key] = (wallpaper.material(f"paper-{room.level['id']}-{room.id}", cfg, origin, room.floor_z), plain_mat)
            return self._papers[key]
        key = tuple(w)
        if key not in self._paints:
            self._paints[key] = plain("paint-room", list(w), 0.88, bump=0.05, spec=0.3, wash=self.cfg.get("wash", 0.07))
        return self._paints[key], self._paints[key]

    def wall_tile(self, key):
        if key not in self._wall_tiles:
            f = self.wall_tiles_cfg[key]
            if f.get("kind") == "image":
                self._wall_tiles[key] = slab_image_material(f"walltile-{key}", f, "wall")
                return self._wall_tiles[key]
            self._wall_tiles[key] = wall_tile_material(f"walltile-{key}", f["a"], f["b"], f["grout"], f["size"], f.get("rough", 0.2),
                                                       vein=f.get("vein"), vein_strength=f.get("veinStrength", 0.45))
        return self._wall_tiles[key]

    @property
    def oven_glass(self):
        """Black glass for built-in oven fronts, made on first use only, so a house without ovens builds as before."""
        if not hasattr(self, "_oven_glass"):
            self._oven_glass = plain("oven-glass", [0.012, 0.012, 0.014], 0.04, spec=0.6, coat=0.5)
        return self._oven_glass

    @property
    def cabinet_led(self):
        """The light lines inside glass-fronted cupboards, made on first use only."""
        if not hasattr(self, "_cabinet_led"):
            self._cabinet_led = plain("cabinet-led", (1, 0.8, 0.55), 0.5, emission=((1.0, 0.74, 0.46), self.cfg.get("cabinetGlow", 30.0)))
        return self._cabinet_led

    @property
    def spot_trim(self):
        """The white trim round a spotlight (spotTrim), made on first use only."""
        if not hasattr(self, "_spot_trim"):
            self._spot_trim = plain("spot-trim", [0.8, 0.79, 0.77], 0.5, spec=0.3)
        return self._spot_trim

    @property
    def satin(self):
        """Satin steel for the room doors' levers (roomDoors), made on first use only."""
        if not hasattr(self, "_satin"):
            self._satin = plain("satin-steel", [0.62, 0.61, 0.6], 0.3, spec=0.8, metal=1.0)
        return self._satin

    def appliance(self, key):
        """A material of the modelled appliances (appliances.py), made on first use only."""
        made = self.__dict__.setdefault("_appliances", {})
        if key not in made:
            made[key] = {
                "black-glass": lambda: self.oven_glass,
                "steel": lambda: self.satin,
                "smoked-glass": lambda: self.glass,
                "steel-dark": lambda: plain("appliance-steel-dark", [0.16, 0.155, 0.15], 0.35, spec=0.6, metal=1.0),
                "alu": lambda: plain("appliance-alu", [0.5, 0.5, 0.49], 0.42, spec=0.6, metal=1.0),
                "iron": lambda: plain("appliance-iron", [0.018, 0.018, 0.019], 0.55, spec=0.4),
                "enamel": lambda: plain("appliance-enamel", [0.03, 0.03, 0.032], 0.35, spec=0.5),
                "white": lambda: plain("appliance-white", [0.7, 0.685, 0.66], 0.16, spec=0.5, coat=0.4),
                "copper": lambda: plain("appliance-copper", [0.62, 0.36, 0.22], 0.3, spec=0.7, metal=1.0),
                "oven-lamp": lambda: plain("appliance-oven-lamp", [1.0, 0.8, 0.55], 0.5, emission=((1.0, 0.72, 0.42), 6.0)),
            }[key]()
        return made[key]

    def floor(self, key):
        if key not in self._floors:
            f = self.cfg["floors"][key]
            if f.get("kind") == "herringbone":  # laid from the plan origin, so every room's floor is one continuous pattern
                self._floors[key] = wallpaper.material(f"floor-{key}", f, (0.0, 0.0), 0.0, floor=True)
            elif f.get("kind") == "image":  # a photo of the real tile, one image per slab
                self._floors[key] = slab_image_material(f"floor-{key}", f, "xy")
            elif f.get("kind") == "wood":
                self._floors[key] = wood_floor_material(f"floor-{key}", f["a"], f["b"], f.get("rough", 0.38), tuple(f.get("size", (2.0, 0.19))))
            else:
                self._floors[key] = tile_material(f"floor-{key}", f["a"], f["b"], f["grout"], f["size"], f.get("rough", 0.14),
                                                  vein=f.get("vein"), vein_strength=f.get("veinStrength", 0.5))
        return self._floors[key]


# ---------------------------------------------------------------- rooms
class Edge:
    """One side of a room's outline: the wall pieces along it and the finished face a person sees."""

    def __init__(self, p, q, walls, clear_cladding=False):
        self.p, self.q = p, q
        self.u = (q - p).normalized()
        self.n = Vector((-self.u.y, self.u.x))  # into the room (outlines are counter-clockwise)
        self.pieces = []
        for w in walls:
            a, b = v2(w["from"]), v2(w["to"])
            if dist_to_line(a, p, self.u) < 0.03 and dist_to_line(b, p, self.u) < 0.03:
                s0, s1 = sorted(((a - p).dot(self.u), (b - p).dot(self.u)))
                if min(s1, (q - p).length) - max(s0, 0) > 0.05:
                    self.pieces.append(w)
        self.open = not self.pieces  # no wall on this side: the room runs on into the next
        self.thickness = max((w["thickness"] for w in self.pieces), default=0.0)
        # the point on the finished face nearest the edge's start, and the offset of that face from the centreline
        self.face = (self.thickness / 2 + SKIN) if self.pieces else 0.0
        # a wall in a cladding material has a skin twice as thick on both sides (geometry.build), which covers the tiles laid
        # on it; `clearCladding` (off by default) sets the room's finished face out past it
        if clear_cladding and any(w["material"] in geometry.CLADDING for w in self.pieces):
            self.face += SKIN
        self.start = p + self.n * self.face
        self.length = (q - p).length
        self.A = self.start
        self.B = q + self.n * self.face


class Room:
    def __init__(self, design, li, room, cfg):
        from .util import ccw
        self.design, self.li, self.data, self.id = design, li, room, room["id"]
        self.level = design["levels"][li]
        self.type = room["type"]
        if self.type not in cfg["roomTypes"]:
            print(f"interior: room {room['id']} ({self.type}) has no roomTypes entry and falls back to default")
        spec = dict(cfg["roomTypes"].get(self.type, cfg["roomTypes"]["default"]))
        spec.update(cfg.get("rooms", {}).get(self.id, {}))
        spec.update(cfg.get("rooms", {}).get(f"{self.level['id']}/{self.id}", {}))  # ids can repeat across levels
        self.spec = spec
        self.exterior = spec.get("finish") == "exterior"
        self.floor_z = self.level["slab"]["top"]
        above = design["levels"][li + 1] if li + 1 < len(design["levels"]) else None
        self.above = above
        self.ceil_z = above["slab"]["bottom"] if above else self.level["elevation"] + self.level["height"]
        # The structure hangs beams under the slab. A flush false ceiling at their soffit hides them, so every room
        # has one flat ceiling and no beam crosses it.
        self.flush = False
        beams = geometry.beams(self.level, above) if above else []
        if beams and not cfg.get("exposeBeams"):
            self.ceil_z = min(self.ceil_z, min(b["bottom"] for b in beams) - SKIN - 0.006)
            self.flush = True
        # a room tucked under a stair landing has its ceiling where its walls stop, below the flight
        self.low = bool(spec.get("ceilingHeight"))
        if self.low:
            self.ceil_z = self.floor_z + spec["ceilingHeight"]
            self.flush = True
        pts = [v2(p) for p in ccw(room["outline"])]
        clear = bool(spec.get("clearCladding"))
        self.edges = [Edge(pts[i], pts[(i + 1) % len(pts)], self.level["walls"], clear) for i in range(len(pts))]
        for i, e in enumerate(self.edges):
            prev = self.edges[i - 1]
            e.A = line_hit(prev.start, prev.u, e.start, e.u)
        for i, e in enumerate(self.edges):
            e.B = self.edges[(i + 1) % len(self.edges)].A
            e.length = (e.B - e.A).length
        self.inner = [e.A for e in self.edges]  # the finished room, counter-clockwise
        xs, ys = [p.x for p in self.inner], [p.y for p in self.inner]
        self.bounds = (min(xs), max(xs), min(ys), max(ys))
        self.area = abs(sum(self.inner[i].x * self.inner[i - 1].y - self.inner[i - 1].x * self.inner[i].y for i in range(len(self.inner)))) / 2

    def contains(self, pt):
        return inside(pt, self.inner)

    def overlaps(self, hole):
        """Whether a hole in a slab (plan polygon) lies in this room, even when it runs up to the room's wall."""
        h = [Vector(p) for p in hole]
        centre = Vector((sum(p.x for p in h) / len(h), sum(p.y for p in h) / len(h)))
        return inside(centre, self.inner) or any(inside(p, self.inner) for p in h) or any(inside(c, h) for c in self.inner)

    def ceiling_holes(self):
        """Holes in the slab above that fall in this room: the stairwell and the sky court"""
        if not self.above or self.low:
            return []
        slab = self.above["slab"]
        holes = [hole for poly in slab["polygons"] for hole in poly["holes"] if self.overlaps(hole)]
        # a double-height void that runs out to the slab's edge is a notch in its outline, not a hole in it: it still
        # opens this room's ceiling (only the 2 Kanal lounge has one; every other void is a true hole, listed above)
        every = [hole for poly in slab["polygons"] for hole in poly["holes"]]
        for v in fitout.notched_voids(slab.get("voids", []), every):
            if self.overlaps(v["outline"]):
                holes.append(v["outline"])
        return holes

    def floor_holes(self):
        return [hole for poly in self.level["slab"]["polygons"] for hole in poly["holes"] if self.overlaps(hole)]

    # ---- how far a wall stretch really reaches (a wall can stop short of the ceiling: the one under a stair landing)
    def wall_spans(self, e, solid_only=False):
        """The wall pieces along edge e as (s0, s1, top), s measured from e.A."""
        out = []
        for w in e.pieces:
            if solid_only and w["part"] != "solid":
                continue
            a, b = v2(w["from"]), v2(w["to"])
            s0, s1 = sorted(((a - e.A).dot(e.u), (b - e.A).dot(e.u)))
            s0, s1 = max(s0, 0.0), min(s1, e.length)
            if s1 > s0:
                out.append((s0, s1, w["top"]))
        return out

    def ceiling_line_dead(self, e):
        """Runs (s0, s1) of edge e where a light line at the ceiling edge must not run: no full-height wall behind it, or
        no ceiling (a stairwell or void in the slab above)."""
        cache = self.__dict__.setdefault("_dead", {})
        key = id(e)
        if key not in cache:
            holes = [[tuple(p) for p in h] for h in self.ceiling_holes()]
            at = lambda s: tuple(e.A + e.u * s + e.n * 0.04)
            cache[key] = wallclip.dead_runs(e.length, self.wall_spans(e), self.ceil_z, at, holes)
        return cache[key]

    def ceiling_line_cutters(self, depth=0.08):
        """Plan rectangles over the dead runs of every edge, to cut out of a ceiling-edge strip."""
        polys = []
        for e in self.edges:
            for s0, s1 in self.ceiling_line_dead(e):
                a, b = e.A + e.u * s0, e.A + e.u * s1
                polys.append([tuple(a - e.n * 0.1), tuple(b - e.n * 0.1), tuple(b + e.n * depth), tuple(a + e.n * depth)])
        return polys


class Interior:
    def __init__(self, design, root, cfg):
        self.design, self.cfg = design, cfg
        self.root = collection("interior", root)
        self.palette = Palette(cfg)
        self.rooms = {}
        self.lights = []
        self._leaves, self._pulls, self._sills = set(), set(), set()  # (level id, opening id) already built
        self._leaves_open = set()  # doors built standing open (openDoors)
        self.featured = {}  # room id -> the wall edge carrying its feature wall
        for li, level in enumerate(design["levels"]):
            for room in level["rooms"]:
                if li < len(cfg["levels"]) and level["id"] in cfg["levels"]:
                    self.rooms[(level["id"], room["id"])] = Room(design, li, room, cfg)
        for room in self.rooms.values():
            self.build_room(room)
        for li, level in enumerate(design["levels"]):
            if level["id"] in cfg["levels"]:
                self.stairs(li, level)
        if cfg.get("voids"):
            for li, level in enumerate(design["levels"]):
                if level["id"] in cfg["levels"] and li + 1 < len(design["levels"]):
                    self.voids(li, level)

    def opt(self, room, key):
        """A style choice: the room type's (or the room's) own, else the design's `style` block, else the default in
        style.py. Every default is what the 5 Marla was built with, so a config that names none is unchanged."""
        return style.choice(self.cfg, room.spec, key)

    # ---- one room
    def build_room(self, room):
        col = collection(f"interior-{room.level['id']}-{room.id}", self.root)
        pal = self.palette
        spec = room.spec
        self.floor(room, col)
        if room.exterior:
            return
        self.walls(room, col)
        self.trim(room, col)
        self.structure(room, col)
        if spec.get("ceiling", "flat") != "none":
            self.ceiling(room, col)
        if spec.get("featureWall"):
            self.feature_wall(room, col)
        if spec.get("panelling"):
            self.panelling(room, col)
        self.fixtures(room, col)
        if spec.get("tiledBlocks"):
            self.tiled_blocks(room, col)
        ch = self.cfg.get("chimney")
        if ch and ch.get("room") == room.id and ch.get("level", room.level["id"]) == room.level["id"]:
            self.chimney(room, col)

    def floor(self, room, col):
        spec = room.spec
        if room.exterior:
            mat = materials.get(room.data.get("floor", "paving-stone"))
        else:
            mat = self.palette.floor(spec.get("floor", "light"))
        obj = prism_object(f"floor-{room.id}", [(p.x, p.y) for p in room.inner], [], room.floor_z - 0.002,
                           room.floor_z + FLOOR_T, mat, col, bevel=False, role="interior")
        holes = room.floor_holes()
        if holes:
            cut(obj, holes, room.floor_z - 0.1, room.floor_z + 0.1)

    def _unique_runs(self, e, z_lo, z_hi):
        """Each wall piece along edge e as (s0, s1, z0, z1, piece), clipped to z_lo..z_hi. With `mergeWallPieces` set,
        minus the stretches an earlier piece already covers at the same height: two exported walls can overlap where
        they meet (a thin and a thick wall, or a wall running past a column), and two coincident panels there render
        black in Cycles, each one's shadow rays hitting the other. Off by default, which keeps the 5 Marla as built."""
        merge = self.cfg.get("mergeWallPieces", False)
        done, out = [], []
        for w in e.pieces:
            a, b = v2(w["from"]), v2(w["to"])
            s0, s1 = sorted(((a - e.A).dot(e.u), (b - e.A).dot(e.u)))
            s0, s1 = max(s0, 0.0), min(s1, e.length)
            z0, z1 = max(w["bottom"], z_lo), min(w["top"], z_hi)
            if s1 - s0 < 0.01 or z1 - z0 < 0.01:
                continue
            runs = [(s0, s1)]
            for d0, d1, dz0, dz1 in (done if merge else []):
                if min(z1, dz1) - max(z0, dz0) < 0.01:
                    continue
                runs = [r for r0, r1 in runs for r in ((r0, min(r1, d0)), (max(r0, d1), r1)) if r[1] - r[0] >= 0.01]
            done.append((s0, s1, z0, z1))
            out += [(r0, r1, z0, z1, w) for r0, r1 in runs]
        return out

    def walls(self, room, col):
        panels, skirts = [], []
        shadow_gap = self.opt(room, "skirting") == "shadow-gap"
        # `openSeams: false`: no skirting where the floor is open, or it runs on as a line across the stairwell's wall
        wells = [[tuple(p) for p in h] for h in room.floor_holes()] if not self.cfg.get("openSeams", True) else []
        for e in room.edges:
            over = wallclip.hole_runs(e.length, lambda s, e=e: tuple(e.A + e.u * s + e.n * 0.04), wells) if wells else []
            for s0, s1, z0, z1, w in self._unique_runs(e, room.floor_z, room.ceil_z):
                panels.append(fbox(e.A, e.u, e.n, s0, s1, -0.003, 0.004, z0, z1))
                if w["bottom"] <= room.floor_z + 0.01:
                    for k0, k1 in wallclip.subtract(s0, s1, over) if over else [(s0, s1)]:
                        if shadow_gap:  # a flush dark reveal at the foot of the wall instead of a board
                            skirts.append(fbox(e.A, e.u, e.n, k0, k1, -0.003, 0.0045, room.floor_z + FLOOR_T, room.floor_z + FLOOR_T + 0.014))
                        else:
                            skirts.append(fbox(e.A, e.u, e.n, k0, k1, 0.0, 0.016, room.floor_z + FLOOR_T, room.floor_z + SKIRT_H + FLOOR_T))
        pal = self.palette
        tile_h = room.spec.get("wallTile")
        if tile_h == "full":  # slabs floor to ceiling
            tile_h = room.ceil_z - room.floor_z
        zones = room.spec.get("wallTileZones", [])
        if tile_h or zones:
            tiles, behind, zoned = [], [], {}
            # `wallTileBehindWc` (off by default) tiles the wall a WC backs onto in a second finish
            wc_walls = self._wc_walls(room) if room.spec.get("wallTileBehindWc") else set()
            top = room.floor_z + (tile_h or room.ceil_z - room.floor_z)
            for i, e in enumerate(room.edges):
                for s0, s1, z0, z1, _ in self._unique_runs(e, room.floor_z, top):
                    if s1 - s0 > 0.01 and z1 - z0 > 0.01:
                        # `wallTileZones` (off by default): the stretches inside a zone's plan box take its slab, with an
                        # optional strip of another along the foot; outside every zone the room's own slab, if it has one
                        for r0, r1, zone in (self._zone_runs(e, s0, s1, zones) if zones else [(s0, s1, None)]):
                            if zone is None:
                                if tile_h:
                                    (behind if i in wc_walls else tiles).append(fbox(e.A, e.u, e.n, r0, r1, 0.004, 0.011, z0, z1))
                                continue
                            cut = z0
                            if zone.get("base"):
                                cut = min(max(z0, room.floor_z + zone["base"][1]), z1)
                                if cut > z0 + 0.005:
                                    zoned.setdefault(zone["base"][0], []).append(fbox(e.A, e.u, e.n, r0, r1, 0.004, 0.011, z0, cut))
                            if z1 > cut + 0.005:
                                zoned.setdefault(zone["key"], []).append(fbox(e.A, e.u, e.n, r0, r1, 0.004, 0.011, cut, z1))
            if tiles:
                solid(f"walltile-{room.id}", tiles, pal.wall_tile(room.spec.get("wallTileKey", "bath")), col, role="interior")
            if behind:
                solid(f"walltile-{room.id}-wc", behind, pal.wall_tile(room.spec["wallTileBehindWc"]), col, role="interior")
            for key, boxes in zoned.items():
                solid(f"walltile-{room.id}-{key}", boxes, pal.wall_tile(key), col, role="interior")
            inner = self._inner_wall_boxes(room, top)
            if inner:
                solid(f"walltile-{room.id}-inner", inner, pal.wall_tile(room.spec.get("wallTileKey", "bath")), col, role="interior")
        if panels:
            solid(f"paint-{room.id}", panels, pal.wall_for(room)[0], col, role="interior")
        if skirts:
            solid(f"skirting-{room.id}", skirts, pal.dark if shadow_gap else pal.skirt, col, bevel=0.0 if shadow_gap else 0.002,
                  role="interior")

    @staticmethod
    def _inner_wall_boxes(room, top):
        """`tileInnerWalls` (off by default): the named walls standing inside the room (a shower's screen wall, which is no
        side of the room's outline) wrapped in the room's slab, stopping at the room's own walls."""
        x0, x1, y0, y1 = room.bounds
        g = SKIN + 0.007
        out = []
        for w in room.level["walls"]:
            if w["wall"] not in room.spec.get("tileInnerWalls", []) or w["part"] != "solid":
                continue
            along = 0 if abs(w["to"][0] - w["from"][0]) > abs(w["to"][1] - w["from"][1]) else 1
            lo = [min(w["from"][a], w["to"][a]) - (0 if a == along else w["thickness"] / 2) - g for a in (0, 1)]
            hi = [max(w["from"][a], w["to"][a]) + (0 if a == along else w["thickness"] / 2) + g for a in (0, 1)]
            a, b = Vector((max(lo[0], x0), max(lo[1], y0))), (min(hi[0], x1), min(hi[1], y1))
            out.append(fbox(a, Vector((1, 0)), Vector((0, 1)), 0, b[0] - a.x, 0, b[1] - a.y, room.floor_z + FLOOR_T, top))
        return out

    @staticmethod
    def _zone_runs(e, s0, s1, zones):
        """Edge e's stretch s0..s1 split where it enters and leaves each zone's plan box [x0, y0, x1, y1], as
        (r0, r1, zone or None); the first zone holding a piece's middle is its zone. A zone may name a whole side of the
        room instead of a box ("wall": left, right, front or rear, as seen in plan)."""
        for zone in zones:
            if "wall" in zone and e.n.dot(Vector(Interior.SIDES[zone["wall"]])) > 0.99:
                return [(s0, s1, zone)]
        zones = [z for z in zones if "box" in z]
        cuts = {s0, s1}
        for zone in zones:
            x0, y0, x1, y1 = zone["box"]
            lo, hi = -math.inf, math.inf
            for a, d, b0, b1 in ((e.A.x, e.u.x, x0, x1), (e.A.y, e.u.y, y0, y1)):
                if abs(d) < 1e-9:
                    if not b0 <= a <= b1:
                        lo, hi = 1.0, 0.0
                else:
                    t0, t1 = sorted(((b0 - a) / d, (b1 - a) / d))
                    lo, hi = max(lo, t0), min(hi, t1)
            for t in (lo, hi):
                if s0 < t < s1:
                    cuts.add(t)
        out = []
        cs = sorted(cuts)
        for r0, r1 in zip(cs, cs[1:]):
            if r1 - r0 < 0.005:
                continue
            mid = e.A + e.u * ((r0 + r1) / 2)
            zone = next((z for z in zones if z["box"][0] <= mid.x <= z["box"][2] and z["box"][1] <= mid.y <= z["box"][3]), None)
            out.append((r0, r1, zone))
        return out

    SIDES = {"left": (1, 0), "right": (-1, 0), "front": (0, 1), "rear": (0, -1)}

    def tiled_blocks(self, room, col):
        """`tiledBlocks` (off by default): masonry built out from a wall and clad in a wall slab, from the developer's
        bath drawings: piers, a bench, a wall furred out round niches, and LED strips along niche heads. Each block names
        the side of the room its wall is on, its extent `along` that wall in plan coordinates (m), `depth` out from the
        finished face (or `o`: [from, to]), and `z` [from, to] above the floor (to the ceiling when absent or null); `key`
        names its slab in `wallTiles`, `led` makes it a light strip, and `cap` lays a floor slab on its top."""
        pal = self.palette
        groups = {}
        zf = room.floor_z + FLOOR_T
        for b in room.spec.get("tiledBlocks", []):
            e = self._side_edge(room, b["wall"], b["along"])
            ax = 0 if abs(e.u.x) > 0.5 else 1
            s0, s1 = sorted((c - e.A[ax]) / e.u[ax] for c in b["along"])
            o0, o1 = b.get("o", [0.0, b.get("depth", 0.0)])
            zr = b.get("z") or [0.0, None]
            z0 = zf if not zr[0] else room.floor_z + zr[0]
            z1 = room.ceil_z if zr[1] is None else room.floor_z + zr[1]
            if b.get("led"):
                groups.setdefault(("led", None), []).append(fbox(e.A, e.u, e.n, s0, s1, o0, o1, z0, z1))
                continue
            if b.get("cap"):
                groups.setdefault(("floor", b["cap"]), []).append(fbox(e.A, e.u, e.n, s0, s1, o0, o1, z1 - 0.015, z1))
                z1 -= 0.015
            groups.setdefault(("tile", b["key"]), []).append(fbox(e.A, e.u, e.n, s0, s1, o0, o1, z0, z1))
        for (kind, key), boxes in groups.items():
            mat = pal.led if kind == "led" else pal.floor(key) if kind == "floor" else pal.wall_tile(key)
            solid(f"tiled-{room.id}-{kind}-{key or 'led'}", boxes, mat, col, role="interior")

    def _side_edge(self, room, side, along):
        """The walled edge of the room on `side` (left, right, front or rear, as seen in plan) that holds most of `along`."""
        want = Vector(self.SIDES[side])
        best = None
        for e in room.edges:
            if e.open or e.n.dot(want) < 0.99:
                continue
            ax = 0 if abs(e.u.x) > 0.5 else 1
            lo, hi = sorted((e.A[ax], e.A[ax] + e.u[ax] * e.length))
            cover = min(hi, max(along)) - max(lo, min(along))
            if best is None or cover > best[0]:
                best = (cover, e)
        if best is None:
            raise InteriorError(f"tiledBlocks: room {room.id} has no {side} wall")
        return best[1]

    def _wc_walls(self, room):
        """Indexes of the room's edges a WC backs onto: the edge facing the way the WC does (as fixtures() lays it out
        from its `back`), nearest the WC's back."""
        out = set()
        for fx in room.level["fixtures"]:
            if fx["type"] != "wc" or not room.contains(Vector((fx["x"] + fx["w"] / 2, fx["y"] + fx["d"] / 2))):
                continue
            n, back = fitout.facing(fx)
            best = None
            for i, e in enumerate(room.edges):
                if e.open or e.n.dot(Vector(n)) < 0.99:
                    continue
                d = abs((Vector(back) - e.A).dot(e.n))
                if best is None or d < best[0]:
                    best = (d, i)
            if best:
                out.add(best[1])
        return out

    # ---- windows and doors
    def trim(self, room, col):
        pal = self.palette
        level = room.level
        kinds = {w["wall"]: w["kind"] for w in level["walls"]}
        reveals, stools, casings, leaves, handles, thresholds, overs = [], [], [], [], [], [], []
        glazing = {"wood": [], "glass": []}
        flush = self.opt(room, "doors") == "flush"
        # `roomDoors` (off by default): every hinged inside door built to the developer's design, in a timber frame
        rd = self.cfg.get("roomDoors")
        panel = {"leaf": [], "frame": [], "lever": []}
        slide = {"metal": [], "glass": []}
        terrace = {"frame": [], "pull": [], "sill": []}
        for op in level["openings"]:
            key = (level["id"], op["id"])  # ids can repeat across levels (the 1 Kanal has a lounge-door on both floors)
            a, b = v2(op["from"]), v2(op["to"])
            mid = (a + b) / 2
            e = next((e for e in room.edges if not e.open and dist_to_line(mid, e.p, e.u) < 0.03
                      and 0 < (mid - e.A).dot(e.u) < e.length), None)
            if e is None:
                continue
            u = (b - a).normalized()
            n = e.n
            W = (b - a).length
            t = op["thickness"]
            face = t / 2 + SKIN
            z0, z1 = op["bottom"], op["top"]
            exterior_wall = kinds.get(op["wall"]) == "exterior"
            designed = bool(rd) and op["type"] in ("door", "double-door") and (not exterior_wall or op.get("roomDoor")) \
                and not op.get("glazed") and not op.get("slider")
            J = 0.02 if designed else 0.0  # the timber jamb lining the reveal
            # where the reveal stops: at the glazing frame on an outside wall, at the door leaf on an inside one
            if exterior_wall and op["type"] != "opening":
                o_f = -(t / 2 - FRAME_SETBACK - FRAME_DEPTH)
            elif op["type"] == "opening":
                o_f = 0.0
            else:
                o_f = 0.02
            # an opening that another one runs straight on from (a glass door beside a fixed pane) has wall there only up to
            # the neighbour's sill, and one head across both
            beside = [self._beside(level, op, p) for p in (a, b)]
            if not op.get("glazed") and op["type"] != "screen":  # glazedDoors have a timber post there, flush with the wall
                for r0, r1, other in ((SKIN - 0.002, SKIN + 0.003, beside[0]), (W - SKIN - 0.003, W - SKIN + 0.002, beside[1])):
                    rz = z1 if other is None else other["bottom"] + SKIN
                    if rz - z0 > 0.02:
                        reveals.append(fbox(a, u, n, r0, r1, o_f, face, z0, rz))
            reveals.append(fbox(a, u, n, 0.0 if beside[0] else SKIN, W if beside[1] else W - SKIN, o_f, face, z1 - SKIN - 0.003, z1 - SKIN + 0.002))
            if op["type"] == "window":
                stools.append(fbox(a, u, n, -0.01, W + 0.01, o_f, face + 0.04, z0 + SKIN - 0.002, z0 + SKIN + 0.03))
            elif flush:
                # no casing: the plaster returns into the reveal. An inside door gets a panel in its leaf's timber from the
                # head to the ceiling, flush with the wall, so it reads as one full-height door.
                # (never higher than the wall it is in: a wall that stops short of the ceiling ends it)
                sa, sb = sorted(((a - e.A).dot(e.u), (b - e.A).dot(e.u)))
                wall_top = max((t for s0, s1, t in room.wall_spans(e) if s0 < sb and s1 > sa), default=room.ceil_z)
                over_top = min(room.ceil_z, wall_top)
                if op["type"] in ("door", "double-door") and not exterior_wall and over_top - z1 > 0.05 and not op.get("glazed") \
                        and not op.get("slider") and not designed:  # those have plaster above
                    overs.append(fbox(a, u, n, SKIN, W - SKIN, face - 0.002, face + 0.006, z1 - SKIN + 0.004, over_top - 0.004))
            else:
                cw = 0.075
                casings.append(fbox(a, u, n, -cw, SKIN, face, face + 0.014, z0, z1 - SKIN))
                casings.append(fbox(a, u, n, W - SKIN, W + cw, face, face + 0.014, z0, z1 - SKIN))
                casings.append(fbox(a, u, n, -cw, W + cw, face, face + 0.014, z1 - SKIN, z1 + cw - SKIN))
            if designed:
                # an architrave on this room's face, and (once) a jamb lining through the wall, in the door's timber
                h = z1 - SKIN
                panel["frame"] += [fbox(a, u, n, SKIN - 0.04, SKIN + J, face - 0.001, face + 0.018, z0, h + 0.04),
                                   fbox(a, u, n, W - SKIN - J, W - SKIN + 0.04, face - 0.001, face + 0.018, z0, h + 0.04),
                                   fbox(a, u, n, SKIN + J, W - SKIN - J, face - 0.001, face + 0.018, h - J, h + 0.04)]
                if key not in self._leaves:
                    far = o_f if exterior_wall else -face  # in an outside wall the lining stops at the facade's frame
                    panel["frame"] += [fbox(a, u, n, SKIN + 0.003, SKIN + J, far, face - 0.001, z0, h - 0.003),
                                       fbox(a, u, n, W - SKIN - J, W - SKIN - 0.003, far, face - 0.001, z0, h - 0.003),
                                       fbox(a, u, n, SKIN + J, W - SKIN - J, far, face - 0.001, h - J, h - 0.003)]
                if exterior_wall and key not in self._leaves:
                    # an outside door of the same design (roomDoors.outside): shut, in the facade's frame, instead of the
                    # facade's own flush leaf
                    self._leaves.add(key)
                    s0, s1 = FRAME_W + 0.004, W - FRAME_W - 0.004
                    at_start = op.get("hinge") == "start"
                    self._panel_leaf(a + u * (s0 if at_start else s1), u if at_start else -u, n, 0.0, s1 - s0,
                                     o_f - 0.058, o_f - 0.012, z0 + 0.012, z1 - FRAME_W - 0.004, panel)
                    # the stop it shuts against, on the room side: without it the sky shows through the leaf's clearance
                    st, top = FRAME_W + 0.018, z1 - FRAME_W - 0.018
                    panel["frame"] += [fbox(a, u, n, FRAME_W - 0.002, st, o_f - 0.011, o_f, z0, top),
                                       fbox(a, u, n, W - st, W - FRAME_W + 0.002, o_f - 0.011, o_f, z0, top),
                                       fbox(a, u, n, FRAME_W - 0.002, W - FRAME_W + 0.002, o_f - 0.011, o_f, top, z1 - FRAME_W + 0.002)]
            if op.get("slider") and key not in self._leaves:
                self._leaves.add(key)
                if op["slider"].get("frame") == "fluted":
                    self._fluted_slider(op, a, u, n, W, t, z0, z1 - SKIN - 0.004, glazing, handles)
                else:
                    self._slider(op, a, u, n, W, z0, z1 - SKIN - 0.004, slide)
            elif (op.get("glazed") or op["type"] == "screen") and key not in self._leaves:
                # a glass door or side panel in a fluted oak frame (glazedDoors, fixups.glaze_doors)
                self._leaves.add(key)
                if op.get("sliding"):
                    self._parting_door(room, op, a, u, W, t, z0, z1 - SKIN - 0.004, glazing, handles)
                elif op["type"] == "screen":
                    self._glass_screen(op, a, u, n, W, t, z0, z1 - SKIN - 0.004, glazing)
                else:
                    self._glass_door(room, op, a, u, n, W, t, z0, z1 - SKIN - 0.004, glazing)
            elif op["type"] in ("door", "double-door") and not exterior_wall and key not in self._leaves:
                self._leaves.add(key)
                count = 2 if op["type"] == "double-door" else 1
                lw = (W - 2 * SKIN - 2 * J - 0.008) / count
                lz1 = z1 - SKIN - J - 0.004
                if designed:
                    nl = Vector((-u.y, u.x))
                    side = 1 if op.get("opensTo") == "left" else -1
                    for i in range(count):
                        at_start = (op.get("hinge") == "start") if count == 1 else (i == 0)
                        if self.opt(room, "openDoors"):
                            hs = SKIN + J + 0.004 if at_start else W - SKIN - J - 0.004
                            t0, t1 = (hs, hs + 0.04) if at_start else (hs - 0.04, hs)
                            self._panel_leaf(a, nl * side, u, 0.02, 0.02 + lw, t0, t1, z0 + 0.012, lz1, panel)
                        else:
                            s0 = SKIN + J + 0.004 + i * lw
                            s1 = s0 + lw - (0.003 if count > 1 else 0)
                            o = a + u * (s0 if at_start else s1)
                            self._panel_leaf(o, u if at_start else -u, n, 0.0, s1 - s0, -0.02, 0.02, z0 + 0.012, lz1, panel)
                    if self.opt(room, "openDoors"):
                        self._leaves_open.add(key)
                elif self.opt(room, "openDoors"):
                    # standing open: each leaf swung 90 degrees on its hinge into the room the plan opens it to (opensTo is
                    # the side of the wall's a-to-b direction, as in plan.ts), edge-on to a visitor walking through
                    nl = Vector((-u.y, u.x))
                    side = 1 if op.get("opensTo") == "left" else -1
                    for i in range(count):
                        at_start = (op.get("hinge") == "start") if count == 1 else (i == 0)
                        hs = SKIN + 0.004 if at_start else W - SKIN - 0.004
                        s_lo, s_hi = (hs, hs + 0.04) if at_start else (hs - 0.04, hs)
                        o_lo, o_hi = (0.02, 0.02 + lw) if side > 0 else (-0.02 - lw, -0.02)
                        leaves.append(fbox(a, u, nl, s_lo, s_hi, o_lo, o_hi, z0 + 0.012, z1 - SKIN - 0.004))
                    self._leaves_open.add(key)
                else:
                  for i in range(count):
                    s0 = SKIN + 0.004 + i * lw
                    leaves.append(fbox(a, u, n, s0, s0 + lw - (0.003 if count > 1 else 0), -0.02, 0.02, z0 + 0.012, z1 - SKIN - 0.004))
                latch = W - SKIN - 0.08 if op.get("hinge") == "start" else SKIN + 0.08
                reach = (-0.15, 0.0) if op.get("hinge") == "start" else (0.0, 0.15)
                for side in (() if key in self._leaves_open or designed else (1, -1)):  # a lever on both faces, so the door reads as a door from either room
                    def o(d, side=side):
                        return sorted((side * d[0], side * d[1]))
                    plate, post, arm = o((0.02, 0.028)), o((0.028, 0.062)), o((0.052, 0.07))
                    handles.append(fbox(a, u, n, latch - 0.026, latch + 0.026, plate[0], plate[1], z0 + 0.9, z0 + 1.08))
                    handles.append(fbox(a, u, n, latch - 0.011, latch + 0.011, post[0], post[1], z0 + 0.975, z0 + 1.0))
                    handles.append(fbox(a, u, n, latch - 0.011 + reach[0], latch + 0.011 + reach[1], arm[0], arm[1],
                                        z0 + 0.972, z0 + 1.003))
            face_spec = self.cfg.get("doorFaces", {}).get(f"{level['id']}/{op['id']}")
            if face_spec and exterior_wall and key not in self._pulls:
                self._pulls.add(key)
                self._door_face(room, face_spec, a, u, n, W, z0, z1, o_f, col)
            if op["type"] in ("door", "double-door") and exterior_wall and not designed and key not in self._pulls \
                    and f"{level['id']}/{op['id']}" not in self.cfg.get("terraceSliders", []):
                # the facade fits the outside handle; inside gets a long brass pull on standoffs
                self._pulls.add(key)
                latch = W - SKIN - 0.12 if op.get("hinge") == "start" else SKIN + 0.12
                handles.append(fbox(a, u, n, latch - 0.013, latch + 0.013, o_f + 0.045, o_f + 0.07, z0 + 0.65, z0 + 1.45))
                for zz in (z0 + 0.72, z0 + 1.38):
                    handles.append(fbox(a, u, n, latch - 0.008, latch + 0.008, o_f, o_f + 0.045, zz, zz + 0.016))
            if f"{level['id']}/{op['id']}" in self.cfg.get("terraceSliders", []) and key not in self._leaves:
                self._leaves.add(key)
                self._terrace_leaf(a, u, n, W, t, z0, z1, o_f, terrace)
            if op["type"] != "screen" and op.get("sliding") and key not in self._sills:  # the leaves run along the whole glass wall
                self._sills.add(key)
                thresholds.append(fbox(a, u, n, -op["sliding"]["start"], W + op["sliding"]["end"], -t / 2, t / 2, z0 - 0.001, z0 + FLOOR_T + 0.002))
            if (op["type"] in ("door", "double-door", "opening") or op.get("slider")) and not exterior_wall and key not in self._sills:
                # a brass bar where the stone floor meets the oak, across the thickness of the wall
                self._sills.add(key)
                thresholds.append(fbox(a, u, n, SKIN, W - SKIN, -t / 2, t / 2, z0 - 0.001, z0 + FLOOR_T + 0.002))
        if reveals:
            solid(f"reveals-{room.id}", reveals, pal.wall_for(room)[1], col, role="interior")
        if stools:
            solid(f"stools-{room.id}", stools, pal.stone, col, bevel=0.004, role="interior")
        if casings:
            solid(f"casings-{room.id}", casings, pal.wall_for(room)[1], col, bevel=0.002, role="interior")  # flush, painted the wall's colour
        # a room may name its own door finish: a timber or stone from the palette, or "wall" for doors painted to vanish
        door = pal.door if "door" not in room.spec else pal.wall_for(room)[1] if room.spec["door"] == "wall" else pal.named(room.spec["door"])
        if leaves:
            solid(f"leaves-{room.id}", leaves, door, col, bevel=0.004, role="interior")
        if overs:
            solid(f"overpanels-{room.id}", overs, door, col, bevel=0.002, role="interior")
        if handles:
            solid(f"handles-{room.id}", handles, pal.metal, col, bevel=0.002, role="interior")
        if thresholds:
            solid(f"thresholds-{room.id}", thresholds, pal.brass, col, bevel=0.001, role="interior")
        if panel["leaf"] or panel["frame"]:
            wood = pal.named(rd["finish"])
            if panel["leaf"]:
                solid(f"doorleaves-{room.id}", panel["leaf"], wood, col, bevel=0.0008, role="interior")
            if panel["frame"]:
                solid(f"doorframes-{room.id}", panel["frame"], wood, col, bevel=0.0015, role="interior")
            if panel["lever"]:
                solid(f"doorlevers-{room.id}", panel["lever"], pal.satin, col, bevel=0.002, role="interior")
        if slide["metal"]:
            solid(f"slider-frames-{room.id}", slide["metal"], pal.metal, col, bevel=0.001, role="interior")
            solid(f"slider-panes-{room.id}", slide["glass"], pal.glass, col, role="interior")
        if terrace["frame"]:  # in the facade's own frame metal, so the leaf belongs to the glazing beside it
            solid(f"terrace-leaf-{room.id}", terrace["frame"], materials.get("metal-dark"), col, bevel=0.0015, role="interior")
            solid(f"terrace-pull-{room.id}", terrace["pull"], pal.satin, col, bevel=0.002, role="interior")
            solid(f"terrace-sill-{room.id}", terrace["sill"], pal.metal, col, bevel=0.001, role="interior")
        if glazing["wood"]:
            finish = self.cfg.get("glazedFinish")
            solid(f"glazed-frames-{room.id}", glazing["wood"], pal.named(finish) if finish else pal.door, col, bevel=0.001, role="interior")
        if glazing["glass"]:
            solid(f"glazed-panes-{room.id}", glazing["glass"], pal.glass, col, role="interior")

    def _door_face(self, room, spec, a, u, n, W, z0, z1, o_f, col):
        """`doorFaces` (off by default): the room side of an outside door made like its facade, so it reads as the same
        door from both sides: a dark backing over the facade's leaf, timber stiles standing proud of it, and long bar
        pulls on standoffs, all in the facade's own library materials. `stiles` [[from, to], ...] and `pulls` [at, ...]
        are plan coordinates (m) along the door's wall; `pullZ` [from, to] is above the door's foot (m). The facade's
        leaf faces the room `o_f - 0.01` from the wall's centreline, inside its frame."""
        ax = 0 if abs(u.x) > 0.5 else 1
        along = lambda c: (c - a[ax]) / u[ax]
        lz0, lz1 = z0 + 0.012, z1 - FRAME_W - 0.004
        back = [fbox(a, u, n, FRAME_W + 0.002, W - FRAME_W - 0.002, o_f - 0.012, o_f - 0.004, lz0, lz1)]
        wood, metal = [], []
        for c0, c1 in spec.get("stiles", []):
            s0, s1 = sorted((along(c0), along(c1)))
            wood.append(fbox(a, u, n, max(s0, FRAME_W + 0.002), min(s1, W - FRAME_W - 0.002), o_f - 0.004, o_f + 0.016, lz0, lz1))
        pz0, pz1 = spec.get("pullZ", [0.61, 2.29])
        for c in spec.get("pulls", []):
            s = along(c)
            metal.append(fbox(a, u, n, s - 0.012, s + 0.012, o_f + 0.046, o_f + 0.064, z0 + pz0, z0 + pz1))
            for zz in (z0 + pz0 + 0.08, z0 + pz1 - 0.1):  # standoffs from the stile to the bar
                metal.append(fbox(a, u, n, s - 0.007, s + 0.007, o_f + 0.016, o_f + 0.046, zz, zz + 0.02))
        solid(f"doorface-back-{room.id}", back, materials.get(spec.get("backing", "metal-dark")), col, role="interior")
        if wood:
            solid(f"doorface-stiles-{room.id}", wood, materials.get(spec.get("wood", "wood-slat")), col, bevel=0.002, role="interior")
        if metal:
            solid(f"doorface-pulls-{room.id}", metal, materials.get("metal-dark"), col, bevel=0.002, role="interior")

    # glass doors and side panels in a fluted oak frame, as the developer's drawings of the 1 Kanal show them
    GLAZE_POST, GLAZE_STILE, GLAZE_RAIL, LEAF_STILE, LEAF_T = 0.10, 0.08, 0.26, 0.045, 0.045

    @staticmethod
    def _ribs(origin, wdir, tdir, w0, w1, t0, t1, z0, z1, pitch=0.012, rib=0.007):
        """Vertical reeds across w0..w1, t0..t1 deep (the core behind shows between them)."""
        count = int((w1 - w0) / pitch)
        start = w0 + ((w1 - w0) - count * pitch) / 2 + (pitch - rib) / 2
        return [fbox(origin, wdir, tdir, start + k * pitch, start + k * pitch + rib, t0, t1, z0, z1) for k in range(count)]

    def _panel_leaf(self, origin, wdir, tdir, w0, w1, t0, t1, z0, z1, out):
        """The developer's room door (textures/1-kanal-house/door.jpeg), alike on both faces. From the hinge (w0) to the
        latch: four planks split by fine grooves, a band of reeds, a column of two recessed panels framed proud with a
        plain block between them and reeds above and below, and a plain stile at the latch edge. A satin lever and a key
        rose on each face."""
        d = 0.004  # the face detail stands this proud of the core
        W, H = w1 - w0, z1 - z0
        X = lambda f: w0 + f * W  # noqa: E731
        Z = lambda f: z0 + f * H  # noqa: E731
        B = lambda a0, a1, b0, b1, c0, c1: fbox(origin, wdir, tdir, a0, a1, b0, b1, c0, c1)  # noqa: E731
        leaf = out["leaf"]
        leaf.append(B(w0, w1, t0 + d, t1 - d, z0, z1))
        for f0, f1, out_dir in ((t1 - d, t1, 1), (t0, t0 + d, -1)):
            g = 0.003
            pw = (X(0.58) - w0 - 3 * g) / 4
            for k in range(4):
                leaf.append(B(w0 + k * (pw + g), w0 + k * (pw + g) + pw, f0, f1, z0, z1))
            leaf += self._ribs(origin, wdir, tdir, X(0.6), X(0.72), f0, f1, z0, z1)
            leaf += self._ribs(origin, wdir, tdir, X(0.72), X(0.87), f0, f1, z0, Z(0.14))
            leaf += self._ribs(origin, wdir, tdir, X(0.72), X(0.87), f0, f1, Z(0.86), z1)
            leaf.append(B(X(0.72), X(0.87), f0, f1, Z(0.32), Z(0.38)))
            r = 0.014
            for p0, p1 in ((Z(0.14), Z(0.32)), (Z(0.38), Z(0.86))):
                leaf += [B(X(0.72), X(0.87), f0, f1, p0, p0 + r), B(X(0.72), X(0.87), f0, f1, p1 - r, p1),
                         B(X(0.72), X(0.72) + r, f0, f1, p0 + r, p1 - r), B(X(0.87) - r, X(0.87), f0, f1, p0 + r, p1 - r)]
            leaf.append(B(X(0.88), w1, f0, f1, z0, z1))
            # the lever and key rose, standing off this face
            face = f1 if out_dir > 0 else f0
            o = lambda a, b: sorted((face + out_dir * a, face + out_dir * b))  # noqa: E731
            zc, lx = z0 + 1.0, w1 - 0.05
            out["lever"] += [B(lx - 0.02, lx + 0.02, *o(0, 0.008), zc - 0.02, zc + 0.02),
                             B(lx - 0.007, lx + 0.007, *o(0.008, 0.055), zc - 0.007, zc + 0.007),
                             B(lx - 0.13, lx + 0.007, *o(0.045, 0.058), zc - 0.007, zc + 0.007),
                             B(lx - 0.016, lx + 0.016, *o(0, 0.006), zc - 0.13, zc - 0.098)]

    def _slider(self, op, a, u, n, W, z0, z1, out):
        """A sliding glass door in slim dark metal frames (slidingDoors): the fixed panel over one half of the opening and
        the sliding one parked in front of it, the other half (`open`) left clear to walk through; a head track across."""
        F, D = 0.035, 0.03  # the frame's face width and depth
        i0, i1 = SKIN + 0.004, W - SKIN - 0.004
        half = (i1 - i0) / 2
        p0, p1 = (i1 - half - 0.02, i1) if op["slider"]["open"] == "start" else (i0, i0 + half + 0.02)
        zt = z1 - 0.045
        out["metal"].append(fbox(a, u, n, i0, i1, -0.05, 0.05, zt, z1))
        for oc in (-0.022, 0.022):  # fixed behind, sliding in front
            o0, o1 = oc - D / 2, oc + D / 2
            out["metal"] += [fbox(a, u, n, p0, p0 + F, o0, o1, z0 + 0.004, zt), fbox(a, u, n, p1 - F, p1, o0, o1, z0 + 0.004, zt),
                             fbox(a, u, n, p0 + F, p1 - F, o0, o1, z0 + 0.004, z0 + 0.004 + F),
                             fbox(a, u, n, p0 + F, p1 - F, o0, o1, zt - F, zt)]
            out["glass"].append(fbox(a, u, n, p0 + F - 0.004, p1 - F + 0.004, oc - 0.004, oc + 0.004, z0 + F, zt - F + 0.004))
        # a slim pull on the sliding panel's open face, at its leading edge (its other face runs over the fixed panel)
        lead = p0 + F + 0.03 if op["slider"]["open"] == "start" else p1 - F - 0.045
        out["metal"].append(fbox(a, u, n, lead, lead + 0.015, 0.037, 0.06, z0 + 0.85, z0 + 1.45))

    @staticmethod
    def _beside(level, op, end):
        """The opening in the same wall that starts exactly where this one ends (at plan point `end`), or None."""
        if op.get("glazed") or op["type"] == "screen":
            return None
        for o in level["openings"]:
            if o is not op and o["wall"] == op["wall"] and o["type"] != "screen" and any((v2(o[k]) - end).length < 1e-3 for k in ("from", "to")):
                return o
        return None

    def _fluted_slider(self, op, a, u, n, W, t, z0, z1, out, handles):
        """The slider in the glass doors' own frame (slidingDoors with `frame: "fluted"`): a plain post each side and a head
        across the wall's thickness, and two panels of fluted stiles and rails round clear glass, one fixed and the other
        parked in front of it."""
        h, P, T = t / 2 + SKIN, 0.05, 0.044
        zt = z1 - 0.05
        out["wood"] += [fbox(a, u, n, 0, P, -h, h, z0, z1), fbox(a, u, n, W - P, W, -h, h, z0, z1), fbox(a, u, n, P, W - P, -h, h, zt, z1)]
        i0, i1 = P + 0.002, W - P - 0.002
        half = (i1 - i0) / 2
        at_start = op["slider"]["open"] == "start"
        p0, p1 = (i1 - half - 0.03, i1) if at_start else (i0, i0 + half + 0.03)
        for o0 in (-T - 0.004, 0.004):  # fixed behind, sliding in front
            self._glazed_panel(a, u, n, p0, p1, o0, o0 + T, z0 + (0.004 if o0 < 0 else FLOOR_T + 0.006), zt - 0.002, self.GLAZE_STILE, out)
        lead = p0 + self.GLAZE_STILE / 2 if at_start else p1 - self.GLAZE_STILE / 2
        handles.append(fbox(a, u, n, lead - 0.0075, lead + 0.0075, 0.004 + T, 0.004 + T + 0.022, z0 + 0.85, z0 + 1.45))

    def _parting_door(self, room, op, a, u, W, t, z0, z1, out, handles):
        """A glass wall whose middle slides apart (glazedDoors with `sliding`), in the same fluted frame as the hinged glass
        doors. Each side panel is fixed in the half of the wall's thickness away from the leaves; the two leaves hang in the
        other half from a track behind a head, and stand open behind the panels (openDoors) or meet in the middle."""
        h, P, J = t / 2 + SKIN, self.GLAZE_POST, self.GLAZE_STILE
        left = (op["leafSide"] if op["type"] == "screen" else op["opensTo"]) == "left"
        n = Vector((-u.y, u.x)) * (1 if left else -1)  # towards the side the leaves run on
        back = -0.03  # the fixed half ends here
        if op["type"] == "screen":
            e0, e1 = (0.0, 0.018) if op["sliding"] == "start" else (W - 0.018, W)
            out["wood"].append(fbox(a, u, n, e0, e1, back, h, z0, z1))  # the wall's cut end, lined beside the parked leaf
            out["wood"] += [fbox(a, u, n, 0, P, -h, back, z0, z1), fbox(a, u, n, W - P, W, -h, back, z0, z1)]
            self._glazed_panel(a, u, n, P, W - P, -h + 0.01, back - 0.004, z0, z1, J, out)
            return
        r0, r1 = -op["sliding"]["start"], W + op["sliding"]["end"]
        head = 0.07
        out["wood"].append(fbox(a, u, n, 0.0, W, -h, back, z1 - head, z1))  # the head over the way through
        out["wood"].append(fbox(a, u, n, r0 + 0.018, r1 - 0.018, back, h, z1 - head, z1))  # and the track's, along the leaves' side
        T, o0 = 0.046, 0.006
        lw = W / 2 + 0.024  # a little wider than half, so a closed leaf still laps its panel's post
        lz0, lz1 = z0 + FLOOR_T + 0.006, z1 - head - 0.004
        is_open = self.opt(room, "openDoors")
        for first in (True, False):
            if is_open:
                s0 = r0 + 0.02 if first else r1 - 0.02 - lw
            else:
                s0 = W / 2 - lw - 0.0015 if first else W / 2 + 0.0015
            self._glazed_panel(a, u, n, s0, s0 + lw, o0, o0 + T, lz0, lz1, J, out)
            lead = s0 + lw - J / 2 if first else s0 + J / 2
            handles.append(fbox(a, u, n, lead - 0.0075, lead + 0.0075, o0 + T, o0 + T + 0.022, z0 + 0.85, z0 + 1.45))
        if is_open:
            self._leaves_open.add((room.level["id"], op["id"]))

    @staticmethod
    def _terrace_leaf(a, u, n, W, t, z0, z1, o_f, out):
        """An outside glass slider's leaf (terraceSliders): stiles and rails round the facade's pane, shut, a long pull on
        both faces at its leading edge, and a flush metal sill through the wall for the floors either side to meet."""
        F = FRAME_W
        s0, s1 = F + 0.002, W - F - 0.002
        o0, o1 = o_f - FRAME_DEPTH + 0.01, o_f - 0.01  # round the pane, inside the facade's frame
        b, top, st = z0 + 0.018, z1 - F - 0.002, 0.055
        out["frame"] += [fbox(a, u, n, s0, s0 + st, o0, o1, b, top), fbox(a, u, n, s1 - st, s1, o0, o1, b, top),
                         fbox(a, u, n, s0 + st, s1 - st, o0, o1, b, b + 0.09), fbox(a, u, n, s0 + st, s1 - st, o0, o1, top - 0.06, top)]
        c = s0 + st / 2
        for face, way in ((o1, 1), (o0, -1)):
            out["pull"].append(fbox(a, u, n, c - 0.008, c + 0.008, *sorted((face + way * 0.028, face + way * 0.044)), z0 + 0.75, z0 + 1.45))
            for zz in (z0 + 0.82, z0 + 1.36):
                out["pull"].append(fbox(a, u, n, c - 0.006, c + 0.006, *sorted((face, face + way * 0.03)), zz, zz + 0.014))
        out["sill"].append(fbox(a, u, n, 0.0, W, -t / 2 - 0.03, t / 2 + SKIN, z0 - 0.001, z0 + FLOOR_T + 0.003))

    @staticmethod
    def _fluted(origin, wdir, tdir, w0, w1, t0, t1, z0, z1, depth=0.005, pitch=0.018, rib=0.011):
        """A member w0..w1 wide and t0..t1 deep with vertical reeds standing proud on both faces."""
        boxes = [fbox(origin, wdir, tdir, w0, w1, t0 + depth, t1 - depth, z0, z1)]
        count = int((w1 - w0) / pitch)
        start = w0 + ((w1 - w0) - count * pitch) / 2 + (pitch - rib) / 2
        for k in range(count):
            c0 = start + k * pitch
            boxes.append(fbox(origin, wdir, tdir, c0, c0 + rib, t1 - depth, t1, z0, z1))
            boxes.append(fbox(origin, wdir, tdir, c0, c0 + rib, t0, t0 + depth, z0, z1))
        return boxes

    def _glazed_panel(self, origin, wdir, tdir, w0, w1, t0, t1, z0, z1, stile, out, plain_stile=False):
        """Stiles at both sides, fluted rails top and bottom between them, and a pane of clear glass in the middle."""
        fl = self._fluted
        if plain_stile:
            out["wood"] += [fbox(origin, wdir, tdir, w0, w0 + stile, t0, t1, z0, z1), fbox(origin, wdir, tdir, w1 - stile, w1, t0, t1, z0, z1)]
        else:
            out["wood"] += fl(origin, wdir, tdir, w0, w0 + stile, t0, t1, z0, z1) + fl(origin, wdir, tdir, w1 - stile, w1, t0, t1, z0, z1)
        r = min(self.GLAZE_RAIL, (z1 - z0) / 4)
        out["wood"] += fl(origin, wdir, tdir, w0 + stile, w1 - stile, t0, t1, z0, z0 + r)
        out["wood"] += fl(origin, wdir, tdir, w0 + stile, w1 - stile, t0, t1, z1 - r, z1)
        mid = (t0 + t1) / 2
        out["glass"].append(fbox(origin, wdir, tdir, w0 + stile - 0.004, w1 - stile + 0.004, mid - 0.005, mid + 0.005, z0 + r - 0.004, z1 - r + 0.004))

    def _glass_screen(self, op, a, u, n, W, t, z0, z1, out):
        """A fixed side panel: a plain oak post at each end, fluted stiles and rails, glass between; or, where the panel
        is a post only (`glass` false), solid oak through the wall."""
        h = t / 2 + SKIN
        P = self.GLAZE_POST
        if not op.get("glass", True) or W < 2 * (P + self.GLAZE_STILE) + 0.1:
            out["wood"].append(fbox(a, u, n, 0, W, -h, h, z0, z1))
            return
        out["wood"] += [fbox(a, u, n, 0, P, -h, h, z0, z1), fbox(a, u, n, W - P, W, -h, h, z0, z1)]
        self._glazed_panel(a, u, n, P, W - P, -h + 0.01, h - 0.01, z0, z1, self.GLAZE_STILE, out)

    def _glass_door(self, room, op, a, u, n, W, t, z0, z1, out):
        """The door section: a plain oak post and a fixed fluted stile at each side, and two framed glass leaves between,
        standing open (openDoors) or shut."""
        h = t / 2 + SKIN
        P, J = self.GLAZE_POST, self.GLAZE_STILE
        out["wood"] += [fbox(a, u, n, 0, P, -h, h, z0, z1), fbox(a, u, n, W - P, W, -h, h, z0, z1)]
        out["wood"] += self._fluted(a, u, n, P, P + J, -h + 0.01, h - 0.01, z0, z1)
        out["wood"] += self._fluted(a, u, n, W - P - J, W - P, -h + 0.01, h - 0.01, z0, z1)
        i0, i1 = P + J, W - P - J
        count = 2 if op["type"] == "double-door" else 1
        lw = (i1 - i0 - 0.004) / count
        lz0, lz1 = z0 + 0.012, z1 - 0.004
        T = self.LEAF_T
        if self.opt(room, "openDoors"):
            nl = Vector((-u.y, u.x))
            side = 1 if op.get("opensTo") == "left" else -1
            for i in range(count):
                at_start = (op.get("hinge") == "start") if count == 1 else (i == 0)
                hinge = a + u * ((i0 + 0.002) if at_start else (i1 - 0.002))
                tdir = u if at_start else -u
                self._glazed_panel(hinge, nl * side, tdir, 0.02, 0.02 + lw, 0.0, T, lz0, lz1, self.LEAF_STILE, out, plain_stile=True)
            self._leaves_open.add((room.level["id"], op["id"]))
        else:
            for i in range(count):
                w0 = i0 + 0.002 + i * lw
                self._glazed_panel(a, u, n, w0, w0 + lw - 0.003, -T / 2, T / 2, lz0, lz1, self.LEAF_STILE, out, plain_stile=True)

    # ---- beams and columns standing in the room
    def structure(self, room, col):
        level, above = room.level, room.above
        x0, x1, y0, y1 = room.bounds
        wrap = []
        for beam in ([] if room.flush else geometry.beams(level, above)):
            a, b = v2(beam["from"]), v2(beam["to"])
            mid = (a + b) / 2
            if not room.contains(mid):
                continue
            along = (b - a).normalized()
            lo, hi = sorted((a.dot(along), b.dot(along)))
            # clip to the room along the beam, then run a little into the walls at both ends
            ends = [a + along * (t - a.dot(along)) for t in (lo, hi)]
            step = 0.02
            tmin, tmax = lo, hi
            while tmin < hi and not room.contains(a + along * (tmin - a.dot(along))):
                tmin += step
            while tmax > lo and not room.contains(a + along * (tmax - a.dot(along))):
                tmax -= step
            if tmax - tmin < 0.1:
                continue
            p0, p1 = a + along * (tmin - a.dot(along) - 0.08), a + along * (tmax - a.dot(along) + 0.08)
            bm = dict(beam, **{"from": (p0.x, p0.y), "to": (p1.x, p1.y)})
            wrap.append(geometry_piece_box(bm, SKIN + 0.004))
        if wrap:
            solid(f"beams-{room.id}", wrap, self.palette.wall, col, role="interior")
        cols = []
        for c in level["columns"]:
            cx0, cx1, cy0, cy1 = c["x"], c["x"] + c["w"], c["y"], c["y"] + c["d"]
            g = SKIN + 0.004
            cx0, cx1, cy0, cy1 = cx0 - g, cx1 + g, cy0 - g, cy1 + g
            # the part of the column inside the finished room
            ix0, ix1, iy0, iy1 = max(cx0, x0), min(cx1, x1), max(cy0, y0), min(cy1, y1)
            if ix1 - ix0 < 0.01 or iy1 - iy0 < 0.01:
                continue
            centre = Vector(((ix0 + ix1) / 2, (iy0 + iy1) / 2))
            if not room.contains(centre) and not any(room.contains(centre + d) for d in (Vector((0.05, 0)), Vector((-0.05, 0)), Vector((0, 0.05)), Vector((0, -0.05)))):
                continue
            cols.append([(ix0, iy0, room.floor_z), (ix1, iy0, room.floor_z), (ix1, iy1, room.floor_z), (ix0, iy1, room.floor_z),
                         (ix0, iy0, room.ceil_z), (ix1, iy0, room.ceil_z), (ix1, iy1, room.ceil_z), (ix0, iy1, room.ceil_z)])
        if cols:
            solid(f"columns-{room.id}", cols, self.palette.wall, col, role="interior")

    # ---- ceiling
    def ceiling(self, room, col):
        pal, spec = self.palette, room.spec
        holes = room.ceiling_holes()
        z = room.ceil_z
        mode = spec.get("ceiling", "flat")
        poly = [(p.x, p.y) for p in room.inner]
        # the ceiling stops 20 mm short of the walls; a dark strip set 6 mm higher reads as a shadow-gap edge
        inner = offset_polygon(poly, -0.02)
        obj = prism_object(f"ceiling-{room.id}", inner, [], z - 0.004, z + 0.02, pal.ceiling, col, bevel=False, role="interior")
        gap = prism_object(f"ceiling-gap-{room.id}", poly, [inner], z + 0.002, z + 0.02, pal.dark, col, bevel=False, role="interior")
        if holes:
            cut(obj, holes, z - 0.1, z + 0.1)
            if self.cfg.get("voids"):  # the dark edge strip must not run on across a void as a line on its walls
                cut(gap, holes, z - 0.1, z + 0.1)
            if mode != "slots":
                mode = "flat"  # a stairwell runs through it: a plain ceiling around the hole
        dead = self.dead_cutters(room)
        if dead:  # no shadow-gap line where the wall stops short of the ceiling or the ceiling is open
            cut(gap, dead, z - 0.1, z + 0.1)
        if not self.cfg.get("openSeams", True):
            over = [[tuple(p) for p in h] for h in holes]
            sides = []
            for e in room.edges:
                at = lambda s, e=e: tuple(e.A + e.u * s + e.n * 0.01)
                runs = wallclip.open_runs(e.length, room.wall_spans(e), z, wallclip.hole_runs(e.length, at, over))
                sides.append((e.A, e.u, e.n, e.face, e.length, runs))
            self.close_seams(room.id, sides, z, gap, col)
        if mode == "slots":
            self.slots(room, poly, z, holes, col)
            self.downlights(room, offset_polygon(poly, -0.45), col)
            return
        drop, band, gap = spec.get("drop", 0.14), spec.get("band", 0.36), 0.035
        inset = poly
        if mode == "cove" and min(e.length for e in room.edges) > 2 * (band + gap) + 0.6:
            band_in = offset_polygon(poly, -band)
            prism_object(f"ceiling-drop-{room.id}", poly, [band_in], z - drop, z, pal.ceiling, col, role="interior")
            # a hairline brass lip on the lower inner edge of the dropped band
            prism_object(f"ceiling-brass-{room.id}", offset_polygon(poly, -(band - 0.014)), [band_in], z - drop - 0.004, z - drop,
                         pal.brass, col, bevel=False, role="interior")
            led_out = offset_polygon(poly, -(band + gap))
            led_in = offset_polygon(poly, -(band + gap + 0.03))
            led = prism_object(f"ceiling-led-{room.id}", led_out, [led_in], z - 0.012, z - 0.003, pal.led, col, bevel=False,
                               role="interior")
            if dead:
                cut(led, self.dead_cutters(room, band + gap + 0.1), z - 0.1, z + 0.1)
            self.cove_lights(room, led_out)
            inset = led_out
        self.downlights(room, inset, col)

    def close_seams(self, name, sides, z, gap, col):
        """`openSeams: false`: along the sides (start, along, inward, face offset, length, runs) with no wall, take the dark line
        out of the ceiling's edge and carry the ceiling on over it, so two rooms open to each other share one plain ceiling."""
        cutters, fill = [], []
        turn = lambda u, v: u.x * v.y - u.y * v.x < -1e-6  # the outline is counter-clockwise: a right turn points into the room
        for i, (a, u, n, face, length, runs) in enumerate(sides):
            low = z - 0.0044 - 0.0001 * i  # sides that meet at a corner never lie in one plane
            prev, nxt = sides[i - 1], sides[(i + 1) % len(sides)]
            before = (any(s1 > prev[4] - 1e-6 for _, s1 in prev[5]), turn(prev[1], u))
            after = (any(s0 < 1e-6 for s0, _ in nxt[5]), turn(u, nxt[1]))
            for s0, s1 in wallclip.join_corners(runs, length, before, after, 0.02):
                p, q = a + u * s0, a + u * s1
                cutters.append([tuple(p - n * 0.03), tuple(q - n * 0.03), tuple(q + n * 0.03), tuple(p + n * 0.03)])
                fill.append(fbox(a, u, n, s0, s1, -face, 0.023, low, z + 0.019))
        if fill:
            cut(gap, cutters, z - 0.1, z + 0.1)
            solid(f"ceiling-join-{name}", fill, self.palette.ceiling, col, bevel=0.0, role="interior")

    def dead_cutters(self, room, depth=0.08):
        """Plan rectangles to cut out of a ceiling-edge strip (none for a stand-in room such as a void's ceiling)."""
        return room.ceiling_line_cutters(depth) if hasattr(room, "ceiling_line_cutters") else []

    def slots(self, room, poly, z, holes, col):
        """A floating ceiling: a lit groove just inside the shadow gap all round, washing the walls, and trimless linear
        light slots across the room along its long side. `ceilingStrips: false` leaves both out: spotlights only."""
        if not self.cfg.get("ceilingStrips", True):
            return
        pal, spec = self.palette, room.spec
        if spec.get("edgeGlow", True):
            out = offset_polygon(poly, -0.03)
            inn = offset_polygon(poly, -0.05)
            edge = prism_object(f"ceiling-edge-{room.id}", out, [inn], z - 0.0055, z - 0.0035, pal.led, col, bevel=False, role="interior")
            dead = self.dead_cutters(room)
            if dead:  # no light line where there is no full-height wall or no ceiling behind it
                cut(edge, dead, z - 0.1, z + 0.1)
            self.cove_lights(room, offset_polygon(poly, -0.04), kind="edge")
        spacing = spec.get("slotSpacing", 1.5)
        if spacing <= 0:
            return
        x0, x1, y0, y1 = room.bounds
        along_x = (x1 - x0) >= (y1 - y0)
        lo, hi = (y0, y1) if along_x else (x0, x1)
        a0, a1 = (x0, x1) if along_x else (y0, y1)
        margin = spec.get("slotMargin", 0.7)
        count = max(1, round((hi - lo - 2 * margin) / spacing) + 1)
        ring = [Vector(p) for p in offset_polygon(poly, -0.35)]
        strips = []
        for k in range(count):
            c = (lo + hi) / 2 if count == 1 else lo + margin + k * (hi - lo - 2 * margin) / (count - 1)
            # walk the line and keep the runs that stay inside the room and clear of holes in the ceiling
            run, t, step = None, a0, 0.05
            while t <= a1 + step:
                pt = Vector((t, c)) if along_x else Vector((c, t))
                ok = t <= a1 and inside(pt, ring) and not any(point_in_polygon((pt.x, pt.y), h) for h in holes)
                if ok and run is None:
                    run = t
                elif not ok and run is not None:
                    if t - step - run > 0.6:
                        strips.append((run, t - step, c))
                    run = None
                t += step
        boxes = []
        for s0, s1, c in strips:
            if along_x:
                boxes.append([(s0, c - 0.018, z - 0.0048), (s1, c - 0.018, z - 0.0048), (s1, c + 0.018, z - 0.0048), (s0, c + 0.018, z - 0.0048),
                              (s0, c - 0.018, z - 0.003), (s1, c - 0.018, z - 0.003), (s1, c + 0.018, z - 0.003), (s0, c + 0.018, z - 0.003)])
                mid, angle = (((s0 + s1) / 2, c)), 0.0
            else:
                boxes.append([(c - 0.018, s0, z - 0.0048), (c + 0.018, s0, z - 0.0048), (c + 0.018, s1, z - 0.0048), (c - 0.018, s1, z - 0.0048),
                              (c - 0.018, s0, z - 0.003), (c + 0.018, s0, z - 0.003), (c + 0.018, s1, z - 0.003), (c - 0.018, s1, z - 0.003)])
                mid, angle = ((c, (s0 + s1) / 2)), math.pi / 2
            self.lights.append({"kind": "slot", "room": room.id, "at": (mid[0], mid[1], z - 0.02), "length": s1 - s0, "angle": angle})
        if boxes:
            solid(f"ceiling-slots-{room.id}", boxes, pal.led, col, role="interior")

    def downlights(self, room, inset, col):
        """Small bright discs on a grid inside the ceiling, keeping clear of beams and holes."""
        pal = self.palette
        spacing = room.spec.get("downlightSpacing", 1.7)
        if spacing <= 0:
            return
        x0, x1, y0, y1 = room.bounds
        # a lowered ceiling hides the beams above it, so they do not push the lights away
        beams = [(v2(b["from"]), v2(b["to"])) for b in geometry.beams(room.level, room.above)] if room.above and not room.low else []
        holes = room.ceiling_holes()
        ring = [Vector(p) for p in inset]
        hung = self.cfg.get("stairPendant")
        # spotlight ceilings: a spot stands clear of any cupboard that reaches the ceiling
        tall = [] if self.cfg.get("ceilingStrips", True) or not room.level else [
            (f["x"], f["y"], f["w"], f["d"]) for f in room.level["fixtures"] if f["type"] in ("wardrobe", "tall-units")]
        self.fill_lights(room, ring, holes)
        spots = []
        nx = max(1, round((x1 - x0) / spacing))
        ny = max(1, round((y1 - y0) / spacing))
        for i in range(nx):
            for j in range(ny):
                pt = Vector((x0 + (i + 0.5) * (x1 - x0) / nx, y0 + (j + 0.5) * (y1 - y0) / ny))
                if tall:
                    pt = Vector(fitout.clear_of(tuple(pt), tall))
                if not inside(pt, ring):
                    continue
                if any(point_in_polygon((pt.x, pt.y), h) for h in holes):
                    continue
                if any(seg_dist(pt, a, b) < 0.35 for a, b in beams):
                    continue
                if hung and (pt - v2(hung["at"])).length < 0.4:  # clear of the stair chandelier's plate
                    continue
                spots.append(pt)
        if not spots:
            return
        bm = bmesh.new()
        r = room.spec.get("downlightRadius", 0.055)
        for pt in spots:
            bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=r, radius2=r, depth=0.01,
                                  matrix=Matrix.Translation((pt.x, pt.y, room.ceil_z - 0.006)))
        me = bpy.data.meshes.new(f"downlights-{room.id}")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(pal.downlight)
        ob = bpy.data.objects.new(f"downlights-{room.id}", me)
        col.objects.link(ob)
        if self.cfg.get("spotTrim"):  # a slim white ring standing a little proud of each lens
            annuli(f"downlight-trims-{room.id}", [(pt.x, pt.y, r, r + self.cfg["spotTrim"], room.ceil_z - 0.014, room.ceil_z - 0.002)
                                                  for pt in spots], self.palette.spot_trim, col)
        self.spot_lights(room, spots, (x1 - x0) / nx * (y1 - y0) / ny)

    # ---- lights (kept as plain data until the scene asks for them: engines want different shadow settings)
    def cove_lights(self, room, ring, kind="cove"):
        for i, p in enumerate(ring):
            q = ring[(i + 1) % len(ring)]
            a, b = Vector(p), Vector(q)
            if (b - a).length < 0.5:
                continue
            runs = [(0.0, (b - a).length)]
            if hasattr(room, "edges") and len(ring) == len(room.edges):  # ring[i] -> ring[i+1] runs along edge i: leave out its dead stretches
                e = room.edges[i]
                dead = room.ceiling_line_dead(e)
                if dead:
                    d = (b - a).normalized()
                    s_a = (a - e.A).dot(e.u)
                    runs = [(r0, r1) for r0, r1 in wallclip.subtract(0.0, (b - a).length, [(d0 - s_a, d1 - s_a) for d0, d1 in dead], 0.5)]
            for r0, r1 in runs:
                a2, b2 = a + (b - a).normalized() * r0, a + (b - a).normalized() * r1
                mid = (a2 + b2) / 2
                self.lights.append({"kind": kind, "room": room.id, "at": (mid.x, mid.y, room.ceil_z - 0.01),
                                    "length": (b2 - a2).length, "angle": math.atan2((b - a).y, (b - a).x)})

    def fill_lights(self, room, ring, holes):
        """`lights.fill` (off by default): {"down", "up"} in watts to each square metre: soft panels under the ceiling and
        lower down facing up, neither seen nor reflected, standing in for the light a real room's walls pass about."""
        fill = self.cfg["lights"].get("fill")
        if not fill:
            return
        x0, x1, y0, y1 = room.bounds
        nx, ny = max(1, round((x1 - x0) / 2.6)), max(1, round((y1 - y0) / 2.6))
        w, d = (x1 - x0) / nx, (y1 - y0) / ny
        drop = min(1.9, (room.ceil_z - room.floor_z) * 0.6) if hasattr(room, "floor_z") else 1.9
        for i in range(nx):
            for j in range(ny):
                c = Vector((x0 + (i + 0.5) * w, y0 + (j + 0.5) * d))
                if not inside(c, ring) or any(point_in_polygon((c.x, c.y), h) for h in holes):
                    continue
                size = 0.8  # smaller where the cell runs out of the room or over a hole
                corners = [c + Vector((a * w * 0.4, b * d * 0.4)) for a in (-1, 1) for b in (-1, 1)]
                if not all(inside(p, ring) for p in corners) or any(point_in_polygon((p.x, p.y), h) for h in holes for p in corners):
                    size = 0.35
                for way, z in (("down", room.ceil_z - 0.03), ("up", room.ceil_z - drop)):
                    self.lights.append({"kind": "fill", "room": room.id, "at": (c.x, c.y, z), "size": (w * size, d * size), "way": way,
                                        "energy": fill[way] * w * d * room.spec.get("fillPower", 1.0), "hidden": True})

    def spot_lights(self, room, spots, cell):
        # a handful per room is enough: the discs themselves carry the look
        step = max(1, len(spots) // 4) if self.cfg.get("ceilingStrips", True) else 1  # with no strips, every one lights the room
        for pt in spots[::step]:
            self.lights.append({"kind": "spot", "room": room.id, "at": (pt.x, pt.y, room.ceil_z - 0.02), "n": len(spots[::step]),
                                "radius": room.spec.get("spotRadius", 0.05), "power": room.spec.get("spotPower", 1.0), "cell": cell})

    def make_lights(self, shadows):
        cfg = self.cfg["lights"]
        warm = tuple(cfg.get("color", (1.0, 0.86, 0.7)))  # downlights, the stair and every new fitting
        for i, l in enumerate(self.lights):
            if l["kind"] == "cove":
                d = bpy.data.lights.new(f"cove-{l['room']}-{i}", "AREA")
                d.shape = "RECTANGLE"
                d.size, d.size_y = l["length"], 0.1
                d.energy = cfg["cove"] * max(0.4, min(2.0, l["length"] / 3.0))
                d.color = tuple(cfg.get("coveColor", (1.0, 0.82, 0.62)))
                rot = (math.pi, 0, l["angle"])
            elif l["kind"] in ("edge", "slot", "wash", "pendant"):
                # linear fittings shining down: the floating edge's groove, ceiling slots, wall washers, the hall pendant
                d = bpy.data.lights.new(f"{l['kind']}-{l['room']}-{i}", "AREA")
                d.shape = "RECTANGLE"
                d.size, d.size_y = l["length"], 0.06
                d.energy = cfg.get(l["kind"], 10) * l["length"]
                d.color = warm
                rot = (0, 0, l["angle"])
            elif l["kind"] == "fill":
                d = bpy.data.lights.new(f"fill-{l['room']}-{i}", "AREA")
                d.shape, (d.size, d.size_y) = "RECTANGLE", l["size"]
                d.energy = l["energy"]
                d.color = warm
                rot = (math.pi if l["way"] == "up" else 0, 0, 0)
            elif l["kind"] == "chandelier" and l.get("cone"):
                # a wave chandelier's downlight in its canopy, shining down through the crystals
                d = bpy.data.lights.new(f"chandelier-{l['room']}-{i}", "SPOT")
                d.spot_size, d.spot_blend, d.shadow_soft_size = math.radians(l["cone"]), 0.6, l["radius"]
                d.energy = cfg.get("chandelier", 120) * l.get("share", 1.0)
                d.color = warm
                rot = (0, 0, 0)
            elif l["kind"] == "chandelier":
                # a soft warm source inside the drum: the crystals pass it to the room and catch it as sparkle
                d = bpy.data.lights.new(f"chandelier-{l['room']}-{i}", "POINT")
                d.shadow_soft_size = l["radius"]
                d.energy = l.get("energy", cfg.get("chandelier", 120))
                d.color = warm
                rot = (0, 0, 0)
            elif l["kind"] == "stair":
                d = bpy.data.lights.new(f"stair-{l['room']}-{i}", "AREA")
                d.shape, d.size, d.size_y = "RECTANGLE", 1.8, 1.8
                d.energy = cfg.get("stair", 90)
                d.color = warm
                rot = (0, 0, 0)
            else:
                d = bpy.data.lights.new(f"spot-{l['room']}-{i}", "SPOT")
                d.spot_size, d.spot_blend, d.shadow_soft_size = math.radians(100), 0.8, l.get("radius", 0.05)
                # `spotArea`: watts to each square metre of ceiling, shared by its spots, so every room is lit alike
                d.energy = (cfg["spotArea"] * l["cell"] if "spotArea" in cfg else cfg["spot"]) * l.get("power", 1.0)
                d.color = warm
                rot = (0, 0, 0)
            d.use_shadow = shadows
            o = bpy.data.objects.new(d.name, d)
            o.location, o.rotation_euler = l["at"], rot
            if l.get("hidden"):  # a fill light, not a fitting: the stair's glass would show its panel, and the marble mirror it
                o.visible_transmission = o.visible_glossy = False
            bpy.context.scene.collection.objects.link(o)

    # ---- fixed fittings: kitchen counters, bath ware, built-in wardrobes
    def fixtures(self, room, col):
        pal = self.palette
        parts = {"base": [], "upper": [], "vanity": [], "wardrobe": [], "basin": [], "top": [], "ceramic": [], "seat": [], "tray": [], "steel": [],
                 "mirror": [], "glass": [], "dark": [], "ledge": [], "glow": [], "console": [], "cistern": [], "apron": [],
                 "hood": [], "oven": [], "handle": [],
                 # glass-fronted cupboards (joinery.py), filled only by `upperStyle` and `wardrobeDesign`
                 "unit": [], "gframe": [], "pane": [], "shelf": [], "cabled": [], "lacquer": [], "inlay": [], "lining": []}
        own = room.spec.get("joinery", {})  # this room's own finishes for its joinery, by part: {"base", "upper", "counter"}
        finish = lambda part, usual: pal.named(own[part]) if part in own else usual  # noqa: E731
        wd = room.spec.get("wardrobeDesign")
        devices = {}  # the modelled appliances' boxes and cylinders, by material (appliances.py)
        z = room.floor_z + FLOOR_T
        handleless = self.opt(room, "cabinetry") == "handleless"
        hung = self.opt(room, "wc") == "wall-hung"
        floating = self.opt(room, "vanityStyle") == "floating"
        shaker = self.opt(room, "fronts") == "shaker"
        rain = self.opt(room, "shower") == "rain"
        uppers = room.spec.get("uppers")  # counters that carry wall units; by default the 5 Marla kitchen's long run
        consoles = room.spec.get("consoles", [])
        for fx in room.level["fixtures"]:
            if not room.contains(Vector((fx["x"] + fx["w"] / 2, fx["y"] + fx["d"] / 2))):
                continue
            back = fx["back"]
            if back in ("left", "right"):
                length, depth = fx["d"], fx["w"]
            else:
                length, depth = fx["w"], fx["d"]
            if back == "left":
                origin, u, n = Vector((fx["x"], fx["y"])), Vector((0, 1)), Vector((1, 0))
            elif back == "right":
                origin, u, n = Vector((fx["x"] + fx["w"], fx["y"])), Vector((0, 1)), Vector((-1, 0))
            elif back == "front":
                origin, u, n = Vector((fx["x"], fx["y"])), Vector((1, 0)), Vector((0, 1))
            else:
                origin, u, n = Vector((fx["x"], fx["y"] + fx["d"])), Vector((1, 0)), Vector((0, -1))
            if not fx.get("detached"):  # a counter return standing off another run (fixtureEdits) sits right against it
                origin = origin + n * 0.018  # clear of the painted wall
                depth -= 0.018

            def box(key, s0, s1, o0, o1, z0, z1, parts=parts, origin=origin, u=u, n=n):
                parts[key].append(fbox(origin, u, n, s0, s1, o0, o1, z0, z1))

            kind = fx["type"]
            if kind == "counter" and fx["id"] in consoles:
                # a low floating media console in timber, lit underneath
                cd = min(depth, 0.42)
                box("console", 0, length, 0, cd, z + 0.3, z + 0.6)
                box("glow", 0.04, length - 0.04, 0.03, cd - 0.04, z + 0.288, z + 0.296)
            elif kind == "counter" and handleless:
                self._modern_counter(room, fx, box, origin, u, n, length, depth, z,
                                     uppers is not None and fx["id"] in uppers, col)
            elif kind == "counter":
                # base cabinets with a stone top, and a wall cabinet above the long run in the kitchen
                front = depth - 0.02
                box("dark", 0.0, length, 0.04, depth - 0.07, z, z + 0.09)  # recessed toe-kick
                box("dark", 0, length, 0, front - 0.018, z + 0.09, z + 0.86)  # the carcass, seen through the door gaps
                box("top", 0, length, 0, depth, z + 0.86, z + 0.9)
                mods = max(1, round(length / 0.6))
                w = length / mods
                for i in range(mods):
                    s0, s1 = i * w + 0.002, (i + 1) * w - 0.002
                    if i % 3 == 0 and w <= 0.9:  # a stack of three drawers, each with a bar pull
                        zc = z + 0.092
                        for h in (0.19, 0.25, 0.29):
                            box("base", s0, s1, front - 0.018, front, zc, zc + h - 0.004)
                            mid = (s0 + s1) / 2
                            bar = min(0.26, w * 0.45)
                            box("steel", mid - bar / 2, mid + bar / 2, front, front + 0.02, zc + h - 0.05, zc + h - 0.038)
                            zc += h
                    else:  # a door with a long vertical pull at its top corner
                        box("base", s0, s1, front - 0.018, front, z + 0.092, z + 0.858)
                        edge = s1 - 0.045 if i % 2 else s0 + 0.045
                        box("steel", edge - 0.008, edge + 0.008, front, front + 0.02, z + 0.62, z + 0.83)
                if (fx["id"] in uppers) if uppers is not None else (room.type == "kitchen" and fx["id"] == "k-counter"):
                    # in runs either side of any window or door behind them, and of a hood over the hob
                    zb = z + 1.45
                    clear = [(o0 - 0.05, o1 + 0.05) for o0, o1, _, top in self._behind(room, origin, u, length) if top > zb]
                    clear += self._hobs(room, fx, origin, u, length) + self._sinks(room, fx, origin, u, length)
                    for r0, r1 in self._gaps(length, clear, least=0.3):
                        box("dark", r0, r1, 0, 0.33 - 0.018, z + 1.45, z + 2.25)
                        ups = max(1, round((r1 - r0) / 0.5))
                        uw = (r1 - r0) / ups
                        for i in range(ups):
                            s0, s1 = r0 + i * uw + 0.002, r0 + (i + 1) * uw - 0.002
                            box("upper", s0, s1, 0.33 - 0.018, 0.33, z + 1.452, z + 2.248)
                            edge = s1 - 0.04 if i % 2 else s0 + 0.04
                            box("steel", edge - 0.008, edge + 0.008, 0.33, 0.35, z + 1.47, z + 1.69)
            elif kind == "sink" and room.spec.get("sinkStyle") == "undermount":
                self._undermount_sink(room, fx, devices, origin, u, n, length, depth, z, col)
            elif kind == "sink":
                box("basin", 0.18, length - 0.18, 0.12, depth - 0.1, z + 0.895, z + 0.903)
                box("steel", length / 2 - 0.015, length / 2 + 0.015, 0.03, 0.05, z + 0.9, z + 1.15)
                box("steel", length / 2 - 0.015, length / 2 + 0.015, 0.03, 0.2, z + 1.13, z + 1.15)
            elif kind == "hob":
                gas = self.cfg.get("hobs", {}).get(f"{room.level['id']}/{fx['id']}")
                if gas:
                    self._appliance(devices, *appliances.hob(length, depth, gas), origin, u, n, z + 0.9)
                else:
                    box("dark", 0.05, length - 0.05, 0.05, depth - 0.05, z + 0.9, z + 0.91)
                if room.spec.get("hood") and room.spec.get("hoodStyle") == "pyramid":
                    self._pyramid_hood(room, devices, parts, origin, u, n, length, z)
                elif room.spec.get("hood"):
                    # a slim chimney hood in the dark metal, in the gap the wall units leave over the hob: a thin canopy
                    # with a light strip under its front edge, and a flue box up to the ceiling (or its dropped edge)
                    drop = room.spec.get("drop", 0.14) if room.spec.get("ceiling") == "cove" else 0.0
                    cz = z + 1.56
                    box("hood", -0.03, length + 0.03, 0, 0.5, cz, cz + 0.06)
                    box("glow", 0.03, length - 0.03, 0.36, 0.44, cz - 0.006, cz - 0.001)
                    box("hood", length / 2 - 0.16, length / 2 + 0.16, 0, 0.3, cz + 0.06, room.ceil_z - drop - 0.005)
            elif kind == "wc" and self.cfg.get("toilet"):
                self._toilet(room, fx, origin + u * (length / 2), n, z, parts, col)
            elif kind == "wc" and hung:
                # a wall-hung pan clear of the floor, in front of a box that hides the cistern: clad in the vanity's
                # timber with a stone shelf on top, so it reads as a fitting against the stone walls, not part of them
                cx = length / 2
                box("cistern", 0, length, 0, 0.17, z, z + 1.02)
                box("top", 0, length, 0, 0.19, z + 1.02, z + 1.05)
                box("ceramic", cx - 0.18, cx + 0.18, 0.18, 0.72, z + 0.28, z + 0.42)
                box("seat", cx - 0.185, cx + 0.185, 0.2, 0.74, z + 0.42, z + 0.44)
                box("steel", cx - 0.11, cx + 0.11, 0.17, 0.18, z + 0.82, z + 0.97)  # flush plate
            elif kind in ("basin", "vanity") and room.spec.get("vanityDesign"):
                self._vanity_design(room, fx, room.spec["vanityDesign"], box, origin, u, n, length, depth, z, col)
            elif kind in ("basin", "vanity") and floating:
                # a wall-hung vanity with handleless drawers, lit underneath, a vessel basin, a wall spout and a mirror
                cx = length / 2
                d0 = min(depth - 0.02, 0.5)
                box("dark", 0.01, length - 0.01, 0, d0 - 0.02, z + 0.45, z + 0.8)
                for z0v, z1v in ((z + 0.452, z + 0.616), (z + 0.634, z + 0.79)):
                    if shaker:  # too shallow for a frame: a slab drawer with a short bar
                        self._front(box, "vanity", 0.012, length - 0.012, d0, z0v, z1v, False,
                                    {"kind": "h", "length": 0.2}, t=0.02)
                    else:
                        box("vanity", 0.012, length - 0.012, d0 - 0.02, d0, z0v, z1v)
                box("top", 0, length, 0, d0 + 0.01, z + 0.8, z + 0.83)
                box("glow", 0.04, length - 0.04, 0.03, d0 - 0.04, z + 0.438, z + 0.446)
                bw = min(0.5, length - 0.15)
                box("ceramic", cx - bw / 2, cx + bw / 2, 0.07, min(d0 - 0.04, 0.42), z + 0.83, z + 0.95)
                box("steel", cx - 0.012, cx + 0.012, 0.0, 0.2, z + 1.03, z + 1.05)
                if room.spec.get("backlitMirror"):
                    box("glow", 0.08, length - 0.08, 0.0, 0.012, z + 1.12, z + 2.08)
                    box("mirror", 0.1, length - 0.1, 0.02, 0.032, z + 1.14, z + 2.06)
                else:
                    box("mirror", 0.1, length - 0.1, 0.0, 0.015, z + 1.2, z + 2.05)
            elif kind == "shower" and rain:
                # a flush tray, a rain head on an arm from the wall, a valve plate, frameless glass, and a lit niche
                box("tray", 0, length, 0, depth, z - 0.004, z + 0.008)
                f = room.spec.get("showerFurring", 0.0)  # the wall built out behind (tiledBlocks): the fittings stand off it
                box("steel", length / 2 - 0.012, length / 2 + 0.012, f, f + 0.32, z + 2.12, z + 2.14)
                box("steel", length / 2 - 0.13, length / 2 + 0.13, f + 0.19, f + 0.45, z + 2.1, z + 2.112)
                box("steel", length / 2 - 0.06, length / 2 + 0.06, f, f + 0.01, z + 1.0, z + 1.12)
                box("glass", 0, 0.01, 0, depth, z + 0.008, z + 2.0)
                box("glass", 0, length, depth - 0.01, depth, z + 0.008, z + 2.0)
                if room.spec.get("niche", True) and length > 1.0:
                    nw, nd, n0, n1 = 0.6, 0.07, z + 1.05, z + 1.45
                    s0 = length - nw - 0.15
                    for b in ((s0, s0 + nw, 0, nd, n0, n0 + 0.015), (s0, s0 + nw, 0, nd, n1 - 0.015, n1),
                              (s0, s0 + 0.015, 0, nd, n0, n1), (s0 + nw - 0.015, s0 + nw, 0, nd, n0, n1), (s0, s0 + nw, 0, 0.004, n0, n1)):
                        box("ledge", *b)
                    box("glow", s0 + 0.02, s0 + nw - 0.02, 0.01, nd - 0.01, n1 - 0.022, n1 - 0.015)
            elif kind == "wc":
                cx, hw = length / 2, 0.19
                box("ceramic", cx - hw, cx + hw, 0.0, 0.2, z + 0.35, z + 0.85)  # cistern
                box("ceramic", cx - 0.17, cx + 0.17, 0.0, 0.62, z, z + 0.4)  # bowl
                box("seat", cx - 0.19, cx + 0.19, 0.08, 0.66, z + 0.4, z + 0.43)  # seat
                box("seat", cx - 0.17, cx + 0.17, 0.16, 0.6, z + 0.43, z + 0.447)  # lid
                box("steel", cx - 0.04, cx + 0.04, 0.08, 0.12, z + 0.85, z + 0.87)  # flush button
            elif kind in ("basin", "vanity"):
                cx = length / 2
                vf = depth - 0.04
                box("dark", 0.02, length - 0.02, 0, vf - 0.018, z + 0.1, z + 0.78)
                bar = min(0.4, length * 0.5)
                for z0v, z1v in ((z + 0.102, z + 0.438), (z + 0.442, z + 0.778)):  # two drawers, long brass bar pulls
                    box("vanity", 0.022, length - 0.022, vf - 0.018, vf, z0v, z1v)
                    box("steel", cx - bar / 2, cx + bar / 2, vf, vf + 0.02, (z0v + z1v) / 2 + 0.1, (z0v + z1v) / 2 + 0.112)
                box("top", 0, length, 0, depth - 0.02, z + 0.78, z + 0.82)
                box("ceramic", cx - 0.25, cx + 0.25, 0.04, depth - 0.1, z + 0.82, z + 0.9)
                box("steel", cx - 0.015, cx + 0.015, 0.03, 0.06, z + 0.9, z + 1.1)
                box("steel", cx - 0.015, cx + 0.015, 0.03, 0.16, z + 1.08, z + 1.1)
                box("mirror", 0.1, length - 0.1, 0.0, 0.015, z + 1.2, z + 2.05)
            elif kind == "shower":
                # a tray, a rail with a head, and glass along the two open sides
                box("tray", 0, length, 0, depth, z, z + 0.03)
                box("steel", 0.08, 0.1, 0.02, 0.04, z + 0.8, z + 2.1)
                box("steel", 0.06, 0.3, 0.02, 0.04, z + 2.0, z + 2.05)
                box("glass", 0, 0.012, 0, depth, z + 0.03, z + 2.0)
                box("glass", 0, length, depth - 0.012, depth, z + 0.03, z + 2.0)
            elif kind == "bathtub":
                # a built-in tub: a clad apron standing under 0.55 m, a ceramic basin sunk 0.10 m below its rim, a stone
                # ledge along the wall side and wall-mounted steel taps. The apron takes the room's own slab when it has
                # one, so the tub reads as cut from the wall, else the vanity's finish.
                ledge, front, end = 0.15, 0.12, 0.06  # the stone shelf at the back, the rim at the front and at each end
                top = z + 0.52
                box("apron", 0, length, depth - front, depth - 0.02, z, top)
                box("apron", 0, length, 0, ledge, z, top)
                box("apron", 0, end, 0, depth - 0.02, z, top)
                box("apron", length - end, length, 0, depth - 0.02, z, top)
                box("apron", end, length - end, ledge, depth - front, z, top - 0.20)  # the base under the basin
                box("ceramic", end, length - end, ledge, depth - front, top - 0.20, top - 0.10)  # the basin, 0.10 below the rim
                box("top", 0, length, 0, ledge, top, top + 0.02)  # the stone ledge along the wall
                cx = length / 2
                box("steel", cx - 0.05, cx + 0.05, 0, 0.012, top + 0.06, top + 0.16)  # mixer plate
                box("steel", cx - 0.012, cx + 0.012, 0, 0.18, top + 0.10, top + 0.118)  # spout over the basin
                for hx in (cx - 0.17, cx + 0.17):  # a cross handle either side
                    box("steel", hx - 0.035, hx + 0.035, 0, 0.03, top + 0.108, top + 0.116)
                    box("steel", hx - 0.007, hx + 0.007, 0.03, 0.055, top + 0.098, top + 0.126)
            elif kind == "tall-units":
                # floor-to-ceiling joinery (fixtureEdits, from the developer's kitchen drawing): a larder, two built-in
                # ovens stacked in dark glass with a drawer under them, and a panel-fronted fridge, each in the wall units'
                # timber with a second door above 2.2 m; push-to-open, so only the ovens carry a bar
                top = room.ceil_z - 0.003
                front = depth - 0.02
                split = z + room.spec.get("upperSplit", 2.2)
                glazed = room.spec.get("tallStyle") == "glass"  # the cupboards behind framed glass, as the wall units are
                e = 0.018 if glazed else 0.0  # inside the end panels
                box("dark", e, length - e, 0.06, depth - 0.07, z, z + 0.1)  # recessed plinth
                units = fx.get("units") or [["larder", length]]
                if any(name == "oven-tower" for name, _ in units):  # the carcass stands open behind the oven's glass
                    at = 0.0
                    for name, w in units:
                        c0, c1 = max(at, 0.018), min(at + w, length - 0.018)
                        at += w
                        if glazed:  # only under the ovens and behind the fridge: the rest is open, lit shelves
                            if name != "larder":
                                box("dark", c0, c1, 0, front - 0.018, z + 0.1, z + (0.69 if name == "oven-tower" else appliances.FRIDGE_H))
                            continue
                        for b0, b1 in (((z + 0.1, z + 0.69), (z + 0.7 + appliances.OVEN_H + appliances.MICRO_H, top))
                                       if name == "oven-tower" else ((z + 0.1, top),)):
                            box("dark", c0, c1, 0, front - 0.018, b0, b1)
                else:
                    box("dark", 0.018, length - 0.018, 0, front - 0.018, z + 0.1, top)  # the carcass, seen in the gaps
                for e0 in (0.0, length - 0.018):  # timber end panels, floor to ceiling, flush with the fronts
                    box("upper", e0, e0 + 0.018, 0, front, z, top)
                pos = 0.0
                for k, (name, w) in enumerate(units):
                    s0, s1 = pos + 0.0015, min(pos + w, length) - 0.0015
                    pos += w
                    side = "hi" if k % 2 == 0 else "lo"

                    def door(z0d, z1d, bar=None, s0=s0, s1=s1, side=side):
                        """A front in the wall units' timber: Shaker with a bar handle (`fronts`), else the flat slab."""
                        if not shaker:
                            box("upper", s0, s1, front - 0.018, front, z0d, z1d)
                        elif bar == "drawer":
                            self._front(box, "upper", s0, s1, front, z0d, z1d, True, {"kind": "h", "length": 0.3})
                        else:
                            self._front(box, "upper", s0, s1, front, z0d, z1d, True,
                                        {"kind": "v", "side": side, "zc": z0d if bar == "low" else z + 1.05,
                                         "length": 0.12 if bar == "low" else 0.45})

                    if glazed:
                        foot = {"oven-tower": 0.7 + appliances.OVEN_H + appliances.MICRO_H + 0.002,
                                "fridge-french": appliances.FRIDGE_H + 0.006}.get(name, 0.102)
                        g0, g1 = max(s0, 0.0185), min(s1, length - 0.0185)
                        if room.spec.get("upperSplit"):  # a pair of doors over the fridge, and one lift-up door on each top cupboard
                            pair = (g1 - g0) / 2 if name == "fridge-french" else 9
                            made = joinery.glass_units(g0, g1, front, z + foot, split, door=pair, split=False) \
                                + joinery.glass_units(g0, g1, front, split, top - 0.002, door=9, split=False)
                        else:
                            made = joinery.glass_units(g0, g1, front, z + foot, top - 0.002, door=9, split=split)
                        for b in made:
                            box(*b)
                    if name == "oven-tower":  # a drawer, an oven with a microwave over it, and a cupboard (appliances.py)
                        y0 = z + 0.7
                        y1 = y0 + appliances.OVEN_H
                        y2 = y1 + appliances.MICRO_H
                        door(z + 0.102, y0 - 0.002, "drawer")
                        e0, e1 = max(s0, 0.018), min(s1, length - 0.018)
                        self._appliance(devices, *appliances.oven(e0, e1, front, y0), origin, u, n)
                        self._appliance(devices, *appliances.microwave(e0, e1, front, y1), origin, u, n)
                        if not glazed:
                            door(y2 + 0.002, split - 0.002, "low")
                    elif name == "fridge-french":  # a white four-door fridge, flush in the joinery with a cupboard over it
                        self._appliance(devices, *appliances.fridge(s0, min(s1, length - 0.018), front), origin, u, n, z)
                        if not glazed:
                            door(z + appliances.FRIDGE_H + 0.006, split - 0.002, "low")
                    elif name == "ovens":
                        door(z + 0.102, z + 0.778, "drawer")
                        for o0, o1 in ((z + 0.8, z + 1.38), (z + 1.402, z + 1.98)):
                            box("oven", s0, s1, front - 0.018, front, o0, o1)
                            box("steel", s0 + 0.05, s1 - 0.05, front, front + 0.025, o1 - 0.07, o1 - 0.056)
                        door(z + 2.002, split - 0.002, "low")
                    elif not glazed:
                        door(z + 0.102, split - 0.002, "tall")
                    if not glazed:
                        door(split + 0.002, top - 0.002, "low")
            elif kind == "worktop-cupboard":  # fixtureEdits: a cupboard standing on the counter in a corner, flush with the tall bank
                front, low, high, top = depth - 0.02, z + 0.9005, z + 1.45, room.ceil_z - 0.003
                split = z + room.spec["upperSplit"]
                box("dark", 0.0, length, 0.0, front - 0.02, low, high - 0.001)
                box("upper", 0.0015, length - 0.0015, front - 0.018, front, low + 0.003, high - 0.002)  # lifts up
                for b in joinery.glass_units(0.0, length, front, high, split, door=9, split=False) \
                        + joinery.glass_units(0.0, length, front, split, top - 0.002, door=9, split=False):
                    box(*b)
            elif kind == "wardrobe":
                top = room.ceil_z - 0.03
                front = depth - 0.05
                if wd:  # gloss lacquer and bronze glass (joinery.wardrobe)
                    others = [(o["x"], o["y"], o["w"], o["d"]) for o in room.level["fixtures"] if o is not fx
                              and o["type"] in ("wardrobe", "tall-units", "counter")]
                    # a cupboard's face stands 5 cm inside its fixture, so the doors here start that much nearer to it
                    blocked = [(b0 + (0.05 if b0 > 0.01 else 0.0), b1 - (0.05 if b1 < length - 0.01 else 0.0)) for b0, b1
                               in fitout.blocked_along((origin.x, origin.y), (u.x, u.y), (n.x, n.y), length, front, others)]
                    made, rails = joinery.wardrobe(length, front, z, top, blocked, fitout.door_runs(length, blocked, filler=0.025))
                    for b in made:
                        box(*b)
                    for e0, e1 in ((-0.002, 0.0), (length, length + 0.002)):  # the lacquer on an end that stands free
                        box("lacquer", e0, e1, 0, front - 0.021, z + 0.075, top)
                    bars = []
                    for r0, r1, ro, rz in rails:
                        p = origin + u * r0 + n * ro
                        bars.append((Vector((p.x, p.y, rz)), Vector((u.x, u.y, 0)), 0.0125, r1 - r0))
                    if bars:
                        cylinders(f"rails-{fx['id']}", bars, pal.named(wd["metal"]), col)
                    continue
                box("dark", 0, length, 0, front - 0.02, z, top)  # carcass and plinth, seen through the gaps
                if shaker:
                    # doors only where they can open: a stretch another cupboard's end stands against (a corner) gets a
                    # fixed panel and a filler instead, and each free run is hung in pairs that meet at their handles
                    others = [(o["x"], o["y"], o["w"], o["d"]) for o in room.level["fixtures"] if o is not fx
                              and o["type"] in ("wardrobe", "tall-units", "counter")]
                    blocked = fitout.blocked_along((origin.x, origin.y), (u.x, u.y), (n.x, n.y), length, front, others)
                    for b0, b1 in blocked:
                        box("wardrobe", b0, b1, front - 0.02, front, z + 0.06, top - 0.003)
                    for r0, r1, sides in fitout.door_runs(length, blocked):
                        step = (r1 - r0) / len(sides)
                        for i, side in enumerate(sides):
                            s0, s1 = r0 + i * step + 0.002, r0 + (i + 1) * step - 0.002
                            if top - z > 2.6:  # Shaker doors to 2.15 m with loft doors over them
                                self._front(box, "wardrobe", s0, s1, front, z + 0.06, z + 2.15, True,
                                            {"kind": "v", "side": side, "zc": z + 1.05, "length": 0.45}, t=0.02)
                                self._front(box, "wardrobe", s0, s1, front, z + 2.154, top - 0.003, True,
                                            {"kind": "v", "side": side, "zc": z + 2.154, "length": 0.12}, t=0.02)
                            else:
                                self._front(box, "wardrobe", s0, s1, front, z + 0.06, top - 0.003, True,
                                            {"kind": "v", "side": side, "zc": z + 1.05, "length": 0.45}, t=0.02)
                    continue
                doors = max(2, round(length / 0.5))
                step = length / doors
                for i in range(doors):
                    s0, s1 = i * step + 0.002, (i + 1) * step - 0.002
                    box("wardrobe", s0, s1, front - 0.02, front, z + 0.06, top - 0.003)
                    if handleless:  # push-to-open: the doors meet in hairline gaps, nothing on their faces
                        continue
                    # a slim vertical brass pull on the edge beside the gap between each pair of doors
                    edge = s1 - 0.035 if i % 2 == 0 else s0 + 0.035
                    box("steel", edge - 0.007, edge + 0.007, front, front + 0.022, z + 0.8, z + 1.45)
        for key, mat in (("base", finish("base", pal.base)), ("upper", finish("upper", pal.upper)), ("vanity", pal.vanity), ("wardrobe", pal.wardrobe),
                         ("basin", pal.basin), ("top", finish("counter", pal.counter)), ("ceramic", pal.ceramic), ("seat", pal.ceramic),
                         ("tray", pal.ceramic), ("steel", pal.steel),
                         ("mirror", pal.mirror), ("glass", pal.glass), ("dark", pal.dark),
                         # a shower niche is lined in the room's own wall slab, if it has one
                         ("ledge", pal.wall_tile(room.spec.get("wallTileKey", "bath")) if room.spec.get("wallTile") else pal.counter),
                         # a tub's apron is clad in the room's own slab, else the vanity's finish
                         ("apron", pal.wall_tile(room.spec.get("wallTileKey", "bath")) if room.spec.get("wallTile") else pal.vanity),
                         ("glow", pal.led), ("console", pal.vanity), ("cistern", pal.vanity), ("hood", pal.steel),
                         ("handle", pal.metal), ("oven", None)):
            if parts[key]:
                mat = mat or pal.oven_glass
                solid(f"fixtures-{key}-{room.id}", parts[key], mat, col,
                      bevel={"ceramic": 0.03, "seat": 0.012, "tray": 0.002, "handle": 0.002}.get(key, 0.003 if key in ("base", "upper", "vanity", "wardrobe", "top", "cistern", "apron", "hood") else 0.0),
                      role="interior")
        for key, mat in (("unit", lambda: finish("upper", pal.upper)), ("gframe", lambda: materials.get("metal-dark")),
                         ("pane", lambda: materials.get("glass-bronze" if wd else "glass-cabinet")),
                         ("shelf", lambda: materials.get("glass-cabinet")), ("cabled", lambda: pal.cabinet_led),
                         ("lacquer", lambda: pal.named(wd["lacquer"])), ("inlay", lambda: pal.named(wd["metal"])),
                         ("lining", lambda: pal.named(wd["lining"]))):
            if parts[key] and not (key == "cabled" and room.spec.get("cabinetLights", True) is False):
                solid(f"cupboard-{key}-{room.id}", parts[key], mat(), col,
                      bevel={"lacquer": 0.0015, "inlay": 0.0008, "gframe": 0.001}.get(key, 0.0), role="interior")
        for key, (boxes, rounds) in devices.items():
            mat = pal.appliance(key)
            if boxes:
                solid(f"appliance-{key}-{room.id}", boxes, mat, col, bevel={"white": 0.0025, "steel": 0.0008}.get(key, 0.0), role="interior")
            if rounds:
                cylinders(f"appliance-{key}-round-{room.id}", rounds, mat, col)

    @staticmethod
    def _appliance(devices, boxes, rounds, origin, u, n, dz=0.0):
        """Place an appliance (appliances.py, in its wall's own frame) in the plan, sorted into `devices` by material."""
        for mat, s0, s1, o0, o1, z0, z1 in boxes:
            devices.setdefault(mat, ([], []))[0].append(fbox(origin, u, n, s0, s1, o0, o1, z0 + dz, z1 + dz))
        axes = {"s": (u.x, u.y, 0), "o": (n.x, n.y, 0), "z": (0, 0, 1)}
        for mat, axis, s, o, z, r, length in rounds:
            p = origin + u * s + n * o
            devices.setdefault(mat, ([], []))[1].append((Vector((p.x, p.y, z + dz)), Vector(axes[axis]), r, length))

    def _toilet(self, room, fx, at, n, z, parts, col):
        """A modelled wall-hung pan (`toilet`, off by default) straight on the finished wall, its cistern taken as built
        into the wall: only a flush plate shows above it. The plan draws a WC a little off its wall, so the pan goes to the
        face of the wall it backs onto rather than to the fixture's own back edge."""
        t = self.cfg["toilet"]
        edges = [room.edges[i] for i in self._wc_walls(room)]
        e = min((e for e in edges if e.n.dot(n) > 0.99), key=lambda e: abs((at - e.A).dot(e.n)), default=None)
        if e is None:
            raise InteriorError(f"toilet: {room.id} has no wall behind {fx['id']}")
        face = 0.011 if room.spec.get("wallTile") else 0.004  # the wall slab's face (walls()), else the paint's
        at = at - n * ((at - e.A).dot(n) - face)
        if not hasattr(self, "_toilet_mesh"):
            self._toilet_mesh = model_mesh(t["model"], self.palette.ceramic)
        obj = bpy.data.objects.new(f"toilet-{fx['id']}", self._toilet_mesh)
        side = Vector((n.y, -n.x))  # the mesh's x: right-handed with n (its y) and up
        obj.matrix_world = Matrix(((side.x, n.x, 0, at.x), (side.y, n.y, 0, at.y), (0, 0, 1, z + t.get("clear", 0.055)), (0, 0, 0, 1)))
        obj["role"] = "interior"
        col.objects.link(obj)
        p = z + t.get("plate", 1.0)
        parts["steel"].append(fbox(at, side, n, -0.12, 0.12, -0.002, 0.009, p, p + 0.16))

    @staticmethod
    def _behind(room, origin, u, length):
        """Windows and doors in the wall behind a counter running `length` from `origin` along u: (s0, s1, bottom, top)."""
        return fitout.openings_behind(room.level["openings"], (origin.x, origin.y), (u.x, u.y), length, SKIN + 0.06)

    BOWL_DEEP = 0.2

    # ---- designed vanities (`vanityDesign`, off by default): the 1 Kanal client's four bathroom references
    def _vanity_design(self, room, fx, spec, box, origin, u, n, length, depth, z, col):
        """A bathroom vanity drawn from a reference, in the room's own finishes: the vanity timber, the counter stone,
        the basin ceramic, the room's metal for taps and the cove light for every glow.

        style "slab": a thick floating timber slab wall to wall, a vessel basin on it at `basins` (m along it), a wall
            spout, a backlit mirror with rounded corners (the powder room).
        style "double": a floating cabinet with handleless doors either side of a lit open niche, a stone top, two
            round vessel basins, wall spouts and two round backlit mirrors, lit underneath; `sinks: 1` for one basin and
            one mirror, centred (Bath 2).
        style "framed": the maintainer's drawing: a floating unit framed in stone, a timber panel over an open hollow
            beside two drawers, a bowl basin on the stone top and an egg-shaped backlit mirror (Bath 4).
        style "curved": rounded ends; a fluted stone band holding two basins cut into the stone top, drawers below, lit
            underneath; one tall mirror with rounded corners, backlit, between two slim wall lights; `sinks: 1` for one
            basin, centred (Bath 3).
        style "slatted": a floating unit faced in vertical timber slats between timber ends, a thin stone top, a slim
            rectangular basin on it with a wall spout, and a tall pill-shaped backlit mirror (Bath 1).
        style "monolith": a thick floating block of the counter stone with a wide trough basin carved into it, over a
            recessed timber drawer with light lines, a wall spout and a tall arched backlit mirror (the master bath).
        """
        pal = self.palette
        style = spec["style"]
        U3, N3, up = Vector((u.x, u.y, 0)), Vector((n.x, n.y, 0)), Vector((0, 0, 1))
        name = f"vanity-{fx['id']}"

        def W(s_, o_, zz):
            p = origin + u * s_ + n * o_
            return Vector((p.x, p.y, zz))

        def plan(poly, z0, z1, mat, tag, holes=()):
            pts = [tuple(origin + u * a + n * b) for a, b in poly]
            hs = [[tuple(origin + u * a + n * b) for a, b in h] for h in holes]
            return prism_object(f"{name}-{tag}", pts, hs, z0, z1, mat, col, bevel=False, role="interior")

        def upright(poly, o0, o1, mat, tag):
            """A plate whose outline is drawn on the wall (s, z), o0..o1 out from it."""
            bm = bmesh.new()
            back = [bm.verts.new(W(a, o0, b)) for a, b in poly]
            front = [bm.verts.new(W(a, o1, b)) for a, b in poly]
            bm.faces.new(back[::-1])
            bm.faces.new(front)
            k = len(poly)
            for i in range(k):
                bm.faces.new((back[i], back[(i + 1) % k], front[(i + 1) % k], front[i]))
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            me = bpy.data.meshes.new(f"{name}-{tag}")
            bm.to_mesh(me)
            bm.free()
            me.materials.append(mat)
            obj = bpy.data.objects.new(me.name, me)
            obj["role"] = "interior"
            col.objects.link(obj)

        def mirror(poly, tag):  # backlit: a glow plate a little larger, then the glass standing off it
            upright(offset_polygon(poly, 0.022), 0.002, 0.008, pal.led, f"{tag}-glow")
            upright(poly, 0.018, 0.028, pal.mirror, tag)

        def vessel(s_, o_, zb, r, h, tag):
            prof = [(0.0, 0.0), (r * 0.5, 0.0), (r * 0.8, h * 0.12), (r * 0.96, h * 0.55), (r, h), (r - 0.007, h),
                    (r * 0.9, h * 0.55), (r * 0.72, h * 0.2), (r * 0.4, h * 0.13), (0.0, h * 0.12)]
            self._lathe(f"{name}-{tag}", prof, W(s_, o_, zb), pal.ceramic, col)
            cylinders(f"{name}-{tag}-drain", [(W(s_, o_, zb + h * 0.12), up, 0.02, 0.004)], pal.steel, col)

        def wall_spout(s_, zc, reach, tag):
            cylinders(f"{name}-{tag}", [(W(s_, 0.0, zc), N3, 0.032, 0.008), (W(s_, 0.0, zc), N3, 0.011, reach),
                                        (W(s_ + 0.11, 0.0, zc), N3, 0.022, 0.006), (W(s_ + 0.11, 0.0, zc), N3, 0.006, 0.07)],
                      pal.steel, col)

        def deck_mixer(s_, o_, ztop, reach, tag):
            cylinders(f"{name}-{tag}", [(W(s_, o_, ztop), up, 0.02, 0.012), (W(s_, o_, ztop), up, 0.013, 0.2),
                                        (W(s_, o_, ztop + 0.19), N3, 0.009, reach),
                                        (W(s_ + 0.07, o_, ztop), up, 0.016, 0.06)], pal.steel, col)

        if style == "slab":
            d0, z1 = min(depth, 0.5), z + 0.86
            box("vanity", 0, length, 0, d0, z + 0.74, z1)
            box("glow", 0.03, length - 0.03, 0.04, d0 - 0.06, z + 0.732, z + 0.738)
            for i, sb in enumerate(spec.get("basins", [length / 2])):
                o_ = d0 * 0.52
                vessel(sb, o_, z1, 0.2, 0.14, f"basin{i}")
                wall_spout(sb, z + 1.08, o_ - 0.07, f"spout{i}")
                mirror(fitout.rounded_rect(sb - 0.3, sb + 0.3, z + 1.22, z + 2.06, 0.08, 0.08), f"mirror{i}")
        elif style == "double":
            d0 = min(depth - 0.02, 0.5)
            cx, nw = length / 2, min(0.45, length * 0.26)
            stone = spec.get("front")  # a wall slab's key: a fixed panel of that stone each side, with no doors, and the
            niche = "vanity"  # niche lined in it
            if stone:
                slab = pal.wall_tile(stone)
                for tag, a, b in (("l", 0.0, cx - nw / 2), ("r", cx + nw / 2, length)):
                    blocks = spec.get("blocks", 1)  # laid as this many blocks a side, an open joint between them
                    cuts = [a + (b - a) * k / blocks for k in range(blocks + 1)]
                    solid(f"{name}-front-{tag}", [fbox(origin, u, n, c0 + (0.003 if k else 0), c1 - (0.003 if k < blocks - 1 else 0), 0, d0, z + 0.38, z + 0.8)
                                                  for k, (c0, c1) in enumerate(zip(cuts, cuts[1:]))], slab, col, bevel=0.003, role="interior")
                    for c in cuts[1:-1]:
                        box("dark", c - 0.003, c + 0.003, 0, d0 - 0.012, z + 0.381, z + 0.799)
                solid(f"{name}-niche", [fbox(origin, u, n, cx - nw / 2, cx + nw / 2, 0, 0.018, z + 0.38, z + 0.8)], slab, col, role="interior")
                solid(f"{name}-niche-floor", [fbox(origin, u, n, cx - nw / 2, cx + nw / 2, 0.018, d0 - 0.002, z + 0.38, z + 0.4)],
                      pal.floor(spec["nicheFloor"]), col, role="interior")
            for a, b in () if stone else ((0.004, cx - nw / 2), (cx + nw / 2, length - 0.004)):  # two handleless doors a side
                box("dark", a + 0.006, b - 0.006, 0, d0 - 0.02, z + 0.38, z + 0.8)  # each side's carcass, not the niche
                m = (a + b) / 2
                for c, d in ((a, m), (m, b)):
                    box("vanity", c + 0.002, d - 0.002, d0 - 0.02, d0, z + 0.382, z + 0.798)
            n0, n1 = cx - nw / 2, cx + nw / 2  # the open niche, lined in the timber and lit from its top
            for b in () if stone else ((n0, n0 + 0.018, 0, d0, z + 0.38, z + 0.8), (n1 - 0.018, n1, 0, d0, z + 0.38, z + 0.8),
                      (n0, n1, 0, d0 - 0.01, z + 0.38, z + 0.4), (n0, n1, 0, 0.018, z + 0.38, z + 0.8)):
                box(niche, *b)
            box("glow", n0 + 0.03, n1 - 0.03, 0.05, d0 - 0.08, z + 0.792, z + 0.797)
            box("top", 0, length, 0, d0 + 0.01, z + 0.8, z + 0.84)
            box("glow", 0.04, length - 0.04, 0.03, d0 - 0.05, z + 0.372, z + 0.378)
            sinks = (length / 4, 3 * length / 4) if spec.get("sinks", 2) == 2 else (cx,)
            r = min(0.2, length / 4 - 0.08) if len(sinks) == 2 else 0.21
            rm = min(0.33, length / 4 - 0.05) if len(sinks) == 2 else min(0.4, length / 2 - 0.15)
            for i, sb in enumerate(sinks):
                o_ = d0 * 0.55
                vessel(sb, o_, z + 0.84, r, 0.13, f"basin{i}")
                wall_spout(sb, z + 1.05, o_ - 0.06, f"spout{i}")
                mirror(fitout.circle(sb, z + 1.62, rm), f"mirror{i}")
        elif style == "framed":
            # the maintainer's drawing: a floating unit framed in the counter stone, split by a slim stone divider; on
            # the left a timber panel over an open hollow, on the right two timber drawers; a bowl basin on the stone
            # top under an egg-shaped backlit mirror
            d0, cx = min(depth - 0.02, 0.5), length / 2
            z0, z1, t, rec = z + 0.38, z + 0.82, 0.04, 0.006
            zm = (z0 + z1) / 2
            for b in ((0, length, 0, d0 + 0.01, z1 - t, z1), (0, length, 0, d0, z0, z0 + t),  # top and bottom
                      (0, t, 0, d0, z0 + t, z1 - t), (length - t, length, 0, d0, z0 + t, z1 - t),  # the two ends
                      (cx - 0.012, cx + 0.012, 0, d0, z0 + t, z1 - t)):  # the slim divider
                box("top", *b)
            box("vanity", t, length - t, 0, 0.018, z0 + t, z1 - t)  # the back, timber, seen in the hollow
            box("dark", cx + 0.012, length - t, 0.018, d0 - rec - 0.02, z0 + t, z1 - t)  # the drawers' carcass
            box("dark", t, cx - 0.012, 0.018, d0 - rec - 0.02, zm, z1 - t)  # behind the panel
            box("vanity", t, cx - 0.012, 0.018, d0 - rec, zm - 0.018, zm)  # the hollow's ceiling
            box("vanity", t + 0.002, cx - 0.014, d0 - rec - 0.02, d0 - rec, zm + 0.002, z1 - t - 0.002)  # the panel
            for a_, b_ in ((z0 + t + 0.002, zm - 0.003), (zm + 0.003, z1 - t - 0.002)):  # two drawers
                box("vanity", cx + 0.014, length - t - 0.002, d0 - rec - 0.02, d0 - rec, a_, b_)
            box("glow", t, length - t, 0.03, d0 - 0.05, z0 - 0.008, z0 - 0.002)
            box("glow", t + 0.01, cx - 0.03, 0.04, d0 - 0.06, zm - 0.024, zm - 0.019)  # a light in the hollow
            r = min(0.2, d0 / 2 - 0.04)
            vessel(cx, d0 * 0.56, z1, r, 0.13, "basin")
            deck_mixer(cx, 0.06, z1, d0 * 0.56 - 0.1, "mixer")
            mirror(fitout.egg(cx, z + 1.6, min(0.32, length / 2 - 0.06), 0.46), "mirror")
        elif style == "curved":
            d0 = min(depth - 0.02, 0.55)
            rc = min(0.22, d0 * 0.45)
            band = fitout.front_rounded(0, length, 0, d0, rc)
            plan(fitout.front_rounded(0.02, length - 0.02, 0, d0 - 0.03, rc - 0.01), z + 0.4, z + 0.62, pal.vanity, "drawers")
            for k in (1, 2):  # three drawers: their joints across the front
                box("dark", length * k / 3 - 0.002, length * k / 3 + 0.002, d0 - 0.032, d0 - 0.027, z + 0.4, z + 0.62)
            plan(fitout.front_rounded(0.008, length - 0.008, 0, d0 - 0.008, rc - 0.003), z + 0.62, z + 0.8, pal.counter, "band")
            flutes = [(W(a, b, z + 0.622), up, 0.0115, 0.176) for a, b in fitout.along_outline(band, 0.03, skip_back=True)]
            cylinders(f"{name}-flutes", flutes, pal.counter, col)
            holes, bowls = [], []
            sinks = (length / 4, 3 * length / 4) if spec.get("sinks", 2) == 2 else (length / 2,)
            hw = min(0.25, length / 4 - 0.07) if len(sinks) == 2 else min(0.3, length / 4)
            for sb in sinks:
                holes.append(fitout.rounded_rect(sb - hw, sb + hw, 0.1, d0 - 0.07, 0.05, 0.05))
            plan(fitout.front_rounded(0, length, 0, d0 + 0.02, rc + 0.01), z + 0.8, z + 0.86, pal.counter, "top", holes)
            for i, h in enumerate(holes):  # the basins carved from the same stone: a floor and walls round it
                plan(h, z + 0.72, z + 0.735, pal.counter, f"bowl{i}")
                plan(offset_polygon(h, 0.012), z + 0.735, z + 0.8, pal.counter, f"bowl{i}-wall", [h])
                sb = sum(q[0] for q in h) / len(h)
                cylinders(f"{name}-drain{i}", [(W(sb, d0 * 0.45, z + 0.735), up, 0.02, 0.003)], pal.steel, col)
                deck_mixer(sb, 0.05, z + 0.86, 0.09, f"mixer{i}")
            plan(fitout.front_rounded(0.05, length - 0.05, 0.03, d0 - 0.08, rc * 0.7), z + 0.392, z + 0.398, pal.led, "glow")
            cx, mw = length / 2, min(0.9, length - 0.6)  # taller than wide, clear of the taps
            mirror(fitout.rounded_rect(cx - mw / 2, cx + mw / 2, z + 1.13, z + 2.3, 0.32, 0.08), "mirror")
            for sl in (cx - mw / 2 - 0.17, cx + mw / 2 + 0.17):  # slim wall lights: a glowing tube between brass caps
                box("steel", sl - 0.022, sl + 0.022, 0, 0.03, z + 1.5, z + 1.84)
                cylinders(f"{name}-sconce-{sl:.2f}", [(W(sl, 0.065, z + 1.5), up, 0.038, 0.02),
                                                       (W(sl, 0.065, z + 1.82), up, 0.038, 0.02)], pal.steel, col)
                cylinders(f"{name}-sconce-glow-{sl:.2f}", [(W(sl, 0.065, z + 1.52), up, 0.034, 0.3)], pal.led, col)
                box("steel", sl - 0.012, sl + 0.012, 0.03, 0.065, z + 1.66, z + 1.68)
        elif style == "slatted":
            d0, cx = min(depth - 0.02, 0.48), length / 2
            z0, z1, e = z + 0.42, z + 0.8, 0.018
            box("dark", e, length - e, 0, d0 - 0.03, z0, z1)  # dark behind the slats' gaps
            for a, b in ((0, e), (length - e, length)):
                box("vanity", a, b, 0, d0, z0, z1)
            k = max(1, round((length - 2 * e) / 0.034))
            step = (length - 2 * e) / k
            for i in range(k):  # push-to-open fronts behind vertical slats with 7 mm gaps
                a = e + i * step
                box("vanity", a + 0.0035, a + step - 0.0035, d0 - 0.03, d0 - 0.004, z0 + 0.002, z1 - 0.003)
            box("top", 0, length, 0, d0 + 0.012, z1, z1 + 0.03)
            box("glow", 0.04, length - 0.04, 0.03, d0 - 0.06, z0 - 0.008, z0 - 0.002)
            zt, oc, hw, hd = z1 + 0.03, d0 * 0.54, min(0.27, length / 2 - 0.12), 0.17
            rim = fitout.rounded_rect(cx - hw, cx + hw, oc - hd, oc + hd, 0.045, 0.045)
            inner = offset_polygon(rim, -0.011)
            plan(rim, zt, zt + 0.12, pal.ceramic, "basin", [inner])
            plan(inner, zt, zt + 0.018, pal.ceramic, "basin-floor")
            cylinders(f"{name}-drain", [(W(cx, oc, zt + 0.018), up, 0.02, 0.003)], pal.steel, col)
            wall_spout(cx, z + 1.07, oc - 0.06, "spout")
            mirror(fitout.rounded_rect(cx - 0.3, cx + 0.3, z + 1.18, z + 2.22, 0.296, 0.296), "mirror")
        elif style == "monolith":
            d0, cx = min(depth - 0.02, 0.52), length / 2
            zt0, zt1 = z + 0.7, z + 0.86  # a 16 cm block of the counter stone
            hw = min(0.36, length / 2 - 0.15)
            trough = fitout.rounded_rect(cx - hw, cx + hw, 0.11, d0 - 0.07, 0.05, 0.05)
            plan([(0, 0), (length, 0), (length, d0), (0, d0)], zt0, zt1, pal.counter, "block", [trough])
            plan(trough, zt0 + 0.02, zt0 + 0.035, pal.counter, "trough-floor")
            oc = (0.11 + d0 - 0.07) / 2
            cylinders(f"{name}-drain", [(W(cx, oc, zt0 + 0.035), up, 0.024, 0.003)], pal.steel, col)
            a, b = 0.07, length - 0.07  # the drawer, set back under the stone
            box("dark", a, b, 0, d0 - 0.09, z + 0.48, zt0)
            box("vanity", a, b, d0 - 0.09, d0 - 0.07, z + 0.482, zt0 - 0.012)
            box("glow", a, b, d0 - 0.07, d0 - 0.03, zt0 - 0.005, zt0 - 0.001)  # a light line down the drawer front
            box("glow", a + 0.04, b - 0.04, 0.04, d0 - 0.13, z + 0.472, z + 0.478)
            wall_spout(cx, z + 1.0, oc - 0.05, "spout")
            mirror(fitout.rounded_rect(cx - 0.34, cx + 0.34, z + 1.12, z + 2.3, 0.336, 0.04), "mirror")
        else:
            raise InteriorError(f"vanityDesign: unknown style {style}")

    @staticmethod
    def _lathe(name, profile, centre, mat, col, steps=48):
        """A round solid turned from a profile of (radius, height) points about a vertical axis at `centre`."""
        bm = bmesh.new()
        vs = [bm.verts.new((centre.x + r, centre.y, centre.z + h)) for r, h in profile]
        es = [bm.edges.new((vs[i], vs[i + 1])) for i in range(len(vs) - 1)]
        bmesh.ops.spin(bm, geom=vs + es, cent=centre, axis=(0, 0, 1), angle=2 * math.pi, steps=steps, use_merge=True)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        for f in bm.faces:
            f.smooth = True
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mat)
        obj = bpy.data.objects.new(name, me)
        obj["role"] = "interior"
        col.objects.link(obj)
        return obj

    @staticmethod
    def _frame(fx):
        """A wall-backed fixture's frame as fixtures() lays it out: origin, u along it, n out from its wall, its length
        and depth, already clear of the painted wall."""
        back = fx["back"]
        length, depth = (fx["d"], fx["w"]) if back in ("left", "right") else (fx["w"], fx["d"])
        (ox, oy), (nx, ny) = fitout.facing(fx)[1], fitout.facing(fx)[0]
        if back == "left":
            origin, u = Vector((fx["x"], fx["y"])), Vector((0, 1))
        elif back == "right":
            origin, u = Vector((fx["x"] + fx["w"], fx["y"])), Vector((0, 1))
        elif back == "front":
            origin, u = Vector((fx["x"], fx["y"])), Vector((1, 0))
        else:
            origin, u = Vector((fx["x"], fx["y"] + fx["d"])), Vector((1, 0))
        n = Vector((nx, ny))
        if not fx.get("detached"):
            origin, depth = origin + n * 0.018, depth - 0.018
        return origin, u, n, length, depth

    @staticmethod
    def _bowl(length, depth):
        """An undermount sink's opening in its own frame (s0, s1, o0, o1), and the bowls under it as (s0, s1): one, or a
        large and a small one when the sink is over a metre long."""
        b = (0.05, length - 0.05, 0.09, depth - 0.06)
        if b[1] - b[0] > 0.9:
            split = b[0] + (b[1] - b[0]) * 0.58
            return b, [(b[0], split - 0.012), (split + 0.012, b[1])]
        return b, [(b[0], b[1])]

    def _sink_holes(self, room, fx, origin, u, n, length, depth):
        """The openings of the undermount sinks set into a counter (`sinkStyle`), in the counter's frame."""
        if room.spec.get("sinkStyle") != "undermount":
            return []
        out = []
        for sk in room.level["fixtures"]:
            if sk["type"] != "sink" or not (fx["x"] - 0.01 <= sk["x"] + sk["w"] / 2 <= fx["x"] + fx["w"] + 0.01
                                            and fx["y"] - 0.01 <= sk["y"] + sk["d"] / 2 <= fx["y"] + fx["d"] + 0.01):
                continue
            so, su, sn, sl, sd = self._frame(sk)
            (s0, s1, o0, o1), _ = self._bowl(sl, sd)
            pts = [so + su * a + sn * b for a in (s0, s1) for b in (o0, o1)]
            ss = [(p - origin).dot(u) for p in pts]
            oo = [(p - origin).dot(n) for p in pts]
            out.append((max(min(ss), 0.0), min(max(ss), length), max(min(oo), 0.0), min(max(oo), depth)))
        return out

    def _undermount_sink(self, room, fx, devices, origin, u, n, length, depth, z, col):
        """`sinkStyle: "undermount"` (off by default): a brushed-steel bowl (or a large and a small one) under an opening
        cut in the stone top, with a drain in each, and a gooseneck mixer with a side lever behind it."""
        steel = devices.setdefault("steel", ([], []))[0]
        rounds = devices.setdefault("steel-dark", ([], []))[1]
        (b0, b1, c0, c1), bowls = self._bowl(length, depth)
        zt, t = z + 0.87, 0.006
        zb = zt - self.BOWL_DEEP
        for s0, s1 in bowls:
            steel += [fbox(origin, u, n, s0, s1, c0, c1, zb - t, zb),  # the floor of the bowl
                      fbox(origin, u, n, s0, s1, c0, c0 + t, zb, zt), fbox(origin, u, n, s0, s1, c1 - t, c1, zb, zt),
                      fbox(origin, u, n, s0, s0 + t, c0, c1, zb, zt), fbox(origin, u, n, s1 - t, s1, c0, c1, zb, zt)]
            if s0 > b0:  # the web between two bowls, below the stone
                steel.append(fbox(origin, u, n, s0 - 0.024, s0, c0, c1, zb, zt - 0.03))
            p = origin + u * ((s0 + s1) / 2) + n * ((c0 + c1) / 2 + 0.04)
            rounds += [(Vector((p.x, p.y, zb)), Vector((0, 0, 1)), 0.045, 0.002),
                       (Vector((p.x, p.y, zb + 0.002)), Vector((0, 0, 1)), 0.03, 0.001)]
        # the mixer: behind the (larger) bowl, its spout reaching over the bowl's middle
        s, ot, top = (bowls[0][0] + bowls[0][1]) / 2, c0 / 2, z + 0.9
        base = origin + u * s + n * ot
        satin = devices.setdefault("steel", ([], []))[1]
        satin += [(Vector((base.x, base.y, top)), Vector((0, 0, 1)), 0.026, 0.045)]
        side = base + u * 0.026
        satin += [(Vector((side.x, side.y, top + 0.03)), Vector((u.x, u.y, 0)), 0.012, 0.022),  # the lever's hub
                  (Vector((side.x, side.y, top + 0.03)) + Vector((u.x, u.y, 0)) * 0.018, Vector((u.x, u.y, 0.35)).normalized(), 0.0065, 0.09)]
        h, r = top + 0.34, 0.1
        path = [(0.0, top + 0.04), (0.0, h)]
        path += [(r - r * math.cos(a), h + r * math.sin(a)) for a in (math.pi * k / 24 for k in range(1, 25))]
        path.append((2 * r, h - 0.05))
        pts = [base + n * o for o, _ in path]
        self._tube(f"tap-{fx['id']}", [(p.x, p.y, zz) for p, (_, zz) in zip(pts, path)], 0.0125, self.palette.satin, col)
        tip = base + n * (2 * r)
        satin.append((Vector((tip.x, tip.y, h - 0.07)), Vector((0, 0, 1)), 0.0155, 0.025))

    @staticmethod
    def _tube(name, pts, radius, mat, col):
        """A round tube along a polyline (a tap's gooseneck), made from a bevelled curve and kept as a smooth mesh."""
        cu = bpy.data.curves.new(name, "CURVE")
        cu.dimensions = "3D"
        cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = radius, 4, True
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for i, p in enumerate(pts):
            sp.points[i].co = (p[0], p[1], p[2], 1.0)
        tmp = bpy.data.objects.new(name + "-curve", cu)
        col.objects.link(tmp)
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
        bpy.data.objects.remove(tmp)
        bpy.data.curves.remove(cu)
        for poly in me.polygons:
            poly.use_smooth = True
        me.materials.clear()
        me.materials.append(mat)
        obj = bpy.data.objects.new(name, me)
        obj["role"] = "interior"
        col.objects.link(obj)
        return obj

    def _pyramid_hood(self, room, devices, parts, origin, u, n, length, z):
        """`hoodStyle: "pyramid"` (off by default): a brushed-steel chimney hood over a hob, as fitted over gas hobs: a
        canopy with a straight front band and sloping sides narrowing to a two-part telescopic flue up to the ceiling, a
        row of push buttons on the band, baffle filters and two lamps underneath."""
        def taper(lo, hi):  # a solid whose bottom and top are different rectangles (s0, s1, o0, o1, z)
            b, t = fbox(origin, u, n, *lo[:4], lo[4], lo[4]), fbox(origin, u, n, *hi[:4], hi[4], hi[4])
            return b[:4] + t[4:]

        steel = devices.setdefault("steel", ([], []))[0]
        dark = devices.setdefault("steel-dark", ([], []))[0]
        c = length / 2
        s0, s1, deep = -0.03, length + 0.03, 0.5
        cz = z + 1.56  # 0.66 m over the burners
        band = cz + 0.06
        rise = cz + 0.38
        fw, fd = 0.14, 0.24  # the flue's half width and depth
        steel.append(fbox(origin, u, n, s0, s1, 0.0, deep, cz, band))  # the front band
        steel.append(taper((s0, s1, 0.0, deep, band), (c - fw - 0.01, c + fw + 0.01, 0.0, fd + 0.02, rise)))  # the canopy
        ceiling = room.ceil_z - 0.002
        joint = (rise + ceiling) / 2
        steel.append(fbox(origin, u, n, c - fw, c + fw, 0.0, fd, rise, joint + 0.02))  # the lower flue, inside the upper
        steel.append(fbox(origin, u, n, c - fw - 0.004, c + fw + 0.004, 0.0, fd + 0.004, joint, ceiling))
        for k in range(4):  # push buttons at the right of the band
            b = s1 - 0.09 - k * 0.04
            dark.append(fbox(origin, u, n, b - 0.012, b + 0.012, deep, deep + 0.003, cz + 0.02, cz + 0.04))
        for f0, f1 in ((s0 + 0.06, c - 0.015), (c + 0.015, s1 - 0.06)):  # two baffle filters under the canopy
            dark.append(fbox(origin, u, n, f0, f1, 0.07, deep - 0.1, cz - 0.003, cz))
        for lamp in (s0 + 0.12, s1 - 0.12):
            parts["glow"].append(fbox(origin, u, n, lamp - 0.03, lamp + 0.03, deep - 0.08, deep - 0.03, cz - 0.004, cz - 0.001))

    @staticmethod
    def _front(box, key, s0, s1, front, z0, z1, shaker, handle=None, t=0.018, recess=0.008):
        """A door or drawer front (fitout.front_boxes) with its face at `front`: the frame `t` deep, the panel recessed
        `recess` behind it, and any bar handle on standoffs in the metal finish."""
        layers = {"frame": (key, front - t, front), "panel": (key, front - t, front - recess),
                  "post": ("handle", front, front + fitout.BAR_STANDOFF),
                  "bar": ("handle", front + fitout.BAR_STANDOFF, front + fitout.BAR_STANDOFF + fitout.BAR_T)}
        for layer, a0, a1, b0, b1 in fitout.front_boxes(s0, s1, z0, z1, shaker, handle):
            k, o0, o1 = layers[layer]
            box(k, a0, a1, o0, o1, b0, b1)

    @staticmethod
    def _sinks(room, fx, origin, u, length, margin=0.05):
        """Where the sinks set into a counter lie along it, (s0, s1) with a margin, when the room keeps wall units off
        them (`clearOverSinks`, off by default)."""
        if not room.spec.get("clearOverSinks"):
            return []
        sinks = [(h["x"], h["y"], h["w"], h["d"]) for h in room.level["fixtures"] if h["type"] == "sink"
                 and fx["x"] - 0.01 <= h["x"] + h["w"] / 2 <= fx["x"] + fx["w"] + 0.01
                 and fx["y"] - 0.01 <= h["y"] + h["d"] / 2 <= fx["y"] + fx["d"] + 0.01]
        return fitout.spans_along((origin.x, origin.y), (u.x, u.y), length, sinks, margin)

    @staticmethod
    def _hobs(room, fx, origin, u, length, margin=0.05):
        """Where the hobs set into a counter lie along it, (s0, s1) with a margin, when the room has a hood over them."""
        if not room.spec.get("hood"):
            return []
        hobs = [(h["x"], h["y"], h["w"], h["d"]) for h in room.level["fixtures"] if h["type"] == "hob"
                and fx["x"] - 0.01 <= h["x"] + h["w"] / 2 <= fx["x"] + fx["w"] + 0.01
                and fx["y"] - 0.01 <= h["y"] + h["d"] / 2 <= fx["y"] + fx["d"] + 0.01]
        return fitout.spans_along((origin.x, origin.y), (u.x, u.y), length, hobs, margin)

    def _modern_counter(self, room, fx, box, origin, u, n, length, depth, z, upper, col):
        """A handleless counter: flat fronts opened from a recessed groove under a thin stone top, the top running down
        a free end as a waterfall, a stone slab splashback, and wall units to the ceiling with a light line beneath."""
        spec = room.spec
        shaker = self.opt(room, "fronts") == "shaker"
        front = depth - 0.02
        box("dark", 0.0, length, 0.06, depth - 0.07, z, z + 0.1)  # recessed plinth
        holes = self._sink_holes(room, fx, origin, u, n, length, depth)
        # the carcass, seen in the gaps and the groove: lower under a sink's bowl
        for c0, c1, low in fitout.split_runs(length, [(h[0], h[1]) for h in holes]):
            box("dark", c0, c1, 0, front - 0.018, z + 0.1, z + 0.87 - (self.BOWL_DEEP + 0.012 if low else 0.0))
        mods = max(1, round(length / 0.6))
        w = length / mods
        if fx.get("plain"):  # fixtureEdits: the end of a run, a plain panel with no doors or drawers
            box("base", 0.0015, length - 0.0015, front - 0.018, front, z + 0.102, z + 0.82)
            mods = 0
        if fx.get("fronts"):  # fixtureEdits: each front in turn, [start, end, "door", "drawers" or "panel"], in metres along
            for f0, f1, front_kind in fx["fronts"]:
                for z0, z1 in ((0.102, 0.43), (0.462, 0.82)) if front_kind == "drawers" else ((0.102, 0.82),):
                    box("base", f0 + 0.0015, f1 - 0.0015, front - 0.018, front, z + z0, z + z1)
            mods = 0
        for i in range(mods):
            s0, s1 = i * w + 0.0015, (i + 1) * w - 0.0015
            if i % 3 == 0 and w <= 0.9:  # a pair of deep drawers, the upper one opened from the groove under the top
                for z0, z1 in ((z + 0.102, z + 0.43), (z + 0.462, z + 0.82)):
                    if shaker:  # framed, with a bar on the top rail
                        self._front(box, "base", s0, s1, front, z0, z1, True, {"kind": "h", "length": 0.3})
                    else:
                        box("base", s0, s1, front - 0.018, front, z0, z1)
            elif shaker:  # a framed door with a bar near its top, at the edge away from its hinge
                self._front(box, "base", s0, s1, front, z + 0.102, z + 0.82, True,
                            {"kind": "v", "side": "hi" if i % 2 else "lo", "zc": z + 0.82, "length": 0.16})
            else:
                box("base", s0, s1, front - 0.018, front, z + 0.102, z + 0.82)
        top1 = z + 0.9
        for t0, t1, o0, o1 in fitout.top_pieces(length, depth, holes):  # the stone, cut round any undermount sink
            box("top", t0, t1, o0, o1, z + 0.87, top1)
        if spec.get("waterfall"):
            for end in (0.0, length):
                out = -0.25 if end == 0.0 else 0.25
                probe = origin + u * (end + out) + n * (depth / 2)
                taken = any(o is not fx and o["x"] - 0.05 <= probe.x <= o["x"] + o["w"] + 0.05 and o["y"] - 0.05 <= probe.y <= o["y"] + o["d"] + 0.05
                            for o in room.level["fixtures"])
                if room.contains(probe) and not taken:
                    a0, a1 = (-0.03, 0.0) if end == 0.0 else (length, length + 0.03)
                    if spec["waterfall"] == "panel":  # the stone on top only: a panel like the fronts closes the end
                        box("top", a0, a1, 0, depth, z + 0.87, top1)
                        box("base", a0, a1, 0, depth, z, z + 0.8695)
                    else:
                        box("top", a0, a1, 0, depth, z, top1)
        behind = self._behind(room, origin, u, length)
        if spec.get("splashback") == "slab" and not fx.get("detached"):
            high = z + 1.45 if upper else top1 + spec.get("splashHeight", 0.55)
            # stop under any window in the wall behind
            spans = [(0.0, length, high)]
            for o0, o1, bottom, _ in behind:
                if bottom >= high:
                    continue
                nxt = []
                for s0, s1, h in spans:
                    if o1 <= s0 or o0 >= s1:
                        nxt.append((s0, s1, h))
                        continue
                    nxt += [(s0, o0, h), (o0, o1, min(h, bottom - 0.01)), (o1, s1, h)]
                spans = [(max(s0, 0.0), min(s1, length), h) for s0, s1, h in nxt]
            if spec.get("splashCorner") and "upperFrom" in fx:  # on into the corner over the counter it meets
                ax = 0 if abs(u.x) > 0.5 else 1
                spans.append((-(origin[ax] - fx["upperFrom"]) * u[ax] + 0.0125, 0.0, high))
            for s0, s1, h in spans:
                if s1 - s0 > 0.01 and h - top1 > 0.02:
                    box("top", s0, s1, 0, 0.012, top1, h)
        if upper:
            # wall units to the ceiling, either side of any window or door they would cover
            zb, zt = z + 1.45, room.ceil_z - 0.005
            clear = [(o0 - 0.05, o1 + 0.05) for o0, o1, _, top in behind if top > zb] + self._hobs(room, fx, origin, u, length) \
                + self._sinks(room, fx, origin, u, length)
            # `upperFrom` on the fixture (fixtureEdits, off by default): the plan coordinate, along the run, where the wall
            # units start when they carry on past the counter's start into the corner over the counter it meets
            ax = 0 if abs(u.x) > 0.5 else 1
            lead = max(0.0, (origin[ax] - fx["upperFrom"]) * u[ax]) if "upperFrom" in fx else 0.0
            corner = fx.get("upperCorner")  # fixtureEdits: a unit across the corner, and on along the other wall to a window
            if corner:
                clear.append((-lead - 1.0, self._corner_uppers(room, corner, origin, u, n, zb, zt, col)))
            spans = self._gaps(length + lead, [(c0 + lead, c1 + lead) for c0, c1 in clear], least=0.25 if corner else 0.3)
            for s0, s1 in [(a - lead, b - lead) for a, b in spans]:
                run = s1 - s0
                if spec.get("upperStyle") == "glass":  # framed glass doors over lit shelves (joinery.glass_units)
                    if spec.get("upperSplit"):  # two tiers parted at one height all round, the top one a single lift-up door
                        zs = z + spec["upperSplit"]
                        made = joinery.glass_units(s0, s1, 0.33, zb, zs, split=False) + joinery.glass_units(s0, s1, 0.33, zs, zt, door=9, split=False)
                    else:
                        made = joinery.glass_units(s0, s1, 0.33, zb, zt)
                    for b in made:
                        box(*b)
                elif shaker:  # finished ends in the units' timber where a run stops (beside a hood or a window)
                    box("dark", s0 + 0.016, s1 - 0.016, 0, 0.33 - 0.018, zb, zt)
                    for e0 in (s0, s1 - 0.016):
                        box("upper", e0, e0 + 0.016, 0, 0.33 - 0.018, zb, zt)
                else:
                    box("dark", s0, s1, 0, 0.33 - 0.018, zb, zt)
                ups = max(1, round(run / 0.5))
                uw = run / ups
                for i in range(0 if spec.get("upperStyle") == "glass" else ups):
                    a0, a1 = s0 + i * uw + 0.0015, s0 + (i + 1) * uw - 0.0015
                    if not shaker:
                        box("upper", a0, a1, 0.33 - 0.018, 0.33, zb + 0.002, zt - 0.002)
                        continue
                    # framed doors, in two tiers when the units are tall, each with a bar at its foot
                    side = "hi" if i % 2 else "lo"
                    zs = zb + 0.9 if zt - zb > 1.2 else None
                    for t0, t1, bar in (((zb + 0.002, zs - 0.0015, 0.16), (zs + 0.0015, zt - 0.002, 0.12)) if zs
                                        else ((zb + 0.002, zt - 0.002, 0.16),)):
                        self._front(box, "upper", a0, a1, 0.33, t0, t1, True,
                                    {"kind": "v", "side": side, "zc": t0, "length": bar})
                unlit = spec.get("cabinetLights", True) is False
                if not unlit:
                    box("glow", s0 + 0.03, s1 - 0.03, 0.27, 0.3, zb - 0.005, zb)
                at = origin + u * ((s0 + s1) / 2) + n * 0.28
                self.lights.append({"kind": "wash", "room": room.id, "at": (at.x, at.y, zb - 0.02), "length": max(0.3, run - 0.1),
                                    "angle": math.atan2(u.y, u.x), "hidden": unlit})

    def _corner_uppers(self, room, corner, origin, u, n, zb, zt, col):
        """`upperCorner` on a counter (fixtureEdits, off by default): {"at": [x, y] the corner of the two walls' faces, "along":
        how far the corner unit runs along this counter's wall, "out": and along the other wall, "to": where the units on
        that wall end (a window's edge), "post": the slim post between their doors}, in metres. One angled glass door
        crosses the corner; a second unit, hinged at the window, carries on to it. Returns where the corner unit ends
        along this counter."""
        at = Vector(corner["at"]) + (u + n) * 0.018  # clear of both painted walls, as the counters are
        a, w, end, post, deep = corner["along"], corner["out"], corner["to"], corner["post"], 0.33
        zs = room.floor_z + FLOOR_T + room.spec["upperSplit"]
        prisms, boxes = {}, {}
        for t0, t1 in ((zb, zs), (zs, zt)):
            for part, poly, z0, z1 in joinery.corner_unit(a, w, deep, t0, t1):
                prisms.setdefault(part, []).append(([at + u * x + n * y for x, y in poly], z0, z1))
            made = joinery.glass_units(w, end, deep, t0, t1, door=9, split=False)
            # its door stands clear of the corner's: the post takes the first few centimetres of the face
            made = [b for b in made if b[0] not in ("gframe", "pane")] + joinery.glass_door(w + post, end - joinery.GAP, deep, t0, t1)
            made.append(("gframe", w + 0.001, w + post - joinery.GAP, deep - joinery.DOOR_T, deep, t0, t1))
            for part, *b in made:
                boxes.setdefault(part, []).append(fbox(at, n, u, *b))
        finish = {"unit": self.palette.named(room.spec["joinery"]["upper"]), "gframe": materials.get("metal-dark"),
                  "pane": materials.get("glass-cabinet"), "shelf": materials.get("glass-cabinet"), "cabled": self.palette.cabinet_led}
        unlit = room.spec.get("cabinetLights", True) is False
        if unlit:
            del finish["cabled"]
        for part, mat in finish.items():
            bevel = 0.001 if part == "gframe" else 0.0
            solid(f"cupboard-corner-{part}-{room.id}", boxes[part], mat, col, bevel=bevel, role="interior")
            verts, faces = [], []
            for poly, z0, z1 in prisms[part]:
                k, m = len(verts), len(poly)
                verts += [(p.x, p.y, z0) for p in poly] + [(p.x, p.y, z1) for p in poly]
                faces += [tuple(range(k, k + m)), tuple(range(k + m, k + 2 * m))]
                faces += [(k + i, k + (i + 1) % m, k + m + (i + 1) % m, k + m + i) for i in range(m)]
            obj = mesh_object(f"cupboard-angled-{part}-{room.id}", verts, faces, mat, col, role="interior")
            bm = bmesh.new()
            bm.from_mesh(obj.data)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bm.to_mesh(obj.data)
            bm.free()
            if bevel:
                add_bevel(obj, bevel)
        # the light line under the units' front edge, as the straight runs have: across the corner, then on to the window
        p, q = at + u * deep + n * w, at + u * a + n * deep
        d = (q - p).normalized()
        back = Vector((-d.y, d.x))
        if back.dot(u + n) > 0:
            back = -back
        if not unlit:
            solid(f"cupboard-corner-glow-{room.id}", [fbox(p, d, back, 0.05, (q - p).length - 0.05, 0.03, 0.06, zb - 0.005, zb),
                                                      fbox(at, n, u, w + 0.03, end - 0.03, 0.27, 0.3, zb - 0.005, zb)],
                  self.palette.led, col, role="interior")
        for spot, length, turn in ((at + u * (a * 0.5) + n * (w * 0.5), 0.35, u), (at + n * ((w + end) / 2) + u * 0.26, end - w - 0.08, n)):
            self.lights.append({"kind": "wash", "room": room.id, "at": (spot.x, spot.y, zb - 0.02), "length": max(0.15, length),
                                "angle": math.atan2(turn.y, turn.x), "hidden": unlit})
        return (at - origin).dot(u) + a

    # ---- the stair: finished treads and painted risers and sides over the structural concrete
    def stairs(self, li, level):
        """Finished stairs. The exported stair is a solid mass of concrete under every step, which would fill the
        stairwell and hide the flight that arrives from below, so each step is rebuilt as part of a sloping slab."""
        pal = self.palette
        col = collection(f"interior-stair-{level['id']}", self.root)
        paint, treads = [], []
        outdoor = self.cfg.get("outdoorStairs", {})  # stairs out on a terrace: paving treads and rendered sides
        glassy = self.cfg.get("style", {}).get("balustrade") == "glass"
        rails_style = self.cfg.get("style", {}).get("stairRails")
        both_axes = rails_style in ("both", "all", "glass")
        all_sides = rails_style in ("all", "glass")
        for i, (lid, b, tag) in enumerate(self.cfg.get("coverPanels", [])):
            if lid == level["id"]:
                solid(f"cover-{lid}-{i}", [aabb(*(c * 0.3048 for c in b))], materials.get(tag), col, role="interior")
        for st in level["stairs"]:
            if st.get("treadPolygons") and (outdoor.get(st["id"]) or {}).get("steel"):
                self._steel_spiral(level, st, outdoor[st["id"]], col)
                continue
            if st.get("outdoor") or not st.get("steps"):
                continue
            out = outdoor.get(st["id"])
            if out is not None:
                o_paint, o_treads = [], []
            old = bpy.data.objects.get(f"stair-{level['id']}-{st['id']}")
            if old:
                bpy.data.objects.remove(old, do_unlink=True)
            steps = list(st["steps"])
            slab, riser = 0.25, st.get("riser", 0.18)
            # the exported flight stops one tread short: its last step is the floor above, which the stairwell hole
            # has cut away, leaving a gap. Add that tread, flush with the floor finish.
            if len(steps) > 1 and st.get("risers"):
                a, b = steps[-2], steps[-1]
                top_z = st["bottom"] + st["risers"] * riser
                if top_z - b["top"] < riser * 1.5 and b["top"] < top_z - 0.01:
                    if abs(a["y"] - b["y"]) < 1e-3 and abs(a["x"] - b["x"]) > 1e-3:
                        steps.append(dict(b, x=2 * b["x"] - a["x"], top=top_z - 0.013))
                    elif abs(a["x"] - b["x"]) < 1e-3 and abs(a["y"] - b["y"]) > 1e-3:  # a flight rising along y
                        steps.append(dict(b, y=2 * b["y"] - a["y"], top=top_z - 0.013))

            def run(i):
                """The axis a step rises along and its direction, from its neighbours in the same flight"""
                a = steps[i]
                for k in (i + 1, i - 1):
                    if not 0 <= k < len(steps):
                        continue
                    b = steps[k]
                    sign = 1 if k > i else -1
                    if abs(a["y"] - b["y"]) < 1e-3 and abs(a["d"] - b["d"]) < 1e-3 and abs(a["x"] - b["x"]) > 1e-3:
                        return "x", sign * (1 if b["x"] > a["x"] else -1)
                    if abs(a["x"] - b["x"]) < 1e-3 and abs(a["w"] - b["w"]) < 1e-3 and abs(a["y"] - b["y"]) > 1e-3:
                        return "y", sign * (1 if b["y"] > a["y"] else -1)
                return None, 0

            # a stair built solid (the 2 Kanal's, which fills its hall): every step inside the footprint stands on the
            # floor, so there is no low space under the landing that looks like a way through
            solid_base = f"{level['id']}/{st['id']}" in self.cfg.get("solidStairs", [])
            for i, step in enumerate(steps):
                axis, sign = run(i)
                top = step["top"]
                lo = max(step["bottom"], top - riser - slab)
                hi = max(step["bottom"], top - slab)
                if solid_base and fitout.within(step, st):
                    lo = hi = step["bottom"]
                for grow, ztop, bucket in ((0.012, top, paint if out is None else o_paint),
                                           (0.02, top + 0.025, treads if out is None else o_treads)):
                    g = grow
                    x0, y0, x1, y1 = step["x"] - g, step["y"] - g, step["x"] + step["w"] + g, step["y"] + step["d"] + g
                    # the underside: lower at the near end of the step, higher at the far end, so the soffit is one slope
                    z = {"x0": hi, "x1": hi, "y0": hi, "y1": hi}
                    if axis == "x":
                        near, far = ("x0", "x1") if sign > 0 else ("x1", "x0")
                        z[near], z[far] = lo, hi
                    elif axis == "y":
                        near, far = ("y0", "y1") if sign > 0 else ("y1", "y0")
                        z[near], z[far] = lo, hi
                    if grow == 0.02:  # a tread
                        bz = [ztop - 0.025] * 4
                    else:
                        bz = [min(z["x0"], z["y0"]) - g, min(z["x1"], z["y0"]) - g, min(z["x1"], z["y1"]) - g, min(z["x0"], z["y1"]) - g]
                        if axis == "x":
                            bz = [z["x0"] - g, z["x1"] - g, z["x1"] - g, z["x0"] - g]
                        elif axis == "y":
                            bz = [z["y0"] - g, z["y0"] - g, z["y1"] - g, z["y1"] - g]
                    bucket.append([(x0, y0, bz[0]), (x1, y0, bz[1]), (x1, y1, bz[2]), (x0, y1, bz[3]),
                                   (x0, y0, ztop), (x1, y0, ztop), (x1, y1, ztop), (x0, y1, ztop)])
            if solid_base:  # close the slot between the two flights, up to the lower one
                b = st["bottom"] - 0.012
                for x0, y0, x1, y1, ftop in fitout.flight_gaps([s for s in steps if fitout.within(s, st)]):
                    (paint if out is None else o_paint).append([(x0, y0, b), (x1, y0, b), (x1, y1, b), (x0, y1, b),
                                                                (x0, y0, ftop), (x1, y0, ftop), (x1, y1, ftop), (x0, y1, ftop)])
            rails, posts, panes = [], [], []
            pane = glassy and out is None
            prev = None
            # "all": every exposed side of every flight and landing, built from the step outlines (_stair_rails_all)
            glass_line = self._stair_glass_line(li, st) if out is None else None
            if glass_line:
                panes, rails = self._stair_glass(glass_line)
            elif all_sides:
                posts, rails = self._stair_rails_all(level, steps)
            for i, step in enumerate([] if all_sides else steps):
                axis, sign = run(i)
                if axis == "y" and both_axes and step["d"] <= 2 and i < len(steps) - 1:
                    # a flight rising along y: the same rail, built in swapped coordinates
                    inner = step["x"] + step["w"] - 0.035 if step["x"] < st["x"] + st["w"] / 2 else step["x"] + 0.035
                    pz0, along = step["top"] + 0.025, step["y"] + step["d"] / 2

                    def xy(a, c):
                        return (c, a)
                elif axis != "x" or step["w"] > 2 or i == len(steps) - 1:
                    prev = None
                    continue
                else:
                    inner = step["y"] + step["d"] - 0.035 if step["y"] < st["y"] + st["d"] / 2 else step["y"] + 0.035
                    pz0, along = step["top"] + 0.025, step["x"] + step["w"] / 2

                    def xy(a, c):
                        return (a, c)
                z0, px = pz0, along
                if prev and prev[3] != axis:
                    prev = None
                if not pane:
                    posts.append([(*xy(px - 0.015, inner - 0.015), z0), (*xy(px + 0.015, inner - 0.015), z0),
                                  (*xy(px + 0.015, inner + 0.015), z0), (*xy(px - 0.015, inner + 0.015), z0),
                                  (*xy(px - 0.015, inner - 0.015), z0 + 0.9), (*xy(px + 0.015, inner - 0.015), z0 + 0.9),
                                  (*xy(px + 0.015, inner + 0.015), z0 + 0.9), (*xy(px - 0.015, inner + 0.015), z0 + 0.9)])
                if prev and abs(prev[1] - inner) < 1e-3:
                    # glass: one sloping pane per step under a slim cap rail; otherwise a handrail and a mid rail
                    levels = ((0.9, 0.022, rails), (0.45, 0.012, rails)) if not pane else ((0.92, 0.011, rails), (0.46, 0.006, panes))
                    for h, t, bucket in levels:
                        if bucket is panes:  # the pane: from just above the treads to under the cap rail
                            p0, p1, c0, c1 = prev[2] + 0.06, prev[2] + 0.905, z0 + 0.06, z0 + 0.905
                        else:
                            p0, p1, c0, c1 = prev[2] + h - t, prev[2] + h + t, z0 + h - t, z0 + h + t
                        bucket.append([(*xy(prev[0], inner - t), p0), (*xy(px, inner - t), c0), (*xy(px, inner + t), c0),
                                       (*xy(prev[0], inner + t), p0), (*xy(prev[0], inner - t), p1), (*xy(px, inner - t), c1),
                                       (*xy(px, inner + t), c1), (*xy(prev[0], inner + t), p1)])
                prev = (px, inner, z0, axis)
            if posts or rails:
                solid(f"stair-rail-{level['id']}-{st['id']}", posts + rails, pal.brass, col, bevel=0.002 if posts else 0.0, role="interior")
            if panes:
                solid(f"stair-glass-{level['id']}-{st['id']}", panes, pal.glass, col, role="interior")
            if out is not None:
                solid(f"stair-sides-{level['id']}-{st['id']}", o_paint, materials.get(out.get("side", "plaster-sand")), col, role="interior")
                solid(f"stair-treads-{level['id']}-{st['id']}", o_treads, materials.get(out.get("tread", "paving-stone")), col,
                      bevel=0.003, role="interior")
                continue
            pd = self.cfg.get("stairPendant")
            if pd and pd["stair"] == f"{level['id']}/{st['id']}":  # it lights the stair in place of the hidden panel
                self._ring_chandelier(pd, dict(st, steps=steps), li, col)
                continue
            cx, cy = st["x"] + st["w"] / 2, st["y"] + st["d"] / 2
            lz = level["slab"]["top"] + 2.3
            if solid_base:  # the 1.8 m panel would sit inside the base: lift it clear of the highest step under it
                under = [s["top"] for s in steps if s["x"] < cx + 0.9 and s["x"] + s["w"] > cx - 0.9
                         and s["y"] < cy + 0.9 and s["y"] + s["d"] > cy - 0.9]
                lz = max([lz] + [t + 0.3 for t in under])
            self.lights.append({"kind": "stair", "room": f"stair-{level['id']}", "at": (cx, cy, lz), "hidden": bool(glass_line)})
        if paint:
            solid(f"stair-paint-{level['id']}", paint, pal.wall, col, role="interior")
            solid(f"stair-treads-{level['id']}", treads, pal.stair_tread, col, bevel=0.003, role="interior")

    def _steel_spiral(self, level, st, spec, col):
        """An outdoor spiral stair in steel and timber (`outdoorStairs` with "steel": true), after the client's photo: a round
        pole, timber wedge treads with a light line under each, a curved outer band carrying upright bars and a
        handrail, and a railed landing to the floor above. It takes the place of the exported plain one."""
        for o in [o for o in bpy.data.objects if o.name.startswith(f"stair-{level['id']}-{st['id']}-")]:
            bpy.data.objects.remove(o, do_unlink=True)
        pal, name, up = self.palette, f"spiral-{level['id']}-{st['id']}", Vector((0, 0, 1))
        steel, wood = materials.get(spec["steel"]) if isinstance(spec["steel"], str) else materials.get("metal-dark"), pal.named(spec["tread"])
        sp = spiral.Spiral(st)
        cx, cy = sp.c
        cylinders(f"{name}-pole", [(Vector((cx, cy, sp.bottom)), up, spiral.POLE, sp.top + spiral.GUARD + 0.1 - sp.bottom),
                                   (Vector((cx, cy, sp.bottom)), up, 0.13, 0.012)], steel, col)
        for i, (poly, z0, z1) in enumerate(sp.wedges()):
            obj = prism_object(f"{name}-tread-{i}", poly, [], z0, z1, wood, col, bevel=False, role="interior")
            add_bevel(obj, 0.003)
        glows = []
        for (x, y), d, length, z1, w, t in sp.lights():
            glows.append(fbox(Vector((x, y)), Vector(d), Vector((-d[1], d[0])), 0, length, -w / 2, w / 2, z1 - t, z1 - 0.0005))
        solid(f"{name}-lights", glows, pal.cabinet_led, col, role="interior")
        # the outer band: one strip of plate following the climb
        bm = bmesh.new()
        rings = []
        for a, z0, z1 in sp.band_quads():
            (xi, yi), (xo, yo) = sp.at(sp.r - sp.band, a), sp.at(sp.r, a)
            rings.append([bm.verts.new(p) for p in ((xi, yi, z0), (xo, yo, z0), (xo, yo, z1), (xi, yi, z1))])
        for r0, r1 in zip(rings, rings[1:]):
            for k in range(4):
                f = bm.faces.new((r0[k], r0[(k + 1) % 4], r1[(k + 1) % 4], r1[k]))
                f.smooth = k in (1, 3)  # the two broad faces
        bm.faces.new(rings[0])
        bm.faces.new(rings[-1][::-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        for e in bm.edges:
            if len(e.link_faces) == 2 and e.link_faces[0].normal.angle(e.link_faces[1].normal) > 0.6:
                e.smooth = False
        me = bpy.data.meshes.new(f"{name}-band")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(steel)
        obj = bpy.data.objects.new(me.name, me)
        obj["role"] = "interior"
        col.objects.link(obj)
        bars = [(Vector((x, y, z0)), up, 0.007, z1 - z0) for x, y, z0, z1 in sp.balusters()]
        self._tube(f"{name}-handrail", sp.handrail(), 0.019, steel, col)
        land = st.get("landing")
        if land:
            x0, y0, x1, y1, zt = land["x"], land["y"], land["x"] + land["w"], land["y"] + land["d"], land["top"]
            solid(f"{name}-deck", [aabb(x0 + 0.002, y0, zt - 0.04, x1, y1 - 0.012, zt)], wood, col, bevel=0.002, role="interior")
            # a steel tray under the deck, its fascia along the open side, and at the start beside the pole
            solid(f"{name}-tray", [aabb(x0 + 0.002, y0, zt - 0.055, x1, y1 - 0.012, zt - 0.0405), aabb(x0 + 0.002, y1 - 0.012, zt - 0.24, x1, y1, zt + 0.04)],
                  steel, col, bevel=0.0015, role="interior")
            n = max(1, round((x1 - x0) / 0.11))
            yr = y1 - 0.006
            bars += [(Vector((x0 + 0.02 + (x1 - x0 - 0.04) * k / n, yr, zt + 0.03)), up, 0.007, spiral.GUARD - 0.03) for k in range(n + 1)]
            self._tube(f"{name}-landing-rail", [(cx, cy, zt + spiral.GUARD), (x0 + 0.02, yr, zt + spiral.GUARD), (x1, yr, zt + spiral.GUARD)], 0.019, steel, col)
        cylinders(f"{name}-bars", bars, steel, col)

    def _stair_glass_line(self, li, st):
        """The line of a dog-leg's glass rail (`stairRails: "glass"`), ending on the line of the balustrade round the
        stairwell above, or None where the stair has another rail."""
        if self.cfg.get("style", {}).get("stairRails") != "glass" or st["type"] != "dog-leg" or li + 1 >= len(self.design["levels"]):
            return None
        floor_z = self.design["levels"][li + 1]["slab"]["top"] + FLOOR_T
        return fitout.dogleg_rail(st["steps"], floor_z, beyond=self.GLASS_OFF)

    def _stair_glass(self, line):
        """A frameless glass rail along `line` in the balustrade's own sections: the shoe resting on the nosings, the pane
        running down behind it to the treads, and the cap, mitred at each turn. Returns (panes, metal) boxes."""
        panes, metal = [], []
        last = len(line) - 2
        ways = [(Vector(q[:2]) - Vector(p[:2])).normalized() for p, q in zip(line, line[1:])]
        for k, (p, q) in enumerate(zip(line, line[1:])):
            u = ways[k]
            side = Vector((-u.y, u.x))
            run = (Vector(q[:2]) - Vector(p[:2])).length
            slope = (q[2] - p[2]) / run
            level = abs(slope) < 1e-6
            turn0 = k > 0 and abs(ways[k - 1].dot(u)) < 0.5
            turn1 = k < last and abs(ways[k + 1].dot(u)) < 0.5
            arrived = k == last and level  # on the floor above, standing as the balustrade does
            for half, lo, hi, bucket in ((self.GLASS_T / 2, 0.03 if arrived else -0.19, 0.985, panes),
                                         (0.025, 0.0 if arrived else -0.005, 0.09, metal), (0.013, 0.985, 1.01, metal)):
                # at a turn the level piece runs through the corner and the sloping one stops at its side, so that no two
                # faces lie on each other; the last piece runs on round the balustrade's corner
                s0 = (-half if level else half) if turn0 else 0.0
                s1 = run + (half if level else -half) if turn1 or k == last else run
                a, b = Vector(p[:2]) + u * s0, Vector(p[:2]) + u * s1
                za, zb = p[2] + slope * s0, p[2] + slope * s1
                ends = [(a - side * half, za), (b - side * half, zb), (b + side * half, zb), (a + side * half, za)]
                bucket.append([(c.x, c.y, z + lo) for c, z in ends] + [(c.x, c.y, z + hi) for c, z in ends])
        return panes, metal

    @staticmethod
    def _stair_rails_all(level, steps):
        """Rails on every exposed side of a stair, continuous around its landings: a post at the middle of each
        exposed step edge (and at each corner of the outline), a handrail and a mid rail between them. Where the
        side runs against a full-height wall the rail is a handrail alone, hung off the wall. The foot of the first
        step and the last step are left open."""
        eps = 1e-3
        rects = [(s["x"], s["y"], s["x"] + s["w"], s["y"] + s["d"], s["top"]) for s in steps]

        def covered(i, side):
            x0, y0, x1, y1, _ = rects[i]
            for j, (a0, b0, a1, b1, _) in enumerate(rects):
                if j == i:
                    continue
                if side == "x0" and abs(a1 - x0) < eps and min(y1, b1) - max(y0, b0) > eps:
                    return True
                if side == "x1" and abs(a0 - x1) < eps and min(y1, b1) - max(y0, b0) > eps:
                    return True
                if side == "y0" and abs(b1 - y0) < eps and min(x1, a1) - max(x0, a0) > eps:
                    return True
                if side == "y1" and abs(b0 - y1) < eps and min(x1, a1) - max(x0, a0) > eps:
                    return True
            return False

        walls = [w for w in level.get("walls", ()) if w["to"][0] == w["from"][0] or w["to"][1] == w["from"][1]]

        def on_wall(px, py, z):
            for w in walls:
                if w["bottom"] > z + 0.1 or w["top"] < z:
                    continue
                h = w["thickness"] / 2
                wx0, wx1 = sorted((w["from"][0], w["to"][0]))
                wy0, wy1 = sorted((w["from"][1], w["to"][1]))
                hx, hy = (h, 0) if wx0 == wx1 else (0, h)  # thickness acts across the wall only
                if wx0 - hx - eps <= px <= wx1 + hx + eps and wy0 - hy - eps <= py <= wy1 + hy + eps:
                    return True
            return False

        out = {"x0": (-1, 0), "x1": (1, 0), "y0": (0, -1), "y1": (0, 1)}
        segs = []  # exposed sides
        last = len(rects) - 1
        for i, (x0, y0, x1, y1, top) in enumerate(rects[:last]):
            foot = None
            if i == 0 and last > 0:
                nx, ny = (rects[1][0] + rects[1][2]) / 2 - (x0 + x1) / 2, (rects[1][1] + rects[1][3]) / 2 - (y0 + y1) / 2
                foot = ("x0" if nx > 0 else "x1") if abs(nx) > abs(ny) else ("y0" if ny > 0 else "y1")
            for side in ("x0", "x1", "y0", "y1"):
                if side == foot or covered(i, side):
                    continue
                nx, ny = out[side]
                if nx:
                    mid = (x0 if nx < 0 else x1, (y0 + y1) / 2)
                    ends = ((mid[0], y0), (mid[0], y1))
                else:
                    mid = ((x0 + x1) / 2, y0 if ny < 0 else y1)
                    ends = ((x0, mid[1]), (x1, mid[1]))
                wall = on_wall(mid[0] + nx * 0.05, mid[1] + ny * 0.05, top)
                inset = 0.075 if wall else 0.035
                line = (mid[0] if nx else mid[1]) - (nx or ny) * inset
                segs.append({"vert": bool(nx), "line": line, "ends": ends, "wall": wall, "top": top,
                             "pt": (line, mid[1]) if nx else (mid[0], line)})

        def post_of(sg):
            return (*sg["pt"], sg["top"] + 0.025)

        def near(a, b):
            return abs(a[0] - b[0]) < eps and abs(a[1] - b[1]) < eps

        links = []  # (point, on a wall, point, on a wall): two posts joined by a rail
        for a in range(len(segs)):
            for b in range(a + 1, len(segs)):
                A, B = segs[a], segs[b]
                if not any(near(p, q) for p in A["ends"] for q in B["ends"]):
                    continue
                if A["vert"] == B["vert"]:
                    if abs(A["line"] - B["line"]) < 0.06 or A["wall"] != B["wall"]:
                        links.append((post_of(A), A["wall"], post_of(B), B["wall"]))
                else:  # a corner of the outline: one more post where the two inset lines meet
                    vx, hz = (A, B) if A["vert"] else (B, A)
                    cx, cy = vx["line"], hz["line"]
                    z = next((r[4] for r in rects if r[0] - eps <= cx <= r[2] + eps and r[1] - eps <= cy <= r[3] + eps),
                             max(A["top"], B["top"]))
                    c = (cx, cy, z + 0.025)
                    links.append((post_of(A), A["wall"], c, False))
                    links.append((c, False, post_of(B), B["wall"]))

        def beam(p, q, h, t):
            dx, dy = q[0] - p[0], q[1] - p[1]
            n = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / n * t, dx / n * t
            lo, hi = h - t, h + t
            return [(p[0] - nx, p[1] - ny, p[2] + lo), (q[0] - nx, q[1] - ny, q[2] + lo), (q[0] + nx, q[1] + ny, q[2] + lo),
                    (p[0] + nx, p[1] + ny, p[2] + lo), (p[0] - nx, p[1] - ny, p[2] + hi), (q[0] - nx, q[1] - ny, q[2] + hi),
                    (q[0] + nx, q[1] + ny, q[2] + hi), (p[0] + nx, p[1] + ny, p[2] + hi)]

        posts, rails, seen = [], [], set()
        for p, pw, q, qw in links:
            rails.append(beam(p, q, 0.9, 0.022))
            if not (pw or qw):
                rails.append(beam(p, q, 0.45, 0.012))
            for pt, w in ((p, pw), (q, qw)):
                key = (round(pt[0], 3), round(pt[1], 3), round(pt[2], 3))
                if w or key in seen:
                    continue
                seen.add(key)
                x, y, z = pt
                posts.append([(x - 0.015, y - 0.015, z), (x + 0.015, y - 0.015, z), (x + 0.015, y + 0.015, z), (x - 0.015, y + 0.015, z),
                              (x - 0.015, y - 0.015, z + 0.9), (x + 0.015, y - 0.015, z + 0.9), (x + 0.015, y + 0.015, z + 0.9),
                              (x - 0.015, y + 0.015, z + 0.9)])
        return posts, rails

    # ---- holes in the slab above a level: a double-height hall and the stairwell
    @staticmethod
    def _along(p, u, length, items, tol=0.06):
        """The stretches (s0, s1, item) of walls or openings that run along the line from p in direction u."""
        out = []
        for w in items:
            a, b = v2(w["from"]), v2(w["to"])
            d = b - a
            if d.length < 1e-6 or abs(d.x * u.y - d.y * u.x) / d.length > 1e-3:
                continue
            if dist_to_line(a, p, u) > w["thickness"] / 2 + tol:
                continue
            s0, s1 = sorted(((a - p).dot(u), (b - p).dot(u)))
            s0, s1 = max(s0, 0.0), min(s1, length)
            if s1 - s0 > 0.02:
                out.append((s0, s1, w))
        return out

    @staticmethod
    def _union(intervals):
        """Overlapping or touching intervals joined."""
        out = []
        for a, b in sorted(intervals):
            if out and a <= out[-1][1] + 1e-4:
                out[-1] = (out[-1][0], max(out[-1][1], b))
            else:
                out.append((a, b))
        return out

    @staticmethod
    def _gaps(length, covered, least=0.1):
        """The parts of 0..length that no interval in `covered` reaches."""
        out, t = [], 0.0
        for s0, s1 in sorted(covered):
            if s0 - t > least:
                out.append((t, s0))
            t = max(t, s1)
        if length - t > least:
            out.append((t, length))
        return out

    def voids(self, li, level):
        """Finish the holes in the slab over this level. A double-height void becomes part of the room below it: its
        ceiling is the next slab up, its walls are finished up both storeys (with reveals for the windows in them), and
        the slab edges left open get a fascia and a frameless glass balustrade. A stairwell gets the same edges, minus
        the balustrade where the flight arrives; the rooms above finish their own walls."""
        from .util import ccw
        design, pal = self.design, self.palette
        upper = design["levels"][li + 1]
        roof = design["levels"][li + 2] if li + 2 < len(design["levels"]) else None
        col = collection(f"interior-voids-{level['id']}", self.root)
        uz = upper["slab"]["top"]
        zf = uz + FLOOR_T
        below = [r for (lid, _), r in self.rooms.items() if lid == level["id"]]
        panels, fascia, glass, metal, reveals, stools = [], [], [], [], [], []
        for v in upper["slab"].get("voids", []):
            ring = [v2(p) for p in ccw(v["outline"])]
            under = [r for r in below if r.overlaps(v["outline"])]
            if not under:
                continue
            double = v["kind"] == "double-height"
            if double:
                top = roof["slab"]["bottom"] if roof else upper["elevation"] + upper["height"]
                beams = geometry.beams(upper, roof) if roof else []
                if beams and not self.cfg.get("exposeBeams"):  # the same flush ceiling as the rooms beside it
                    top = min(top, min(b["bottom"] for b in beams) - SKIN - 0.006)
            else:
                top = uz
            arrive = self._arrival(level, ring) if not double else None
            joint = None  # (edge, the point along it where the balustrade meets the stair's own glass)
            if arrive:
                line = next((ln for ln in (self._stair_glass_line(li, st) for st in level["stairs"] if st.get("steps")) if ln), None)
                if line:
                    i0 = arrive[0]
                    p0, q0 = ring[i0], ring[(i0 + 1) % len(ring)]
                    s = (Vector(line[-1][:2]) - p0).dot((q0 - p0).normalized())
                    arrive = (i0, arrive[1], s) if abs(s - arrive[2]) < abs(s - arrive[1]) else (i0, s, arrive[2])
                    joint = (i0, s)
            # the foot of a flight that climbs on from the floor above (the 2 Kanal roof stair) stays open too
            leave = None
            if not double and self.cfg.get("openFlightFoot"):
                leave = fitout.flight_foot(upper.get("stairs", []), [(p.x, p.y) for p in ring])
            offsets = []
            for i, p in enumerate(ring):
                q = ring[(i + 1) % len(ring)]
                u = (q - p).normalized()
                n = Vector((-u.y, u.x))  # into the void
                L = (q - p).length
                prev_u = (p - ring[i - 1]).normalized()
                next_u = (ring[(i + 2) % len(ring)] - q).normalized()
                convex0 = prev_u.x * u.y - prev_u.y * u.x > 0
                convex1 = u.x * next_u.y - u.y * next_u.x > 0
                pieces = self._along(p, u, L, upper["walls"])
                holes = self._along(p, u, L, upper["openings"])
                covered = [(s0, s1) for s0, s1, _ in pieces + holes]
                offsets.append(SKIN if covered else 0.0)
                # where the rooms below finish this face, and how high: the band above them is finished here
                lows = []
                for r in under:
                    for e in r.edges:
                        if e.open or abs(e.u.dot(u)) < 0.999 or dist_to_line(e.A, p, u) > SKIN + 0.05:
                            continue
                        a0, a1 = sorted(((e.A - p).dot(u), (e.B - p).dot(u)))
                        lows.append((max(a0, 0.0), min(a1, L), r.ceil_z))
                cuts = sorted({0.0, L, *[c for s0, s1, _ in lows for c in (s0, s1)], *[c for s0, s1 in covered for c in (s0, s1)]})
                for a0, a1 in zip(cuts, cuts[1:]):
                    if a1 - a0 < 0.005:
                        continue
                    mid = (a0 + a1) / 2
                    if not any(s0 <= mid <= s1 for s0, s1 in covered):
                        continue
                    z_lo = min((z for s0, s1, z in lows if s0 <= mid <= s1), default=level["slab"]["top"])
                    if top > z_lo:
                        panels.append(fbox(p, u, n, a0, a1, SKIN - 0.003, SKIN + 0.004, z_lo, min(uz, top)))
                    if double:  # the upper storey's wall pieces, broken by its windows; overlapping pieces painted once
                        heights = sorted((max(w["bottom"], uz), min(w["top"], top)) for s0, s1, w in pieces if s0 <= mid <= s1)
                        for z0, z1 in self._union(heights):
                            if z1 - z0 > 0.01:
                                panels.append(fbox(p, u, n, a0, a1, SKIN - 0.003, SKIN + 0.004, z0, z1))
                if double:
                    for s0, s1, op in holes:
                        self._void_reveals(op, n, upper, reveals, stools)
                def ext(s, d, at_end, L=L, convex0=convex0, convex1=convex1):
                    """How far a run ending at a corner of the hole reaches past it: on, round an outside corner; back
                    from an inside one, so runs on the two sides meet without crossing."""
                    if abs(s - (L if at_end else 0.0)) > 0.02:
                        return 0.0
                    return d if (convex1 if at_end else convex0) else -d

                # from the ceiling of the rooms that look up into the hole: a room tucked under the landing has its own
                # low ceiling, and measuring from that would hang a deep white band over the flight
                z_lo = min((r.ceil_z for r in under if not r.low), default=min(r.ceil_z for r in under)) - 0.004
                for g0, g1 in self._gaps(L, covered):
                    # the slab's cut edge, finished from the ceiling below to the floor above, and glass along it
                    fascia.append(fbox(p, u, n, g0 - ext(g0, 0.012, False), g1 + ext(g1, 0.012, True), 0.0, 0.012, z_lo, zf))
                    runs = [(g0, g1)]
                    if arrive and arrive[0] == i:
                        runs = [(g0, min(g1, arrive[1])), (max(g0, arrive[2]), g1)]
                    if leave and leave[0] == i:
                        runs = [r for b0, b1 in runs for r in ((b0, min(b1, leave[1])), (max(b0, leave[2]), b1))]
                    for b0, b1 in runs:
                        if b1 - b0 > 0.15:
                            meets = tuple(bool(joint) and joint[0] == i and abs(b - joint[1]) < 1e-6 for b in (b0, b1))
                            self._balustrade(p, u, n, b0 - ext(b0, 0.075, False), b1 + ext(b1, 0.075, True), zf, glass, metal, meets)
            if double:
                self._void_ceiling(v, ring, offsets, top, col, level["slab"]["top"] + FLOOR_T, upper)
        if panels:
            solid(f"void-paint-{level['id']}", panels, pal.wall, col, role="interior")
        if reveals:
            solid(f"void-reveals-{level['id']}", reveals, pal.wall, col, role="interior")
        if stools:
            solid(f"void-stools-{level['id']}", stools, pal.stone, col, bevel=0.004, role="interior")
        if fascia:
            solid(f"void-fascia-{level['id']}", fascia, pal.wall, col, role="interior")
        if glass:
            solid(f"balustrade-glass-{level['id']}", glass, pal.glass, col, role="interior")
        if metal:
            solid(f"balustrade-rail-{level['id']}", metal, pal.brass, col, bevel=0.002, role="interior")

    def _arrival(self, level, ring):
        """(edge index, s0, s1): where a stair from this level arrives at the hole's edge, which stays open."""
        for st in level["stairs"]:
            steps = st.get("steps") or []
            if len(steps) < 2:
                continue
            a, b = steps[-2], steps[-1]
            run = Vector((b["x"] - a["x"], b["y"] - a["y"]))
            if run.length < 1e-6:
                continue
            run.normalize()
            c = Vector((b["x"] + b["w"] / 2, b["y"] + b["d"] / 2))
            for i, p in enumerate(ring):
                q = ring[(i + 1) % len(ring)]
                u = (q - p).normalized()
                n = Vector((-u.y, u.x))
                if n.dot(run) > -0.99 or dist_to_line(c, p, u) > max(b["w"], b["d"]) * 1.5:
                    continue  # the flight must run out of the hole across this edge, and end at it
                ends = [(Vector((b["x"] + dx, b["y"] + dy)) - p).dot(u) for dx in (0, b["w"]) for dy in (0, b["d"])]
                return i, min(ends) - 0.05, max(ends) + 0.05
        return None

    GLASS_OFF, GLASS_T = 0.055, 0.012  # the balustrade's line behind the slab edge, and its glass

    def _balustrade(self, p, u, n, s0, s1, zf, glass, metal, meets=(False, False)):
        """Frameless glass about a metre high in a slim base shoe, with a thin metal cap rail, just off the slab edge. An
        end that `meets` the stair's glass (_stair_glass) stops against the side of that piece, which turns the corner."""
        if s1 - s0 < 0.1:
            return
        ends = lambda half: (s0 + half * meets[0], s1 - half * meets[1])  # noqa: E731
        glass.append(fbox(p, u, n, *ends(0.006), -0.061, -0.049, zf + 0.03, zf + 0.985))
        metal.append(fbox(p, u, n, *ends(0.025), -0.08, -0.03, zf, zf + 0.09))
        metal.append(fbox(p, u, n, *ends(0.013), -0.068, -0.042, zf + 0.985, zf + 1.01))

    def _void_reveals(self, op, n, level, reveals, stools):
        """Reveals and a stone sill for a window in a wall that rises through the void (as trim() does for a room)."""
        a, b = v2(op["from"]), v2(op["to"])
        u = (b - a).normalized()
        W, t = (b - a).length, op["thickness"]
        face = t / 2 + SKIN
        exterior = any(w["wall"] == op["wall"] and w["kind"] == "exterior" for w in level["walls"])
        o_f = -(t / 2 - FRAME_SETBACK - FRAME_DEPTH) if exterior and op["type"] != "opening" else 0.0
        z0, z1 = op["bottom"], op["top"]
        reveals.append(fbox(a, u, n, SKIN - 0.002, SKIN + 0.003, o_f, face, z0, z1))
        reveals.append(fbox(a, u, n, W - SKIN - 0.003, W - SKIN + 0.002, o_f, face, z0, z1))
        reveals.append(fbox(a, u, n, SKIN, W - SKIN, o_f, face, z1 - SKIN - 0.003, z1 - SKIN + 0.002))
        if op["type"] == "window":
            stools.append(fbox(a, u, n, -0.01, W + 0.01, o_f, face + 0.04, z0 + SKIN - 0.002, z0 + SKIN + 0.03))

    def _void_ceiling(self, v, ring, offsets, top, col, floor_z, upper):
        """The ceiling over a double-height void, floating like the rooms' own, with a lit edge and the hall pendant."""
        pal = self.palette
        lines = [(ring[i] + Vector((-(ring[(i + 1) % len(ring)] - ring[i]).normalized().y,
                                    (ring[(i + 1) % len(ring)] - ring[i]).normalized().x)) * offsets[i],
                  (ring[(i + 1) % len(ring)] - ring[i]).normalized()) for i in range(len(ring))]
        poly = [tuple(line_hit(lines[i - 1][0], lines[i - 1][1], lines[i][0], lines[i][1])) for i in range(len(lines))]
        inner = offset_polygon(poly, -0.02)
        prism_object(f"ceiling-{v['id']}", inner, [], top - 0.004, top + 0.02, pal.ceiling, col, bevel=False, role="interior")
        gap = prism_object(f"ceiling-gap-{v['id']}", poly, [inner], top + 0.002, top + 0.02, pal.dark, col, bevel=False, role="interior")
        if not self.cfg.get("openSeams", True):
            sides = []
            for i, a in enumerate(poly):
                a, b = Vector(a), Vector(poly[(i + 1) % len(poly)])
                u, length = lines[i][1], (b - a).length
                spans = [(s0, s1, w["top"]) for s0, s1, w in self._along(a, u, length, upper["walls"])]
                sides.append((a, u, Vector((-u.y, u.x)), offsets[i], length, wallclip.open_runs(length, spans, top)))
            self.close_seams(v["id"], sides, top, gap, col)
        xs, ys = [q[0] for q in poly], [q[1] for q in poly]
        spec = dict(self.cfg.get("voidCeiling", {"edgeGlow": True, "slotSpacing": 0}))
        ns = SimpleNamespace(id=v["id"], spec=spec, bounds=(min(xs), max(xs), min(ys), max(ys)), ceil_z=top)
        self.slots(ns, poly, top, [], col)
        pd = self.cfg.get("pendant")
        if not pd:
            self._void_spots(ns, poly, None, col)
            return
        # a long linear pendant on two fine cables, centred on the void and running along its longer side
        area = sum(poly[i][0] * poly[i - 1][1] - poly[i - 1][0] * poly[i][1] for i in range(len(poly))) / -2
        cx = sum((poly[i][0] + poly[i - 1][0]) * (poly[i - 1][0] * poly[i][1] - poly[i][0] * poly[i - 1][1]) for i in range(len(poly))) / (6 * area)
        cy = sum((poly[i][1] + poly[i - 1][1]) * (poly[i - 1][0] * poly[i][1] - poly[i][0] * poly[i - 1][1]) for i in range(len(poly))) / (6 * area)
        if "at" in pd:
            cx, cy = pd["at"]
        self._void_spots(ns, poly, (cx, cy, max(pd.get("length", 1.5), pd.get("diameter", 0.0)) / 2 + 0.3), col)
        along_x = (max(xs) - min(xs)) >= (max(ys) - min(ys))
        u = Vector((1, 0)) if along_x else Vector((0, 1))
        if pd.get("style") == "wave":
            if pd.get("along") in ("x", "y"):  # turned to face the views that look along the void's longer side
                u = Vector((1, 0)) if pd["along"] == "x" else Vector((0, 1))
            self._wave_chandelier(pd, v["id"], cx, cy, u, floor_z, top, col)
            return
        if pd.get("model"):
            self._chandelier(pd, v["id"], cx, cy, floor_z, top, col)
            return
        n = Vector((-u.y, u.x))
        L = pd.get("length", 2.4)
        origin = Vector((cx, cy)) - u * (L / 2)
        zp = floor_z + pd.get("height", 3.2)  # the bar's underside above the hall floor
        body = [fbox(origin, u, n, 0, L, -0.022, 0.022, zp, zp + 0.045)]
        body += [fbox(origin, u, n, s - 0.0015, s + 0.0015, -0.0015, 0.0015, zp + 0.045, top - 0.004) for s in (0.25, L - 0.25)]
        body += [fbox(origin, u, n, s - 0.03, s + 0.03, -0.03, 0.03, top - 0.012, top - 0.004) for s in (0.25, L - 0.25)]  # canopies
        solid(f"pendant-{v['id']}", body, pal.brass, col, bevel=0.002, role="interior")
        solid(f"pendant-glow-{v['id']}", [fbox(origin, u, n, 0.02, L - 0.02, -0.014, 0.014, zp - 0.003, zp + 0.001)], pal.led, col,
              role="interior")
        self.lights.append({"kind": "pendant", "room": v["id"], "at": (cx, cy, zp - 0.02), "length": L - 0.04,
                            "angle": math.atan2(u.y, u.x)})

    def _void_spots(self, ns, poly, pendant, col):
        """Spotlights in a double-height void's ceiling, when it has a `downlightSpacing`, clear of its pendant (x, y, reach)."""
        if ns.spec.get("downlightSpacing", 0) <= 0:
            return
        x, y, c = pendant or (0.0, 0.0, 0.0)
        ns.above, ns.low, ns.level = None, False, None
        ns.ceiling_holes = lambda: [[(x - c, y - c), (x + c, y - c), (x + c, y + c), (x - c, y + c)]] if pendant else []
        self.downlights(ns, offset_polygon(poly, -0.45), col)

    def _ring_chandelier(self, pd, st, li, col):
        """`stairPendant` (off by default): {"stair", "at": [x, y] m, "low": the lowest ring's foot above the stair's foot (m),
        "count", "diameter", "smallest", "gap", "glow", "power"}: lit gold rings tapering down on fine wires over a stair
        (ring_chandelier.py), from a plate on the ceiling of the room above."""
        from . import ring_chandelier as rc
        at = v2(pd["at"])
        above = [r for (lid, _), r in self.rooms.items() if lid == self.design["levels"][li + 1]["id"] and r.contains(at)]
        if not above:
            raise InteriorError("stairPendant: no room above the stair at that point to hang it from")
        top = above[0].ceil_z
        under = top - 0.045
        rings, wires = rc.layout(st["bottom"] + pd["low"], under, pd.get("count", 9), pd.get("diameter", 0.85),
                                 pd.get("smallest", 0.17), pd.get("gap", 0.235))
        room = rc.headroom(rings, pd["at"], st["steps"])
        if room < 2.1:
            raise InteriorError(f"stairPendant: only {room:.2f} m between a ring and the step under it")
        if rings[0][0] > under - 0.5:
            raise InteriorError("stairPendant: its top ring is too close to the ceiling")
        gold = plain("ring-gold", (0.72, 0.5, 0.24), 0.28, spec=0.8, metal=1.0)
        glow = plain("ring-glow", (0.9, 0.88, 0.84), 0.5, emission=(tuple(pd.get("color", (1.0, 0.93, 0.84))), pd.get("glow", 9.0)))
        x, y = at
        body, lit = [], []
        for z, r in rings:
            # gold on top and inside, the glow on the outer face and underneath, so it is lit from every side below
            body += [(x, y, r - rc.DEPTH, r, z + rc.HEIGHT - rc.LIP, z + rc.HEIGHT),
                     (x, y, r - rc.DEPTH, r - rc.DEPTH + rc.LIP, z, z + rc.HEIGHT - rc.LIP)]
            lit.append((x, y, r - rc.DEPTH + rc.LIP, r - 0.001, z + 0.001, z + rc.HEIGHT - rc.LIP))
        up = Vector((0, 0, 1))
        made = [annuli(f"stair-chandelier-rings-{st['id']}", body, gold, col, segments=128),
                annuli(f"stair-chandelier-glow-{st['id']}", lit, glow, col, segments=128),
                cylinders(f"stair-chandelier-plate-{st['id']}", [(Vector((x, y, under)), up, 0.19, 0.042)], gold, col)]
        bm = bmesh.new()
        for a, b in wires:
            a, b = Vector((x + a[0], y + a[1], a[2])), Vector((x + b[0], y + b[1], b[2]))
            turn = up.rotation_difference((b - a).normalized()).to_matrix().to_4x4()
            bmesh.ops.create_cone(bm, cap_ends=False, segments=5, radius1=0.0006, radius2=0.0006, depth=(b - a).length,
                                  matrix=Matrix.Translation((a + b) / 2) @ turn)
        me = bpy.data.meshes.new(f"stair-chandelier-wires-{st['id']}")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(gold)
        obj = bpy.data.objects.new(me.name, me)
        obj["role"] = "interior"
        col.objects.link(obj)
        for o in made[:2] + [obj]:
            o.visible_shadow = False  # the lamps below stand inside the rings: no bars of shadow across the walls
        for k in (1, len(rings) // 2, len(rings) - 2):
            self.lights.append({"kind": "chandelier", "room": f"stair-{st['id']}", "at": (x, y, rings[k][0]), "radius": 0.12,
                                "energy": pd.get("power", 90) / 3, "hidden": True})

    def _chandelier(self, pd, vid, cx, cy, floor_z, top, col):
        """A modelled chandelier in place of the linear bar, when the pendant names a `model` (off by default). The model
        is a prep script's meshes under render/models/: <model>-glass, -metal and -glow, with <model>.json for its size
        and the drum's height range (scripts/prep-chandelier-model.py). It is scaled to `diameter`, with its lowest
        crystal `height` above the hall floor. A slim rod rises from its own top plate to a canopy on the ceiling. It is
        lit from inside the drum, its frame in the house's metal and its drops in cut crystal."""
        pal = self.palette
        with open(os.path.join(MODELS, pd["model"] + ".json"), encoding="utf-8") as fh:
            meta = json.load(fh)
        s = pd["diameter"] / max(meta["size"][0], meta["size"][1])
        z0 = floor_z + pd.get("height", 3.2)
        z1 = z0 + meta["size"][2] * s
        if z1 > top - 0.3:
            raise InteriorError(f"pendant: the chandelier's top at {z1:.2f} m reaches within 0.3 m of the ceiling at {top:.2f} m")
        # the disc under the drum's top plate: a soft glow of its own over a dark face, so the light just below it does not
        # turn it into a white blot when looked at from straight underneath
        glow = plain("chandelier-glow", (0.03, 0.028, 0.025), 0.6,
                     emission=(tuple(self.cfg["lights"].get("color", (1.0, 0.86, 0.7))), pd.get("glow", 2.0)))
        for part, mat in (("glass", materials.get("crystal")), ("metal", pal.brass), ("glow", glow)):
            obj = bpy.data.objects.new(f"chandelier-{part}-{vid}", model_mesh(f"{pd['model']}-{part}.npz", mat))
            obj.location, obj.scale = (cx, cy, z0), (s, s, s)
            obj["role"] = "interior"
            col.objects.link(obj)
        up = Vector((0, 0, 1))
        cylinders(f"chandelier-rod-{vid}", [(Vector((cx, cy, z1 - 0.01)), up, 0.009, top - 0.012 - (z1 - 0.01)),
                                            (Vector((cx, cy, top - 0.03)), up, 0.07, 0.026)], pal.brass, col)
        d0, d1 = meta["drum"]  # low in the drum, well below the disc, among the crystals it lights
        self.lights.append({"kind": "chandelier", "room": vid, "at": (cx, cy, z0 + (d0 + 0.25 * (d1 - d0)) * s),
                            "radius": pd.get("lightRadius", 0.1)})

    def _wave_chandelier(self, pd, vid, cx, cy, u, floor_z, top, col):
        """`pendant.style: "wave"` (off by default): a crystal rain chandelier, its drops ending in a wave
        (wave_chandelier.py). A polished steel canopy `length` by `width` sits on the void's ceiling with five downlights
        in its underside; fine steel wires hang from it to faceted crystal beads and balls, the lowest `height` above the
        hall floor, the wave `amplitude` high. It runs along the void's longer side, or along `along` ("x" or "y"). The downlights shine through the
        crystals, as the fitting's own GU10 spots do, so the drops sparkle and the hall below is lit."""
        from . import wave_chandelier as wave
        L, W = pd.get("length", 1.5), pd.get("width", 0.45)
        under = top - 0.075  # the canopy's underside
        drop = pd["drop"] if "drop" in pd else under - (floor_z + pd.get("height", 3.0))
        if drop < 0.6:
            raise InteriorError(f"pendant: the wave chandelier's drop of {drop:.2f} m is too short for its crystals")
        plan = wave.layout(L, W, drop, pd.get("amplitude", 0.14))
        n = Vector((-u.y, u.x))

        def at(s, t, z):
            p = Vector((cx, cy)) + u * s + n * t
            return Vector((p.x, p.y, z))

        chrome = plain("chandelier-chrome", (0.9, 0.9, 0.89), 0.02, spec=0.8, metal=1.0)
        lamp = plain("chandelier-lamp", (0.9, 0.85, 0.75), 0.4,
                     emission=(tuple(self.cfg["lights"].get("color", (1.0, 0.86, 0.7))), pd.get("glow", 25.0)))
        o = Vector((cx, cy)) - u * (L / 2 + 0.03) - n * (W / 2 + 0.03)
        body = [fbox(o, u, n, 0, L + 0.06, 0, W + 0.06, under, top - 0.016),  # the canopy
                fbox(o, u, n, 0.03, L + 0.03, 0.03, W + 0.03, top - 0.017, top - 0.003)]  # its ceiling plate
        dark = []
        for end in (0.2, L - 0.1):  # two rows of vent slots in the front face, as on the fitting
            for k in range(6):
                a = end + k * 0.016
                dark.append(fbox(o, u, n, a, a + 0.006, -0.0015, 0.001, under + 0.022, under + 0.044))
        solid(f"chandelier-canopy-{vid}", body, chrome, col, bevel=0.004, role="interior")
        solid(f"chandelier-vents-{vid}", dark, self.palette.dark, col, role="interior")
        down, rings, lenses = Vector((0, 0, -1)), [], []
        for s, t in plan["lamps"]:
            rings.append((at(s, t, under + 0.001), down, 0.042, 0.006))
            lenses.append((at(s, t, under - 0.004), down, 0.03, 0.002))
            self.lights.append({"kind": "chandelier", "room": vid, "at": tuple(at(s, t, under - 0.02)),
                                "radius": 0.06, "cone": pd.get("cone", 60), "share": 1 / len(plan["lamps"])})
        cylinders(f"chandelier-rings-{vid}", rings, chrome, col)
        cylinders(f"chandelier-lenses-{vid}", lenses, lamp, col)

        wires, glass = bmesh.new(), bmesh.new()
        for st in plan["strands"]:
            highest = min(c[0] - c[1] for c in st["crystals"])
            bmesh.ops.create_cone(wires, cap_ends=False, segments=5, radius1=0.0005, radius2=0.0005, depth=highest,
                                  matrix=Matrix.Translation(at(st["s"], st["t"], under - highest / 2)))
            for depth, r, kind in st["crystals"]:
                # faceted: balls as a twice-divided icosahedron, beads as a once-divided one pressed flat
                m = Matrix.Translation(at(st["s"], st["t"], under - depth))
                if kind == "bead":
                    m = m @ Matrix.Diagonal((1.0, 1.0, 0.6, 1.0))
                bmesh.ops.create_icosphere(glass, subdivisions=2 if kind == "ball" else 1, radius=r, matrix=m)
        for bm, name, mat in ((wires, "wires", chrome), (glass, "glass", materials.get("crystal"))):
            for f in bm.faces:
                f.smooth = False
            me = bpy.data.meshes.new(f"chandelier-{name}-{vid}")
            bm.to_mesh(me)
            bm.free()
            me.materials.append(mat)
            obj = bpy.data.objects.new(me.name, me)
            obj["role"] = "interior"
            col.objects.link(obj)

    # ---- feature walls: fluted timber, a stone media wall, a fabric headboard wall; and tone-on-tone panelling
    def _clear_of_fixtures(self, room, e, s0, s1, depth=0.15):
        """True if no built-in fitting stands in front of the stretch s0..s1 of edge e."""
        for k in range(9):
            s = s0 + (s1 - s0) * k / 8
            for o in (0.05, depth):
                pt = e.A + e.u * s + e.n * o
                for fx in room.level["fixtures"]:
                    if fx["x"] - 0.25 <= pt.x <= fx["x"] + fx["w"] + 0.25 and fx["y"] - 0.25 <= pt.y <= fx["y"] + fx["d"] + 0.25:
                        return False
        return True

    def _solid_spans(self, e):
        spans = []
        for w in e.pieces:
            if w["part"] != "solid":
                continue
            a, b = v2(w["from"]), v2(w["to"])
            s0, s1 = sorted(((a - e.A).dot(e.u), (b - e.A).dot(e.u)))
            spans.append((max(s0, 0), min(s1, e.length)))
        return spans

    def feature_wall(self, room, col):
        pal = self.palette
        want = room.spec["featureWall"]  # a compass side of the room, or "auto" for its best blank wall
        kind = room.spec.get("featureKind", "fluted")
        normals = {"east": (-1, 0), "west": (1, 0), "north": (0, -1), "south": (0, 1)}
        if want == "auto":
            cands = [e for e in room.edges if not e.open]
        else:
            nx, ny = normals[want]
            cands = [e for e in room.edges if not e.open and abs(e.n.x - nx) < 0.01 and abs(e.n.y - ny) < 0.01]
        best = None
        for e in cands:
            for s0, s1 in self._solid_spans(e):
                if s1 - s0 < 1.6 or not self._clear_of_fixtures(room, e, s0 + 0.3, s1 - 0.3):
                    continue
                if best is None or s1 - s0 > best[2] - best[1]:
                    best = (e, s0, s1)
        if best is None:
            return
        e, s0, s1 = best
        if kind in ("travertine", "fluted-tight", "oak-panel"):
            self._modern_feature(room, e, s0, s1, kind, col)
            return
        want_span = room.spec.get("featureSpan", {"fluted": 2.5, "media": 3.2, "headboard": 2.6}.get(kind, 2.5))
        span = min(want_span, s1 - s0 - 0.5)
        if span < 0.8:
            return
        self.featured[room.id] = e
        mid = (s0 + s1) / 2
        lo, hi = mid - span / 2, mid + span / 2
        zb0, zb1 = room.floor_z + SKIRT_H + FLOOR_T, room.ceil_z - 0.22
        lowest = min((t for _, _, t in wallclip.top_runs(room.wall_spans(e, solid_only=True), lo, hi, room.ceil_z)), default=room.ceil_z)
        if lowest < room.ceil_z - wallclip.TOL:  # the wall stops short of the ceiling: dress it only up to its top
            zb1 = min(zb1, lowest - 0.05)
            if zb1 - zb0 < 0.5:
                return

        def put(name, boxes, mat, bevel=0.001):
            solid(f"feature-{name}-{room.id}", boxes, mat, col, bevel=bevel, role="interior")

        def timber(a0, a1):
            pitch, w = 0.075, 0.04
            count = int((a1 - a0) / pitch)
            start = a0 + ((a1 - a0) - count * pitch) / 2
            return [fbox(e.A, e.u, e.n, start + i * pitch, start + i * pitch + w, 0.012, 0.05, zb0, zb1) for i in range(count)]

        def brass(*positions):
            return [fbox(e.A, e.u, e.n, p - 0.006, p + 0.006, 0.0, 0.056, zb0, zb1) for p in positions]

        if kind == "media":
            # a large-format stone panel in the middle, fluted walnut on both sides and a floating console beneath
            side = span * 0.2
            put("backer", [fbox(e.A, e.u, e.n, lo, hi, 0.0, 0.012, zb0, zb1)], pal.dark, 0.002)
            put("stone", [fbox(e.A, e.u, e.n, lo + side, hi - side, 0.0, 0.03, zb0, zb1)], pal.feature_stone, 0.002)
            put("slats", timber(lo, lo + side - 0.01) + timber(hi - side + 0.01, hi), pal.slat, 0.002)
            put("brass", brass(lo + side - 0.005, hi - side + 0.005) + [fbox(e.A, e.u, e.n, lo - 0.012, lo, 0.0, 0.052, zb0, zb1),
                                                                         fbox(e.A, e.u, e.n, hi, hi + 0.012, 0.0, 0.052, zb0, zb1)], pal.brass)
            cz = room.floor_z + FLOOR_T + 0.34
            put("console", [fbox(e.A, e.u, e.n, lo + 0.1, hi - 0.1, 0.0, 0.4, cz, cz + 0.32)], pal.vanity, 0.003)
            put("console-glow", [fbox(e.A, e.u, e.n, lo + 0.12, hi - 0.12, 0.03, 0.37, cz - 0.014, cz - 0.002)], pal.led, 0.0)
            # a recessed niche's worth of depth reads behind a hidden shelf light above the TV zone
            put("wash", [fbox(e.A, e.u, e.n, lo + side, hi - side, 0.03, 0.06, zb1 - 0.02, zb1)], pal.led, 0.0)
        elif kind == "headboard":
            # a linen-covered panel with brass channel inlays, flanked by dark reveals
            put("backer", [fbox(e.A, e.u, e.n, lo - 0.03, hi + 0.03, 0.0, 0.012, zb0, zb1)], pal.dark, 0.002)
            put("fabric", [fbox(e.A, e.u, e.n, lo, hi, 0.0, 0.028, zb0, zb1)], pal.fabric, 0.004)
            n_in = 3
            put("brass", brass(*[lo + span * (k + 1) / (n_in + 1) for k in range(n_in)]) +
                [fbox(e.A, e.u, e.n, lo - 0.012, lo, 0.0, 0.034, zb0, zb1), fbox(e.A, e.u, e.n, hi, hi + 0.012, 0.0, 0.034, zb0, zb1)], pal.brass)
            put("glow", [fbox(e.A, e.u, e.n, lo, hi, 0.0, 0.05, zb1, zb1 + 0.02)], pal.led, 0.0)
        elif kind == "paper":
            # a wallpapered panel framed in brass, with a concealed light line above it: a headboard wall in paper
            cfg = pal.cfg["papers"][room.spec["featurePaper"]]
            if not (abs(e.u.x) < 1e-6 or abs(e.u.y) < 1e-6):
                raise ValueError(f"interior: the paper feature wall of {room.id} is not on an axis")
            p0, p1 = e.A + e.u * lo, e.A + e.u * hi
            origin = (min(p0.x, p1.x), min(p0.y, p1.y))
            paper = wallpaper.material(f"paper-feature-{room.id}", cfg, origin, room.floor_z)
            put("backer", [fbox(e.A, e.u, e.n, lo - 0.03, hi + 0.03, 0.0, 0.012, zb0, zb1)], pal.dark, 0.002)
            put("paper", [fbox(e.A, e.u, e.n, lo, hi, 0.0, 0.028, zb0, zb1)], paper, 0.0)
            put("brass", [fbox(e.A, e.u, e.n, lo - 0.012, lo, 0.0, 0.034, zb0, zb1), fbox(e.A, e.u, e.n, hi, hi + 0.012, 0.0, 0.034, zb0, zb1)],
                pal.brass)
            put("glow", [fbox(e.A, e.u, e.n, lo, hi, 0.0, 0.05, zb1, zb1 + 0.02)], pal.led, 0.0)
        else:
            put("backer", [fbox(e.A, e.u, e.n, lo, hi, 0.0, 0.012, zb0, zb1)], pal.dark, 0.002)
            put("slats", timber(lo, hi), pal.slat, 0.002)
            put("glow", [fbox(e.A, e.u, e.n, lo, hi, 0.0, 0.03, zb1, zb1 + 0.02)], pal.led, 0.0)
            put("brass", [fbox(e.A, e.u, e.n, lo - 0.012, lo, 0.0, 0.052, zb0, zb1), fbox(e.A, e.u, e.n, hi, hi + 0.012, 0.0, 0.052, zb0, zb1)],
                pal.brass)

    def _modern_feature(self, room, e, s0, s1, kind, col):
        """Floor-to-ceiling feature walls, washed by a light slot in the ceiling just off the wall:
            travertine    vein-cut stone slabs with fine joints
            fluted-tight  close timber flutes on a dark ground
            oak-panel     oak veneer boards, with a lit reveal at headboard height unless `lightLine` is false
        `featureAll` covers every solid stretch of the chosen wall; otherwise one stretch of `featureSpan`."""
        pal, spec = self.palette, room.spec
        self.featured[room.id] = e
        if spec.get("featureAll"):
            spans = [(a, b) for a, b in self._union(self._solid_spans(e)) if b - a > 0.3]
        else:
            span = min(spec.get("featureSpan", s1 - s0), s1 - s0)
            mid = (s0 + s1) / 2
            spans = [(mid - span / 2, mid + span / 2)]
        z0, zcap = room.floor_z + FLOOR_T, room.ceil_z - 0.003
        mat = pal.named(spec.get("featureMaterial", {"travertine": "travertine", "fluted-tight": "oak", "oak-panel": "oak"}[kind]))
        backer, faces, glow, joints = [], [], [], []
        # cladding never rises above the wall it is fixed to: a stretch whose wall stops short (the one under a stair
        # landing) is clad only up to that wall's top. Stretches with a full-height wall are laid out as ever.
        solid_spans = room.wall_spans(e, solid_only=True)
        climbing = self._steps_along(room, e)
        runs = []
        for lo, hi in spans:
            runs += [(a, b, top) for a, b, top in wallclip.top_runs(solid_spans, lo, hi, zcap) if top - z0 > 0.1]
        for lo, hi, z1 in runs:
            if kind == "travertine":
                # slabs about 1.2 m wide, set in two courses with a hairline joint between them
                count = max(1, round((hi - lo) / 1.2))
                w = (hi - lo) / count
                split = z0 + (z1 - z0) * 0.5
                for k in range(count):
                    a0, a1 = lo + k * w + 0.0012, lo + (k + 1) * w - 0.0012
                    faces.append(fbox(e.A, e.u, e.n, a0, a1, 0.0, 0.022, z0, split - 0.0012))
                    faces.append(fbox(e.A, e.u, e.n, a0, a1, 0.0, 0.022, split + 0.0012, z1))
                joints.append(fbox(e.A, e.u, e.n, lo, hi, 0.0, 0.016, z0, z1))
            elif kind == "fluted-tight":
                backer.append(fbox(e.A, e.u, e.n, lo, hi, 0.0, 0.01, z0, z1))
                pitch, fw = 0.032, 0.022
                count = int((hi - lo) / pitch)
                start = lo + ((hi - lo) - count * pitch) / 2 + (pitch - fw) / 2
                faces += [fbox(e.A, e.u, e.n, start + k * pitch, start + k * pitch + fw, 0.008, 0.03, z0, z1) for k in range(count)]
            else:
                zl = room.floor_z + spec.get("lightLineHeight", 1.15)
                line = spec.get("lightLine", True) and zl + 0.03 < z1
                count = max(1, round((hi - lo) / 0.6))
                w = (hi - lo) / count
                for k in range(count):
                    a0, a1 = lo + k * w + 0.001, lo + (k + 1) * w - 0.001
                    if line:
                        faces.append(fbox(e.A, e.u, e.n, a0, a1, 0.0, 0.026, z0, zl - 0.012))
                        faces.append(fbox(e.A, e.u, e.n, a0, a1, 0.0, 0.026, zl + 0.012, z1))
                    else:
                        faces.append(fbox(e.A, e.u, e.n, a0, a1, 0.0, 0.026, z0, z1))
                backer.append(fbox(e.A, e.u, e.n, lo, hi, 0.0, 0.014, z0, z1))
                if line:  # the strip glows on its own; the slot above does the lighting
                    glow.append(fbox(e.A, e.u, e.n, lo, hi, 0.0, 0.016, zl - 0.006, zl + 0.006))
            if spec.get("featureWash", True) and self.cfg.get("ceilingStrips", True) and z1 >= zcap - wallclip.TOL:
                # a slot in the ceiling just off the wall grazes light down its face (not over a stair: no ceiling there)
                for w0, w1 in wallclip.subtract(lo + 0.05, hi - 0.05, [(a, b) for a, b, _ in climbing], 0.3):
                    glow.append(fbox(e.A, e.u, e.n, w0, w1, 0.09, 0.12, room.ceil_z - 0.005, room.ceil_z - 0.003))
                    a = e.A + e.u * ((w0 + w1) / 2) + e.n * 0.12
                    self.lights.append({"kind": "wash", "room": room.id, "at": (a.x, a.y, room.ceil_z - 0.02), "length": max(0.3, w1 - w0),
                                        "angle": math.atan2(e.u.y, e.u.x)})
        for name, boxes, m in (("backer", backer, pal.dark), ("joints", joints, pal.dark), ("face", faces, mat), ("glow", glow, pal.led)):
            if boxes:
                obj = solid(f"feature-{name}-{room.id}", boxes, m, col, bevel=0.0015 if name == "face" else 0.0, role="interior")
                # a stair climbing along the wall: the cladding stays below its steps, the wall above them is the stairwell's
                for a, b, top in climbing:
                    p0, p1 = e.A + e.u * (a - 0.002), e.A + e.u * (b + 0.002)
                    cut(obj, [[tuple(p0 - e.n * 0.02), tuple(p1 - e.n * 0.02), tuple(p1 + e.n * 0.2), tuple(p0 + e.n * 0.2)]],
                        top - 0.02, room.ceil_z + 0.1)

    def chimney(self, room, col):
        """A freestanding fluted stone chimney in a double-height room: a dark core standing on the floor and rising to
        the void's ceiling, clad in tight stone flutes on its faces. Only the design whose config names one gets it, so
        every other house builds exactly as before. `chimney` names the room and level, the wall it stands against
        ("west", "east", "north", "south"), how far along that wall its centre sits (0 to 1), its size across and along
        the wall in metres, and the stone and fluting it is made of."""
        ch, pal = self.cfg["chimney"], self.palette
        li = room.li
        above = self.design["levels"][li + 1] if li + 1 < len(self.design["levels"]) else None
        roof = self.design["levels"][li + 2] if li + 2 < len(self.design["levels"]) else None
        top = room.ceil_z
        voids = above["slab"].get("voids", []) if above else []
        if any(v.get("kind") == "double-height" and room.overlaps(v["outline"]) for v in voids):
            top = roof["slab"]["bottom"] if roof else above["elevation"] + above["height"]
            beams = geometry.beams(above, roof) if roof else []
            if beams and not self.cfg.get("exposeBeams"):
                top = min(top, min(b["bottom"] for b in beams) - SKIN - 0.006)
        top -= 0.003
        z0 = room.floor_z + FLOOR_T
        if top - z0 < 1.0:
            return
        x0, x1, y0, y1 = room.bounds
        across, along = ch.get("size", [0.55, 1.5])
        centre = min(1.0, max(0.0, ch.get("centre", 0.5)))
        side = ch.get("side", "west")
        off = 0.035  # clear of the wall face, so the back flutes never graze the glass or paint
        if side in ("west", "east"):
            cy = min(max(y0 + (y1 - y0) * centre, y0 + along / 2 + 0.05), y1 - along / 2 - 0.05)
            py0, py1 = cy - along / 2, cy + along / 2
            px0 = x0 + off if side == "west" else x1 - off - across
            px1 = px0 + across
        else:
            cx = min(max(x0 + (x1 - x0) * centre, x0 + along / 2 + 0.05), x1 - along / 2 - 0.05)
            px0, px1 = cx - along / 2, cx + along / 2
            py0 = y0 + off if side == "south" else y1 - off - across
            py1 = py0 + across

        def box(a0, a1, b0, b1):
            return fbox(Vector((a0, b0)), Vector((1, 0)), Vector((0, 1)), 0, a1 - a0, 0, b1 - b0, z0, top)

        solid(f"chimney-core-{room.id}", [box(px0, px1, py0, py1)], pal.dark, col, role="interior")
        pitch, face, proj = 0.032, 0.022, 0.03
        def flutes(a0, a1):
            n = int((a1 - a0) / pitch)
            start = a0 + ((a1 - a0) - n * pitch) / 2 + (pitch - face) / 2
            return [start + k * pitch for k in range(n)]
        parts = []
        for s in flutes(py0, py1):  # the two long faces, set a little into the core so no faces are coplanar
            parts.append(box(px1 - 0.004, px1 + proj, s, s + face))
            parts.append(box(px0 - proj, px0 + 0.004, s, s + face))
        for s in flutes(px0, px1):  # the two ends
            parts.append(box(s, s + face, py1 - 0.004, py1 + proj))
            parts.append(box(s, s + face, py0 - proj, py0 + 0.004))
        if parts:
            solid(f"chimney-flutes-{room.id}", parts, pal.named(ch.get("material", "travertine")), col, bevel=0.0015, role="interior")

    @staticmethod
    def _steps_along(room, e):
        """The steps and landings of the level's stairs that stand against edge e, as (s0, s1, top) along it."""
        out = []
        for st in room.level.get("stairs", ()):
            if st.get("outdoor"):
                continue
            for step in st.get("steps") or ():
                corners = [Vector((step["x"] + dx, step["y"] + dy)) for dx in (0, step["w"]) for dy in (0, step["d"])]
                ss = [(c - e.A).dot(e.u) for c in corners]
                os_ = [(c - e.A).dot(e.n) for c in corners]
                s0, s1 = max(min(ss), 0.0), min(max(ss), e.length)
                if s1 - s0 > 0.01 and min(os_) < 0.15 and max(os_) > 0.0:
                    out.append((s0, s1, step["top"]))
        return out

    def panelling(self, room, col):
        """Slim raised picture-frame mouldings, painted the wall's own colour, on the plain stretches of the walls."""
        pal = self.palette
        frames = []
        z0, z1 = room.floor_z + 0.28, min(room.ceil_z - 0.32, room.floor_z + 2.35)
        for e in room.edges:
            if e.open or self.featured.get(room.id) is e:
                continue
            for s0, s1 in self._solid_spans(e):
                if s1 - s0 < 1.1 or not self._clear_of_fixtures(room, e, s0 + 0.2, s1 - 0.2, depth=0.1):
                    continue
                lowest = min((t for _, _, t in wallclip.top_runs(room.wall_spans(e, solid_only=True), s0, s1, room.ceil_z)), default=room.ceil_z)
                if lowest < z1 + 0.05:  # a wall that stops short of the ceiling gets its frames only up to its top
                    continue
                count = max(1, int((s1 - s0 - 0.3) / 1.05))
                pw = (s1 - s0 - 0.3) / count
                for i in range(count):
                    a0 = s0 + 0.15 + i * pw + 0.07
                    a1 = s0 + 0.15 + (i + 1) * pw - 0.07
                    f = 0.03
                    # bars butt against each other rather than overlap, so no coincident faces show at the corners
                    for (p0, p1, q0, q1) in ((a0, a1, z0, z0 + f), (a0, a1, z1 - f, z1), (a0, a0 + f, z0 + f, z1 - f), (a1 - f, a1, z0 + f, z1 - f)):
                        frames.append(fbox(e.A, e.u, e.n, p0, p1, 0.004, 0.018, q0, q1))
        if frames:
            solid(f"panelling-{room.id}", frames, pal.wall_for(room)[1], col, bevel=0.002, role="interior")


def seg_dist(pt, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (pt - a).dot(ab) / max(ab.length_squared, 1e-9)))
    return (pt - (a + ab * t)).length


def geometry_piece_box(piece, grow):
    from .util import piece_box
    return piece_box(piece, grow=grow, grow_ends=0.0)


# ---------------------------------------------------------------- scene-level pieces
def split_world(fill, warm=(1.0, 0.95, 0.88)):
    """The camera and the windows still see the sky; light bounced in from it is dimmer and warmer, so a closed
    room is lit by its sun patch and its own lights rather than a flat blue wash."""
    world = bpy.data.worlds["noor-sky"]
    nt = world.node_tree
    sky = nt.nodes["sky"]
    out = next(n for n in nt.nodes if n.type == "OUTPUT_WORLD")
    tod = nt.nodes["tod"]
    tint = nt.nodes.new("ShaderNodeMix")
    tint.data_type, tint.blend_type = "RGBA", "MULTIPLY"
    tint.inputs["Factor"].default_value = 1.0
    tint.inputs["B"].default_value = (*warm, 1)
    nt.links.new(tod.outputs["Result"], tint.inputs["A"])
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = fill
    nt.links.new(tint.outputs["Result"], bg.inputs["Color"])
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(bg.outputs[0], mix.inputs[1])
    nt.links.new(sky.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])


def drop_backplates():
    """The cards behind windows that stop them reading as voids from outside would block the view from inside."""
    bp = bpy.data.objects.get("interior-backplates")
    if bp:
        bpy.data.objects.remove(bp)


def facade_finish(cfg, palette):
    """`facadeFinish` (off by default): facade parts of a role in one of the interior's stones, for the walkthrough only (the
    1 Kanal's entrance podium and steps in the main stair's marble). Returns the objects changed."""
    done = []
    for role, finish in cfg.get("facadeFinish", {}).items():
        if finish != "stairTread":
            raise InteriorError(f"facadeFinish: {role}: unknown finish {finish}")
        objs = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(f"facade-{role}-")]
        if not objs:
            raise InteriorError(f"facadeFinish: the facade has no part with the role {role}")
        for o in objs:
            o.data.materials.clear()
            o.data.materials.append(palette.stair_tread)
            done.append(o.name)
    return done


SOFT = ("floor-", "walltile-", "stone-", "stair-tread", "veneer-", "paint-lacquer", "paint-taupe", "paint-trim", "counter-marble",
        "feature-stone", "cabinet-base")
PANES = ("glass-clear", "glass-tinted", "glass-cabinet", "glass-bronze")


def soften(spec):
    """`reflections` (off by default): {"lift", "specular", "coat", "glass"}. The interior's polished finishes are made
    rougher, `lift` of the way to fully matt, with their specular and coat scaled down, and panes reflect `glass` as much.
    Mirrors, metals, sinks, appliances and crystal are not named here, so they stay as they are."""
    def lift(r):
        return r + (1 - r) * spec["lift"]

    done = 0
    for mat in bpy.data.materials:
        pane = mat.name.split(".")[0] in PANES
        if not pane and not mat.name.startswith(SOFT):
            continue
        bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        level = bsdf.inputs["Specular IOR Level"]
        if pane:
            level.default_value *= spec["glass"]
            done += 1
            continue
        rough = bsdf.inputs["Roughness"]
        if rough.is_linked:  # from a map range: the slab's own roughness at one end, its joints' at the other
            node = rough.links[0].from_node
            for end in ("To Min", "To Max"):
                node.inputs[end].default_value = lift(node.inputs[end].default_value)
        rough.default_value = lift(rough.default_value)
        level.default_value *= spec["specular"]
        bsdf.inputs["Coat Weight"].default_value *= spec["coat"]
        done += 1
    return done


def build(design, root, cfg):
    made = Interior(design, root, cfg)
    if cfg.get("reflections"):
        print(f"interior: softened {soften(cfg['reflections'])} materials")
    if cfg.get("facadeFinish"):
        print(f"walkthrough: facade finish: {facade_finish(cfg, made.palette)}")
    return made
