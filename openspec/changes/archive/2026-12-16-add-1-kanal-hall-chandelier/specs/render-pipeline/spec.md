## ADDED Requirements

### Requirement: Modelled chandelier
An interior configuration SHALL be able to hang a modelled chandelier in a double-height void in place of the linear pendant. The pendant names a `model` under `render/models/` and a `diameter`. The chandelier SHALL be scaled to that diameter, with its lowest point at the pendant's height above the floor below. It SHALL hang on a slim rod from a canopy on the void's ceiling, and be lit from inside. Its frame SHALL be in the house's metal and its drops in clear crystal that does not darken the room behind it. The render SHALL stop with a clear error if its top comes within 0.3 m of the ceiling. No design SHALL get one unless it names it.

#### Scenario: 1 Kanal hall
- **WHEN** the 1 Kanal stair lobby is seen from the hall floor and from the gallery
- **THEN** a crystal drum chandelier about 85 cm across hangs at the middle of the void, its lowest crystals 3.2 m above the floor, its frame in the balustrade's dark bronze, and its underside showing no blown white area

#### Scenario: Other houses unchanged
- **WHEN** the 5 Marla, 10 Marla or 2 Kanal is rendered
- **THEN** no chandelier is built and its light is absent
