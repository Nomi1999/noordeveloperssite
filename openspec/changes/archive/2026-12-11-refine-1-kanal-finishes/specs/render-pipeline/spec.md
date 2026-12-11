## ADDED Requirements

### Requirement: Finishes laid from tile photos
An interior configuration SHALL be able to name a floor, a wall slab or the stair tread as `kind: "image"`, with a texture file under `render/textures/`. The image is laid one per slab of the given size, each slab mirrored at random, with a hairline joint; a stair tread finish may instead be continuous with no joints. A missing texture file SHALL stop the render with a clear error. Textures SHALL carry no text, logos or labels. No configuration SHALL use one unless it names it.

#### Scenario: 1 Kanal floors
- **WHEN** the 1 Kanal stair lobby is rendered
- **THEN** its floor shows the pale veined marble of the developer's photo in large slabs with fine joints, and neighbouring slabs differ

#### Scenario: Other houses unchanged
- **WHEN** the 5 Marla and 10 Marla drawing rooms are rendered again
- **THEN** their images match the earlier renders within one level per pixel

### Requirement: Tile behind the WC
A room configured with `wallTileBehindWc` SHALL finish the wall a WC backs onto in that wall finish and its other tiled walls in `wallTileKey`. No room SHALL get it unless it sets the key.

#### Scenario: 1 Kanal powder room
- **WHEN** the powder room is seen from its door
- **THEN** the wall behind the wall-hung WC is the beige slab and the other walls are the grey stone

### Requirement: Glass doors with side panels
A design-wide `glazedDoors` entry SHALL turn a named inside door into a door section of the given width with glass leaves, and add glass side panels (or a solid post) of the given widths or reaching to the next wall, all in a fluted timber frame. The wall SHALL come out under the door head across the run, in the structure as well as the finish, and stay above it. The design's plan SHALL NOT change. No design SHALL get one unless it names it.

#### Scenario: 1 Kanal drawing room door
- **WHEN** the stair lobby is seen facing the drawing room
- **THEN** the open glass doors stand in a fluted timber frame with a 5′-3″ glass panel on one side and a 2′-6″ panel on the other, plaster above, and the drawing room seen through the glass

### Requirement: Modelled WC
An interior configuration SHALL be able to name a WC model (`toilet`) under `render/models/`, at real scale. Every WC in the house is then that model, hung on the finished face of the wall it backs onto, with a flush plate above and no cistern box. A missing model file SHALL stop the render with a clear error. No design SHALL get one unless it names it.

#### Scenario: 1 Kanal bathrooms
- **WHEN** any 1 Kanal bathroom is rendered
- **THEN** the modelled pan hangs on the tiled wall clear of the floor, with no gap behind it and a flush plate above
