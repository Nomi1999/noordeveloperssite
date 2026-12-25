## 1. Look

- [x] 1.1 A throwaway three.js model of the stairwell and a marble swatch. The maintainer approves them. (Approved 2026-12-25.)

## 2. Plan data

- [x] 2.1 The two windows, the terrace door and the glass strip round it; exported. Verify only the 1 Kanal's data changes and `npm test` passes.

## 3. Builder

- [x] 3.1 Spotlight ceilings, unlit cabinets, the ring chandelier and softer reflections, all off by default. Verify `npm run test:render` passes and no other house names them.
- [x] 3.2 Regression on Modal: 5 Marla `drawing`, 10 Marla `drawing` and 2 Kanal `kitchen` from HEAD and the working tree, within 1 level.

## 4. Config and spots

- [x] 4.1 The interior config, the marble, the two spots at the door and the descriptions. Verify `check_spots.py` shows 0 errors.

## 5. Previews

- [x] 5.1 Previews of twelve views, checked for brightness, noise and reflections.
- [x] 5.2 The maintainer approves the previews. (Approved 2026-12-25, after the first-floor lounge and kitchenette were brightened.)

## 6. Full render and site

- [x] 6.1 Every view at `mid` with its depth image. Verify all are on disk and no Modal app is running.
- [x] 6.2 Encode, `npm test`, `npm run build`, and walk the tour without console errors.
- [x] 6.3 Verify `git diff --stat` touches no other house.

## Notes

- Spotlights alone left the rooms dark, so `lights.fill` was added, and the first-floor lounge and kitchenette got `spotPower` and `fillPower` to match the ground floor. The kitchenette's old -0.6 exposure and bath 3's old +0.45 were removed.
- The full set rendered on Modal (L40S) in 24 minutes: 116 views in 18.4, 116 depth images in 5.6.
- `depth-viewer.ts` now looks colours up along the ray, for every tour: thin things at an edge in depth (the new rings, handrails) were drawn ragged.
