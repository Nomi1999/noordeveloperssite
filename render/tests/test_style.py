"""The 5 Marla config must build exactly as before the 1 Kanal style switches: every switch at its default.

Run with plain Python (no Blender): python -m unittest discover render/tests
"""

import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from noor_render import style  # noqa: E402

SHOTS = os.path.join(os.path.dirname(HERE), "shots")


def config(slug):
    with open(os.path.join(SHOTS, f"{slug}-interior.json"), encoding="utf-8") as f:
        return json.load(f)


class FiveMarlaUnchanged(unittest.TestCase):
    cfg = config("5-marla")

    def specs(self):
        yield from self.cfg["roomTypes"].items()
        yield from self.cfg.get("rooms", {}).items()

    def test_style_choices_default_everywhere(self):
        self.assertNotIn("style", self.cfg)
        for name, spec in self.specs():
            for key, default in style.STYLE.items():
                self.assertEqual(style.choice(self.cfg, spec, key), default, f"{name}: {key}")

    def test_design_wide_switches_are_off(self):
        for key in style.GLOBAL:
            self.assertNotIn(key, self.cfg, key)

    def test_no_room_switches_on_a_new_element(self):
        for name, spec in self.specs():
            for key in style.ROOM_OFF:
                self.assertNotIn(key, spec, f"{name}: {key}")
            self.assertNotIn(spec.get("ceiling", "flat"), style.NEW_CEILINGS, name)
            self.assertNotIn(spec.get("featureKind", "fluted"), style.NEW_FEATURES, name)
            self.assertNotEqual(spec.get("wallTile"), "full", name)

    def test_palette_and_lights_name_nothing_new(self):
        for key in style.PALETTE_OFF:
            self.assertNotIn(key, self.cfg["palette"], key)
        for key in style.LIGHTS_OFF:
            self.assertNotIn(key, self.cfg["lights"], key)


class OneKanalStyle(unittest.TestCase):
    cfg = config("1-kanal")
    types = {"stair-hall", "drawing", "powder-room", "dining", "kitchen", "corridor", "tv-lounge", "back-kitchen", "bathroom",
             "bedroom", "dressing", "other", "master-bedroom", "family-lounge", "study", "terrace", "washroom"}

    def test_every_room_type_has_an_entry(self):
        self.assertEqual(self.types - set(self.cfg["roomTypes"]), set())

    def test_switches_the_new_style_on(self):
        spec = self.cfg["roomTypes"]["bathroom"]
        for key, want in (("doors", "flush"), ("skirting", "shadow-gap"), ("wc", "wall-hung"), ("vanityStyle", "floating"),
                          ("shower", "rain"), ("cabinetry", "handleless")):
            self.assertEqual(style.choice(self.cfg, spec, key), want, key)
        self.assertTrue(self.cfg["voids"])


class WindowsClearOfColumns(unittest.TestCase):
    """fixups.clear_columns: the 1 Kanal kitchen window ran into column A2; the 5 Marla has nothing to trim."""

    def test_kitchen_window_starts_at_the_column(self):
        from noor_render import fixups, loader
        design = loader.load("1-kanal")
        self.assertIn("kitchen-side", fixups.clear_columns(design))
        ground = design["levels"][0]
        op = next(o for o in ground["openings"] if o["id"] == "kitchen-side")
        col = next(c for c in ground["columns"] if c["ref"] == "A2")
        self.assertAlmostEqual(op["from"][1], col["y"] + col["d"], places=6)
        fill = [w for w in ground["walls"] if w["part"] == "solid" and w["wall"] == op["wall"]
                and abs(w["to"][1] - op["from"][1]) < 1e-6 and abs(w["from"][1] - loader.FT * 45) < 1e-6]
        self.assertEqual(len(fill), 1)

    def test_bath_vents_leave_no_slit_beside_the_column(self):
        """A trim thinner than the finishes' smallest piece lengthens the wall beside it; a filler that thin is dropped."""
        from noor_render import fixups, loader
        design = loader.load("1-kanal")
        fixups.clear_columns(design)
        for level, vent in ((design["levels"][0], "bath-vent"), (design["levels"][1], "bath3-vent")):
            op = next(o for o in level["openings"] if o["id"] == vent)
            solid = [w for w in level["walls"] if w["wall"] == op["wall"] and w["part"] == "solid"]
            self.assertTrue(any(abs(w["from"][1] - op["to"][1]) < 1e-6 for w in solid), vent)
            self.assertFalse([w for w in solid if abs(w["to"][1] - w["from"][1]) < fixups.SLIVER])

    def test_five_marla_untouched(self):
        from noor_render import fixups, loader
        self.assertEqual(fixups.clear_columns(loader.load("5-marla")), [])


def image_finishes(cfg):
    """Every finish in a config laid from a tile photo (kind "image"), as (where, spec)."""
    pal = cfg.get("palette", {})
    out = [(f"floors.{k}", f) for k, f in pal.get("floors", {}).items() if f.get("kind") == "image"]
    out += [(f"wallTiles.{k}", f) for k, f in cfg.get("wallTiles", {}).items() if f.get("kind") == "image"]
    if pal.get("stairTread", {}).get("kind") == "image":
        out.append(("stairTread", pal["stairTread"]))
    return out


class TilePhotos(unittest.TestCase):
    """Finishes laid from the developer's tile photos: their files exist, and only the 1 Kanal uses any."""

    def test_every_image_finish_names_a_committed_texture(self):
        textures = os.path.join(os.path.dirname(HERE), "textures")
        for slug in ("1-kanal", "5-marla", "10-marla", "2-kanal"):
            if not os.path.exists(os.path.join(SHOTS, f"{slug}-interior.json")):
                continue
            for where, spec in image_finishes(config(slug)):
                self.assertTrue(os.path.exists(os.path.join(textures, spec["file"])), f"{slug} {where}: {spec['file']}")

    def test_other_houses_use_none(self):
        for slug in ("5-marla", "10-marla"):
            cfg = config(slug)
            self.assertEqual(image_finishes(cfg), [], slug)
            self.assertNotIn("glazedDoors", cfg, slug)
            for spec in list(cfg["roomTypes"].values()) + list(cfg.get("rooms", {}).values()):
                self.assertNotIn("wallTileBehindWc", spec, slug)

    def test_one_kanal_rooms_name_real_finishes(self):
        cfg = config("1-kanal")
        floors, tiles = cfg["palette"]["floors"], cfg["wallTiles"]
        for name, spec in list(cfg["roomTypes"].items()) + list(cfg["rooms"].items()):
            if "floor" in spec:
                self.assertIn(spec["floor"], floors, name)
            for key in ("wallTileKey", "wallTileBehindWc"):
                if key in spec:
                    self.assertIn(spec[key], tiles, f"{name}: {key}")


class WcFacing(unittest.TestCase):
    def test_facing_follows_back(self):
        from noor_render import fitout
        fx = {"x": 1.0, "y": 2.0, "w": 0.4, "d": 0.6}
        self.assertEqual(fitout.facing(dict(fx, back="front")), ((0.0, 1.0), (1.0, 2.0)))
        self.assertEqual(fitout.facing(dict(fx, back="rear")), ((0.0, -1.0), (1.0, 2.6)))
        self.assertEqual(fitout.facing(dict(fx, back="left")), ((1.0, 0.0), (1.0, 2.0)))
        self.assertEqual(fitout.facing(dict(fx, back="right")), ((-1.0, 0.0), (1.4, 2.0)))


class GlazedDoors(unittest.TestCase):
    """fixups.glaze_doors on the 1 Kanal export: the lounge, drawing and dining doors and their glass side panels, as the
    developer's drawings lay them out."""

    def setUp(self):
        from noor_render import fixups, loader
        self.FT = loader.FT
        self.design = loader.load("1-kanal")
        self.runs = fixups.glaze_doors(self.design, config("1-kanal")["glazedDoors"])
        self.ground = self.design["levels"][0]

    def ft(self, runs):
        return [(kind, round(s0 / self.FT, 2), round(s1 / self.FT, 2)) for kind, s0, s1 in runs]

    def test_runs(self):
        # s from each door's original `from` point, in feet: a 5 ft section centred on the opening, panels beside it
        self.assertEqual(self.ft(self.runs["ground/lounge-door"]), [("post", -1.23, -0.5), ("door", -0.5, 4.5), ("glass", 4.5, 9.91)])
        self.assertEqual(self.ft(self.runs["ground/drawing-door"]), [("glass", -5.75, -0.5), ("door", -0.5, 4.5), ("glass", 4.5, 7.0)])
        self.assertEqual(self.ft(self.runs["ground/dining-door"]), [("door", 0.0, 5.0), ("glass", 5.0, 9.5)])

    def test_wall_comes_out_under_the_head_only(self):
        for wall, (lo, hi) in (("lobby-rear-a", (20.875, 32.0125)), ("drawing-wall", (23.55, 36.3)), ("dining-wall", (30.1, 39.6))):
            axis = 0 if wall == "lobby-rear-a" else 1
            for w in self.ground["walls"]:
                if w["wall"] != wall:
                    continue
                a, b = sorted((w["from"][axis] / self.FT, w["to"][axis] / self.FT))
                inside = a > lo - 1e-3 and b < hi + 1e-3
                if w["part"] == "solid":
                    self.assertTrue(b <= lo + 1e-3 or a >= hi - 1e-3, f"{wall}: solid piece {a:.3f}-{b:.3f} left in the run")
                elif inside:
                    self.assertAlmostEqual(w["bottom"] / self.FT, 9.5, places=6)

    def test_openings(self):
        ops = {o["id"]: o for o in self.ground["openings"]}
        self.assertTrue(ops["lounge-door"]["glazed"])
        self.assertFalse(ops["lounge-door-start"]["glass"])
        self.assertEqual([round(c / self.FT, 3) for c in ops["drawing-door-start"]["from"]], [35.05, 23.55])
        self.assertNotIn("dining-door-start", ops)

    def test_first_floor_lounge_fills_its_opening(self):
        # no side panel: the glass door takes the plan's 6 ft opening and no wall comes out
        from noor_render import loader
        self.assertEqual(self.ft(self.runs["first/lounge-door"]), [("door", 0.0, 6.0)])
        first, plain = self.design["levels"][1], loader.load("1-kanal")["levels"][1]
        op = next(o for o in first["openings"] if o["id"] == "lounge-door")
        self.assertTrue(op["glazed"])
        self.assertFalse([o for o in first["openings"] if o["type"] == "screen"])
        solid = lambda lv: sorted((w["wall"], *w["from"], *w["to"]) for w in lv["walls"] if w["part"] == "solid")  # noqa: E731
        for a, b in zip(solid(first), solid(plain)):
            self.assertEqual(a[0], b[0])
            for x, y in zip(a[1:], b[1:]):
                self.assertAlmostEqual(x, y, places=6)

    def test_five_marla_has_none(self):
        self.assertNotIn("glazedDoors", config("5-marla"))


class KitchenAndBath2(unittest.TestCase):
    """The render-only changes from the developer's kitchen and Bath 2 drawings: the kitchen's sliding door opening and
    the fittings changed through fixtureEdits; the site's plan data is not touched."""

    def setUp(self):
        from noor_render import fixups, loader
        self.FT = loader.FT
        self.design = loader.load("1-kanal")
        cfg = config("1-kanal")
        self.slid = fixups.slide_doors(self.design, cfg["slidingDoors"])
        self.edits = fixups.edit_fixtures(self.design, cfg["fixtureEdits"])
        self.ground = self.design["levels"][0]

    def test_slider_spans_seven_feet_clear_of_the_walls(self):
        op = next(o for o in self.ground["openings"] if o["id"] == "kitchen-lounge-door")
        ys = sorted(c[1] / self.FT for c in (op["from"], op["to"]))
        self.assertAlmostEqual(ys[0], 46.85, places=2)
        self.assertAlmostEqual(ys[1], 53.9, places=2)
        self.assertEqual(op["slider"]["open"], "start")
        for w in self.ground["walls"]:
            if w["wall"] == "kitchen-wall" and w["part"] == "solid":
                a, b = sorted((w["from"][1] / self.FT, w["to"][1] / self.FT))
                self.assertTrue(b <= 46.85 + 1e-3 or a >= 53.9 - 1e-3, f"solid piece {a:.2f}-{b:.2f} left in the slider")

    def test_fixtures(self):
        self.assertEqual(sorted(self.edits["added"]), ["k-return", "k-tall"])
        self.assertEqual(self.edits["removed"], [])
        fx = {f["id"]: f for f in self.ground["fixtures"]}
        tall = fx["k-tall"]
        self.assertAlmostEqual(sum(w for _, w in tall["units"]), tall["w"], places=3)
        self.assertEqual(tall["bottom"], fx["k-sink"]["bottom"])
        # the sink run reaches the tall bank's face, and the vanity spans the recess between the piers
        self.assertAlmostEqual((fx["k-counter-side"]["y"] + fx["k-counter-side"]["d"]) / self.FT, 53.95, places=2)
        self.assertAlmostEqual(fx["b2-basin"]["d"] / self.FT, 5.65, places=2)

    def test_every_hinged_outside_door_but_the_main_one_follows_the_room_doors(self):
        from noor_render import fixups, loader
        d = loader.load("1-kanal")
        fixups.outside_room_doors(d, config("1-kanal")["roomDoors"]["outside"])
        plain = [o["id"] for lv in d["levels"] for o in lv["openings"] if o["type"] in ("door", "double-door")
                 and next(w["kind"] for w in lv["walls"] if w["wall"] == o["wall"]) == "exterior" and not o.get("roomDoor")]
        self.assertEqual(plain, ["main-door"])

    def test_plan_data_unchanged(self):
        with open(os.path.join(os.path.dirname(HERE), "data", "1-kanal.json"), encoding="utf-8") as f:
            raw = json.load(f)
        ids = {f["id"] for f in raw["levels"][0]["fixtures"]}
        self.assertNotIn("k-tall", ids)

    def test_bath2_blocks_name_known_slabs(self):
        cfg = config("1-kanal")
        b2 = cfg["rooms"]["ground/bath2"]
        for b in b2["tiledBlocks"]:
            self.assertIn(b["wall"], ("left", "right", "front", "rear"))
            self.assertTrue(b.get("led") or b["key"] in cfg["wallTiles"], b)
        for z in b2["wallTileZones"] + cfg["rooms"]["ground/dress2"]["wallTileZones"]:
            self.assertIn(z["key"], cfg["wallTiles"])

    def test_other_houses_have_none(self):
        for slug in ("5-marla", "10-marla"):
            cfg = config(slug)
            for key in ("roomDoors", "slidingDoors", "fixtureEdits", "glazedFinish", "toilet"):
                self.assertNotIn(key, cfg)
            for spec in list(cfg.get("roomTypes", {}).values()) + list(cfg.get("rooms", {}).values()):
                for key in ("wallTileZones", "tiledBlocks", "showerFurring"):
                    self.assertNotIn(key, spec)


class ThirdRound(unittest.TestCase):
    """The maintainer's 2026-12-11 changes: dark glass door frames, the first-floor bedroom tile and the modelled WC."""

    def setUp(self):
        self.cfg = config("1-kanal")

    def test_glass_door_frames_match_the_room_doors(self):
        self.assertEqual(self.cfg["glazedFinish"], self.cfg["roomDoors"]["finish"])
        self.assertIn(self.cfg["glazedFinish"], self.cfg["palette"]["woods"])

    def test_first_floor_bedrooms_take_the_bedroom_tile(self):
        rooms = self.cfg["rooms"]
        for room in ("bed3", "dress3", "bed4", "master"):
            self.assertEqual(rooms[f"first/{room}"]["floor"], "bedroom-grey")
        self.assertEqual(self.cfg["palette"]["floors"]["bedroom-grey"]["size"], [0.914, 1.829])  # 36 x 72 in
        self.assertNotIn("ground/bed1", rooms)  # the ground floor bedrooms keep their oak

    def test_toilet_model_is_a_wall_hung_pan_in_metres(self):
        import numpy as np
        with np.load(os.path.join(os.path.dirname(HERE), "models", self.cfg["toilet"]["model"])) as d:
            width, length, height = d["size"]
            self.assertTrue(0.34 < width < 0.4 and 0.5 < length < 0.58 and 0.33 < height < 0.42)
            self.assertAlmostEqual(float(d["lo"][1]), 0.0, places=4)  # its flat back is the wall's face
            self.assertLess(int(d["faces"].max()), len(d["verts"]))
        seat = self.cfg["toilet"]["clear"] + height
        self.assertTrue(0.4 < seat < 0.46)


if __name__ == "__main__":
    unittest.main()
