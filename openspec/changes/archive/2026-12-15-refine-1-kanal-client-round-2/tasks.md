## 1. Plan data

- [x] 1.1 Store, study slider, dining and kitchen doors in `src/designs/1-kanal.ts`, exported. Verify only `render/data/1-kanal.json` changes and `npm test` passes.

## 2. Textures

- [x] 2.1 `onyx-dark`, `marble-gold`, `deserta-beige` and `rust-copper`. Verify no text or sticker shows and the earlier textures are byte-identical.

## 3. Builder

- [x] 3.1 Parting glass door and fluted slider. Verify the GlazedDoors and KitchenAndBath2 tests pass.
- [x] 3.2 Glass stair railing joined to the balustrade. Verify the rail line test passes.
- [x] 3.3 Appliances, inner-wall tiling, side zones, terrace slider leaf and entrance step finish, all off by default. Verify `npm run test:render` passes and no other house names them.

## 4. Config and spots

- [x] 4.1 The 1 Kanal interior config and spot descriptions. Verify `check_spots.py` shows 0 errors and `npm test` passes.

## 5. Probes and look

- [x] 5.1 Previews of every changed area. Verify no gaps, bare plaster, z-fighting or text.
- [x] 5.2 Regression: 5 Marla `drawing`, 10 Marla `drawing`, 2 Kanal `kitchen` and one 2 Kanal stair view, HEAD against the working tree, within 1 level.
- [x] 5.3 The maintainer approves the look. Approved 15 Dec 2026, with the full render on Modal.

## 6. Full render and site

- [x] 6.1 Every spot at `mid` with its depth image. Verify all are on disk and no Modal app is left running.
- [x] 6.2 Encode, `npm test`, `npm run build`, and walk the tour without console errors. Verify the floor plans and a 360 px phone view.
- [x] 6.3 Verify `git diff --stat` touches no other house.

## Notes

- **Stair lamp:** the stairwell's hidden fill light showed through the new glass as a white triangle, and was already mirrored in the marble as a white rectangle. It is now hidden from glass and reflections on a glass-railed stair only.
- **Tuned after the first probes:** the walnut darker than first planned (a 0.058/0.037/0.022, b 0.085/0.055/0.033, still between the oak and the doors), the onyx gain 2.2 to 1.5, Bath 4 views +0.45 exposure, and the store's spot moved clear of its open door.
- **Regression (L4, CUDA, preview):** 5 Marla `drawing`, 10 Marla `drawing`, 2 Kanal `kitchen`, `stair-foot` and `stair-head` all within 1 level of HEAD (894 to 1,188 pixels differ by one).
- **Full render (15 Dec 2026):** 116 views at `mid` and 116 depth images on Modal, mostly L4 with the last views and most depth images on L40S. The first run's local client was stopped by low laptop memory at 103 views; a second stalled when the depth run held all 10 GPU slots; a depth run lost its connection at 18. Each restart skipped finished files. Modal spend that day: $9.27.
