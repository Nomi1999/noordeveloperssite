## Purpose

Turns exported design data into photoreal architectural renders through a scripted, reproducible Blender pipeline, including day-to-dusk lighting and a construction-progress control for the scroll-build hero.

## Requirements

### Requirement: Scene generated from design data
The render scene SHALL be built entirely by scripts from a design's exported JSON and committed configuration. No hand-edited Blender file SHALL be a source of truth. Running the pipeline again with the same inputs SHALL produce the same scene.

#### Scenario: Design changes
- **WHEN** a design is changed, re-exported and re-rendered
- **THEN** the render reflects the change with no manual scene editing

#### Scenario: Unsupported export version
- **WHEN** the pipeline is given a design export with an unsupported schema version
- **THEN** it stops before building anything and names the expected and found versions

### Requirement: Headless command-line operation
The pipeline SHALL run without the Blender interface from a single command that takes the design, shot, engine, quality preset and an optional frame range. The command SHALL be runnable through npm scripts.

#### Scenario: Preview render of one shot
- **WHEN** the maintainer runs the command for the 1 Kanal design, shot `front-day`, EEVEE, preview quality
- **THEN** a single image is written to the render output folder without opening Blender's window

### Requirement: Materials from tags with licensed assets
Every material tag in the design vocabulary SHALL map to a physically based material. Every external texture, sky map or model SHALL be CC0-licensed and listed in a lockfile with its source URL, license and checksum. A fetch command SHALL download all locked assets.

#### Scenario: Missing asset
- **WHEN** a render runs and a locked asset has not been downloaded
- **THEN** the pipeline stops with a message naming the asset and the fetch command

#### Scenario: License audit
- **WHEN** the lockfile is reviewed
- **THEN** every entry is marked CC0 with a source URL

### Requirement: Time of day
The scene SHALL expose one time-of-day control from 0 (clear daylight) to 1 (dusk). At dusk, the sky darkens to blue hour, the sun is low and warm, and interior spaces visible through glazing emit warm light in the brand accent's color family.

#### Scenario: Dusk render
- **WHEN** a shot is rendered with time of day at 1
- **THEN** every window of a finished building facing the camera shows warm interior light, and exterior surfaces read as blue-hour lit

### Requirement: Construction progress phases
The scene SHALL expose one construction-progress control from 0 to 6 that moves the building through these phases in order:

| Range | Phase |
|---|---|
| 0–1 | Design: plan linework draws itself onto the empty plot |
| 1–2 | Foundation: excavation, footings and plinth |
| 2–3 | Structure: columns rise and slabs form, level by level |
| 3–4 | Walls: brick infill and parapets build up |
| 4–5 | Finishing: plaster, cladding, glazing, railings, gate and landscaping |
| 5–6 | Complete |

At every value, nothing SHALL appear before the element that supports it, and textures SHALL NOT visibly stretch while elements build up.

#### Scenario: Mid-structure
- **WHEN** a shot is rendered with progress at 2.5
- **THEN** the foundation is complete, ground-floor columns and slab are present, upper-level columns are partly risen, and no walls or finishes are visible

#### Scenario: Support order
- **WHEN** progress is stepped through every 0.05 increment
- **THEN** no slab, wall or finish is visible without its supporting element beneath it

### Requirement: Engines and quality presets
The pipeline SHALL support EEVEE and Cycles with at least a preview and a final quality preset each. Final presets SHALL use a fixed sampling seed and denoising so consecutive frames do not flicker.

#### Scenario: Engine switch
- **WHEN** the same shot is rendered with EEVEE and with Cycles
- **THEN** both renders show the same framing, materials and lighting direction

### Requirement: Resumable rendering
Frame renders SHALL be written atomically (to a temporary name, then renamed), and a frame-range render SHALL skip frames whose final files already exist, so an interrupted overnight render can be resumed.

#### Scenario: Interrupted render
- **WHEN** a 192-frame render is stopped at frame 100 and the same command is run again
- **THEN** rendering continues from frame 100 and no incomplete frame file remains from the interruption

### Requirement: Review contact sheets
The pipeline SHALL produce a contact sheet image for any rendered set of stills or frames, labelled with shot, frame number, progress and time of day.

#### Scenario: Reviewing a sequence
- **WHEN** a frame range has been rendered
- **THEN** a single contact sheet shows evenly sampled frames with their labels

### Requirement: Fast source renders for enhancement
The pipeline SHALL provide one command that renders every still of a named design at 2048px wide with the fast engine, as source images for AI enhancement, skipping any that already exist. It SHALL NOT need Cycles or a dedicated GPU.

#### Scenario: Rendering a design's sources
- **WHEN** the maintainer runs the command for the 5 Marla design
- **THEN** its four shots are written to the render output folder at 2048px wide without opening Blender's window

#### Scenario: Re-running after an interruption
- **WHEN** the command is run again after two of the four shots were written
- **THEN** only the two missing shots are rendered

### Requirement: Neighbouring context fits the plot
Generated neighbouring houses SHALL be sized from the design's plot, so that each stays inside its own plot on any plot from 5 Marla to 2 Kanal. On a side where the design stands on the plot line, the neighbouring house SHALL also stand on the plot line, with no gap. Neighbouring houses SHALL fill the frame of every shot of a design, on small plots as well as large ones, except where a street runs along that side. The neighbours of the 2 Kanal, 5 Marla and 10 Marla houses SHALL be unchanged.

#### Scenario: Neighbours on a shallow plot
- **WHEN** the 5 Marla scene is built
- **THEN** no neighbouring house extends past the rear of its plot

#### Scenario: Attached house
- **WHEN** a shot of the 5 Marla house is rendered
- **THEN** the neighbouring houses meet it on both sides with no visible gap

#### Scenario: Existing designs unaffected
- **WHEN** the 2 Kanal scene is built before and after this change
- **THEN** its neighbouring houses have the same positions and sizes

### Requirement: Plot outline in the scene
The plot ground, its landscaping and its boundary walls SHALL follow the design's plot outline, including slanted edges and cut corners, with no gaps at the corners.

#### Scenario: Cut corner
- **WHEN** the aerial shot of a design with a cut corner is rendered
- **THEN** the boundary wall follows the cut and the ground beyond it is street, not plot

### Requirement: Corner street
A design's render context MAY declare a street along its right side. The scene SHALL then build a road and footpaths along that side, joined to the front street, with no neighbouring house on that side or between the plot and the street.

#### Scenario: Side view
- **WHEN** the side-street shot of a corner design is rendered
- **THEN** the side facade and side boundary wall are seen across an open road, with no house in the way

#### Scenario: Other designs
- **WHEN** a design declares no side street
- **THEN** its scene has the front street only, as before

### Requirement: Dusk facade lighting
Facade elements MAY be declared as LED strips, wall lights or wall-wash downlights. LED strips SHALL glow, wall lights SHALL throw light both up and down the wall behind them, and wall-wash downlights SHALL leave scallops of light on the wall below. All SHALL be off by day and SHALL fade in together with the interior lights, and they SHALL NOT appear before the finishes in the construction phases.

#### Scenario: Dusk still
- **WHEN** the 1 Kanal is rendered at dusk
- **THEN** the LED lines glow on the pier and the feature wall, the wall lights make up-and-down cones of light, and the soffit downlights are lit

#### Scenario: Day still
- **WHEN** the 1 Kanal is rendered by day
- **THEN** none of these lights is lit, and the fittings read as dark metal or unlit strips

### Requirement: Boundary hiding per shot
A shot MAY name plot sides whose boundary wall is left out of that shot, leaving a low kerb in its place. A keyed sequence MAY do the same, and the named sides SHALL then be left out of every one of its frames. Other shots of the design SHALL still show the wall.

#### Scenario: Open facade view
- **WHEN** a shot names the front and right sides
- **THEN** the facade and planting are seen over a low kerb on those sides, and a shot naming no sides shows the full boundary wall

#### Scenario: Open sequence
- **WHEN** a sequence config names sides to hide
- **THEN** every frame leaves those sides out, and the design's still shots are unaffected

#### Scenario: Sequence naming no sides
- **WHEN** a sequence config names no sides to hide
- **THEN** its frames show the full boundary wall

### Requirement: Sequence context overrides
A keyed sequence MAY override scene context settings such as the front road's width, in the same form as a still shot. The override SHALL apply to every frame of that sequence and SHALL NOT change any other shot or sequence.

#### Scenario: Camera on a wider road
- **WHEN** a sequence ends on a still's camera and that still widens the front road
- **THEN** the sequence can name the same width, and its last frame shows the same road and the same neighbours as the still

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

### Requirement: Panorama render
The pipeline SHALL render a 360° equirectangular panorama from any named viewpoint in a design, at eye height above the finished floor, with no gaps or visible seams. Viewpoints SHALL be listed in a committed configuration file per design, with the room, position, starting direction and the viewpoints reachable from it. The panorama SHALL be written as a 2:1 image, with a fixed, documented relation between image direction and compass direction in the house, and SHALL be renderable with Cycles. The command SHALL accept the design, viewpoint and quality preset, and SHALL be runnable through npm scripts.

#### Scenario: One panorama
- **WHEN** the maintainer runs the panorama command for the 5 Marla drawing room viewpoint with Cycles
- **THEN** a 2:1 equirectangular image is written to the render output folder without opening Blender's window

#### Scenario: Seams
- **WHEN** a panorama is viewed in a 360° viewer
- **THEN** no seam, gap or change of exposure is visible anywhere in it

#### Scenario: Not mirrored
- **WHEN** a viewer turns right in a panorama
- **THEN** they see what a person standing at that point and turning right in the house would see, so a marker computed from the plan lands on the door it names

#### Scenario: Unknown viewpoint
- **WHEN** the command is given a viewpoint that is not in the design's viewpoint file
- **THEN** it stops and lists the available viewpoints

### Requirement: Resumable, time-limited panorama sets
Every panorama image SHALL be written atomically (to a temporary name, then renamed). A command for a whole design's panoramas SHALL render every viewpoint in turn, skip those whose final image already exists, and be able to run under a time limit without leaving an incomplete image in place.

#### Scenario: Interrupted overnight run
- **WHEN** a run of all viewpoints is stopped halfway through the fifth panorama and run again
- **THEN** the four finished panoramas are not rendered again and the fifth is rendered

#### Scenario: Time limit
- **WHEN** the run is stopped by its time limit
- **THEN** no incomplete panorama image is left where a finished one is expected

### Requirement: Review of panoramas
The pipeline SHALL produce, for a set of panoramas, an overview image showing each one with its room name, so the maintainer can approve finishes and lighting before the set goes on the site.

#### Scenario: Reviewing a set
- **WHEN** all 5 Marla panoramas have been rendered and the overview command is run
- **THEN** a single image shows every panorama labelled with its room

### Requirement: Interior style per design
Each design's interior configuration SHALL define its own finish style: the palette, wall, floor and ceiling treatments, trim and door style, metal finish, feature-wall kinds, bathroom and kitchen finishes, and light colour. One design's style SHALL NOT change another design's interior. Walls SHALL be finishable per room in paint (any colour) or a wallpaper pattern, with every room still taking the design's wall colour if none is set. Style elements that are new to the builder (such as wallpaper, per-room paint, tray ceilings with an indirect cove, brass inlays,  flush full-height doors, shadow-gap skirting, linear light slots, frameless glass balustrades, floating vanities, wall-hung WCs, handleless cabinetry and pendant lights) SHALL be off unless a design's configuration turns them on.

#### Scenario: Distinct looks
- **WHEN** the 1 Kanal drawing room and the 5 Marla drawing room are rendered
- **THEN** they show different finish styles, each from its own design's configuration

#### Scenario: Existing style unchanged
- **WHEN** a 5 Marla panorama is rendered with the CUDA backend after the new style elements exist
- **THEN** the image matches the one rendered before they existed to within one level per channel, differing no more than a repeat render of the earlier code does (Cycles on a GPU is not bit-identical from run to run)

#### Scenario: Third distinct look
- **WHEN** the 10 Marla drawing room is rendered next to the 1 Kanal and 5 Marla drawing rooms
- **THEN** it shows the dark, tonal look of its own configuration: ink and ivory walls, wallpaper in the drawing room, satin brass and smoked walnut

#### Scenario: One theme across rooms
- **WHEN** every 10 Marla room is rendered
- **THEN** each uses only the theme's materials (ink, ivory, brass and smoked walnut), and no wallpaper pattern or paint colour falls outside that palette

### Requirement: GPU backend for panoramas
When a panorama is rendered on a GPU, the pipeline SHALL use the fastest backend the machine offers, trying OptiX before CUDA and the others, and SHALL report the backend and device it used. The maintainer SHALL be able to force a particular backend, so that regression renders can be compared pixel for pixel with earlier ones. When no GPU backend is available, rendering SHALL fall back to the CPU and say so.

#### Scenario: OptiX available
- **WHEN** a panorama is rendered with the GPU option on a machine whose NVIDIA GPU supports OptiX
- **THEN** it renders with OptiX and the log names OptiX and the device

#### Scenario: Forced backend
- **WHEN** the maintainer forces CUDA for a regression render
- **THEN** the render uses CUDA even though OptiX is available

#### Scenario: No GPU
- **WHEN** the GPU option is given on a machine with no supported GPU
- **THEN** the panorama renders on the CPU and the log says no GPU was found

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

### Requirement: Solid stair base and open flight foot
A stair named in a design's `solidStairs` SHALL be built solid from the floor to its treads, with no slot between its flights and its light clear of the base, so no low space under a landing reads as a way through. With `openFlightFoot`, the balustrade round a stairwell SHALL stay open where a flight to the floor above starts at the hole's edge. Both SHALL be off unless a design's configuration turns them on.

#### Scenario: 2 Kanal main stair
- **WHEN** the 2 Kanal hall is seen from the front of the hall
- **THEN** the stair stands on a plastered solid base with the landing rail above it, and no space under the landing is visible

#### Scenario: Roof flight foot
- **WHEN** the 2 Kanal stair head is seen from the gallery
- **THEN** the foot of the flight to the roof is open, and glass runs only along the open sides of the stairwell

### Requirement: Notched double-height void
A double-height void that reaches the slab's outline, and so is exported as a notch rather than a hole, SHALL open the ceiling of the room below it exactly as a void that is a hole does: no ceiling, slots or downlights inside it.

#### Scenario: 2 Kanal lounge
- **WHEN** the lounge is seen from the family lounge or the gallery on the first floor
- **THEN** the lounge floor and its chimney are visible past the balustrade, with no ceiling across the void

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
A design-wide `glazedDoors` entry SHALL turn a named inside door into a door section of the given width with glass leaves, and add glass side panels (or a solid post) of the given widths or reaching to the next wall, all in a fluted timber frame. The wall SHALL come out under the door head across the run, in the structure as well as the finish, and stay above it. An entry marked as sliding SHALL instead part in two leaves that run behind fixed panels on both sides, and SHALL stop the build if a panel is missing. The design's plan SHALL NOT change. No design SHALL get one unless it names it.

#### Scenario: 1 Kanal drawing room door
- **WHEN** the stair lobby is seen facing the drawing room
- **THEN** the open glass doors stand in a fluted timber frame with a 5′-3″ glass panel on one side and a 2′-6″ panel on the other, plaster above, and the drawing room seen through the glass

#### Scenario: 1 Kanal dining door
- **WHEN** the stair lobby is seen facing the dining room
- **THEN** a 4′-6″ way through stands open between two 2′-6″ fixed glass panels, with one sliding leaf parked behind each

### Requirement: Modelled WC
An interior configuration SHALL be able to name a WC model (`toilet`) under `render/models/`, at real scale. Every WC in the house is then that model, hung on the finished face of the wall it backs onto, with a flush plate above and no cistern box. A missing model file SHALL stop the render with a clear error. No design SHALL get one unless it names it.

#### Scenario: 1 Kanal bathrooms
- **WHEN** any 1 Kanal bathroom is rendered
- **THEN** the modelled pan hangs on the tiled wall clear of the floor, with no gap behind it and a flush plate above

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

### Requirement: Modelled chandelier
An interior configuration SHALL be able to hang a modelled chandelier in a double-height void in place of the linear pendant. The pendant names a `model` under `render/models/` and a `diameter`. The chandelier SHALL be scaled to that diameter, with its lowest point at the pendant's height above the floor below. It SHALL hang on a slim rod from a canopy on the void's ceiling, and be lit from inside. Its frame SHALL be in the house's metal and its drops in clear crystal that does not darken the room behind it. The render SHALL stop with a clear error if its top comes within 0.3 m of the ceiling. No design SHALL get one unless it names it.

#### Scenario: 1 Kanal hall
- **WHEN** the 1 Kanal stair lobby is seen from the hall floor and from the gallery
- **THEN** a crystal drum chandelier about 85 cm across hangs at the middle of the void, its lowest crystals 3.2 m above the floor, its frame in the balustrade's dark bronze, and its underside showing no blown white area

#### Scenario: Other houses unchanged
- **WHEN** the 5 Marla, 10 Marla or 2 Kanal is rendered
- **THEN** no chandelier is built and its light is absent

### Requirement: Shaker fronts
A design whose style sets `fronts` to `shaker` SHALL build every cabinet, wall unit, tall unit and wardrobe door, and every counter drawer, as a frame round a recessed panel, with a slim bar handle on standoffs in the palette's metal finish: vertical at the edge away from the hinge on a door, horizontal on a drawer's top rail. Wardrobes taller than 2.6 m SHALL have loft doors above doors 2.15 m high. Wall units taller than 1.2 m SHALL be in two tiers. Vanity drawers SHALL stay flat, with a short bar each. With `fronts` at its default, every front SHALL build as before. A room MAY set `fronts` itself, over the design's style, and a room's `wardrobeDesign` SHALL take the place of Shaker wardrobes in it.

#### Scenario: A wardrobe reads as joinery
- **WHEN** a wardrobe is rendered in a Shaker room with no `wardrobeDesign`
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
