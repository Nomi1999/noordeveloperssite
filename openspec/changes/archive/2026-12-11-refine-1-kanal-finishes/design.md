## Context

The 1 Kanal walkthrough (archived change `2026-11-10-add-1-kanal-walkthrough`) uses procedural finishes. The developer supplied photos of the real tiles (`textures/1-kanal-house/floor-tiles/`) and drawings of the lounge, drawing and dining doors (`lounge door detail.png`, `drawing and dining door detail.png`).

## Decisions (maintainer, 2026-12-10)

- The stair marble goes on the treads and the half landing only. Risers and soffit stay painted.
- The powder room floor uses the grey wall slab. The beige slab is on the wall behind the WC only.
- Spaces with no tile yet take the tile of the room they open off. This is provisional until the developer sends the rest.
- The two unlabelled tiles (stair lobby, dining/kitchen) are taken as 120×270 cm slabs.
- Glass doors: a 5′ door section with two glass leaves and fluted oak framing, and fixed glass side panels in the same frame. The glass is clear, 8 ft high, with plaster above. The leaves stand open like every other inside door in the tour.
- Lounge: the side panel is on the right only, following the drawing. The ~9″ left of the door is a solid oak post.
- Style gate approved after one round (kitchen and dining grey darkened and warmed, the beige behind the WC warmed).

## Decisions (maintainer, 2026-12-10, second round)

Sources: `textures/1-kanal-house/door.jpeg`, `floor-tiles/bathroom1_tile.png`, `floor-tiles/bath2_tiles.png` (plan and elevations A, B, C), and `drawings/kitchen.png`.

- **Room doors:** every hinged inside door on both floors follows the developer's photo: dark smoked oak with vertical plank grooves, a fluted band, two recessed panels and a satin steel lever, in a dark frame. The door runs to the 8 ft head with plaster above, so there is no over-panel. The glass doors and the **main entrance stay as they are**. The hinged outside doors that are not glass (`raw-door`, `wr-door` and the first-floor `terrace-door`) follow the same design, shut in the facade's metal frame (`roomDoors.outside`); only the walkthrough changes, not the exterior renders.
- **Bath 1 (ground):** the pale limestone (120×300 cm) goes on the floor and every wall.
- **Bath 2 (ground):** tiles and fittings as drawn. Tile A (dark grey stone, 120×270) goes on the floor, the shower and WC wall, and the long wall with the bench, and continues along the Dress's door wall (elevation C). Tile B (woven khaki, 120×270) goes on the vanity wall above an A strip. Also as drawn: a recessed full-height vanity between two 6″ piers, a 3′ bench with a niche above it, and two 1′×1′-6″ niches in the shower at 4 ft. These are render only: the site's 2D plan does not change.
- **Kitchen** (render only, the 2D plan does not change):
  - The sink run is on the window wall, up to a tall bank of integrated oak units on the raw-kitchen wall (larder, two stacked ovens in dark glass, and a panel-fronted fridge).
  - The hob run is on the dining-side wall, about 2′-7″ deep, with a short return at its end.
  - The 4′ double door to the TV lounge becomes a 7′ sliding glass door in slim dark metal frames, with one fixed panel and one sliding. It stands slid open.

## Decisions (maintainer, 2026-12-11, third round)

After walking the finished tour. Render only, like the second round.

- **Glass doors:** the frames of the lounge, drawing and dining doors and their side panels take the room doors' dark wood (`glazedFinish: "door-dark"`), in place of oak.
- **First-floor bedrooms:** `1st_floor_bedrooms.jpeg` (`bedroom-grey`, taken as 36″×72″) goes on the floors of Bedrooms 3 and 4, the master bedroom and Bedroom 3's dressing room. The ground floor bedrooms keep oak.
- **WCs:** the maintainer's own model (`3d model assets/white_mesh.glb`) replaces the box pan in every bathroom, hung straight on the tiled wall. The oak cistern box goes; the cistern is taken as built into the wall, with a flush plate above the pan. `scripts/prep-toilet-model.py` smooths the generator's voxel steps, scales it to 0.54 m and saves `render/models/1-kanal/toilet.npz`.

## Decision (maintainer, 2026-12-11, first-floor lounge door)

The first-floor family lounge gets a glass double door like the ground floor lounge's, in the same dark fluted frame, filling its 6 ft opening. No side panel, so no wall comes out. The plan already had a double door there; the tour showed an empty opening because the builder remembered built doors by id alone and the ground floor's `lounge-door` has the same id. Doors are now remembered by level and id. No other house repeats a door id across floors.

## Tile → room mapping

| Texture | Slab | Rooms |
|---|---|---|
| `marble-white` | 120×270 | ground lobby, drawing, TV lounge. Provisional: lounge lobby, electrical |
| `stone-grey` | 120×270 | dining, kitchen. Provisional: kitchen entry, raw kitchen |
| `powder-grey` | 120×270 | powder room floor and walls |
| `powder-beige` | 120×270 | powder room wall behind the WC |
| `stair-marble` | continuous | stair treads and landing |
| `obrix-grey` | 36″×72″ | first-floor study |
| `bedroom-grey` | 36″×72″ (maintainer) | first-floor bedrooms and Bedroom 3's dressing room |
| `zenquartz` | 36″×72″ (assumed) | first-floor lounge. Provisional: first-floor stair hall, lobby, passages, pier link, pier, kitchenette |

## Glass runs (plan feet; s from each door's `from`)

| Door | Section | Side panels |
|---|---|---|
| lounge-door | 5′, centred | end: to the `lobby-rear-b` face (~5′-5″); start: oak post to the kitchen-wall corner |
| drawing-door | 5′, centred (plan opening 4′) | start 5′-3″ (front), end 2′-6″ (stair) |
| dining-door | 5′ (plan opening 5′) | end 4′-6″ (back) |

## Approach

- **Textures.** Each photo is cropped and its lighting flattened: each channel is divided by its own heavy blur, then the crop's median colour is restored. Crops smaller than a slab are made seamless by a half-roll cross-fade, one axis at a time. The material then repeats them within the slab from a random start. A texture's physical coverage (`texSize`) is estimated from the slab's known width across the photo.
- **Image finish** (`slab_image_material`). It computes the slab cell and the position in the slab from object coordinates. A white noise on the cell picks the mirroring and the start. A map range on the distance to the slab edge draws the joint, which also drives roughness and a slight bump. A `gain` tunes the colour without re-preparing an image. The stair uses box projection with no joints.
- **Glass doors.** The data is corrected before anything is built, as `clear_columns` does, so the wall cores open too. The new `screen` openings and the widened door flow through the existing reveal, lintel and feature-wall code, and the travertine cladding stops at the glass because it clads only `solid` pieces. `trim()` builds the posts, fluted stiles and rails, and the panes.
- **Depth.** Glass uses `glass-clear`, which the depth render ignores. The frames are new geometry, so every depth image is rendered again.

## Risks

- Brighter floors raise the bounce light. Exposure may need a small cut, to be settled at the style gate.
- The photos' colour was taken under showroom light. `gain` is tuned against the photos at the style gate.
