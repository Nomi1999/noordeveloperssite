## Why

The developer sent photos of the tiles going into the 1 Kanal house and drawings of its glass doors, and asked for the walkthrough to look as close as possible to them. Today every 1 Kanal floor, the stair and the powder room are procedural stand-ins, and the doors from the stair lobby to the drawing room, dining room and TV lounge are flush oak.

## What Changes

- Seven showroom photos become clean slab textures (`render/textures/1-kanal/`, made by `scripts/prep-tile-textures.py`): cropped clear of every label, size text, sticker and plant, with the showroom lighting flattened. The stair marble photo is covered in reflections, so its texture is generated from its colours.
- A new `kind: "image"` finish for floors, wall slabs and stair treads lays a texture one image per slab, each slab mirrored at random, with a hairline joint.
- A new room key `wallTileBehindWc` tiles the wall a WC backs onto in a second finish.
- A new design-wide key `glazedDoors` turns named inside doors into glass doors with glass side panels in a fluted oak frame. The wall comes out under the door head across the run (`fixups.glaze_doors`), and plaster stays above.
- The 1 Kanal config uses all three. Every spot is re-rendered at `mid`, with new depth images, and re-encoded. Spot descriptions that named the old finishes are updated.
- Each new key is off unless a configuration names it. The 5 Marla, 10 Marla and 2 Kanal renders are unchanged.

## Impact

- `render/noor_render/interior.py`, `fixups.py`, `fitout.py`, `style.py`, `scene.py`, `render/tests/test_style.py`
- New: `scripts/prep-tile-textures.py`, `render/textures/1-kanal/*.jpg`
- `render/shots/1-kanal-interior.json`, `src/designs/walkthroughs/1-kanal.json`, `public/walkthroughs/1-kanal/`
- The design plan (`src/designs/1-kanal.ts`) and the site's 2D floor plans are not changed: the glass exists only in the renders.
