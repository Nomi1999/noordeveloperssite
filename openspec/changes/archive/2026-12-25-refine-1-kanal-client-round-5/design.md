## Decisions (maintainer, 2026-12-25)

1. The lit edge line goes along with the long strips: spotlights only.
2. "The master bedroom on both floors" means Bedroom 2 and the master bedroom above it. Both rear windows grow.
3. White marble with soft grey veins, the same in the kitchen, the raw kitchen and the kitchenette.
4. Renders on Modal. **A three.js look first, then previews:** no full-quality render before the maintainer approves the previews.

## Choices made in the plan

- The light onto the worktops stays, from a source that is neither seen nor reflected.
- The bath suites' wardrobes, mirrors and vanities keep their lights; only the kitchen cabinets were named.
- The hall's crystal chandelier stays. No hood is added in the kitchenette.

## Chandelier

The two flights stand 3 in apart, so there is no open well. It hangs over the lower flight, beside the upper flight's glass railing, with its lowest ring at least 7 ft above the step below it.

`ring_chandelier.py` lays it out as plain arithmetic, so `test_round5.py` can prove without Blender that the rings are clear of each other and of the walls, the railing and the steps.

## Light

The strips gave most of the light. Every spotlight now has a lamp of its own (before, about four in each room did), and rooms that had only strips get a grid of spots.

## Reflections

`reflections` softens the interior's own materials as they are made: roughness is raised toward a floor, and specular and coat are scaled down. Panes get a weaker reflection. Mirrors, metals, sinks, appliances and crystal are left alone.

## Risks

- Rooms may be darker without the strips: previews are checked for brightness first.
- Exterior stills and the homepage video are not rendered again. They show the narrower door and dark glass strip.
