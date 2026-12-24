## Why

On 2026-12-24 the maintainer walked the 1 Kanal tour and asked for five changes, three with reference photos: glass-and-metal kitchen cabinets with dark veined counters, lacquer and bronze-glass bathroom cupboards, a spiral stair on the roof-stair terrace, a corrected Bath 2 vanity, and a door from dressing room 3 to the terrace over the porch.

## What Changes

- **Kitchens (main and raw):** wall units with clear glass doors in slim near-black metal frames, taupe insides, glass shelves and light lines, empty. Flat taupe fronts opened from a groove on base units; the tall bank glazed like the wall units. Near-black marble with gold and cream veins on worktops and splashback.
- **Bathroom cupboards** (Bath 1, Bath 4, the master bath, and the dressing rooms of Bath 2 and Bath 3): bronze glass doors in slim gold frames from wall to wall, lacquered loft doors, a lit plinth, and lit empty shelves and hanging space. Each suite has its own lacquer colour.
- **Terrace stair:** a steel spiral with timber treads replaces the L-shaped stair, and reaches the roof by a landing at the existing parapet gap.
- **Bath 2 vanity:** a photographed marble top, fixed grey stone blocks in front instead of doors, and the grey wall tile behind the mirror. The khaki tile stays on the WC and shower wall only.
- **Dressing room 3:** the front-wall cupboards go. A glass door in the existing dark glass strip opens to the terrace over the porch, which joins the tour with three new spots.
- Builder keys, all off by default: room keys `upperStyle`, `joinery` and `wardrobeDesign`; palette `paints` and image stones; vanity `front` and `nicheFloor`; `outdoorStairs` `steel`. Plan data: a spiral stair's optional `sweep` and `landing`; an outside `door` with a glass material is glazed.
- The views that see a change are rendered again on Modal, after the maintainer approves the previews.

## Impact

- `src/designs/` (`model.ts`, `geometry.ts`, `export.ts`, `plan.ts`, `1-kanal.ts`, `walkthroughs/1-kanal.json`), `render/data/1-kanal.json`, `render/data/schema.json`
- `render/noor_render/` (`joinery.py` and `spiral.py` are new), `render/tests/test_round4.py`
- `render/shots/1-kanal-interior.json`, `render/textures/1-kanal/kitchen-marble.jpg`, `scripts/gen-kitchen-marble.py`, `public/walkthroughs/1-kanal/`
- No other house: every new key is off unless the 1 Kanal sets it.
