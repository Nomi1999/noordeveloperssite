## Context

Room names follow the tour. In the code "Bath 3" (off Bedroom 3's dressing room) is `first/bath5`, and "Bath 4" (off Bedroom 4) is `first/bath3`. The room id `pier` stays, so spot ids and links hold; only its name and type change.

## Decisions (maintainer's answers of 2026-12-14)

1. The store keeps its terrace door as well as the new one.
2. The dining door is two parting leaves.
3. The tour and the site's floor plans change. The exterior stills and the hero are not rendered again.
4. Everything renders on Modal.

## Design

| Item | Choice |
|---|---|
| Dining door | The same 9′-6″ run: 2′-6″ fixed, 4′-6″ way through, 2′-6″ fixed. Leaves hang in the dining half of the wall's thickness and park behind the panels. |
| Kitchen slider | The same 7′ opening; fluted wood in place of metal. |
| Ground bedroom floor | Between the oak and the door wood, nearer the doors. Bedroom 2's dressing room takes it too, so the boards run through its door. |
| Stair railing | The two flights' lines are carried into the landing to where they meet, about 6″ in, so the glass turns there level, with no step in the cap. At the top it runs to the balustrade's line and turns the corner. |
| Bath 2 | The long wall is built out 7″. The shelf is 3′ wide, from 1′-6″ to 7′-4″, with three shelves and a light strip under its head. The WC is re-centred. |
| Bath 3 | The rust slab on the wall facing the door, joint centred on the clear wall. The beige elsewhere, so the strong pattern stays on one wall. |
| Bath 4 | The marble on walls only; the floor stays. |
| Master bath | The onyx slab on floor and walls, near-black as in the photo, with softer, closer lights and +0.6 exposure. |
| Appliances | Plain-Python geometry in `appliances.py`, so it is tested without Blender. No brand, text or digits. |

## Risks

- **Dark master bath:** noise and lost detail. Checked in the probes and tuned before the full set.
- **Other houses:** the builder is shared. A regression gate compares HEAD with the working tree on one view each of the 5 Marla and 10 Marla and two of the 2 Kanal.
- The client's drawing of Bath 2 has a 1′ strip of the grey stone at the foot of the WC wall. The call asked for "the entire wall", so it is left out.
