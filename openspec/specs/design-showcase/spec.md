## Purpose

Shows Noor Developers' concept designs, with renders, facts and floor plans, as proof of what they can build, and turns interest in a design into a call or WhatsApp message.

## Requirements

### Requirement: Designs index
`/designs/` SHALL list every design in the design registry as a card with its primary render, name, kind, plot size and two or three key facts. Every card SHALL be labelled as a concept design. The cards SHALL fill the width of the page, with no empty column beside them, when the registry holds an even number of designs. The index SHALL list the designs in the order 1 Kanal, 2 Kanal, 5 Marla, 10 Marla.

#### Scenario: New design added
- **WHEN** a new design is added to the registry with its renders
- **THEN** it appears on the index and gets its own detail page with no page code changes

#### Scenario: Two designs on a wide screen
- **WHEN** a visitor opens `/designs/` on a wide screen with two designs in the registry
- **THEN** the two cards sit side by side and fill the width of the page

#### Scenario: Four designs on a wide screen
- **WHEN** a visitor opens `/designs/` on a wide screen with four designs in the registry
- **THEN** the cards sit in two rows of two that fill the width of the page, with the Kanal houses in the first row and the Marla houses in the second

### Requirement: Design detail page
Each design SHALL have a page at `/designs/<slug>/` with:
- a large lead render;
- a gallery of its other renders;
- a key facts panel computed from design data (plot size, covered area, storeys, plus bedrooms and bathrooms for houses); the 1 Kanal's panel SHALL give, in place of the bathroom total, its bedrooms with attached bathrooms, its powder washroom and, in small brackets, its servant washroom, which is mentioned nowhere else;
- floor plans for every level;
- the fully finished checklist;
- a call-to-action section.

The page SHALL state that the design is a concept and can be built on the visitor's own plot or adapted to it.

#### Scenario: Facts match the design
- **WHEN** a design's data changes
- **THEN** its facts panel and floor plans update after rebuild without editing the page

### Requirement: Level switcher
Floor plans SHALL be presented with one level visible at a time and a control to switch levels, labelled by level name. Without JavaScript, all levels SHALL be shown one after another.

#### Scenario: Switching levels
- **WHEN** a visitor selects "First floor"
- **THEN** the first floor plan and its room schedule are shown, and the control marks it as selected for assistive technology

### Requirement: Render gallery
Selecting a gallery image SHALL open it large in an accessible dialog that can be closed with Escape or a close button, with focus returned to the selected image. Without JavaScript, selecting an image SHALL open the full-size image directly.

#### Scenario: Keyboard gallery use
- **WHEN** a keyboard user opens a gallery image and presses Escape
- **THEN** the dialog closes and focus returns to that image

### Requirement: Design-specific actions
The Call and WhatsApp actions on a design page, including the sticky mobile bar, SHALL use a prefilled WhatsApp message naming that design. Each design page SHALL use that design's share image.

#### Scenario: WhatsApp from the 2 Kanal page
- **WHEN** the visitor uses WhatsApp on `/designs/2-kanal/`
- **THEN** the prefilled message names the 2 Kanal design

### Requirement: Describing an irregular plot
Wherever the site shows a plot's dimensions, a plot with an outline SHALL be described by its width range and depth, because a single width × depth would misstate it. A rectangular plot SHALL still be shown as width × depth.

#### Scenario: Corner plot on the designs index
- **WHEN** the 1 Kanal card is shown on `/designs/`
- **THEN** its plot reads as a width range and a depth in feet and inches, labelled 1 Kanal

#### Scenario: Rectangular plot
- **WHEN** the 2 Kanal card is shown on `/designs/`
- **THEN** its plot reads `75'-0" × 120'-0"`, as before

### Requirement: Walkthrough section
A design detail page SHALL show a walkthrough section, placed after the floor plans, when the design has a walkthrough, and SHALL show nothing new when it does not. The section SHALL state that the walkthrough shows the concept design finished and without furniture, that the client brings their own, and SHALL offer a clear control to start it. Adding a walkthrough to another design SHALL need only content (its panoramas, viewpoints and room descriptions), not new page code.

#### Scenario: Design with a walkthrough
- **WHEN** a visitor opens `/designs/5-marla/`
- **THEN** a walkthrough section appears after the floor plans with a control to start it

#### Scenario: Design without one
- **WHEN** a visitor opens `/designs/1-kanal/`
- **THEN** the page has no walkthrough section and is otherwise unchanged

#### Scenario: Another design later
- **WHEN** panoramas and viewpoints are added for a second design
- **THEN** its page shows the walkthrough section with no page code changes
