## Purpose

Lets a visitor walk through a finished house as a series of 360° views, moving between rooms the way an apartment-complex tour does, so they can see what the inside of a Noor Developers house is like before they call.

## Requirements

### Requirement: Rooms covered
A design's walkthrough SHALL let the visitor stand in every room of the house on every storey that the design's room list contains: living and bedroom spaces, kitchens, bathrooms, dressing rooms, laundry and utility rooms, stair, lobby, passage and lounge areas, and any terrace or sky court. The only exceptions are rooms that the walkthrough names as left out, each with a reason. A room too large or irregular to read from one spot SHALL have more than one viewpoint. The 5 Marla walkthrough SHALL cover the porch, drawing room, TV lounge and stair, kitchen, bedroom 1 and its bath on the ground floor, and the master bedroom and its bath, balcony, family lounge, sky court, bedroom 2 and its bath and the laundry on the first floor. The 1 Kanal walkthrough SHALL cover, on the ground floor, the stair lobby with the main stair, the drawing room, powder room, dining room, kitchen and its entry, TV lounge and its lobby, raw kitchen, bedrooms 1 and 2 with their baths and dressing room, and the electrical room. On the first floor it SHALL cover bedrooms 3 and 4 with their baths and dressing room, the master bedroom with its dress and bath, the lobby, TV lounge, kitchenette, study, the passage, the store, the stair, and the right, stair and side terraces. It SHALL leave out only the front terrace over the porch and the outside-entry washroom, because neither can be reached from inside the house. Its double-height entrance hall SHALL be seen from below on the ground floor and from the first-floor passage and stair beside the void. The 10 Marla walkthrough SHALL cover, on the ground floor, the drawing room, foyer, TV lounge, dining room, kitchen, store, guest bath, and bedroom 1 and its bath, and on the first floor the master bedroom, dressing room and master bath, the laundry, the family lounge and stair head, the corridor, the closet, bedrooms 2 and 3 with their baths, and the terrace. It SHALL start at an outdoor viewpoint at the car gate, and SHALL leave out only the roof's stair room, which is not part of the tour, and the first-floor stair shaft, which has no floor to stand on and is seen from the stair's own spots. The 2 Kanal walkthrough SHALL cover, on the ground floor, the foyer, drawing room, powder room, dining room, the double-height lounge, the stair hall with the main stair, the kitchen, the back kitchen, bedroom 1 with its dressing room and bath, the store, bedroom 2 with its bath, and the laundry, and on the first floor the gallery round the void with the stair head, bedrooms 3, 4, 5 and 6 with their baths and dressing rooms, the master bedroom with its dressing room and bath, the family lounge, and the terrace over the porch. It SHALL start at an outdoor viewpoint at the car gate, with a second outdoor spot on the car porch, and SHALL leave out only the servant room and its bath, because neither can be reached from inside the house, the guard cabin at the gate, because it is a separate building entered from outside, and the roof's stair room, which is not part of the tour. Its double-height lounge SHALL be seen from the lounge floor looking up and from the gallery on the first floor looking down past the balustrade.

#### Scenario: Every room reachable
- **WHEN** a visitor has used the walkthrough of the 5 Marla house
- **THEN** every room in its room list can be reached, and none is missing

#### Scenario: Every 1 Kanal room reachable
- **WHEN** a visitor has used the walkthrough of the 1 Kanal house
- **THEN** every ground- and first-floor room except the two named exceptions can be reached, including the smallest (the electrical room and the store)

#### Scenario: Room missing
- **WHEN** a walkthrough has no viewpoint for a room that it does not name as left out
- **THEN** the site build fails and names the room

#### Scenario: Double-height hall from both storeys
- **WHEN** a visitor stands in the 1 Kanal entrance hall and then on the first floor beside the void
- **THEN** the hall's full height is visible looking up from below, and the hall floor is visible looking down past a balustrade from above

#### Scenario: Every 10 Marla room reachable
- **WHEN** a visitor has used the walkthrough of the 10 Marla house
- **THEN** every ground- and first-floor room can be reached, the terrace included, and the roof's stair room and the first-floor stair shaft are the named exceptions

#### Scenario: Outdoor start
- **WHEN** a visitor starts the 10 Marla walkthrough
- **THEN** it opens at the car gate looking at the porch, and from the gate and from the car porch a circle at the main door leads into the TV lounge

#### Scenario: Every 2 Kanal room reachable
- **WHEN** a visitor has used the walkthrough of the 2 Kanal house
- **THEN** every ground- and first-floor room except the servant suite, the guard cabin and the roof stair room can be reached, including the two smallest (the laundry and the powder room), and each of the seven bedrooms has a spot in it

#### Scenario: 2 Kanal lounge from both storeys
- **WHEN** a visitor stands in the 2 Kanal lounge and then on the first-floor gallery beside the void
- **THEN** the lounge's walls are seen rising 22 feet to the roof above, and from the gallery the lounge floor is seen below past a continuous balustrade, with the stair climbing beside it

#### Scenario: 2 Kanal outdoor start
- **WHEN** a visitor starts the 2 Kanal walkthrough
- **THEN** it opens at the car gate looking up the drive at the car porch and the glass terrace above it, and from the gate and the porch a circle at the main door leads into the foyer

#### Scenario: One door to the outside
- **WHEN** a room's only door opens to the outside of the house, as with the 2 Kanal servant room and guard cabin
- **THEN** that room is named as left out with that reason and the site build still passes

#### Scenario: Through the 1 Kanal store and study to the terrace
- **WHEN** a visitor comes up the 1 Kanal's stair and turns toward the front of the house
- **THEN** a short passage leads straight to the study door, the study's sliding glass door leads out to the front terrace, and the store is entered only from that terrace

### Requirement: Finished, unfurnished interiors
Every view SHALL show a finished house with no furniture, because Noor Developers delivers a finished house and the client brings only furniture. Views SHALL show finishes, fixed fittings, doors, windows, lighting and the view out of each window. They SHALL NOT show furniture, appliances other than fixed kitchen and bath fittings, people, brands or text. Built-in kitchen appliances (a hob, a hood, an oven, a microwave and a fridge set in the joinery) count as fixed fittings, and SHALL carry no maker's name, text or digits.

#### Scenario: No furniture in view
- **WHEN** a visitor looks in every direction in any room
- **THEN** no sofa, bed, table or other loose furniture is visible

### Requirement: Looking around
In each view the visitor SHALL be able to turn through a full horizontal circle and look up and down, by dragging with a mouse or a finger, with the keyboard arrow keys, and (where the device offers it and the visitor allows it) by moving the device. The visitor SHALL be able to zoom in and out within a fixed range. A view SHALL open facing a chosen direction per room, so the first thing in view is the room's main feature.

#### Scenario: Dragging
- **WHEN** a visitor drags across a view
- **THEN** the view turns with the drag and stops when the drag ends

#### Scenario: Keyboard
- **WHEN** a keyboard user focuses the viewer and presses an arrow key
- **THEN** the view turns in that direction

### Requirement: Moving between rooms
Each view SHALL show white circles on the floor for the viewpoints reachable from it: one for each other spot in the same room, where that spot is, and one at each door, opening, open boundary or stair that leads to the next room, labelled with the destination's room name. An open boundary is a stretch where two rooms on the same storey meet with no wall, and its circle SHALL sit at the middle of that stretch. A circle SHALL be drawn flatter and smaller the further away it is, SHALL carry an up or down mark when it leads to another storey, and SHALL be selectable by mouse, finger and keyboard. Larger rooms SHALL have more than one spot so that the whole space can be seen. Selecting a circle SHALL move the visitor there with a short turn-and-zoom movement (none when reduced motion is requested), and SHALL open the next view looking the way they were travelling through a door, or into the room when moving between spots in one room. The view SHALL open fully zoomed out and tilted slightly down so the circles are in view. Reachable views SHALL follow how the house is connected, so the visitor never moves through a wall.

#### Scenario: Through a doorway
- **WHEN** a visitor selects the circle on the drawing room door
- **THEN** the TV lounge view opens, facing away from the drawing room

#### Scenario: Back again
- **WHEN** a visitor has moved from the drawing room to the TV lounge
- **THEN** the TV lounge view shows a circle back to the drawing room

#### Scenario: Between floors
- **WHEN** a visitor is on the stair view on the ground floor
- **THEN** a circle takes them to the first-floor view at the top of the stair, the first-floor view has a circle back down, and the stair that comes up from below is visible there beside the stair that goes up

#### Scenario: Through an open boundary
- **WHEN** a visitor is in the 1 Kanal first-floor TV lounge, which opens onto the kitchenette with no wall between them
- **THEN** a circle at the middle of the open stretch takes them to the kitchenette, and the kitchenette view has one back

#### Scenario: Through a wall
- **WHEN** a walkthrough links two rooms with no door, opening, open boundary or stair between them
- **THEN** the site build fails and names the link

### Requirement: List of places
The walkthrough SHALL have a "Go to a room" control that opens a scrollable list of the places in the house over the view, under a heading for each storey. Each room, outdoor area and named part of the stair SHALL be listed once, by name, however many viewpoints it has. Selecting a name SHALL open that place's main viewpoint and close the list. The place the visitor is in SHALL be marked. The list SHALL start closed, and SHALL also close on Escape or a press outside it. The walkthrough SHALL NOT show a floor-plan map.

#### Scenario: Jumping from the list
- **WHEN** a visitor opens the list and selects the kitchen
- **THEN** the kitchen view opens, the list closes, and the kitchen is marked when the list is next opened

#### Scenario: Another storey
- **WHEN** a visitor on the ground floor selects a first-floor bedroom in the list
- **THEN** that bedroom's view opens directly, without walking up the stair

#### Scenario: Room with several viewpoints
- **WHEN** a room has more than one viewpoint, some with names such as "Drawing room, by the window"
- **THEN** the list names the room once, and it is marked from any of its viewpoints

### Requirement: Room names and context
The walkthrough SHALL show the current room's name and storey at all times, and SHALL label the house as a concept design. It SHALL show no prices, availability, trust signals or regulatory wording, and its copy SHALL follow the site's voice rules.

#### Scenario: Room label
- **WHEN** a view is open
- **THEN** its room name and storey are visible without interaction

### Requirement: Loading
A walkthrough SHALL NOT download any panorama until the visitor starts it. Once started, the first view SHALL show a loading state until its image has loaded, and the views reachable from the current one SHALL be loaded in the background so that most moves show no wait. A failed image load SHALL show an error message and a way to retry, and SHALL NOT leave a blank or frozen viewer.

#### Scenario: Page opened, tour not started
- **WHEN** a visitor opens the design page and does not start the walkthrough
- **THEN** no panorama image is requested

#### Scenario: Neighbouring rooms ready
- **WHEN** a visitor has been in a view for a few seconds on a normal connection
- **THEN** selecting a circle opens the next view without a loading state

#### Scenario: Image fails
- **WHEN** a panorama cannot be loaded
- **THEN** the viewer shows a message and a retry control, and the rest of the page keeps working

### Requirement: Works without JavaScript
Without JavaScript, the walkthrough section SHALL show a still image of every room in tour order, each with its room name and an alternative text describing the room. It SHALL NOT show a broken or empty viewer.

#### Scenario: JavaScript off
- **WHEN** a visitor opens the 5 Marla page with JavaScript disabled
- **THEN** the walkthrough section lists a still and name for each room

### Requirement: Accessible and device-friendly
Every control (start, markers, list of places, zoom, fullscreen, close) SHALL be reachable and usable by keyboard, have an accessible name, and show a visible focus state. Controls SHALL be large enough to use by touch. The walkthrough SHALL fit a phone screen in portrait, SHALL be usable in fullscreen, and SHALL NOT trap keyboard focus. Where a visitor has asked for reduced motion, transitions between views SHALL be instant instead of animated. Each room SHALL have a text description available to assistive technology.

#### Scenario: Keyboard-only tour
- **WHEN** a keyboard user tabs through the walkthrough
- **THEN** they can start it, select a circle and go to a place from the list, and can leave it again with Tab or Escape

#### Scenario: Phone in portrait
- **WHEN** a visitor opens the walkthrough on a 360px wide screen
- **THEN** the view, the room name and the list of places are all usable without horizontal page scrolling

### Requirement: Self-contained, no tracking
The viewer SHALL be served from the site itself, with no third-party scripts, styles, fonts or images, and SHALL NOT set cookies or send analytics or any visitor data to anyone.

#### Scenario: Network requests
- **WHEN** a visitor starts the walkthrough
- **THEN** every request goes to the site's own domain

### Requirement: Calls to action
The walkthrough section SHALL keep the design page's Call and WhatsApp actions within reach, with the prefilled message naming the design, and SHALL NOT replace the page's call-to-action section.

#### Scenario: Contacting from the tour
- **WHEN** a visitor on a phone is in the walkthrough
- **THEN** the sticky Call and WhatsApp bar remains visible or reachable

### Requirement: Walking links
A walkthrough MAY set `walking: true`. The tour SHALL then offer, from every spot, each other spot on the same level and at the same height that the visitor can see within 30 feet, nearest first. A line of sight passes open floor, inside doors (rendered standing open), arches and glass sliding doors, including a glass sliding door out to a terrace; it is stopped by a wall, by a solid door in an outside wall (which stays shut), and by a hole in the floor such as a stairwell or a double-height void; a spot standing within 10 degrees of a nearer one is left out and reached through it. Each such marker is drawn on the destination spot, links across levels and links without a line of sight stay as authored, and the viewer keeps the visitor's heading when they move. A stair with a landing part way up SHALL have spots on the landing, so the visitor climbs from the foot of the stair to the landing, to the foot of the second flight, and to the top; a landing spot sees only spots at its own height. A walkthrough that does not set `walking` is unchanged. The 10 Marla and 1 Kanal set it; the 5 Marla does not.

#### Scenario: Seeing through a doorway
- **WHEN** two spots on one level have a clear line between them, passing walls only at a door, arch or sliding door
- **THEN** each offers the other as a place to walk to, with its marker on the other spot

#### Scenario: Not through a wall
- **WHEN** a wall with no opening on the line separates two spots
- **THEN** neither offers the other, unless an authored link joins them

#### Scenario: Through glass, not through a shut front door
- **WHEN** a spot inside the 10 Marla family lounge looks out through the glass sliding door to the terrace, and a spot on the car porch faces the closed main door
- **THEN** the lounge spot and the terrace spots offer each other, and the porch reaches the TV lounge only through the authored link at the main door

#### Scenario: Climbing by the landing
- **WHEN** a visitor stands at the foot of the 10 Marla or 1 Kanal stair
- **THEN** the stair leads to a spot on the landing, then to the foot of the second flight, then to the top of the stair on the floor above, and the same way back down

#### Scenario: A small house is left as it was
- **WHEN** a walkthrough does not set `walking`
- **THEN** its links, marker positions and marker heights are those it was authored with

### Requirement: Doorway spots
In a `walking` tour, each doorway between rooms that the visitor passes through SHALL have a spot just inside it, so the visitor walks door to door along a path of spots.

#### Scenario: Walking from room to room
- **WHEN** a visitor stands at a spot and looks through a doorway to the next room
- **THEN** a spot just inside that doorway is offered, and from it the next room's spots are in view

### Requirement: Routes only where a person can walk
A walkthrough's links SHALL follow routes a person can walk upright: through doors, openings, open sides between rooms and stairs, never under a stair landing or flight.

#### Scenario: 2 Kanal hall
- **WHEN** the visitor stands at the front of the 2 Kanal hall
- **THEN** the links lead to the lounge and the kitchen only, and the back hall, the stair foot, the bedrooms, the store and the laundry are reached from the lounge through its open side by Bedroom 1

#### Scenario: Walking past a solid stair base
- **WHEN** a walking tour lists a stair as `level/stair` in `solidStairs` (only the 2 Kanal lists `ground/stair`)
- **THEN** a line of sight between two spots on that floor that crosses the stair's footprint offers no walk, while spots standing on the stair (with `rise`) keep their links, and every other tour's links are unchanged

#### Scenario: Bath 4
- **WHEN** the visitor is in Bedroom 4
- **THEN** Bath 4's door is clear of the wardrobe and the visitor can walk through it

### Requirement: 1 Kanal finishes
The 1 Kanal walkthrough SHALL show the tiles and doors the developer supplied: the pale veined marble in the stair lobby, drawing room and TV lounge; the grey stone in the dining room and kitchen; the grey stone powder room with a beige slab behind the WC; the dark brown marble on the stair treads and landing, and on the entrance platform and steps; the grey stones in the first-floor study, lounge and bedrooms; and walnut-toned boards in the ground-floor bedrooms and dressing room. No bedroom SHALL have a timber wall panel, and the study SHALL have none either: all its walls take the house's paint.

Glass doors SHALL stand in fluted wood in the dark finish of the room doors: hinged, with glass side panels, from the stair lobby to the drawing room and TV lounge; sliding apart in two leaves between fixed glass panels from the stair lobby to the dining room; sliding between the kitchen and the TV lounge; and a double door without side panels from the gallery to the first-floor lounge.

The main stair SHALL have a frameless glass railing with the same shoe, glass and cap as the first-floor gallery's, and SHALL join it at the stair head with no gap or step.

The master bath SHALL have the near-black onyx-look slab on its floor and all its walls. Bath 4 SHALL have the pale veined marble on all its walls. Bath 3 SHALL have the rust and copper slab on the wall facing its door, and the beige stone on its floor and other walls. Bath 2 SHALL have the woven khaki tile on the whole wall behind the WC and shower and on no other wall, its grey stone behind the vanity's mirror, and shelves built into its long wall in that wall's grey stone, with no bench.

Each bathroom in the tour SHALL have a floating vanity with a backlit mirror, in the room's own finishes. Bath 2's vanity SHALL have a pale veined marble top over two fixed blocks of grey stone, with no doors, on each side of an open lit niche. The other vanities SHALL be in smoked oak where they have timber.

The main kitchen, the raw kitchen and the first-floor kitchenette SHALL have wall units with clear glass doors in slim dark metal frames over empty glass shelves, with no lights inside; flat taupe fronts without handles on their base units; and white marble with soft grey veins on their worktops and splashbacks. The end of the L-shaped counter SHALL be a taupe panel under the stone. The larder and the cupboards over the ovens and the fridge SHALL have the same framed glass doors as the wall units. The main kitchen SHALL have cabinets on three walls: an angled corner unit between the hood and the window, wall units running up to the window's edge, none over the window, and a cupboard on the worktop beside the larder.

The tall cupboards of the bath suites SHALL fill their wall from side to side with bronze glass doors in slim gold metal frames, with a lit plinth and lit, empty insides, and lacquered loft doors above in a colour of each suite's own: greige in Bath 1, graphite in Bath 2's dressing room, cappuccino in Bath 3's, ivory in Bath 4 and bronze-brown in the master bath.

Bath 3's dressing room SHALL have cupboards on its side wall only, and a glass door in its front wall to the terrace over the porch, which SHALL be part of the tour. The terrace off the family lounge SHALL have a black steel spiral stair with timber treads, a light line under each, climbing to the roof.

The raw kitchen SHALL have a window beside its outside door, from worktop height to the door head, and wall units over its counter with a hood over the hob and none over the sink. Kitchen hobs SHALL have steel chimney hoods, and kitchen sinks SHALL be steel bowls set under the stone with gooseneck mixers. The end of the kitchen's L-shaped counter SHALL be a plain panel. The main door SHALL look the same from the entrance hall as from the porch: dark, with four walnut stiles and two long black pulls.

Ceilings SHALL be lit by recessed round spotlights only, with no light strips, lit edge lines or slots beside feature walls. Polished floors, treads, tiles, counters and glass SHALL reflect softly, without sharp images of the lights.

A chandelier of nine slim gold rings, each smaller than the one above, SHALL hang over the main stair's lower flight, at least 7 ft above the step below it. Bedroom 2 and the master bedroom SHALL each have a rear window 10 ft wide from 1 ft to 8 ft above the floor.

Spaces the developer has not yet specified take the tile of the room they open off. Spot descriptions SHALL match these finishes and name no brand.

#### Scenario: Stair lobby
- **WHEN** a visitor stands in the middle of the entrance hall
- **THEN** the floor is the pale marble, the stair treads are dark brown marble behind a glass railing, and the dining and drawing rooms are seen through framed glass

#### Scenario: Powder room
- **WHEN** a visitor looks into the powder room from its door
- **THEN** the floor and walls are grey stone and the wall behind the WC is beige

#### Scenario: Stair head
- **WHEN** a visitor stands at the top of the 1 Kanal main stair
- **THEN** the stair's glass railing turns into the gallery's at one corner under a continuous cap rail

#### Scenario: No bare wall in a tiled bath
- **WHEN** a visitor turns round in Bath 3 or Bath 4
- **THEN** the shower's screen wall and the wall behind the basin are tiled like the room's other walls

#### Scenario: Raw kitchen
- **WHEN** a visitor stands in the raw kitchen
- **THEN** a window beside the side door rises from the worktop to the door head, and glass-fronted wall units in dark metal frames run either side of a hood over the hob, with none over the sink

#### Scenario: Main door from inside
- **WHEN** a visitor at the entrance hall looks back at the main door
- **THEN** it shows the dark backing, walnut stiles and long black pulls it shows from the porch

#### Scenario: Terrace over the porch
- **WHEN** a visitor in bedroom 3's dressing room goes through its glass door
- **THEN** they stand on the terrace over the porch and can walk back in the same way

#### Scenario: Bath 2 tiles
- **WHEN** a visitor looks at Bath 2's vanity
- **THEN** the wall behind the mirror is the room's grey stone, and the khaki tile is only on the WC and shower wall

#### Scenario: Ceilings
- **WHEN** a visitor looks up in any room of the 1 Kanal
- **THEN** they see round spotlights and no strip of light

#### Scenario: Stair chandelier
- **WHEN** a visitor stands on the stair landing or at the head of the stair
- **THEN** they see nine lit gold rings on fine wires, tapering downward over the lower flight
