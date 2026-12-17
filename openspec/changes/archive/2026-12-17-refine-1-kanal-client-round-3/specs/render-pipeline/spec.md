## MODIFIED Requirements

### Requirement: Kitchen wall units clear of openings, with an optional hood
Wall units over a kitchen counter SHALL stop either side of any window or door in the wall behind them, whatever the cabinetry style. A room configured with `hood` SHALL also leave a gap in the wall units over each hob set into the counter and fill it with a chimney hood in the design's metal finish. No configuration SHALL get a hood unless it sets the key. A room configured with `clearOverSinks` SHALL likewise leave no wall unit over each sink set into the counter; no other room SHALL change.

#### Scenario: Window behind the wall units
- **WHEN** the 2 Kanal kitchen's side counter, with the side window behind it, is rendered
- **THEN** the wall units run either side of the window and none covers it

#### Scenario: Hood over the hob
- **WHEN** the 2 Kanal kitchen's hob counter is rendered
- **THEN** wall units run either side of a dark-metal chimney hood over the hob, its flue rising to the ceiling

#### Scenario: Other houses unchanged
- **WHEN** the 5 Marla, 1 Kanal and 10 Marla kitchens are rendered again
- **THEN** their images match the earlier renders within one level per pixel

#### Scenario: Nothing over the sink
- **WHEN** the 1 Kanal raw kitchen's counter is rendered
- **THEN** no wall unit hangs over the sink or in the corner beyond it

## ADDED Requirements

### Requirement: Shaker fronts
A design whose style sets `fronts` to `shaker` SHALL build every cabinet, wall unit, tall unit and wardrobe door, and every counter drawer, as a frame round a recessed panel, with a slim bar handle on standoffs in the palette's metal finish: vertical at the edge away from the hinge on a door, horizontal on a drawer's top rail. Wardrobes taller than 2.6 m SHALL have loft doors above doors 2.15 m high. Wall units taller than 1.2 m SHALL be in two tiers. Vanity drawers SHALL stay flat, with a short bar each. With `fronts` at its default, every front SHALL build as before.

#### Scenario: A wardrobe reads as joinery
- **WHEN** a 1 Kanal wardrobe is rendered
- **THEN** each door shows a frame round a recessed panel and a bar handle, with a loft door over it

#### Scenario: Other houses unchanged
- **WHEN** the 5 Marla, 10 Marla and 2 Kanal views are rendered again
- **THEN** their images match the earlier renders within one level per pixel

### Requirement: Wave chandelier and designed vanities
A pendant configured with `style: "wave"` SHALL be a crystal rain chandelier: a canopy on the void's ceiling with downlights, and wires carrying beads and balls whose feet form a wave at the configured height. A room configured with `vanityDesign` SHALL build that design (`slab`, `double`, `framed`, `curved`, `slatted` or `monolith`) in place of its basin or vanity, in the room's own finishes. No other house SHALL change.

#### Scenario: Hall chandelier
- **WHEN** a 1 Kanal hall view is rendered
- **THEN** a crystal wave hangs about 3 m above the hall floor on fine wires from a steel canopy on the void's ceiling

#### Scenario: Bath 2 vanity
- **WHEN** the 1 Kanal Bath 2 view is rendered
- **THEN** a floating vanity with one bowl basin stands under a round backlit mirror, with an open lit niche below

### Requirement: Wardrobe doors that open
With Shaker fronts, a wardrobe SHALL have no door where another wardrobe, tall unit or counter stands against its face. That stretch SHALL be a fixed panel with a filler beside it, and its other doors SHALL hang in pairs whose handles meet.

#### Scenario: Two wardrobes at a corner
- **WHEN** the 1 Kanal master bath's wardrobes are rendered
- **THEN** the wardrobe on the long wall has a fixed panel where the other's end meets it, and every door it shows can swing open

### Requirement: Chimney hood and undermount sinks
A room configured with `hoodStyle: "pyramid"` SHALL get a steel chimney hood with a front band, a sloping canopy and a flue to the ceiling instead of the flat hood. A room configured with `sinkStyle: "undermount"` SHALL have each sink's opening cut out of the counter top, with a steel bowl under it and a gooseneck mixer behind it. A fixture with `plain` SHALL be a flush panel without doors or drawers. No other room SHALL change.

#### Scenario: Raw kitchen
- **WHEN** the 1 Kanal raw kitchen is rendered
- **THEN** a steel chimney hood with a sloping canopy hangs over the hob, and the sink is a steel bowl under the stone with a gooseneck tap

### Requirement: Outside door's room face
A door named in the design-wide `doorFaces` SHALL show, on its room side, a backing, timber stiles and bar pulls at the plan positions given, in the facade's own library materials, instead of the plain facade leaf and the default brass pull.

#### Scenario: 1 Kanal main door
- **WHEN** the 1 Kanal entrance hall is rendered
- **THEN** the main door shows a dark backing, four walnut stiles and two long black pulls, as the porch view shows its outside
