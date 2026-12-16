## Why

The maintainer asked on 2026-12-16 for the 1 Kanal study's oak-panelled wall to take the same paint as its other walls.

## What Changes

- The study's room type drops its oak-panel feature wall (`featureWall`, `featureKind`, `featureAll`, `lightLine`), so every wall is painted.
- The two study spot descriptions no longer mention oak panelling. The tour views that see the study's wall are rendered again.

## Impact

- `render/shots/1-kanal-interior.json`, `render/tests/test_style.py`, `src/designs/walkthroughs/1-kanal.json`, `public/walkthroughs/1-kanal/`
