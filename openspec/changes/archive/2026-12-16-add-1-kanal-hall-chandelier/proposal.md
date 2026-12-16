## Why

The maintainer found the linear brass pendant over the 1 Kanal's double-height stair lobby too plain. They supplied a crystal drum chandelier, a free CGTrader model under its Royalty Free licence, to hang in its place, low like the bar.

## What Changes

- **Model prep:** a new script, `scripts/prep-chandelier-model.py`, runs in local Blender. It thins the model from 1.85 million to about 197,000 triangles, keeps its sharp edges crisp, and saves glass, metal and glow meshes with a small size file under `render/models/1-kanal/`.
- **Builder:** the void's `pendant` can name a `model` and a `diameter`. The chandelier then replaces the bar: scaled to that diameter, with its lowest crystal at the pendant's height, on a slim rod to a ceiling canopy. It is lit by a soft warm light low in its drum. Its frame is in the house's metal and its drops in a new cut-crystal material, which refracts but lets shadow rays through.
- **1 Kanal:** an 85 cm chandelier, 3.2 m above the hall floor, in the dark bronze of the balustrade rails. The 29 tour views that see the hall's upper space are rendered again.
- Nothing else names a model, so the 5 Marla, 10 Marla and 2 Kanal are unchanged.

## Impact

- `scripts/prep-chandelier-model.py`, `render/models/1-kanal/chandelier*.npz` and `chandelier.json`
- `render/noor_render/interior.py`, `materials.py` and `style.py`, and `render/tests/test_style.py`
- `render/shots/1-kanal-interior.json`, `public/walkthroughs/1-kanal/`
