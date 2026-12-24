## MODIFIED Requirements

### Requirement: Interior from design data
The pipeline SHALL be able to build the inside of a design's rooms from the same exported data and committed configuration as the exterior: finished walls (in paint or wallpaper, chosen per room), floor, ceiling with lighting, skirting, window and door trim, door leaves, and fixed fittings for kitchens and baths. Finishes SHALL be chosen per room in committed configuration, SHALL use only materials already allowed by the materials requirement, and SHALL NOT include furniture. Rooms and levels with no interior configuration SHALL be built as before, so existing exterior renders are unchanged. Where the design has a double-height space or a stairwell, the room below SHALL take its ceiling from the next slab that covers it, and every open edge on the floor above SHALL have a balustrade. Every interior stair in the design, whatever its shape, SHALL be built as a finished stair with treads, risers, a soffit and a balustrade, with no raw construction mass left in view. An outdoor stair seen from a viewpoint SHALL be finished in exterior materials with a rail or side wall. A bathtub in the design's export SHALL be built as a fixed fitting: a low apron clad in the room's own wall finish, an inset white basin, a ledge on the wall side and metal taps, no higher than about 0.55 m, and it SHALL appear in every view that sees it. A design with no bathtub SHALL be unchanged. A freestanding stone chimney named in the configuration of a double-height room SHALL be built from the room's floor to that void's ceiling, fluted in stone on its faces, and SHALL appear in every view that sees it. A design whose configuration names no chimney SHALL be unchanged.

#### Scenario: Interior follows the design
- **WHEN** a room's size or an opening's position changes in the design data and the interior is rendered again
- **THEN** the walls, floor, ceiling, trim and door follow the change with no manual scene editing

#### Scenario: Exterior renders unaffected
- **WHEN** an exterior shot is rendered after the interior builder exists
- **THEN** the image is the same as before it was added

#### Scenario: Structure left showing
- **WHEN** a beam, column or party-wall face stands inside a built room
- **THEN** it is finished like the walls around it, with no raw structural material visible

#### Scenario: Double-height space
- **WHEN** a panorama is rendered in a room under a void in the slab above
- **THEN** the room's walls continue up to the higher ceiling, the slab edge is finished, and a balustrade runs along the void's edge on the upper floor

#### Scenario: Indoor and outdoor stairs
- **WHEN** the 1 Kanal's dog-leg main stair and its spiral terrace stair to the roof are seen in panoramas
- **THEN** the main stair is a finished interior stair with a balustrade, the terrace stair is a finished steel spiral with timber treads and a handrail, and neither shows the exported plain stair

#### Scenario: Paint or wallpaper per room
- **WHEN** the 10 Marla drawing room is configured with a wallpaper and its foyer with a paint colour
- **THEN** the drawing room's wall faces show the wallpaper pattern and the foyer's walls show the paint colour, each filling its room up to the ceiling with the door, window and trim openings cut out cleanly

#### Scenario: Wallpaper pattern is scaled and aligned
- **WHEN** a wallpaper covers a wall
- **THEN** its pattern repeat is the same size on every wall of the room, runs upright, starts square at the room corner, and shows no stretching at openings or corners

#### Scenario: Built-in bathtub
- **WHEN** a panorama is rendered in a 2 Kanal bath that has a bathtub
- **THEN** the tub is present against its wall as a stone-clad built-in with an inset white basin and metal taps, standing no higher than about 0.55 m, with no gap where the exported fixture is

#### Scenario: No bathtub elsewhere
- **WHEN** a panorama is rendered in any 5 Marla, 1 Kanal or 10 Marla room
- **THEN** no bathtub fitting is added, because those designs have none

#### Scenario: Freestanding chimney in a double-height room
- **WHEN** a panorama is rendered in the 2 Kanal lounge
- **THEN** the fluted stone chimney stands on the floor against the glass wall and rises the full height to the roof slab, with stone flutes on its faces, and no other design has one

### Requirement: Shaker fronts
A design whose style sets `fronts` to `shaker` SHALL build every cabinet, wall unit, tall unit and wardrobe door, and every counter drawer, as a frame round a recessed panel, with a slim bar handle on standoffs in the palette's metal finish: vertical at the edge away from the hinge on a door, horizontal on a drawer's top rail. Wardrobes taller than 2.6 m SHALL have loft doors above doors 2.15 m high. Wall units taller than 1.2 m SHALL be in two tiers. Vanity drawers SHALL stay flat, with a short bar each. With `fronts` at its default, every front SHALL build as before. A room MAY set `fronts` itself, over the design's style, and a room's `wardrobeDesign` SHALL take the place of Shaker wardrobes in it.

#### Scenario: A wardrobe reads as joinery
- **WHEN** a wardrobe is rendered in a Shaker room with no `wardrobeDesign`
- **THEN** each door shows a frame round a recessed panel and a bar handle, with a loft door over it

#### Scenario: Other houses unchanged
- **WHEN** the 5 Marla, 10 Marla and 2 Kanal views are rendered again
- **THEN** their images match the earlier renders within one level per pixel

## ADDED Requirements

### Requirement: Glass-fronted cabinets and lacquered wardrobes
A room configured with `upperStyle: "glass"` SHALL build its wall units as lined boxes with glass doors in slim metal frames, glass shelves and light lines, stopping at the same windows, hoods and sinks as other wall units. A room configured with `wardrobeDesign` SHALL build its wardrobes with bronze glass doors along their whole width over a lit inside, lacquered loft doors and a lit plinth, with only a slim metal post where two cupboards meet at a corner. A room with `tallStyle: "glass"` SHALL glaze the cupboards of its tall units in the same way as its wall units. A room's `joinery` SHALL name its own base, wall unit and counter finishes. With none of these keys set, every room SHALL build as before.

#### Scenario: Kitchen wall units
- **WHEN** the 1 Kanal kitchen is rendered
- **THEN** its wall units show empty lit shelves through glass doors in dark metal frames

#### Scenario: Other houses unchanged
- **WHEN** the 5 Marla, 10 Marla and 2 Kanal views are rendered again
- **THEN** their images match the earlier renders within one level per pixel

### Requirement: Spiral stair with a landing
A spiral stair in the plan data MAY set its total turn (`sweep`) and a landing at its top. Without them its plan and export SHALL be unchanged. An outdoor spiral configured with `steel` SHALL be built in panoramas with a round pole, timber wedge treads with a light line under each, a curved steel band, upright bars and a handrail that runs on along the landing.

#### Scenario: 1 Kanal roof stair
- **WHEN** the 1 Kanal's stair terrace is rendered
- **THEN** the spiral climbs one and a half turns and its landing meets the gap in the roof parapet

### Requirement: Glazed outside door
An outside door whose material is a glass SHALL be built as a frame round a pane, not as a timber leaf. One named in `terraceSliders` SHALL have a framed leaf with long pulls on both faces and a sill.

#### Scenario: Dressing room 3's door
- **WHEN** the 1 Kanal's dressing room 3 is rendered
- **THEN** the terrace over the porch is seen through a dark-framed glass door
