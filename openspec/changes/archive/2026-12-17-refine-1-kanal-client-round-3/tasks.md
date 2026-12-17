## 1. Plan data

- [x] 1.1 The raw kitchen window in `src/designs/1-kanal.ts`, exported. Verify only `render/data/1-kanal.json` changes and `npm test` passes.

## 2. Builder

- [x] 2.1 Regression baseline from HEAD on vast.ai (RTX 5090, CUDA, preview): 5 Marla `drawing`, 10 Marla `drawing`, 2 Kanal `kitchen`.
- [x] 2.2 `fronts`, `clearOverSinks`, `hoodStyle`, `sinkStyle`, `plain` and `doorFaces`, all off by default. Verify `npm run test:render` passes and no other house names them.
- [x] 2.3 Regression after: the same views from the working tree, within 1 level of the baseline.

## 3. Config and spots

- [x] 3.1 The 1 Kanal interior config and spot descriptions. Verify `check_spots.py` shows 0 errors and `npm test` passes.

## 4. Probes and look

- [x] 4.1 Previews of `raw`, `kitchen`, `master-dress`, `master-bath`, `hall-entry` and `kitchenette`. Verify the window stool, the units clear of the sink, the hood, the fronts and handles, the floor seam, the door face, and no gaps, bare plaster, z-fighting or text.
- [x] 4.2 The maintainer approves the look at `mid` on `raw`, `kitchen` and `master-dress`.

## 5. Full render and site

- [x] 5.1 Every spot at `mid` with its depth image (on Modal, the maintainer's choice on 17 Dec 2026). Verify all are on disk and no machine is left running.
- [ ] 5.2 Encode, `npm test`, `npm run build`, and walk the tour without console errors.
- [x] 5.3 Verify `git diff --stat` touches no other house.

## Notes
- **Regression (17 Dec 2026, vast.ai RTX 5090, CUDA, preview):** 5 Marla `drawing` 1,228 pixels, 10 Marla `drawing` 1,409, and 2 Kanal `kitchen` 975 differ by one level, none beyond. The first 5 Marla baseline stalled after setup and was restarted. The first 5 Marla "after" landed on a host with no working GPU (it rendered on the CPU), so it was thrown away and rendered again.
- **Previews:** `raw`, `kitchen`, `master-dress`, `master-bath`, `hall-entry`, `kitchenette` and `d-raw-inner-door`. After the first look, wall-unit runs got smoked-oak end panels where they stop (beside a hood), because the dark carcass side showed there. `raw` was rendered again to confirm the fix.
- **Cost so far:** credit went from $8.34 to $6.01. Downloads to the laptop ran slowly (up to about 17 min for a 36 MB image with several running at once), which kept machines billing.
- **Vanity previews (17 Dec 2026, Colab T4, preview):** the powder room, Bath 2, Bath 3 and Bath 4 from the client's pictures, then one basin each in Bath 2 and Bath 3 once the client confirmed it, Bath 4 redrawn from the maintainer's own sketch, and Bath 1 (`slatted`) and the master bath (`monolith`) at the maintainer's request for the rooms with no reference. Colab downloads of 37 MB images timed out three times in a row; a JPEG made in the session and downloaded instead was enough for review.
- **Full render (17 Dec 2026, Modal, L40S and L4 x10):** 113 panoramas at `mid` in 27.6 min and 113 depth images in 4.6 min, no failures. The previous images are kept in `render/out/1-kanal/before-round3/`. Modal's workspace limit stopped the GPUs once during the depth images; the maintainer raised it and the run went on. Encoded with `--quality high,mid`; `npm test` (212) and `npm run build` pass; only 1 Kanal files changed.
