## Context

- The raw kitchen (`ground/raw`, x 3.75–17.6, y 54.35–60.9 ft) had a 1.7 ft vent high in its outside wall beside the door. The site photo shows a full window there, from worktop height to the door head.
- `back-kitchen` had `"uppers": []` and no hood. Its counter runs along the rear wall with the sink at the window end (x 4.5–6.5) and the hob at x 8.5–11.5.
- With `cabinetry: handleless`, every front was a flat slab with hairline gaps, and wall units, tall units, wardrobes and vanities were in light oak (`"oak"`).
- `first/master-bath` ("Dress and bath") is one room laid in `onyx-dark` throughout. On the ground floor, `dress2` takes the bedroom's walnut where it meets `bath2` at y 73.1 ft.
- The main door's outside is the facade (`1-kanal.ts`: `entrance-dark`, four `entrance-stile`s and two `entrance-handle`s). Inside, the hall saw the facade leaf's plain `wood-panel` and one brass pull.

## Decisions (maintainer, 2026-12-17)

1. Cabinet wood: **smoked oak**, the wood of the fluted TV walls and the kitchen's fluted slider.
2. Door style: **Shaker with slim dark-bronze bar handles**; wardrobes with **loft doors** and a plinth.
3. Base units: **stay dark**, with the same fronts and handles (a two-tone kitchen).
4. Raw window: **as read from the photo**: beside the door, sill at worktop height, head level with the door, about 2'-3" wide.
5. Renders: **vast.ai** for every render in this round.
6. After the first previews: **no** dressing-area floor (the master bath stays onyx throughout); wardrobe doors that can all open at corners; a **plain** end on the kitchen's L; hoods of a real design; realistic sinks.
7. Later on 2026-12-17: the hall's drum chandelier is replaced by a crystal rain chandelier from the maintainer's photo. A render of the chandelier on its own came first, then the hall. The four vanities follow the client's reference images, in each bathroom's existing finishes, with the reference colours ignored. Bath 2 and Bath 3 have one basin each, as the client confirmed after the first previews; Bath 4 follows the maintainer's drawing. The previews ran on vast.ai, then Modal, then Colab, as the maintainer asked each time.

## Design

### Raw kitchen window (plan)
`vent("raw-vent", "left", 29.35, 1.7)` becomes `win("raw-window", "left", 28.9, 2.25, { sill: 3, height: 5 })`, re-exported. The window sits beside the counter's end, and its stool meets the worktop.

### Wall units and hood
The config sets `uppers: ["raw-counter"]`, `hood: true` and `clearOverSinks: true`. `_sinks()` finds the sinks set into a counter, as `_hobs()` finds hobs, and their spans join the clearances in both counter builders. The piece left in the corner before the sink is under 0.3 m, so no unit is hung there, and that also keeps the units clear of the new window.

### Shaker fronts
`fitout.front_boxes()` lays out a front as four full-depth frame members round a panel recessed 8 mm. They tile the front exactly, so no two boxes overlap. A front too small for a 3 cm frame stays a slab. A bar handle stands on two standoffs: vertical on the stile at the edge away from the hinge, or horizontal on a drawer's top rail. `Interior._front()` maps the layers to depths and the bar to a new `handle` part in the palette's dark bronze. With `fronts` at its default (`slab`), every builder path keeps its old boxes. Applied to:
- counter bases: doors and drawers, still dark;
- wall units: two tiers when taller than 1.2 m, a bar at the foot of each;
- tall units: the larder, oven drawer and cupboards;
- wardrobes: doors to 2.15 m with loft doors over them;
- floating vanity drawers: slab fronts, too shallow for a frame, each with a short bar.

### Wardrobe corners
Two wardrobes meet at a corner in Bath 2's and Bath 3's dressing rooms and in the master bath: the one on the long wall has the other's end against its face. `fitout.blocked_along()` finds that stretch, from any wardrobe, tall unit or counter standing within 15 cm of the face. It gets a fixed panel and a 5 cm filler. `fitout.door_runs()` hangs the rest in pairs whose handles meet, and an odd door at the corner, hinged there. Only with `fronts: shaker`.

### Plain counter end
`fixtureEdits` gives `ground/k-return` (the end of the kitchen's L) `plain: true`: a single flush panel in the base finish instead of fronts.

### Hood
`hoodStyle: "pyramid"` builds a brushed-steel chimney hood. It has a 6 cm front band 0.66 m over the burners and a canopy sloping from the band to a flue 28 cm wide. The flue is in two telescopic sections up to the ceiling. There are four push buttons on the band, two dark baffle filters and two lamps underneath. The sloping canopy is one eight-cornered solid, built with the same box meshing.

### Wave chandelier
`pendant.style: "wave"` replaces the drum. `wave_chandelier.layout()` is plain Python. Wires stand 5 cm apart in five staggered rows under a 1.5 by 0.45 m canopy. Each wire's foot follows `drop - amp * (1 + sin(phase))`, its phase shifting across the width so the crystals twist. Each foot carries a 40 mm ball and one or two smaller balls above it. Above those, flattened faceted beads are threaded every 3.5 to 6.5 cm, in a band whose top also follows the wave. The balls are twice-divided icosahedra and the beads once-divided ones, flat-shaded so they read as cut crystal in the `crystal` material. Five spot lights at 60 degrees in the canopy share the `chandelier` light's 120 W. `along: "x"` turns it across the hall. `run.py --isolate chandelier- --pendant drop=1.0` renders it alone, under a plain ceiling and before a plain wall, at the photo's proportions. `--aim` points a still at a chosen point.

### Vanities
`vanityDesign: {style}` replaces a room's basin or vanity fixture with one of six designs. `slab`, `double`, `framed`, `slatted` and `monolith` are boxes and prisms plus turned (lathe) bowl basins and backlit mirrors cut to shape (`fitout.rounded_rect`, `circle`, `egg`). `curved` draws its plan with `fitout.front_rounded` and wraps flutes round its front with `fitout.along_outline`. Its top is a prism with the two basin openings as holes, over a floor and walls in the same stone. The vanity takes the palette's vanity timber, the stone takes the counter, the basins take the ceramic, the taps and wall lights take the room's metal, and every glow takes the cove light. `fixtureEdits` stretches the powder room's basin fixture wall to wall, and lengthens Bath 1's, Bath 4's and the master bath's to 1.2 m; the master bath's stops 0.2 ft short of its window. On 2026-12-17 the maintainer asked for the bathrooms they had not given a reference for to look as modern: Bath 1 gets `slatted` and the master bath `monolith`. The washroom is not in the tour, so it keeps its basin.

### Sinks
`sinkStyle: "undermount"` cuts the sink's opening out of the stone top (`fitout.top_pieces`) and drops the carcass under it (`fitout.split_runs`). Under the opening hangs a brushed-steel bowl 20 cm deep with a drain. A sink over a metre long gets a large and a small bowl, split by a web below the stone. The mixer has a round base, a side lever, and a gooseneck tube (a bevelled curve turned into a mesh) that ends over the bowl's middle.

### Door faces
`doorFaces["ground/main-door"]` builds, over the facade leaf's room face, a backing in `metal-dark`, the stiles at the facade's x positions 2 cm proud in `wood-slat`, and the two pulls at the facade's x positions, 2–7.5 ft up, all in the facade's own library materials. The door's brass inside pull is skipped.

## Risks

- Smoked oak and the dark bases make the kitchens darker: check noise at `mid`.
- Shaker frames add many small boxes, so builds take longer. The bevels are clamped small.
- Builder paths are shared with the 2 Kanal (counters), so run the regression gate on 5 Marla `drawing`, 10 Marla `drawing` and 2 Kanal `kitchen`.
