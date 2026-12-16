## Context

The study's room type in `render/shots/1-kanal-interior.json` carried `featureWall: "auto"`, `featureKind: "oak-panel"`, `featureAll: true` and `lightLine: false`. The builder clad the study's longest wall in oak boards. Since the study layout change, that is its wall on the void.

## Decisions (maintainer, 2026-12-16)

1. No panels: the wall takes the same paint as the study's other walls.

## Design

Only the config changes: the four keys are removed, so the study builds like any plain room of the house. There is no builder change, so the other houses are untouched. The views that change are found by rendering the candidates and comparing them with their old images. Any view that differs only by noise gets its old render back.
