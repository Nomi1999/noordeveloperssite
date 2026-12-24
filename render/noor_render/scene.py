"""Build the whole scene for one design and shot from the export and committed config."""

import bpy

from . import assets, construction, facade, geometry, lighting, loader, materials, shots, site, vegetation
from .util import collection


KERB_HEIGHT = 0.335  # m, where a shot hides a boundary wall


def clear():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras, bpy.data.curves,
                 bpy.data.collections, bpy.data.node_groups, bpy.data.worlds, bpy.data.textures):
        for item in list(coll):
            coll.remove(item)
    materials.reset()


def hide_boundary(design, sides):
    """Leaves the named plot edges out of one shot: the panels above the base go, any taller wall drops to a kerb,
    and their gates stand open."""
    prefixes = tuple(f"boundary-{side}-" for side in sides)
    if prefixes:
        design["facade"] = [f for f in design["facade"] if not f["id"].startswith(prefixes)]
    for w in design["site"]["boundary"]["walls"]:
        if w["side"] in sides:
            w["top"] = min(w["top"], KERB_HEIGHT)
    for g in design["site"]["boundary"]["gates"]:
        if g["side"] in sides:
            g["open"] = True


class Scene:
    def __init__(self, slug, shot_name, clay=None, shot=None):
        """shot: a shot dict to use instead of looking shot_name up (a sequence's first frame)."""
        design = loader.load(slug)  # stops on an unsupported export before anything is built
        config = shots.load(slug)
        shot = shot or shots.get(config, shot_name)
        hide_boundary(design, shot.get("hideBoundary", []))
        if shot.get("interior"):
            from . import fixups, interior
            icfg = interior.load_config(slug)
            if icfg.get("clearColumns"):
                print(f"walkthrough: windows trimmed clear of columns: {fixups.clear_columns(design)}")
            if icfg.get("glazedDoors"):  # glass doors and side panels: the wall comes out before anything is built
                print(f"walkthrough: glazed doors: {sorted(fixups.glaze_doors(design, icfg['glazedDoors']))}")
            if icfg.get("slidingDoors"):  # sliding glass doors in widened openings
                print(f"walkthrough: sliding doors: {fixups.slide_doors(design, icfg['slidingDoors'])}")
            if icfg.get("wallEnds"):
                print(f"walkthrough: wall ends: {fixups.move_wall_ends(design, icfg['wallEnds'])}")
            if (icfg.get("roomDoors") or {}).get("outside"):  # outside doors to the room doors' design
                print(f"walkthrough: outside room doors: {fixups.outside_room_doors(design, icfg['roomDoors']['outside'])}")
            if icfg.get("fixtureEdits"):  # render-only fittings from the developer's drawings
                print(f"walkthrough: fixtures: {fixups.edit_fixtures(design, icfg['fixtureEdits'])}")
        assets.check_all()
        clear()
        root = collection("noor")
        context = {**config.get("context", {}), **shot.get("context", {})}
        footprint = geometry.build(design, root)
        room_lights = facade.build(design, root)
        site.build(design, root, footprint, context)
        vegetation.build(design, root, context)
        construction.blueprint(design, root)
        construction.assign(design)
        soffits = [f for f in design["facade"] if f["type"] == "box" and f["role"] in ("soffit", "canopy")]
        self.rig = lighting.Rig(shot, room_lights, soffits, root, design["facade"])
        self.interior = None
        if shot.get("interior"):
            from . import interior
            self.interior = interior.build(design, root, interior.load_config(slug))
            interior.drop_backplates()
            fill = shot.get("light", {}).get("skyFill", 0.15)
            if fill is not None:  # None: a view outdoors keeps the full sky
                interior.split_world(fill)
        self.camera = shots.camera(shot)
        if clay:
            materials.apply_clay(keep_glass=clay == "glass")
        self.design, self.shot, self.shot_name = design, shot, shot_name
        bpy.app.handlers.frame_change_pre.append(construction.frame_handler)

    def set_state(self, build, tod):
        construction.apply(build)
        self.rig.apply(tod, build)
