## Context

The hall's light was a 2.4 m brass bar on two cables, 3.2 m above the floor (`_void_ceiling`). The supplied model (`3d model assets/chailder.zip`, not committed) is a Blender 3.4 file: a crystal drum on chains from a small plate, 26 cm across and 1.85 million triangles. It has no text or logo.

## Decisions (maintainer, 2026-12-16)

1. The chandelier replaces the bar, hung low like it.
2. The licence is CGTrader's Royalty Free, checked by the maintainer on the item page. It allows commercial renders with no credit.
3. Scaled to about 85 cm, the frame recoloured to the house's metal. The look was approved from preview probes.
4. Probes and the final render on Modal.

## Design

| Item | Choice |
|---|---|
| Thinning | Per part, by Decimate (collapse). The crystals keep 11 %, the chain links 25 % (without their subdivision) and the drum's band 40 %, giving 197,000 triangles. Side-by-side Workbench pictures show no visible change. |
| Shading | The model's 30 degree Auto Smooth edges are split before export, so the builder's all-smooth shading keeps them sharp. |
| Frame | x and y on the axis, z up from the lowest crystal, at the model's own size. `chandelier.json` records the size and the drum band's height range. |
| Scale and hanging | Diameter 0.85 m, about 3.5 times the model. The lowest crystal is 3.2 m above the floor and the top about 4.4 m. A 9 mm rod rises to a 14 cm canopy on the void's ceiling. The builder stops with an error if the top comes within 0.3 m of the ceiling. |
| Crystal | Refracting glass (IOR 1.55, roughness 0). Shadow rays see a Transparent BSDF, so the light inside reaches the room and the drops cast no black shadows. |
| Light | A 120 W warm point light, 10 cm soft radius, a quarter of the way up the drum band. A first probe put it at the band's middle, only 11 cm under the glow disc, which bounced it back as a white blot seen from below. |
| Glow disc | A dark face with a soft emission of its own (strength 2), so it reads as a frosted diffuser. |

## Risks

- **Sparkle noise:** refracting crystal round a light can leave fireflies. No fireflies showed in the probes.
- **Other houses:** `pendant.model` and the `chandelier` light are new keys that no other configuration names. The tests check this, and `chandelier` is listed with the lights that stay off by default.
