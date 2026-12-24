"""Corrections to a design export for the walkthrough only (no Blender needed, so plain Python can test them).

They change the scene a panorama is rendered from, never the export, the floor plans or the exterior shots.
"""

import math


SLIVER = 0.01  # m: interior._unique_runs skips wall pieces shorter than this


def _stretch(level, wall, old, new):
    """Move the end of `wall`'s solid piece that stands at plan point `old` to `new`; False if none ends there."""
    for w in level["walls"]:
        if w["wall"] == wall and w["part"] == "solid":
            for end in ("from", "to"):
                if math.dist(w[end], old) < 1e-6:
                    w[end] = new
                    return True
    return False


def clear_columns(design):
    """A window the export runs into a structural column (the 1 Kanal kitchen's side window starts 0.11 m before
    column A2, so the column stands inside it) is trimmed to start or end at the column's face. The wall the window
    gave up is filled with a solid piece from the sill's foot to the lintel's head. Returns the trimmed window ids."""
    trimmed = []
    for level in design["levels"]:
        columns = level.get("columns", [])
        for op in level["openings"]:
            if op["type"] != "window":
                continue
            (ax, ay), (bx, by) = op["from"], op["to"]
            length = math.hypot(bx - ax, by - ay)
            if length < 1e-6:
                continue
            ux, uy = (bx - ax) / length, (by - ay) / length
            s0, s1 = 0.0, length
            for c in columns:
                if c["top"] <= op["bottom"] or c["bottom"] >= op["top"]:
                    continue
                corners = [(c["x"] + dx, c["y"] + dy) for dx in (0, c["w"]) for dy in (0, c["d"])]
                along = [(px - ax) * ux + (py - ay) * uy for px, py in corners]
                across = [(py - ay) * ux - (px - ax) * uy for px, py in corners]
                half = op["thickness"] / 2
                if min(across) >= half or max(across) <= -half:
                    continue  # beside the wall, not in it
                c0, c1 = min(along), max(along)
                if c1 <= s0 + 1e-6 or c0 >= s1 - 1e-6:
                    continue
                if c0 - s0 <= s1 - c1:  # nearer the start: the window starts at the column's far face
                    s0 = max(s0, c1)
                else:
                    s1 = min(s1, c0)
            if s0 < 1e-6 and s1 > length - 1e-6:
                continue
            if s1 - s0 < 0.3:
                continue  # a column filling the window is a design question, not a trim
            pieces = [w for w in level["walls"] if w.get("opening") == op["id"]]
            point = lambda s: [ax + ux * s, ay + uy * s]  # noqa: E731
            for a, b in ((0.0, s0), (s1, length)):
                if b - a > 1e-6 and pieces:
                    if b - a < SLIVER:
                        # too thin for the finishes, which skip pieces this small and would leave a slit (1 Kanal Bath 1):
                        # the wall beside the window runs on to the column instead
                        old, new = (point(0.0), point(b)) if a < 1e-6 else (point(length), point(a))
                        if _stretch(level, pieces[0]["wall"], old, new):
                            continue
                    fill = dict(pieces[0], part="solid", opening=None, **{"from": point(a), "to": point(b)})
                    fill["bottom"] = min(w["bottom"] for w in pieces)
                    fill["top"] = max(w["top"] for w in pieces)
                    level["walls"].append(fill)
            for w in pieces:
                w["from"], w["to"] = point(s0), point(s1)
            op["from"], op["to"] = point(s0), point(s1)
            trimmed.append(op["id"])
    return trimmed


def _blocks(level, op, ax, ay, ux, uy):
    """Along-wall ranges (s0, s1) where another wall crosses or runs into this door's wall line: a glass run stops at them."""
    half = op["thickness"] / 2
    out = []
    for w in level["walls"]:
        if w["wall"] == op["wall"]:
            continue
        (fx, fy), (tx, ty) = w["from"], w["to"]
        dl = math.hypot(tx - fx, ty - fy)
        if dl < 1e-6:
            continue
        px, py = -(ty - fy) / dl * w["thickness"] / 2, (tx - fx) / dl * w["thickness"] / 2
        corners = [(fx + px, fy + py), (fx - px, fy - py), (tx + px, ty + py), (tx - px, ty - py)]
        along = [(cx - ax) * ux + (cy - ay) * uy for cx, cy in corners]
        across = [(cy - ay) * ux - (cx - ax) * uy for cx, cy in corners]
        if min(across) >= half - 1e-6 or max(across) <= -half + 1e-6:
            continue
        out.append((min(along), max(along)))
    return out


def _cut(level, op, own, r0, r1, point, ax, ay, ux, uy):
    """Take the door's own wall out under its head from r0 to r1 along it (from the opening's `from` point), leaving the
    solid pieces either side and a lintel piece above."""
    for w in list(own):
        if w["part"] != "solid":
            continue
        s_a = (w["from"][0] - ax) * ux + (w["from"][1] - ay) * uy
        s_b = (w["to"][0] - ax) * ux + (w["to"][1] - ay) * uy
        p0, p1 = min(s_a, s_b), max(s_a, s_b)
        c0, c1 = max(p0, r0), min(p1, r1)
        if c1 - c0 < 1e-6:
            continue
        for k0, k1 in ((p0, c0), (c1, p1)):
            if k1 - k0 > 1e-6:
                level["walls"].append(dict(w, **{"from": point(k0), "to": point(k1)}))
        if w["top"] > op["top"] + 1e-6:
            level["walls"].append(dict(w, part="lintel", opening=op["id"], bottom=op["top"], **{"from": point(c0), "to": point(c1)}))
        level["walls"].remove(w)


def _door(design, key):
    level_id, door_id = key.split("/", 1)
    level = next(lv for lv in design["levels"] if lv["id"] == level_id)
    return level, next(o for o in level["openings"] if o["id"] == door_id)


def outside_room_doors(design, keys):
    """Outside doors ("<level>/<door id>") that take the room doors' design (roomDoors.outside): the facade leaves their
    leaf out and the interior builds it. Returns the ids."""
    for key in keys:
        op = _door(design, key)[1]
        if op["type"] not in ("door", "double-door"):
            raise ValueError(f"roomDoors.outside: {key} is a {op['type']}, not a hinged door")
        op["roomDoor"] = True
    return list(keys)


def slide_doors(design, spec):
    """Sliding glass doors (the 1 Kanal kitchen's door to the TV lounge).

    spec: "<level>/<door id>" -> {"width": the new opening (m, by default the plan's), "shift": its centre moved along
    from -> to (m, default 0), "open": "start" or "end", the half left clear with the sliding panel parked over the other,
    "frame": "metal" (slim, the default) or "fluted" (the glass doors' fluted timber)}. The wall comes out
    under the head across the new width (a lintel above), the opening takes the new width, and it is marked `slider`
    for trim() to build. Returns {door id: (s0, s1)} along the original opening from its `from` point."""
    done = {}
    for key, want in spec.items():
        level, op = _door(design, key)
        (ax, ay), (bx, by) = op["from"], op["to"]
        length = math.hypot(bx - ax, by - ay)
        ux, uy = (bx - ax) / length, (by - ay) / length
        point = lambda s: [ax + ux * s, ay + uy * s]  # noqa: E731
        c = length / 2 + want.get("shift", 0.0)
        width = want.get("width", length)
        s0, s1 = c - width / 2, c + width / 2
        if any(b0 < s1 - 1e-6 and b1 > s0 + 1e-6 for b0, b1 in _blocks(level, op, ax, ay, ux, uy)):
            raise ValueError(f"slidingDoors: {op['id']} runs into another wall")
        _cut(level, op, [w for w in level["walls"] if w["wall"] == op["wall"]], s0, s1, point, ax, ay, ux, uy)
        op["from"], op["to"] = point(s0), point(s1)
        op["slider"] = {"open": want.get("open", "start"), "frame": want.get("frame", "metal")}
        done[op["id"]] = (round(s0, 4), round(s1, 4))
    return done


def move_wall_ends(design, moves):
    """Render-only: [level, wall, old, new] (feet) moves one end of a wall's solid piece a few millimetres, where two
    walls' faces lie in one plane and overlap, which Cycles renders black. Returns the walls moved."""
    ft = 0.3048
    for lid, wall, old, new in moves:
        level = next(lv for lv in design["levels"] if lv["id"] == lid)
        if not _stretch(level, wall, [c * ft for c in old], [c * ft for c in new]):
            raise ValueError(f"wallEnds: no piece of {lid}/{wall} ends at {old}")
    return [f"{m[0]}/{m[1]}" for m in moves]


def edit_fixtures(design, spec):
    """Render-only fittings: "<level>/<fixture id>" -> fields to change on that fixture (metres, as loaded), {"remove":
    true} to take it out, or, for an id the level does not have, a whole new fixture (type, x, y, w, d, back; bottom
    defaults to the level's other fixtures'). The design's own data and the site's 2D plan stay as they are.
    Returns the ids changed, removed and added."""
    out = {"changed": [], "removed": [], "added": []}
    for key, want in spec.items():
        level_id, fid = key.split("/", 1)
        level = next(lv for lv in design["levels"] if lv["id"] == level_id)
        fx = next((f for f in level["fixtures"] if f["id"] == fid), None)
        if want.get("remove"):
            if fx is not None:
                level["fixtures"].remove(fx)
                out["removed"].append(fid)
        elif fx is not None:
            fx.update(want)
            out["changed"].append(fid)
        else:
            missing = {"type", "x", "y", "w", "d", "back"} - set(want)
            if missing:
                raise ValueError(f"fixtureEdits: new fixture {fid} needs {sorted(missing)}")
            bottom = next((f["bottom"] for f in level["fixtures"]), level.get("elevation", 0.0))
            level["fixtures"].append({"bottom": bottom, **want, "id": fid})
            out["added"].append(fid)
    return out


def glaze_doors(design, spec):
    """Glass doors with glass side panels, in a fluted oak frame (the 1 Kanal's lounge, drawing and dining doors).

    spec: "<level>/<door id>" -> {"door": width of the door section (m), "sidelights": {"start"|"end": width (m), "fill"
    (to the next wall), or "post" (a solid oak post to the next wall, no glass)}}. `start` and `end` follow the door's
    from -> to direction. The door section is centred on the opening and may be wider than it (its frame takes the
    extra). With `"sliding": true` the door section has no posts of its own: two leaves part and run behind the side panels,
    on the side the plan's `opensTo` names, so both sides need a panel. The wall under the door head across the whole run is taken out, a lintel piece is left above it, the door
    opening widens to the section and each side panel becomes an opening of type "screen" (`glass` false for a post).
    Returns {spec key: [(kind, s0, s1)]} with s along the original opening from its `from` point, for a test or a log."""
    done = {}
    for key, want in spec.items():
        level, op = _door(design, key)
        door_id = op["id"]
        (ax, ay), (bx, by) = op["from"], op["to"]
        length = math.hypot(bx - ax, by - ay)
        ux, uy = (bx - ax) / length, (by - ay) / length
        point = lambda s: [ax + ux * s, ay + uy * s]  # noqa: E731
        own = [w for w in level["walls"] if w["wall"] == op["wall"]]
        ends = [(x - ax) * ux + (y - ay) * uy for w in own for x, y in (w["from"], w["to"])]
        lo_wall, hi_wall = min(ends), max(ends)
        blocks = _blocks(level, op, ax, ay, ux, uy)
        d = want.get("door", length)
        sd0, sd1 = length / 2 - d / 2, length / 2 + d / 2
        if any(b0 < sd1 - 1e-6 and b1 > sd0 + 1e-6 for b0, b1 in blocks):
            raise ValueError(f"glazedDoors: {door_id}'s door section runs into another wall")
        runs = [("door", sd0, sd1)]
        for side, sign in (("start", -1), ("end", 1)):
            w = want.get("sidelights", {}).get(side)
            if w is None:
                continue
            # how far the wall goes on this side before another wall stands in the way
            if sign < 0:
                limit = max([b1 for b0, b1 in blocks if b1 <= sd0 + 1e-6] + [lo_wall])
                reach = sd0 - limit
            else:
                limit = min([b0 for b0, b1 in blocks if b0 >= sd1 - 1e-6] + [hi_wall])
                reach = limit - sd1
            width = reach if w in ("fill", "post") else min(w, reach)
            if w not in ("fill", "post") and w > reach + 1e-6:
                print(f"glazedDoors: {door_id} {side} panel trimmed from {w:.3f} to {reach:.3f} m by the next wall")
            if width < 0.02:
                continue
            s0, s1 = (sd0 - width, sd0) if sign < 0 else (sd1, sd1 + width)
            runs.append(("post" if w == "post" else "glass", s0, s1))
        _cut(level, op, own, min(r[1] for r in runs), max(r[2] for r in runs), point, ax, ay, ux, uy)
        op["from"], op["to"] = point(sd0), point(sd1)
        op["glazed"] = True
        if want.get("sliding"):
            if [r[0] for r in sorted(runs, key=lambda r: r[1])] != ["glass", "door", "glass"]:
                raise ValueError(f"glazedDoors: {door_id} slides, so it needs a glass panel on both sides")
            op["sliding"] = {"start": sd0 - min(r[1] for r in runs), "end": max(r[2] for r in runs) - sd1}
        for kind, s0, s1 in runs[1:]:
            side = "start" if s1 <= sd0 + 1e-6 else "end"
            level["openings"].append({**{k: op[k] for k in ("wall", "thickness", "bottom", "top")}, "id": f"{door_id}-{side}",
                                      "type": "screen", "glass": kind == "glass", "door": door_id,
                                      "from": point(s0), "to": point(s1), "hinge": "start", "opensTo": "left", "material": None,
                                      **({"sliding": side, "leafSide": op["opensTo"]} if want.get("sliding") else {})})
        done[key] = sorted(runs, key=lambda r: r[1])
    return done
