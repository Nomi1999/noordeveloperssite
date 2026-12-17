"""The 1 Kanal client's third round (17 Dec 2026), and proof that none of it reaches the other houses.

- Shaker fronts (style `fronts`): a frame round a recessed panel with a bar handle; the slab default is one box.
- `clearOverSinks`: the raw kitchen's wall units stop either side of its sink, as they do round the hob.
- `doorFaces`: the main door's room side built like its facade.

Run with plain Python (no Blender): python -m unittest discover -s render/tests
"""

import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
RENDER = os.path.dirname(HERE)
sys.path.insert(0, RENDER)
from noor_render import fitout, loader, style  # noqa: E402

SHOTS = os.path.join(RENDER, "shots")
FT = loader.FT


def config(slug):
    with open(os.path.join(SHOTS, f"{slug}-interior.json"), encoding="utf-8") as f:
        return json.load(f)


def specs(cfg):
    return list(cfg["roomTypes"].values()) + list(cfg.get("rooms", {}).values())


class ShakerFronts(unittest.TestCase):
    def test_slab_is_one_box(self):
        self.assertEqual(fitout.front_boxes(0.0, 0.5, 0.1, 0.8, shaker=False), [("frame", 0.0, 0.5, 0.1, 0.8)])

    def test_frame_surrounds_the_panel_without_overlap(self):
        boxes = fitout.front_boxes(0.0, 0.5, 0.0, 0.7)
        frames = [b for b in boxes if b[0] == "frame"]
        panel = next(b for b in boxes if b[0] == "panel")
        self.assertEqual(len(frames), 4)
        f = fitout.FRONT_FRAME
        self.assertAlmostEqual(panel[1], f)
        self.assertAlmostEqual(panel[2], 0.5 - f)
        self.assertAlmostEqual(panel[3], f)
        self.assertAlmostEqual(panel[4], 0.7 - f)
        area = sum((b[2] - b[1]) * (b[4] - b[3]) for b in boxes)
        self.assertAlmostEqual(area, 0.5 * 0.7)  # frame and panel tile the front exactly

    def test_a_narrow_front_gets_a_narrower_frame(self):
        boxes = fitout.front_boxes(0.0, 0.2, 0.0, 0.7)
        self.assertAlmostEqual(boxes[0][2] - boxes[0][1], 0.04)

    def test_vertical_bar_sits_on_the_stile_inside_the_front(self):
        f = fitout.FRONT_FRAME
        boxes = fitout.front_boxes(0.0, 0.5, 1.0, 1.9, handle={"kind": "v", "side": "hi", "zc": 1.0, "length": 0.16})
        bar = next(b for b in boxes if b[0] == "bar")
        self.assertAlmostEqual((bar[1] + bar[2]) / 2, 0.5 - f / 2)
        self.assertGreaterEqual(bar[3], 1.0 + 0.03 - 1e-9)  # clamped up from the foot
        self.assertAlmostEqual(bar[4] - bar[3], 0.16)
        self.assertEqual(len([b for b in boxes if b[0] == "post"]), 2)

    def test_drawer_bar_is_on_the_top_rail_and_at_most_half_the_width(self):
        boxes = fitout.front_boxes(0.0, 0.4, 0.0, 0.33, handle={"kind": "h", "length": 0.3})
        bar = next(b for b in boxes if b[0] == "bar")
        self.assertAlmostEqual(bar[2] - bar[1], 0.2)
        self.assertGreater(bar[3], 0.33 - fitout.FRONT_FRAME)


class OnlyTheOneKanal(unittest.TestCase):
    def test_no_other_house_switches_anything_on(self):
        for slug in ("5-marla", "10-marla", "2-kanal"):
            cfg = config(slug)
            self.assertNotIn("doorFaces", cfg, slug)
            for spec in specs(cfg) + [cfg.get("style", {})]:
                self.assertEqual(style.choice(cfg, spec, "fronts"), "slab", slug)
                self.assertNotIn("clearOverSinks", spec, slug)

    def test_the_one_kanal_has_them(self):
        cfg = config("1-kanal")
        self.assertEqual(cfg["style"]["fronts"], "shaker")
        self.assertIn("ground/main-door", cfg["doorFaces"])
        self.assertEqual(cfg["palette"]["wardrobe"], "smoked-oak")
        self.assertEqual(cfg["palette"]["upper"], "smoked-oak")


class RawKitchen(unittest.TestCase):
    design = loader.load("1-kanal")
    ground = next(lv for lv in design["levels"] if lv["id"] == "ground")

    def fx(self, fid):
        return next(f for f in self.ground["fixtures"] if f["id"] == fid)

    def test_units_clear_the_sink_and_the_hob(self):
        counter = self.fx("raw-counter")
        origin, u, length, _ = fitout.counter_line(counter)
        rect = lambda f: (f["x"], f["y"], f["w"], f["d"])
        clear = fitout.spans_along(origin, u, length, [rect(self.fx("raw-sink")), rect(self.fx("raw-hob"))], 0.05)
        runs = fitout.gaps(length, clear, least=0.3)
        sink = fitout.spans_along(origin, u, length, [rect(self.fx("raw-sink"))])[0]
        self.assertTrue(runs)
        self.assertTrue(all(s1 <= sink[0] or s0 >= sink[1] for s0, s1 in runs))
        self.assertGreater(runs[0][0], sink[1])  # nothing in the corner before the sink either

    def test_window_beside_the_door_at_worktop_height(self):
        win = next(o for o in self.ground["openings"] if o["id"] == "raw-window")
        door = next(o for o in self.ground["openings"] if o["id"] == "raw-door")
        self.assertEqual(win["type"], "window")
        self.assertAlmostEqual(win["top"], door["top"], places=3)
        self.assertAlmostEqual(win["bottom"] - door["bottom"], 3 * FT, places=3)
        self.assertFalse(any(o["id"] == "raw-vent" for o in self.ground["openings"]))


class MainDoorFace(unittest.TestCase):
    def test_stiles_and_pulls_lie_within_the_door(self):
        cfg = config("1-kanal")["doorFaces"]["ground/main-door"]
        design = loader.load("1-kanal")
        ground = next(lv for lv in design["levels"] if lv["id"] == "ground")
        door = next(o for o in ground["openings"] if o["id"] == "main-door")
        x0, x1 = sorted((door["from"][0], door["to"][0]))
        for c0, c1 in cfg["stiles"]:
            self.assertTrue(x0 < c0 < c1 < x1)
        for c in cfg["pulls"]:
            self.assertTrue(x0 < c < x1)
        self.assertLess(cfg["pullZ"][1], door["top"] - door["bottom"])


class WardrobeCorners(unittest.TestCase):
    """The master bath's (and Bath 2's, and Bath 3's dressing room's) two wardrobes meet at a corner: the one on the long
    wall has the other's end against its face there, so no door may hang in that stretch."""

    def test_corner_stretch_gets_no_door(self):
        design = loader.load("1-kanal")
        first = next(lv for lv in design["levels"] if lv["id"] == "first")
        a = next(f for f in first["fixtures"] if f["id"] == "mb-wardrobe-a")
        b = next(f for f in first["fixtures"] if f["id"] == "mb-wardrobe-b")
        # wardrobe-a backs onto the right wall: it runs along +y, its face looks along -x
        origin, u, n = (a["x"] + a["w"] - 0.018, a["y"]), (0.0, 1.0), (-1.0, 0.0)
        length, front = a["d"], a["w"] - 0.018 - 0.05
        blocked = fitout.blocked_along(origin, u, n, length, front, [(b["x"], b["y"], b["w"], b["d"])])
        self.assertEqual(len(blocked), 1)
        self.assertAlmostEqual(blocked[0][1], b["d"], places=3)  # as deep as the other wardrobe
        runs = fitout.door_runs(length, blocked)
        self.assertTrue(all(r0 >= blocked[0][1] for r0, _, _ in runs))

    def test_the_other_wardrobe_is_not_blocked(self):
        design = loader.load("1-kanal")
        first = next(lv for lv in design["levels"] if lv["id"] == "first")
        a = next(f for f in first["fixtures"] if f["id"] == "mb-wardrobe-a")
        b = next(f for f in first["fixtures"] if f["id"] == "mb-wardrobe-b")
        origin, u, n = (b["x"], b["y"] + 0.018), (1.0, 0.0), (0.0, 1.0)
        blocked = fitout.blocked_along(origin, u, n, b["w"], b["d"] - 0.068, [(a["x"], a["y"], a["w"], a["d"])])
        self.assertEqual(blocked, [])

    def test_pairs_meet_and_an_odd_door_hangs_at_the_corner(self):
        self.assertEqual(fitout.door_runs(2.0, [])[0][2], ["hi", "lo", "hi", "lo"])
        r0, _, sides = fitout.door_runs(2.1, [(0.0, 0.5)])[0]
        self.assertAlmostEqual(r0, 0.55)
        self.assertEqual(sides, ["hi", "hi", "lo"])


class SinksAndHoods(unittest.TestCase):
    def test_top_leaves_the_opening_open_and_covers_the_rest(self):
        hole = (0.5, 1.0, 0.09, 0.5)
        pieces = fitout.top_pieces(2.0, 0.6, [hole])
        area = sum((p[1] - p[0]) * (p[3] - p[2]) for p in pieces)
        self.assertAlmostEqual(area, 2.0 * 0.6 - 0.5 * 0.41)
        mid = (0.75, 0.3)
        self.assertFalse(any(p[0] <= mid[0] <= p[1] and p[2] <= mid[1] <= p[3] for p in pieces))

    def test_carcass_drops_only_under_the_bowl(self):
        self.assertEqual(fitout.split_runs(2.0, [(0.5, 1.0)]), [(0.0, 0.5, False), (0.5, 1.0, True), (1.0, 2.0, False)])

    def test_only_the_one_kanal_kitchens_use_them(self):
        for slug in ("5-marla", "10-marla", "2-kanal"):
            for spec in specs(config(slug)):
                self.assertNotIn("hoodStyle", spec, slug)
                self.assertNotIn("sinkStyle", spec, slug)
        cfg = config("1-kanal")
        for key in ("kitchen", "back-kitchen"):
            self.assertEqual(cfg["roomTypes"][key]["hoodStyle"], "pyramid")
            self.assertEqual(cfg["roomTypes"][key]["sinkStyle"], "undermount")
        self.assertEqual(cfg["rooms"]["first/kitchenette"]["sinkStyle"], "undermount")

    def test_counter_end_is_plain(self):
        self.assertTrue(config("1-kanal")["fixtureEdits"]["ground/k-return"]["plain"])


class WaveChandelier(unittest.TestCase):
    """The hall's crystal rain chandelier, from the maintainer's photo: its drops end in a wave."""

    def setUp(self):
        from noor_render import wave_chandelier as wave
        self.wave = wave
        self.plan = wave.layout(1.5, 0.45, 4.0, 0.14)

    def test_the_feet_make_a_wave_within_its_amplitude(self):
        feet = [st["foot"] for st in self.plan["strands"]]
        self.assertLessEqual(max(feet), 4.0 + 1e-9)
        self.assertGreater(min(feet), 4.0 - 0.28 - 1e-9)
        self.assertGreater(max(feet) - min(feet), 0.2)

    def test_crystals_hang_on_the_wire_without_overlapping(self):
        for st in self.plan["strands"]:
            cs = sorted(st["crystals"], key=lambda c: -c[0])
            self.assertAlmostEqual(cs[0][0] + cs[0][1], st["foot"])
            for (z0, r0, _), (z1, r1, _) in zip(cs, cs[1:]):
                self.assertGreaterEqual(z0 - r0, z1 + r1 - 1e-9)
            self.assertTrue(all(z - r > 0 for z, r, _ in cs))

    def test_wires_stay_under_the_canopy(self):
        for st in self.plan["strands"]:
            self.assertLess(abs(st["s"]), 0.75)
            self.assertLess(abs(st["t"]), 0.225)
        self.assertEqual(len(self.plan["lamps"]), 5)

    def test_only_the_one_kanal_hangs_it(self):
        self.assertEqual(config("1-kanal")["pendant"]["style"], "wave")
        for slug in ("5-marla", "10-marla", "2-kanal"):
            self.assertNotEqual((config(slug).get("pendant") or {}).get("style"), "wave")


class VanityDesigns(unittest.TestCase):
    """The 1 Kanal client's four vanity references (2026-12-17), each built in its bathroom's own finishes."""

    def test_each_bathroom_has_its_design(self):
        cfg = config("1-kanal")
        self.assertEqual(cfg["roomTypes"]["powder-room"]["vanityDesign"]["style"], "slab")
        self.assertEqual(cfg["rooms"]["ground/bath2"]["vanityDesign"]["style"], "double")
        self.assertEqual(cfg["rooms"]["first/bath3"]["vanityDesign"]["style"], "framed")
        self.assertEqual(cfg["rooms"]["ground/bath1"]["vanityDesign"]["style"], "slatted")
        self.assertEqual(cfg["rooms"]["first/master-bath"]["vanityDesign"]["style"], "monolith")
        # the client confirmed one basin each in Bath 2 and Bath 3
        self.assertEqual(cfg["rooms"]["ground/bath2"]["vanityDesign"]["sinks"], 1)
        self.assertEqual(cfg["rooms"]["first/bath5"]["vanityDesign"]["sinks"], 1)
        self.assertEqual(cfg["rooms"]["first/bath5"]["vanityDesign"]["style"], "curved")

    def test_no_other_house_uses_them(self):
        for slug in ("5-marla", "10-marla", "2-kanal"):
            for spec in specs(config(slug)):
                self.assertNotIn("vanityDesign", spec, slug)

    def test_powder_slab_runs_wall_to_wall_with_its_basin_three_feet_from_the_door_wall(self):
        edit = config("1-kanal")["fixtureEdits"]["ground/powder-basin"]
        front_face, rear_face = (15.4 + 0.375) * 0.3048, (22.05 - 0.375) * 0.3048
        self.assertAlmostEqual(edit["y"], front_face, delta=0.03)
        self.assertAlmostEqual(edit["y"] + edit["d"], rear_face, delta=0.03)
        basin = config("1-kanal")["roomTypes"]["powder-room"]["vanityDesign"]["basins"][0]
        self.assertAlmostEqual(edit["d"] - basin, 0.9144, delta=0.03)

    def test_powder_wc_is_centred_in_the_floor_beside_the_counter(self):
        # the client's plan: the WC sits in the middle of the space the counter leaves, not of the whole back wall
        edits = config("1-kanal")["fixtureEdits"]
        counter_front = 29.7 * 0.3048 + 1.5 * 0.3048
        side_wall = (35.05 - 0.375) * 0.3048
        centre = edits["ground/powder-wc"]["x"] + 1.6 * 0.3048 / 2
        self.assertAlmostEqual(centre, (counter_front + side_wall) / 2, delta=0.01)

    def test_bath4_vanity_runs_along_the_shower_wall_into_the_corner(self):
        # the maintainer's drawing is long and low: the unit takes 1.2 m of the 4.5 ft wall beside the shower
        edit = config("1-kanal")["fixtureEdits"]["first/b3-basin"]
        rear_face = (69.45 - 0.375) * 0.3048
        self.assertAlmostEqual(edit["d"], 1.2)
        self.assertLess(edit["y"] + edit["d"], rear_face)
        self.assertGreater(edit["y"], 64.6 * 0.3048)  # still on the shower wall

    def test_master_vanity_stays_clear_of_the_window(self):
        edit = config("1-kanal")["fixtureEdits"]["first/mb-basin"]
        self.assertLess(edit["y"] + edit["d"], 77.8 * 0.3048)  # the vent window starts at 77.8 ft
        self.assertGreater(edit["y"], 73.45 * 0.3048)  # past the jog into the dressing area

    def test_bath1_vanity_clears_the_wc_and_the_wardrobe(self):
        edit = config("1-kanal")["fixtureEdits"]["ground/b1-basin"]
        self.assertGreater(edit["x"], 6.35 * 0.3048 + 0.45)  # the WC's side, plus room to stand
        self.assertLess(edit["x"] + edit["w"], 15.4 * 0.3048)

    def test_outlines(self):
        import math
        rr = fitout.rounded_rect(0, 1, 0, 2, 0.3, 0.1)
        self.assertAlmostEqual(min(p[0] for p in rr), 0)
        self.assertAlmostEqual(max(p[1] for p in rr), 2)
        fr = fitout.front_rounded(0, 1.6, 0, 0.55, 0.22)
        self.assertEqual(fr[:2], [(0, 0), (1.6, 0)])  # square against the wall
        self.assertAlmostEqual(max(p[1] for p in fr), 0.55)
        eg = fitout.egg(0, 0, 0.3, 0.42)
        top = [p for p in eg if p[1] > 0.3]
        bottom = [p for p in eg if p[1] < -0.3]
        self.assertLess(max(abs(p[0]) for p in top), max(abs(p[0]) for p in bottom))  # narrower at the top
        flutes = fitout.along_outline(fr, 0.03, skip_back=True)
        self.assertTrue(all(p[1] > -1e-9 for p in flutes))
        self.assertGreater(len(flutes), 50)
        self.assertEqual(len(fitout.circle(0, 0, 1)), 64)


if __name__ == "__main__":
    unittest.main()
