## Why

On 2026-12-25 the maintainer walked the 1 Kanal tour after round 4 and asked for eight changes. The strip lights in the ceilings look poor and leave hard streaks on polished surfaces, the black and gold kitchen marble did not work out, the first-floor kitchenette does not match the kitchens, two bedrooms have small windows, dressing room 3's terrace door is narrow, and the staircase should have a chandelier.

## What Changes

- **Ceilings:** no strip lights, lit edge lines or feature-wall slots in any room or in the hall's void. Recessed round spotlights with a slim white trim light every room.
- **Kitchens and kitchenette:** no lights inside the glass cabinets. White marble with soft grey veins on every worktop and splashback. The kitchenette takes the kitchen's glass wall units and flat taupe fronts.
- **Bedroom 2 and the master bedroom:** rear windows 10 x 7 ft with a 1 ft sill, centred on the room.
- **Staircase:** a chandelier of nine gold rings, tapering downward, over the lower flight.
- **Dressing room 3:** the glass terrace door goes from 2.3 ft to 3.5 ft wide.
- **Reflections:** softer on floors, treads, tiles, counters, lacquer and glass.
- Builder keys, all off by default: `ceilingStrips`, `spotTrim`, `stairPendant`, `reflections`, `openSeams` and `lights.fill`, and the room key `cabinetLights`.
- The whole tour is rendered again on Modal, after the maintainer approves the previews.

## Impact

- `src/designs/1-kanal.ts`, `src/designs/walkthroughs/1-kanal.json`, `render/data/1-kanal.json`
- `render/noor_render/` (`ring_chandelier.py` is new), `render/tests/test_round5.py`
- `render/shots/1-kanal-interior.json`, `render/textures/1-kanal/kitchen-marble.jpg`, `scripts/gen-kitchen-marble.py`, `public/walkthroughs/1-kanal/`
- No other house: every new key is off unless the 1 Kanal sets it.
