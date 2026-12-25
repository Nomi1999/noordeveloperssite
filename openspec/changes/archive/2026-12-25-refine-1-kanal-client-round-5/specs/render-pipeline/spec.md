## ADDED Requirements

### Requirement: Spotlight ceilings
A design with `ceilingStrips: false` SHALL build no light slots, lit ceiling edges or feature-wall slots in any room or void, and every downlight in it SHALL light the room. With `spotTrim` set, each downlight SHALL have a slim trim ring. A room with `cabinetLights: false` SHALL have no light lines inside its glass cabinets, and its worktop lights SHALL be neither seen nor reflected. With `openSeams: false`, a ceiling SHALL run on without a dark line where two rooms meet with no wall, and no skirting SHALL cross a wall over a stairwell. With `lights.fill` set, unseen soft panels SHALL even out the light of the spotlights. With none of these set, every room SHALL build as before.

#### Scenario: No strips
- **WHEN** a 1 Kanal room is rendered
- **THEN** its ceiling has round spotlights only

#### Scenario: Other houses unchanged
- **WHEN** the 5 Marla, 10 Marla and 2 Kanal views are rendered again
- **THEN** their images match the earlier renders within one level per pixel

### Requirement: Ring chandelier over a stair
A design MAY name a `stairPendant`: a number of lit rings, tapering downward on fine wires from a round ceiling plate, at a point in plan. The build SHALL fail if its lowest ring is less than 2.1 m above a step below it.

#### Scenario: 1 Kanal stair
- **WHEN** the 1 Kanal's staircase is rendered
- **THEN** nine rings hang over the lower flight, clear of the railing and the walls

### Requirement: Softer reflections
A design MAY set `reflections` to soften its interior's polished finishes and glass. Mirrors, metals, sinks, appliances and crystal SHALL be left as they are. Without it every material SHALL be made as before.

#### Scenario: Stair treads
- **WHEN** the 1 Kanal's marble treads are rendered under the spotlights
- **THEN** they show a soft sheen and no sharp image of a light
