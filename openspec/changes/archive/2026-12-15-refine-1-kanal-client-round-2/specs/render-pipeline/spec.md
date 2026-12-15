## ADDED Requirements

### Requirement: Glass stair railing
An interior configuration SHALL be able to give a dog-leg stair a frameless glass railing (`stairRails: "glass"`) in the balustrade's own shoe, glass and cap. The railing SHALL follow both flights, turn over the landing at one height, and end on the line of the balustrade at the floor above. No design SHALL get one unless it names it.

#### Scenario: 1 Kanal main stair
- **WHEN** the stair is seen from its foot, its landing and its head
- **THEN** the glass is continuous with no gap at either turn, and stands clear of every tread

### Requirement: Modelled kitchen appliances
An interior configuration SHALL be able to name a modelled gas hob for a hob fixture (`hobs`), and an oven with a microwave over it or a four-door fridge in a bank of tall units. They SHALL be generic, with no maker's name, text or digits. No design SHALL get one unless it names it.

#### Scenario: 1 Kanal kitchens
- **WHEN** the kitchen, raw kitchen and kitchenette are rendered
- **THEN** each hob shows burners, pan supports and knobs, and the kitchen's oven, microwave and fridge are told apart at a glance

#### Scenario: Other kitchens unchanged
- **WHEN** the 2 Kanal kitchen is rendered again
- **THEN** its image matches the earlier render within one level per pixel

### Requirement: Tiling walls inside a room
A room SHALL be able to name walls that stand inside its outline (`tileInnerWalls`) to be finished in the room's wall slab, to lay a second slab over one whole side (`wallTileZones` with a `wall`), and to set its tiles out past a clad wall's skin (`clearCladding`). No room SHALL get any of these unless it sets the key.

#### Scenario: 1 Kanal Bath 3
- **WHEN** Bath 3 is seen from its door
- **THEN** the whole facing wall shows the rust and copper slab and no charcoal cladding shows through

### Requirement: Entrance steps in an interior finish
An interior configuration SHALL be able to finish a facade part in the main stair's stone for the walkthrough only (`facadeFinish`). The exterior stills SHALL NOT change, and no design SHALL get it unless it names it.

#### Scenario: 1 Kanal entrance
- **WHEN** the walkthrough's drive and porch spots are rendered
- **THEN** the entrance platform and steps are in the stair's dark brown marble

## MODIFIED Requirements

### Requirement: Glass doors with side panels
A design-wide `glazedDoors` entry SHALL turn a named inside door into a door section of the given width with glass leaves, and add glass side panels (or a solid post) of the given widths or reaching to the next wall, all in a fluted timber frame. The wall SHALL come out under the door head across the run, in the structure as well as the finish, and stay above it. An entry marked as sliding SHALL instead part in two leaves that run behind fixed panels on both sides, and SHALL stop the build if a panel is missing. The design's plan SHALL NOT change. No design SHALL get one unless it names it.

#### Scenario: 1 Kanal drawing room door
- **WHEN** the stair lobby is seen facing the drawing room
- **THEN** the open glass doors stand in a fluted timber frame with a 5′-3″ glass panel on one side and a 2′-6″ panel on the other, plaster above, and the drawing room seen through the glass

#### Scenario: 1 Kanal dining door
- **WHEN** the stair lobby is seen facing the dining room
- **THEN** a 4′-6″ way through stands open between two 2′-6″ fixed glass panels, with one sliding leaf parked behind each
