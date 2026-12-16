## MODIFIED Requirements

### Requirement: Concept designs
The project SHALL include four designs, none taller than two storeys. A roof level with a stair room and water tanks SHALL NOT count as a storey.

- The **1 Kanal house** stands on a five-sided corner plot of about 5,000 sq ft, labelled 1 Kanal, with streets on its front and right sides. It has a ground and a first floor plus a roof with water tanks behind a parapet and no stair room; an outdoor stair gives roof access. It contains five bedrooms, each with an attached bathroom, a study, a double-height stair lobby, a drawing room with a powder room beside it, a dining room, a TV lounge and a kitchen with a raw kitchen behind it on the ground floor, an upstairs TV lounge with a kitchenette, a store, three first-floor terraces, a covered car porch for two cars, and a front lawn. It has no servant room or laundry.
- The **2 Kanal house** (75′×120′ plot) has a ground and a first floor plus a roof with a stair room and water tanks, at least six bedrooms with attached bathrooms, a double-height lounge, an upstairs family lounge, a covered car porch for at least three cars, and a larger lawn than the 1 Kanal.
- The **5 Marla house** (25′×45′ plot) has the same levels as the 2 Kanal and stands on the plot line on both sides. It contains at least three bedrooms, each with an attached bathroom, a drawing room, a TV lounge, a family lounge upstairs, a kitchen, and a covered car porch for at least one car.
- The **10 Marla house** (35′×65′ plot) has the same levels as the 2 Kanal and stands on the plot line on its left side, with an open side passage on its right behind the porch. It contains at least four bedrooms, each with an attached bathroom, a drawing room, a dining area, a TV lounge, a family lounge upstairs, a kitchen, a covered car porch for at least two cars, and a front lawn or planted strip.

The style of the 1 Kanal and 2 Kanal houses SHALL be contemporary: flat roofs with parapets, strong horizontal slabs, and a restrained palette of plaster, stone, wood and dark metal.

#### Scenario: Program check
- **WHEN** the computed facts of each design are listed
- **THEN** each design meets every count and feature in its program

#### Scenario: Storey limit
- **WHEN** the computed facts of any design are listed
- **THEN** its storey count is at most two

#### Scenario: No service rooms on the 1 Kanal only
- **WHEN** the rooms of the 1 Kanal and 2 Kanal are listed
- **THEN** the 1 Kanal has no servant room or laundry, and the 2 Kanal's rooms are unchanged

#### Scenario: 1 Kanal store and study
- **WHEN** the 1 Kanal's first-floor plan is shown
- **THEN** the store has one door, to the front terrace, and no way in from the house; the study takes the whole corner beside the void, is entered straight ahead from the top of the stair, and its front is glass from end to end, with a sliding door to the same terrace at the void end

### Requirement: 1 Kanal matches its reference
The 1 Kanal SHALL reproduce the maintainer's supplied floor plans and elevation renders. Each room labelled on the plans SHALL measure within 3″ of its labelled size inside its walls, with two kinds of exception: the study, whose width gives way to the side terrace shown in the renders and which takes in the side passage at the client's request, and the three spaces whose label contradicts the walls drawn on the same plan (the first-floor front bedroom, the first-floor front bath and the driveway), which SHALL follow the drawn walls. Where plan and renders disagree, the renders SHALL decide the stone pier, the terrace door, the study corner window with its side terrace, and the entrance, which rises unbroken to the canopy with the left terrace stopping beside it; the plan SHALL decide everything else. The reference renders' cars and house number SHALL NOT be reproduced, and furniture SHALL NOT be modelled.

#### Scenario: Room sizes
- **WHEN** the clear size of each labelled room is compared with its size on the plans
- **THEN** every room is within 3″ on both sides, except the study and the three spaces that follow their drawn walls

#### Scenario: Maintainer review
- **WHEN** the generated floor plans are placed beside the supplied plans
- **THEN** the maintainer approves them before any render is made
