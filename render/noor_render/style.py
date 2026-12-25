"""The interior style switches and their defaults (no Blender needed, so plain Python can test them).

Every switch defaults to what the 5 Marla was built with, so a config that names none of them builds exactly as
before. `render/shots/1-kanal-interior.json` turns them on. See design D2 of the add-1-kanal-walkthrough change.
"""

# style choices a room type (or room) may make, falling back to the config's "style" block, then to these
STYLE = {
    "skirting": "board",  # or "shadow-gap": a flush dark reveal at the foot of the wall
    "doors": "cased",  # or "flush": no casing, a timber panel from the head to the ceiling
    "cabinetry": "handled",  # or "handleless": J-groove counters, push-to-open wardrobes
    "fronts": "slab",  # or "shaker": framed door and drawer fronts with bar handles, and loft doors on wardrobes (1 Kanal)
    "wc": "floor",  # or "wall-hung"
    "vanityStyle": "standing",  # or "floating"
    "shower": "rail",  # or "rain": rain head, valve plate, lit niche
    "openDoors": False,  # or True: inside door leaves stand open, swung against the wall, so a doorway is an opening to walk through
}

# design-wide switches read from the top of the config
GLOBAL = {
    "voids": False,  # finish double-height voids and stairwell edges (ceiling, walls, fascia, balustrade, pendant)
    "mergeWallPieces": False,  # paint overlapping wall pieces once (they render black in Cycles when doubled)
    "outdoorStairs": {},  # stair id -> {"tread", "side"}: built in exterior materials; a spiral with "steel": timber treads in steel
    "pendant": None,  # {"length", "height"}: a linear pendant in a double-height void; with "model" and "diameter", a chandelier
    "ceilingStrips": True,  # False: no light slots, lit ceiling edges or feature-wall slots anywhere, and every spot lights its room
    "openSeams": True,  # False: no dark line across a ceiling where two rooms meet with no wall, nor on a wall over a stairwell
    "spotTrim": None,  # the width (m) of a white trim ring round every spotlight
    "stairPendant": None,  # {"stair": "<level>/<id>", "at", "low", ...}: lit rings tapering down over a stair (ring_chandelier.py)
    "reflections": None,  # {"lift", "specular", "coat", "glass"}: softer polished finishes and panes (interior.soften)
    "voidCeiling": None,  # the void ceiling's slot spec
    "clearColumns": False,  # trim a window the export runs into a column to the column's face (fixups.py)
    "chimney": None,  # a freestanding fluted stone chimney in a double-height room, off unless named
    "glazedDoors": {},  # "<level>/<door id>" -> glass door in a fluted oak frame with glass side panels (fixups.py)
    "roomDoors": None,  # {"finish": wood}: every hinged inside door planked, fluted and panelled, in a timber frame, plaster above
    "glazedFinish": None,  # the wood of the glazedDoors' frames; by default the palette's `door`
    "toilet": None,  # {"model": file under render/models/, "clear": m off the floor, "plate": m}: a modelled pan in place of the box one
    "slidingDoors": {},  # "<level>/<door id>" -> a glass slider, in slim metal or fluted timber, in a widened opening (fixups.py)
    "terraceSliders": [],  # "<level>/<door id>": outside sliding doors given a leaf frame, a pull and a sill of their own
    "hobs": {},  # "<level>/<fixture id>" -> {"burners", "top", "knobs"}: a modelled gas hob (appliances.py)
    "facadeFinish": {},  # facade role -> "stairTread": the entrance steps in the main stair's stone, in the walkthrough only
    "coverPanels": [],  # [level, [x0, y0, z0, x1, y1, z1] (feet), material]: a thin panel over an outside wall whose finishes lie in one plane
    "wallEnds": [],  # [level, wall, [x, y], [x, y]] (feet): a wall piece's end moved, where two walls lie in one plane (fixups.py)
    "fixtureEdits": {},  # "<level>/<fixture id>" -> new fields, or a whole new fixture: render only (fixups.py)
    "doorFaces": {},  # "<level>/<door id>" -> an outside door's room face built like its facade: stiles, backing, pulls
}
GLOBAL_STYLE = {
    "balustrade": "rail",  # or "glass" for the main stair
    # or "both": rails on flights rising along y too, or "all": rails on every exposed side of every flight and landing (2 Kanal),
    # or "glass": a dog-leg's open side in the balustrade's own glass, shoe and cap, joined to it (1 Kanal); other stairs as "all"
    "stairRails": "x",
}

# room-type keys that switch on new elements; absent means off
ROOM_OFF = ("uppers", "consoles", "waterfall", "splashback", "backlitMirror", "featureAll", "featureMaterial", "lightLine",
            "ceilingHeight", "door", "edgeGlow", "slotSpacing", "downlightRadius", "wall", "featurePaper", "wallTileBehindWc",
            "wallTileZones", "tiledBlocks", "showerFurring", "tileInnerWalls", "clearCladding",
            "clearOverSinks",
            "hoodStyle", "sinkStyle", "vanityDesign",
            "joinery", "upperStyle", "tallStyle", "splashCorner", "upperSplit", "wardrobeDesign",
            "cabinetLights", "spotPower", "fillPower")
NEW_CEILINGS = ("slots",)
NEW_FEATURES = ("travertine", "fluted-tight", "oak-panel", "paper")
PALETTE_OFF = ("metal", "door", "slat", "upper", "vanity", "wardrobe", "stairTread", "woods", "stones", "papers", "paints")
LIGHTS_OFF = ("color", "coveColor", "edge", "slot", "wash", "pendant", "chandelier", "spotArea", "fill")


def choice(cfg, spec, key):
    """A style choice for a room: its own spec, else the config's style block, else the default."""
    return spec.get(key, cfg.get("style", {}).get(key, STYLE[key]))
