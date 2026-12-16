## Why

The client marked up the first floor of the 1 Kanal (2026-12-16) by hand on a screenshot of the plan. At the top of the stair they want a short passage leading straight to the study door. The side gallery along the void should become part of the study. The store should open only to the terrace. The window at the end of the gallery should become the study's door to the terrace, with glass from there to the corner.

## What Changes

- **Plan:** the study takes the whole corner beside the void. Its wall on the void stands over the drawing room's wall and rises with it through both storeys. Its door sits in the line of the stairwell's wall, straight ahead from the top of the stair. The store's door from the hall is walled up, so it keeps only its terrace door. The small link in front of it goes, and the void becomes a plain rectangle.
- **Study front:** the sliding glass door moves to the void end, where the gallery window was. Fixed glass runs from it to the corner, with no wall between.
- **Tour:** the side-gallery and store-link spots go (113 views). The study door, study terrace and nearby spots are moved or described again. About 35 views that see the change are rendered again.
- The site's floor plans follow the data. No builder code changes, so the other houses are untouched.

## Impact

- `src/designs/1-kanal.ts`, `render/data/1-kanal.json`, `src/designs/walkthroughs/1-kanal.json`
- `src/designs/program.test.ts`, `src/designs/walkthrough.test.ts`, `render/tests/test_style.py`
- `render/shots/1-kanal-interior.json`, `public/walkthroughs/1-kanal/`
- The exterior stills and the hero sequence are not rendered again. They keep the slider in its old place on the study front.
