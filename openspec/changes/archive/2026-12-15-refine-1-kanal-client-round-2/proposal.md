## Why

The client walked the finished 1 Kanal tour and, on a call on 2026-12-14, asked for changes to its doors, finishes, stair railing, three bathrooms, kitchen appliances and two parts of the first-floor plan.

## What Changes

- **Doors:** the dining door parts in two sliding leaves between fixed glass panels. The kitchen's sliding door takes the same dark fluted wood frame.
- **Plan:** the first-floor pier becomes a store with a door from the gallery, and keeps its terrace door. The study gains a sliding glass door to the front terrace. The site's floor plans follow.
- **Bedrooms:** no timber wall panels. The ground-floor bedrooms get darker, walnut-toned boards.
- **Stair:** a frameless glass railing that joins the gallery's. The entrance platform and steps take the stair's marble, in the tour only.
- **Baths:** new slabs in the master bath, Bath 3 and Bath 4. In Bath 2 a built-in shelf replaces the bench and one tile covers the WC and shower wall.
- **Kitchens:** modelled gas hobs, an oven and microwave that look different, and a white four-door fridge.
- Every new builder key is off unless a configuration names it. The 5 Marla, 10 Marla and 2 Kanal renders are unchanged.

## Impact

- `src/designs/1-kanal.ts`, `render/data/1-kanal.json`, `src/designs/walkthroughs/1-kanal.json`, `src/designs/program.test.ts`, `src/designs/walkthrough.test.ts`
- `render/noor_render/interior.py`, `fixups.py`, `fitout.py`, `style.py`, new `appliances.py`; `render/tests/test_style.py`
- `scripts/prep-tile-textures.py` and four new textures in `render/textures/1-kanal/`
- `render/shots/1-kanal-interior.json`, `public/walkthroughs/1-kanal/`
- The exterior stills and the hero sequence are not rendered again: they keep the black granite steps and the fixed study window.
