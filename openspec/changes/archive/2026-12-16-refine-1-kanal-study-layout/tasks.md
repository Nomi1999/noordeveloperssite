## 1. Plan data

- [x] 1.1 Study, store, void and study front in `src/designs/1-kanal.ts`, exported. Verify only `render/data/1-kanal.json` changes and `npm test` passes.

## 2. Config and spots

- [x] 2.1 Remove the deleted rooms from the interior config. Move and describe the spots again. Verify `check_spots.py` shows 0 errors and `npm test` passes.

## 3. Probes and look

- [x] 3.1 Previews of `c1`, `d-study-door`, `study-terrace`, `hall-east` and `terrace-door`. Verify the new wall, the balustrade's end, the sealed store and the glass front show no gaps, bare plaster or z-fighting.
- [x] 3.2 The maintainer approves the probes. Approved 16 Dec 2026.

## 4. Render and site

- [x] 4.1 The affected views at `mid` with their depth images, on Modal. Verify all are on disk and no Modal app is left running.
- [x] 4.2 Remove the deleted spots' files. Encode, `npm test`, `npm run test:render`, `npm run build`, and walk the tour without console errors.
- [x] 4.3 Verify `git diff --stat` touches no other house.

## Notes

- **Spots:** 116 down to 113. `passage-side`, `c3` and `d-pier-opening` are gone. `c1` moved back to 39.8, because 1.4 ft from the new study door was too close. `g1` now sees the study door along the void's edge, so the walking test checks `passage`, which looks across the void.
- **Render (16 Dec 2026, Modal):** 34 views at `mid` and their 34 depth images. The first run stopped after 10 views. Modal billed $1.83, about the GPU time for every view, so the other images were probably rendered, but they never downloaded. A restart with an 8-minute watchdog finished the other 24 in 7.4 min, and the depth images took 2.5 min. Modal spend that day: $3.93, probes included.
- **Encode:** only the 34 changed views' files changed. The other 79 came out byte-identical.
- **Browser walk:** Chrome DevTools did not connect in this session, so the maintainer walked the updated tour on the dev server (16 Dec 2026).
