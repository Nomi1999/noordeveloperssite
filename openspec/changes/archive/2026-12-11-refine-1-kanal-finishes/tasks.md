## 1. Textures

- [x] 1.1 Write `scripts/prep-tile-textures.py` and make the seven textures under `render/textures/1-kanal/`. Verify the contact sheet shows no text, label, sticker or plant in any texture.
- [x] 1.2 The maintainer approves the textures against the photos. (Approved 2026-12-11, after walking the finished tour.)

## 2. Builder

- [x] 2.1 Regression baseline from HEAD on an L4 (CUDA): 5 Marla `drawing`, 10 Marla `drawing`, 1 Kanal `master-bath`. Verify all three PNGs are on disk.
- [x] 2.2 `slab_image_material` and the `kind: "image"` branches for floors, wall tiles and stair treads. Verify `npm run test:render` passes.
- [x] 2.3 `wallTileBehindWc` (with `fitout.facing`). Verify the WcFacing test passes.
- [x] 2.4 `glazedDoors`: `fixups.glaze_doors` and the frames, panes and glass leaves in `trim()`. Verify the GlazedDoors tests pass.
- [x] 2.5 `style.py` lists the new keys as off. Verify the 5 Marla guard tests pass.

## 3. Config

- [x] 3.1 The 1 Kanal floors, wall tiles, stair tread, room mapping and glazed doors. Verify the TilePhotos tests pass.

## 4. Probes and style gate

- [x] 4.1 Cycles preview probes of the changed rooms. Verify every texture is in the right room, slabs differ, the glass runs have no gaps or z-fighting, and the travertine stops round the glass.
- [x] 4.2 Style gate at `mid` (`hall-mid`, `d-powder-door`, `kitchen`, `stair-foot`, `lounge`). Verify the maintainer approves in writing. (Approved 2026-12-10 after one round of tweaks.)
- [x] 4.3 Regression gate. Verify `scripts/diff-renders.py --tolerance 1` passes for all three baseline views.

## 4b. Second round: doors, Bath 1, Bath 2, kitchen

- [x] 4b.1 Textures `limestone-pale`, `slate-grey` and `khaki-weave`, with the drawing's letters and A's label patched out. Verify the contact sheet shows no letter, label or text.
- [x] 4b.2 `roomDoors`: the planked, fluted and panelled leaf with a lever, dark jambs and architraves, and no over-panel. Verify a probe of a bedroom door and a bath door, with the glass doors and the main entrance unchanged.
- [x] 4b.3 `wallTileZones`, `tiledBlocks` (piers, bench, niches), `fixtureEdits`, and the `tall-units` fixture. Verify the plain-Python tests and the Bath 2 and kitchen probes.
- [x] 4b.4 `slidingDoors`: the kitchen opening widened to 7′ and the slim metal slider standing open. Verify the probe and that the kitchen doorway spot is clear of the panels.
- [x] 4b.5 Config for Bath 1, Bath 2, Dress, kitchen and doors. Verify `npm run test:render` passes and the 5 Marla and 10 Marla configs use none of the new keys.
- [x] 4b.6 The maintainer approves the probes. (Approved 2026-12-11, after walking the finished tour.)

## 5. Full render

- [x] 5.1 The maintainer agrees to the cost. Move the old PNGs and depth images aside, then render every spot at `mid` and every depth image. Verify `status-render.ps1` shows all 115 of each and no Colab session is left.
- [x] 5.2 Check the overview at full size, and re-render noisy views at `high`. Verify no view is noisy.

## 6. Text, encode, site

- [x] 6.1 Update spot descriptions that name old finishes or doors. Verify `npm run build` passes the content audit.
- [x] 6.2 Encode with `--quality high,mid`. Verify `npm test` and `npm run build` pass and the tour walks without console errors.
- [x] 6.3 Verify `git diff --stat` touches no other house.

## 7. Third round: glass door wood, first-floor bedroom tile, WC model

- [x] 7.1 `bedroom-grey` texture, with the maker's name and the sticker left out. Verify the texture shows no text and every other texture is unchanged.
- [x] 7.2 `toilet` (modelled pan on the wall face, flush plate) and `glazedFinish`, both off by default. Verify `npm run test:render` passes and no other config names them.
- [x] 7.3 Probes of the doors, floors and all six WCs in the tour. Verify no gaps at the wall, no hairlines in the dark frames and no slit in Bath 1.
- [x] 7.4 The maintainer approves the probes.
- [x] 7.5 Render the 93 views that see a change at `mid` on Modal, and the depth images of those that see a WC. Verify all are on disk and no app is left running.
- [x] 7.6 Regression: 5 Marla `drawing`, 10 Marla `drawing`, 2 Kanal `kitchen`, HEAD against the working tree, within 1 level.
- [x] 7.7 Encode, `npm test`, `npm run build`, and walk the tour without console errors.

## 8. Glass door to the first-floor lounge

- [x] 8.1 `first/lounge-door` in `glazedDoors`, and doors remembered by level and id. Verify `npm run test:render` passes and the test views show the door clear of the kitchenette counter.
- [x] 8.2 Render the 47 views that see the door at `mid` on Modal, with their depth images. Verify all are on disk and no app is left running.
- [x] 8.3 Encode, `npm test`, `npm run build`, and walk the tour without console errors.

## Notes
- 2026-12-10, second round probes (Modal, L40S, `render/out/1-kanal/probe-round2/`): `bath1`, `bath2`, `dress2`, `kitchen`, `k2`, `d-kitchen-lounge-door`, `bed1` and `hall-mid`. The Bath 2 vanity first sat 2 in inside the 9 in exterior wall (face at 46.875 ft, not 47.06), which hid its mirror, and the tall bank showed its dark carcass at the ends. Both were fixed (the vanity's back is now at 46.78 ft, the tall bank stands 0.03 ft off the rear wall and has oak end panels) and re-rendered. The `d-kitchen-lounge-door` spot moved from y 50.1 to 48.6, into the slider's clear half.
- The regression run started at 18:11 hung on a dead Colab session, and its bundle predated the second round's code. It was stopped, and it must be rerun on the final code. The 1 Kanal `master-bath` baseline now differs by design, because the new room doors show in it. Only the 5 Marla and 10 Marla diffs gate.

- 2026-12-10, maintainer: no wall units on the window wall at all; they move to the hob wall (`uppers: ["k-counter-rear"]`), with the slim chimney hood over the hob as in the 2 Kanal (`hood: true`, which also leaves the gap in the wall units over the hob). The interim `upperClear` key was dropped.
- 2026-12-10, maintainer: the wall unit right of the hood (0.31 m) was too thin. `upperFrom: 1.2527` on `k-counter-rear` carries the hob-wall units on into the corner, to the window wall's face, so that unit is now 0.95 m with two doors; checked on Modal (`kitchen`, `k1`).
- 2026-12-10, regression gate (maintainer: Modal): each view rendered from HEAD (`NOOR_REF=HEAD`) and from the final working tree on Modal L4s with `--backend CUDA`, into `render/out/<design>/modal-base` and `modal-after`. 5 Marla `drawing`: 1,192 pixels differ, max 1 level. 10 Marla `drawing`: 1,227, max 1. 2 Kanal `kitchen` (added, because the hood and wall-unit code is shared): 861, max 1. All within the tolerance of 1. The 1 Kanal `master-bath` was dropped from the gate, since its new room doors change it by design. Modal limits how many apps start at once ("App create rate limit exceeded"), so start runs about 40 s apart.
- 2026-12-11, full render: the laptop restarted at 06:57 and killed the second driver with 29 views left. The review of the first 86 views found the old flush leaf still on the hinged outside doors, which the maintainer's "every door except the glass ones and the main entrance" covers. `roomDoors.outside` gives them the room doors' design. The 23 spots that see one (found by projecting the doors into the old depth images) were rendered with it; the earlier 19 are in `render/out/1-kanal/panoramas-old-outside-doors/`.
- 2026-12-11, door stop: the `pier` view showed a line of sky beside the shut terrace door, through the 4 mm clearance between the new leaf and the facade's frame. `trim()` now adds a timber stop on the room side of these doors. `pier`, `d-pier-opening` and `raw` were rendered again (the earlier ones are in `render/out/1-kanal/panoramas-door-gap/`); from outside nothing changes.
- 2026-12-11, review at full size: all 115 panoramas were checked on contact sheets, and their flat surfaces measured for noise against the old approved set. The median residual is 0.24 of a level (0.21 before, the difference being the tiles' own grain), so no view needed a `high` render.
- 2026-12-11, depth images: 24 on Colab, then the maintainer asked for Modal for the rest, because Colab would grant only one T4. 91 images took 5.5 min on ten L4s. Against the old depth images, only the kitchen and the glass doors' surroundings differ by more than a few percent.
- 2026-12-11, encode and build: 115 views encoded, `npm test` (207) and `npm run build` with the content audit pass. `git status` shows only the 1 Kanal's own files, the shared builder in `render/noor_render/` (off by default, see the regression gate), its tests, the textures and the scripts.
- 2026-12-11, site check (`npm run dev`): all 115 spots of `/designs/1-kanal/` load and can be reached from the map with no console errors, on desktop; the tour opens and the kitchen loads at 360 px with no sideways scroll. 4.1 was checked on the finished panoramas instead of previews. Still open: the maintainer's approvals (1.2, 4b.6).
- 2026-12-11, third round probes (Modal L40S, `render/out/1-kanal/probe-round3/`, first versions in `v1/`): three faults fixed. The glazed frames' plaster reveals showed as pale hairlines against the dark wood, so `trim()` builds none where a post covers them. The bedroom tile read flatter than the photo (contrast 1.7, gain 0.43). `clear_columns` filled a 7.6 mm strip beside the Bath 1 and Bath 4 vents that the wall finishes skip as too thin, leaving a dark slit; slivers now lengthen the wall beside them. The 5 Marla, 10 Marla and 2 Kanal have none, and their trimmed data is identical to HEAD's.
- 2026-12-11, third round finished on Modal: the maintainer approved the probes; 93 views and 27 depth images rendered, no losses. The search for affected views used the depth images, which stop at window glass, so it missed the outdoor spots that look in through windows (`terrace-door` still showed oak frames). All 13 outdoor views were rendered again. Regression: 5 Marla `drawing`, 10 Marla `drawing` and 2 Kanal `kitchen` are within 1 level of the base. 207 site tests, 63 render tests and the build pass; all 115 spots open on the local site without console errors. Replaced images are in `panoramas-before-round3/` and `depth-before-round3/`.
- 2026-12-11, first-floor lounge door: 47 views and 47 depth images on Modal, no losses. Views that look in through windows were found by tracing straight lines past the walls, the floor slab and the shut outside doors, as the depth images stop at window glass. Known and left as is: a 3 to 4 cm strip of bare wall shows beside the posts and under the head of all four glass doors up close; the maintainer is happy with them. Replaced images are in `panoramas-before-first-lounge/` and `depth-before-first-lounge/`.
