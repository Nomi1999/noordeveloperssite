"""The 1 Kanal client's fourth round (24 Dec 2026): glass kitchen units, lacquered wardrobes, the steel spiral stair,
Bath 2's stone vanity and dressing room 3's terrace door; and proof that none of it reaches the other houses.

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
from noor_render import fitout, joinery, loader, spiral  # noqa: E402

DESIGN = loader.load("1-kanal")
OTHERS = ("5-marla", "10-marla", "2-kanal")


def config(slug):
    with open(os.path.join(RENDER, "shots", f"{slug}-interior.json"), encoding="utf-8") as f:
        return json.load(f)


def specs(cfg):
    return list(cfg["roomTypes"].values()) + list(cfg.get("rooms", {}).values())


def level(lid):
    return next(lv for lv in DESIGN["levels"] if lv["id"] == lid)


def overlaps(boxes, eps=1e-6):
    """Pairs of boxes (part, s0, s1, o0, o1, z0, z1) that share a volume."""
    out = []
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            if all(min(a[k + 1], b[k + 1]) - max(a[k], b[k]) > eps for k in (1, 3, 5)):
                out.append((a, b))
    return out


class GlassUnits(unittest.TestCase):
    def test_nothing_overlaps_and_all_stays_inside(self):
        for run in (0.45, 1.1, 1.96):
            for top in (2.3, 3.3):
                boxes = joinery.glass_units(0.0, run, 0.33, 1.45, top)
                self.assertEqual(overlaps(boxes), [], (run, top))
                for _, s0, s1, o0, o1, z0, z1 in boxes:
                    self.assertTrue(s0 < s1 and o0 < o1 and z0 < z1)
                    self.assertTrue(s0 >= -1e-9 and s1 <= run + 1e-9 and o0 >= 0 and o1 <= 0.33 + 1e-9)
                    self.assertTrue(z0 >= 1.45 - 1e-9 and z1 <= top + 1e-9)
                parts = {b[0] for b in boxes}
                self.assertEqual(parts, {"unit", "gframe", "pane", "shelf", "cabled"})


def _area(poly):
    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1])) / 2


def _apart(p, q, eps=1e-6):
    """Two convex polygons share no area: some edge of one has the whole of the other outside it."""
    for a, b in ((p, q), (q, p)):
        a = a if _area(a) > 0 else a[::-1]
        for (x0, y0), (x1, y1) in zip(a, a[1:] + a[:1]):
            size = math.hypot(x1 - x0, y1 - y0)
            if all(((x1 - x0) * (y - y0) - (y1 - y0) * (x - x0)) / size < eps for x, y in b):
                return True
    return False


class KitchenCorner(unittest.TestCase):
    """The big kitchen's third wall of cabinets, as the maintainer saved it in the three.js model."""
    cfg = config("1-kanal")
    corner = cfg["fixtureEdits"]["ground/k-counter-rear"]["upperCorner"]

    def test_the_angled_unit_overlaps_nothing(self):
        for z0, z1 in ((1.45, 2.51), (2.51, 3.0)):
            made = joinery.corner_unit(self.corner["along"], self.corner["out"], 0.33, z0, z1)
            for i, (_, p, a0, a1) in enumerate(made):
                self.assertGreater(abs(_area(p)), 0)
                self.assertTrue(z0 - 1e-9 <= a0 < a1 <= z1 + 1e-9)
                for _, q, b0, b1 in made[i + 1:]:
                    if min(a1, b1) - max(a0, b0) > 1e-6:
                        self.assertTrue(_apart(p, q))

    def test_the_cabinets_run_right_up_to_the_window(self):
        window = next(o for o in level("ground")["openings"] if o["id"] == "kitchen-side")
        column = next(c for c in level("ground")["columns"] if c["ref"] == "A2")
        start = max(window["from"][1], column["y"] + column["d"])  # the window is trimmed clear of the column
        gap = start - (self.corner["at"][1] + 0.018 + self.corner["to"])
        self.assertTrue(0 <= gap < 0.006, gap)

    def test_the_two_doors_on_the_window_wall_cannot_meet(self):
        """The angled door stands open from the corner unit's end; the next door swings from the window."""
        c = self.corner
        a, b = c["along"] - 0.33, c["out"] - 0.33
        reach = c["to"] - c["out"]
        clear = reach * b / math.hypot(a, b)  # from the window-side hinge to the open angled door
        self.assertLess(reach - c["post"], clear)

    def test_the_fronts_under_the_counter_do_not_overlap(self):
        for fid in ("k-counter-side", "k-counter-rear"):
            fronts = self.cfg["fixtureEdits"][f"ground/{fid}"]["fronts"]
            self.assertTrue(all(s0 < s1 for s0, s1, _ in fronts))
            self.assertTrue(all(p[1] <= q[0] + 1e-9 for p, q in zip(fronts, fronts[1:])))


class Wardrobes(unittest.TestCase):
    def test_glass_runs_the_whole_width(self):
        """The maintainer's note on the first previews: no plain slabs beside the glass."""
        for length in (2.286, 1.95):
            boxes, _ = joinery.wardrobe(length, 0.42, 0.0, 3.2, [], fitout.door_runs(length, [], filler=0.025))
            panes = sorted((b[1], b[2]) for b in boxes if b[0] == "pane")
            self.assertLess(panes[0][0], 0.03)
            self.assertGreater(panes[-1][1], length - 0.03)
            for (_, e), (s, _) in zip(panes, panes[1:]):
                self.assertLess(s - e, 0.05)
            faces = [b for b in boxes if b[0] == "lacquer" and b[4] > 0.417 and b[5] < 2.4]
            self.assertEqual(faces, [])

    def test_nothing_overlaps(self):
        for length, blocked in ((2.286, []), (1.95, []), (2.4, [(0.0, 0.5)]), (2.0, [])):
            boxes, rails = joinery.wardrobe(length, 0.42, 0.0, 3.2, blocked, fitout.door_runs(length, blocked))
            self.assertEqual(overlaps(boxes), [], length)
            self.assertTrue(rails)
            for _, s0, s1, o0, o1, z0, z1 in boxes:
                self.assertTrue(s0 < s1 and o0 < o1 and z0 < z1)
                self.assertTrue(s0 >= -1e-9 and s1 <= length + 1e-9 and z1 <= 3.2 + 1e-9)

    def test_every_cupboard_of_the_five_bath_suites_has_it(self):
        cfg = config("1-kanal")
        for lid in ("ground", "first"):
            for f in level(lid)["fixtures"]:
                if f["type"] != "wardrobe":
                    continue
                c = (f["x"] + f["w"] / 2, f["y"] + f["d"] / 2)
                room = next(r for r in level(lid)["rooms"] if _inside(c, r["outline"]))
                self.assertIn("wardrobeDesign", cfg["rooms"][f"{lid}/{room['id']}"], f["id"])

    def test_each_suite_has_its_own_colour(self):
        rooms = config("1-kanal")["rooms"]
        colours = [s["wardrobeDesign"]["lacquer"] for s in rooms.values() if "wardrobeDesign" in s]
        self.assertEqual(len(colours), 5)
        self.assertEqual(len(set(colours)), 5)


def _inside(p, poly):
    hit = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > p[1]) != (y1 > p[1]) and p[0] < (x1 - x0) * (p[1] - y0) / (y1 - y0) + x0:
            hit = not hit
    return hit


class RoofStair(unittest.TestCase):
    st = next(s for s in level("first")["stairs"] if s["id"] == "roof-stair")
    sp = spiral.Spiral(st)

    def test_it_climbs_one_and_a_half_turns_to_the_roof(self):
        roof = level("roof")["elevation"] if "elevation" in level("roof") else self.st["landing"]["top"]
        self.assertAlmostEqual(self.sp.count * self.sp.step, 3 * math.pi, places=3)
        self.assertAlmostEqual(self.sp.top, self.st["landing"]["top"], places=3)
        self.assertAlmostEqual(self.sp.top, roof, places=3)

    def test_the_last_tread_ends_at_the_landing(self):
        x, y = self.sp.at(self.sp.r, self.sp.angle(self.sp.count))
        land = self.st["landing"]
        self.assertAlmostEqual(x, land["x"], places=3)
        self.assertAlmostEqual(y, land["y"], places=3)

    def test_headroom_between_the_turns(self):
        turn = 2 * math.pi / self.sp.step * self.sp.riser
        self.assertGreater(turn - self.sp.tread, 2.05)

    def test_the_rail_keeps_its_height_and_bars_stand_on_the_band(self):
        rail = self.sp.handrail()
        self.assertTrue(all(b[2] > a[2] for a, b in zip(rail, rail[1:])))
        for x, y, z0, z1 in self.sp.balusters():
            self.assertAlmostEqual(math.hypot(x - self.sp.c[0], y - self.sp.c[1]), self.sp.r - self.sp.band / 2)
            self.assertAlmostEqual(z1 - z0, spiral.GUARD - spiral.BAND_UP + 0.01)

    def test_it_stands_clear_of_the_sliding_door(self):
        door = next(o for o in level("first")["openings"] if o["id"] == "stair-terrace-door")
        self.assertGreater(door["from"][0] - (self.st["x"] + self.st["w"]), 0.8)

    def test_it_is_built_in_steel(self):
        self.assertTrue(config("1-kanal")["outdoorStairs"]["roof-stair"]["steel"])


class Finishes(unittest.TestCase):
    cfg = config("1-kanal")

    def test_both_kitchens_match_the_photo(self):
        for key in ("kitchen", "back-kitchen"):
            spec = self.cfg["roomTypes"][key]
            self.assertEqual(spec["upperStyle"], "glass")
            self.assertEqual(spec["fronts"], "slab")
            self.assertEqual(spec["joinery"]["counter"], "kitchen-marble")
        self.assertEqual(self.cfg["roomTypes"]["kitchen"]["waterfall"], "panel")  # stone on top only
        self.assertEqual(self.cfg["roomTypes"]["kitchen"]["tallStyle"], "glass")

    def test_khaki_tile_is_only_on_bath_2s_wc_and_shower_wall(self):
        zones = self.cfg["rooms"]["ground/bath2"]["wallTileZones"]
        self.assertEqual(zones, [{"wall": "rear", "key": "khaki-weave"}])

    def test_every_named_finish_exists(self):
        pal = self.cfg["palette"]
        known = {**pal["paints"], **pal["stones"], **pal["woods"]}
        for spec in specs(self.cfg):
            for key in list(spec.get("joinery", {}).values()) + list(spec.get("wardrobeDesign", {}).values()):
                self.assertIn(key, known)
        for s in pal["stones"].values():
            if s.get("kind") == "image":
                self.assertTrue(os.path.exists(os.path.join(RENDER, "textures", s["file"])))

    def test_dressing_room_3_opens_to_the_terrace(self):
        first = level("first")
        self.assertFalse(any(f["id"] == "d3-wardrobe-b" for f in first["fixtures"]))
        self.assertTrue(any(f["id"] == "d3-wardrobe-a" for f in first["fixtures"]))
        self.assertEqual(next(o for o in first["openings"] if o["id"] == "dress-terrace-door")["material"], "glass-clear")
        self.assertIn("first/dress-terrace-door", self.cfg["terraceSliders"])

    def test_no_other_house_uses_any_of_it(self):
        for slug in OTHERS:
            cfg = config(slug)
            self.assertNotIn("wallEnds", cfg)
            self.assertNotIn("coverPanels", cfg)
            self.assertNotIn("paints", cfg["palette"])
            for spec in specs(cfg):
                for key in ("upperStyle", "tallStyle", "splashCorner", "upperSplit", "joinery", "wardrobeDesign"):
                    self.assertNotIn(key, spec, slug)
            self.assertFalse(any(s.get("steel") for s in cfg.get("outdoorStairs", {}).values()), slug)
            for lv in loader.load(slug)["levels"]:
                self.assertFalse(any(o["type"] == "door" and (o["material"] or "").startswith("glass-") for o in lv["openings"]), slug)
                self.assertFalse(any("landing" in s for s in lv["stairs"]), slug)


if __name__ == "__main__":
    unittest.main()
