## 1. Model

- [x] 1.1 `scripts/prep-chandelier-model.py` in local Blender: the meshes and `chandelier.json` under `render/models/1-kanal/`. Verify the triangles are under 300,000 and the before and after pictures match.

## 2. Builder and config

- [x] 2.1 Crystal material, the `pendant.model` chandelier with its rod, canopy and light, and the 1 Kanal config. Verify `npm run test:render` passes and no other house names the keys.

## 3. Probes

- [x] 3.1 Previews of `hall-mid`, `hall-entry`, `stair-head` and `stair-foot`. Verify the scale, the hanging height and the crystals, with no blown highlights.
- [x] 3.2 The maintainer approves the look. Approved 16 Dec 2026.

## 4. Render and site

- [x] 4.1 The 29 views that see the hall's upper space, at `mid`, with depth images, on Modal. Verify all are on disk and no Modal app is left running.
- [x] 4.2 Encode, `npm test`, `npm run test:render` and `npm run build`. The maintainer walks the tour.

## Notes

- The first probe from under the chandelier showed its glow disc as a white blot. The light moved down the drum and the disc got a dark face with its own soft glow (see design.md).
- **Render (16 Dec 2026, Modal):** 29 views at `mid` and their depth images, in 7 min and 2 min. Six of them changed only by noise: `forecourt`, `drive-2`, `porch`, `stair-landing`, `stair-turn` and `d-study-door`. They don't see the chandelier, so their old renders were put back, and 23 views' files changed. Chandelier spend: about $2.75 with the probes.
- **Hall brightness:** with the chandelier the hall views are about 7 % darker on average (`hall-entry` 124.7 to 115.4 mean level). The bar sent 71 W straight down onto the marble; the drum's dark top plate holds back part of the new light's 120 W.
- **Approved:** the maintainer walked the tour and kept the hall's brightness as rendered (16 Dec 2026).
