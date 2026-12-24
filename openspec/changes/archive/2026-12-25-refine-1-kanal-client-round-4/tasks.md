## 1. Plan data

- [x] 1.1 The spiral stair's `sweep` and `landing`, the terrace door, and `d3-wardrobe-b` removed; exported. Verify only the 1 Kanal's data and the schema change and `npm test` passes.

## 2. Builder

- [x] 2.1 Glass wall units, lacquered wardrobes, the steel spiral, Bath 2's stone front and the glazed outside door, all off by default. Verify `npm run test:render` passes and no other house names them.
- [x] 2.2 Regression on Modal: 5 Marla `drawing`, 10 Marla `drawing` and 2 Kanal `kitchen` from HEAD and the working tree, within 1 level.

## 3. Config and spots

- [x] 3.1 The interior config, the new spots and the descriptions. Verify `check_spots.py` shows 0 errors.

## 4. Previews

- [x] 4.1 Previews of every changed room, checked for gaps, z-fighting, noise and light leaks.
- [x] 4.2 The maintainer approves the previews. (Approved 2026-12-24; other houses re-checked within 1 level.)

## 5. Full render and site

- [x] 5.1 The affected views at `mid` with depth images. Verify all are on disk and no Modal app is running. (85 views, 2026-12-24.)
- [x] 5.2 Encode, `npm test`, `npm run build`, and walk the tour without console errors.
- [x] 5.3 Verify `git diff --stat` touches no other house.
