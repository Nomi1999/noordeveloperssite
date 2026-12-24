## Decisions (maintainer, 2026-12-24)

1. Kitchens match the photo, counters included, in both the main and the raw kitchen. The first-floor kitchenette was not asked for and stays.
2. All tall bathroom cupboards change; the vanities keep their wood. The photo's curve is not wanted.
3. Shelves are empty and lit.
4. Dressing room 3's door is glass and stands in the dark glass strip already on the house front.
5. Renders on Modal. **Previews first:** no full-quality render before the maintainer approves the previews.

## Colours of the cupboards

| Room | Finish around it | Lacquer |
|---|---|---|
| Bath 1 | pale limestone | warm greige |
| Bath 2 dressing | dark grey stone, walnut floor | warm graphite |
| Bath 3 dressing | beige stone, rust slab | cappuccino |
| Bath 4 | pale marble, warm grey veins | champagne ivory |
| Master bath | near-black onyx | deep bronze-brown |

## Changes after the first previews (maintainer, 2026-12-24)

- Cupboards fill the wall from side to side, with glass doors only: no lacquered slabs beside the glass. The lacquer colour stays on the loft doors and inner drawers.
- Bath 2's stone front is two blocks a side, not one continuous piece, after the maintainer's sketch.
- The kitchen marble is near-black, not brown, and on the counter's top and splashback only, not down the end of the L.
- The larder and the cupboards over the ovens and fridge get framed glass doors like the wall units.

## The big kitchen's third wall of cabinets (maintainer, 2026-12-24)

Worked out in a throwaway three.js model, whose saved design this follows.

- The hood and window corner is one wall unit with a single angled glass door, and a narrow unit carries on from it to the window's edge, hinged at the window beside a 45 mm post, so the two doors never meet. No cabinets over the window.
- The render trims the window clear of column A2, so it starts 0.34 m later than the plan's opening. The units run to the trimmed edge.
- A cupboard stands on the worktop in the window and larder corner: a taupe lift-up front below, glass above. All top cupboards part at 2.51 m.
- Off by default: `upperCorner`, `fronts` and the `worktop-cupboard` fixture (fixtureEdits), and the room key `upperSplit`.

## Layouts

`joinery.py` lays out glass wall units and wardrobes, and `spiral.py` the stair, as plain arithmetic, so that `test_round4.py` can prove without Blender that no two boxes overlap and that the climb ends at the landing. Wardrobes keep `fitout.blocked_along` and `door_runs`, so a corner stretch stays a fixed panel and every door can open.

## Stair

6 ft across, 1.5 turns, 20 risers of 6.9 in, about 7 ft between turns. It tops out on a landing along the front wall that meets the existing parapet gap, so the roof outline does not change. It leaves about 2.8 ft clear before the sliding door.

## Risks

- Glass in front of lit shelves is noisy: the light lines are emissive strips, and previews are checked for noise at full size.
- Exterior stills and the homepage video are not rendered again. The new door stands in the dark glass strip they already show, so they differ only in its frame and handle.
