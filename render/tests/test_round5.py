"""The 1 Kanal client's fifth round (25 Dec 2026): spotlight ceilings, unlit kitchen cabinets, the ring chandelier over
the stair, bigger rear windows and a wider terrace door; and proof that none of it reaches the other houses.

Run with plain Python (no Blender): python -m unittest discover -s render/tests
"""

import json
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
RENDER = os.path.dirname(HERE)
sys.path.insert(0, RENDER)
from noor_render import fitout, wallclip, loader, ring_chandelier as rc  # noqa: E402

DESIGN = loader.load("1-kanal")
FT = loader.FT


def config(slug):
    with open(os.path.join(RENDER, "shots", f"{slug}-interior.json"), encoding="utf-8") as f:
        return json.load(f)


CFG = config("1-kanal")


def level(lid):
    return next(lv for lv in DESIGN["levels"] if lv["id"] == lid)


def opening(lid, oid):
    return next(o for o in level(lid)["openings"] if o["id"] == oid)


class Chandelier(unittest.TestCase):
    pd = CFG["stairPendant"]
    st = next(s for s in level("ground")["stairs"] if s["id"] == "stair")
    top = level("roof")["slab"]["bottom"]
    rings, wires = rc.layout(st["bottom"] + pd["low"], top - 0.045, pd["count"], pd["diameter"], pd["smallest"], pd["gap"])

    def test_nine_rings_taper_downward_and_never_touch(self):
        self.assertEqual(len(self.rings), 9)
        for (z0, r0), (z1, r1) in zip(self.rings, self.rings[1:]):
            self.assertGreater(z0 - (z1 + rc.HEIGHT), 0.15)
            self.assertGreater(r0, r1)

    def test_seven_feet_of_headroom(self):
        self.assertGreater(rc.headroom(self.rings, self.pd["at"], self.st["steps"]), 2.13)

    def test_it_hangs_over_the_lower_flight_clear_of_wall_and_upper_flight(self):
        flight = self.st["steps"][0]
        y, r = self.pd["at"][1], self.rings[0][1]
        self.assertGreater(y - r - flight["y"], 0.1)
        self.assertGreater(flight["y"] + flight["d"] - (y + r), 0.1)

    def test_wires_pass_inside_the_rings_above(self):
        for k in range(len(self.rings)):
            for (x0, y0, z0), (x1, y1, z1) in self.wires[k * rc.WIRES:(k + 1) * rc.WIRES]:
                for z, r in self.rings[:k]:
                    t = (z - z0) / (z1 - z0)
                    self.assertLess(math.hypot(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t), r - rc.DEPTH)


class Ceilings(unittest.TestCase):
    def test_no_strips_and_every_room_has_spots(self):
        self.assertIs(CFG["ceilingStrips"], False)
        for key, spec in CFG["roomTypes"].items():
            if spec.get("ceiling") != "none":
                self.assertGreater(spec.get("downlightSpacing", 0), 0, key)
        for key, spec in CFG["rooms"].items():
            self.assertGreater(spec.get("downlightSpacing", 1), 0, key)


    def test_a_spot_moves_clear_of_a_cupboard(self):
        self.assertEqual(fitout.clear_of((1.0, 1.0), [(0.9, 0.0, 0.6, 3.0)], 0.35), (0.55, 1.0))
        self.assertEqual(fitout.clear_of((0.2, 1.0), [(0.9, 0.0, 0.6, 3.0)], 0.35), (0.2, 1.0))


    def test_a_ceiling_joins_the_next_one_only_where_no_wall_reaches_it(self):
        spans = [(0.0, 1.0, 3.0), (1.0, 2.0, 2.0)]  # a full wall, a low one, then nothing
        self.assertEqual(wallclip.open_runs(4.0, spans, 3.0), [(1.0, 4.0)])
        self.assertEqual(wallclip.open_runs(4.0, spans, 3.0, [(3.0, 4.0)]), [(1.0, 3.0)])
        self.assertEqual(wallclip.open_runs(1.0, spans, 3.0), [])
        wall, corner, reflex = (False, False), (True, False), (True, True)
        self.assertEqual(wallclip.join_corners([(0.0, 4.0)], 4.0, wall, corner, 0.02), [(0.02, 4.0)])
        self.assertEqual(wallclip.join_corners([(0.0, 4.0)], 4.0, reflex, reflex, 0.02), [(-0.02, 4.02)])


class Kitchens(unittest.TestCase):
    def test_all_three_match(self):
        for spec in (CFG["roomTypes"]["kitchen"], CFG["roomTypes"]["back-kitchen"], CFG["rooms"]["first/kitchenette"]):
            self.assertEqual((spec["upperStyle"], spec["fronts"], spec["cabinetLights"]), ("glass", "slab", False))
            self.assertEqual(spec["joinery"], {"base": "taupe", "upper": "taupe", "counter": "kitchen-marble"})


class Openings(unittest.TestCase):
    def width(self, o):
        return math.dist(o["from"], o["to"]) / FT

    def test_the_two_rear_windows_match_bedroom_1s(self):
        want = opening("ground", "bed1-side")
        for lid, oid in (("ground", "bed2-rear"), ("first", "master-rear")):
            got = opening(lid, oid)
            self.assertAlmostEqual(self.width(got), self.width(want), places=3)
            for end in ("bottom", "top"):
                self.assertAlmostEqual(got[end] - level(lid)["elevation"], want[end] - level("ground")["elevation"], places=4)
            self.assertAlmostEqual((got["from"][0] + got["to"][0]) / 2 / FT, 31.6, places=2)

    def test_the_terrace_door_is_wider(self):
        self.assertAlmostEqual(self.width(opening("first", "dress-terrace-door")), 3.5, places=3)


class OtherHouses(unittest.TestCase):
    def test_none_uses_any_of_it(self):
        for slug in ("5-marla", "10-marla", "2-kanal"):
            cfg = config(slug)
            for key in ("ceilingStrips", "openSeams", "spotTrim", "stairPendant", "reflections"):
                self.assertNotIn(key, cfg, slug)
            self.assertFalse({"spotArea", "fill"} & set(cfg["lights"]), slug)
            for spec in list(cfg["roomTypes"].values()) + list(cfg.get("rooms", {}).values()):
                self.assertNotIn("cabinetLights", spec, slug)
                self.assertNotIn("spotPower", spec, slug)


if __name__ == "__main__":
    unittest.main()
