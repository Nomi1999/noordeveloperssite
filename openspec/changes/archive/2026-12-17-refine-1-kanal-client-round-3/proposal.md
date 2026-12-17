## Why

On 2026-12-17 the maintainer compared the 1 Kanal walkthrough with the house as built and asked for five changes: the raw kitchen window as in the site photo, wall units and a hood in the raw kitchen, joinery that reads as real cabinets in a wood that suits the house, the bedroom's floor in the master dressing area, and a main door that looks the same from inside as from outside. After the first previews the maintainer withdrew the dressing-area floor (the master bath stays in onyx throughout) and asked for: wardrobe doors that can all open where two wardrobes meet at a corner, a plain end on the kitchen's L-shaped counter, hoods of a real design, and realistic sinks. Later the same day they asked for the hall chandelier to be replaced by a crystal rain chandelier from a photo, and for four vanities after the client's reference images (the powder room, Bath 2, Bath 3 and Bath 4), in each bathroom's existing finishes.

## What Changes

- **Plan:** the raw kitchen's small high vent becomes a window beside its outside door: sill at worktop height (3 ft), head level with the door (8 ft), 2'-3" wide (`raw-window`).
- **Raw kitchen:** wall units over the counter, a chimney hood over the hob, and no wall unit over the sink.
- **Joinery:** every door and drawer front in the house becomes Shaker (a frame round a recessed panel) with slim dark-bronze bar handles. Wardrobes get loft doors above 2.15 m. Wall units, tall units, wardrobes and vanities are in smoked oak. Base units stay dark.
- **Wardrobe corners:** where one wardrobe's end stands against another's face, that stretch gets a fixed panel and a filler, and the doors hang only where they can open.
- **Kitchen counter end:** the end of the L-shaped counter is a plain panel, with no drawers.
- **Hoods:** a brushed-steel chimney hood with a front band, sloping canopy, telescopic flue, push buttons, filters and lamps, in place of the flat box.
- **Hall chandelier:** a crystal rain chandelier built from the maintainer's photo. A mirror-polished steel canopy on the void's ceiling has five downlights. About 150 fine wires carry faceted beads and end in crystal balls whose lowest points form a twisted wave, about 3 m above the hall floor. It runs across the hall, so most views see the wave side-on.
- **Vanities:** the powder room gets a timber slab wall to wall with a bowl basin and a wall spout, and the bowl sits 3 ft from the door wall as in the client's plan. Bath 2 gets a floating vanity with a lit open niche for towels, one bowl basin and a round backlit mirror (the client confirmed one basin). Bath 4 follows the maintainer's own drawing: a floating unit framed in stone with a slim stone divider, a timber panel over an open hollow beside two drawers, a bowl basin on top and an egg-shaped backlit mirror; it grows to 1.2 m along the shower wall. Bath 3 gets a vanity with rounded ends, a fluted stone band, one basin carved into the stone top, a tall backlit mirror with rounded corners and two slim wall lights. Bath 1 gets a floating vanity faced in vertical timber slats with a slim rectangular basin and a pill-shaped backlit mirror, and the master bath a thick floating stone block with a carved trough basin over a recessed drawer, under a tall arched backlit mirror.
- **Sinks:** brushed-steel undermount bowls under an opening cut in the stone (two bowls for the main kitchen's long sink), each with a drain, and a gooseneck mixer with a side lever.
- **Main door:** its room side gets the facade's dark backing, four walnut stiles and two long black pulls.
- Builder keys, all off by default: style `fronts` (`shaker`), room keys `clearOverSinks`, `hoodStyle`, `sinkStyle` and `vanityDesign`, the pendant's `style: "wave"` and `along`, a fixture's `plain`, and the design-wide `doorFaces`.
- Every tour view is rendered again, at `mid` with depth images, on vast.ai.

## Impact

- `src/designs/1-kanal.ts`, `render/data/1-kanal.json`
- `render/noor_render/interior.py`, `fitout.py`, `style.py`; `render/tests/test_round3.py`, `test_fitout.py`
- `render/shots/1-kanal-interior.json`, `src/designs/walkthroughs/1-kanal.json`, `public/walkthroughs/1-kanal/`
- No other house: every new key is off unless the 1 Kanal config sets it.
