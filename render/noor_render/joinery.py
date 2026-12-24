"""Glass-fronted cabinets and lacquered wardrobes (the 1 Kanal client's fourth round), as plain arithmetic.

No Blender here, so it is tested with plain Python. Every function returns boxes (part, s0, s1, o0, o1, z0, z1): `s` along
the wall, `o` out from it and `z` up, in metres. `part` names a list in Interior.fixtures(), which gives it a material:

    unit      the wall units' own finish          lacquer   the wardrobe's gloss lacquer
    gframe    the glass doors' slim metal frame   inlay     the wardrobe's metal inlays and pulls
    pane      a door's glass                      shelf     a clear glass shelf
    lining    a wardrobe's timber lining          cabled    a warm light line
    dark      a carcass in shadow
"""

import math

FRAME = 0.022  # a glass door's frame, face width
DOOR_T = 0.02  # and its depth
GAP = 0.0015  # half the joint between two doors
BOARD = 0.016  # sides, partitions, floors
PANE = 0.004
STRIP_W, STRIP_T = 0.01, 0.005  # a light line under a shelf


def glass_door(s0, s1, front, z0, z1, frame=FRAME, t=DOOR_T, frame_part="gframe"):
    """A framed glass door with its face at `front`: four frame members round a pane, none overlapping another."""
    o0, mid = front - t, front - t / 2
    return [(frame_part, s0, s0 + frame, o0, front, z0, z1), (frame_part, s1 - frame, s1, o0, front, z0, z1),
            (frame_part, s0 + frame, s1 - frame, o0, front, z0, z0 + frame),
            (frame_part, s0 + frame, s1 - frame, o0, front, z1 - frame, z1),
            ("pane", s0 + frame, s1 - frame, mid - PANE / 2, mid + PANE / 2, z0 + frame, z1 - frame)]


def _light(s0, s1, o, z):
    """A light line along the underside of a board whose foot is at `z`, a little in from its ends."""
    return ("cabled", s0 + 0.02, s1 - 0.02, o, o + STRIP_W, z - STRIP_T, z - 0.0005)


def glass_units(s0, s1, front, z0, z1, door=0.5, shelf_gap=0.34, split=None):
    """Wall units with framed glass doors over a run s0..s1, z0..z1, their face at `front`: a lined box divided behind
    every joint between doors, glass shelves about `shelf_gap` apart, a light line under each board and shelf at the
    back, and two tiers of doors when the units are taller than 1.2 m (parted at `split`, else 0.95 m up; False for one tier)."""
    inner = front - DOOR_T - 0.002
    count = max(1, round((s1 - s0) / door))
    w = (s1 - s0) / count
    if split is None:
        split = z0 + 0.95 if z1 - z0 > 1.2 else None
    tiers = [(z0, split), (split, z1)] if split else [(z0, z1)]
    out = [("unit", s0, s1, 0.0, 0.012, z0, z1)]
    for i in range(count + 1):  # the two ends, and a partition behind each joint
        c = s0 + i * w
        a, b = (c, c + BOARD) if i == 0 else (c - BOARD, c) if i == count else (c - BOARD / 2, c + BOARD / 2)
        out.append(("unit", a, b, 0.012, inner, z0, z1))
    for i in range(count):
        a = s0 + i * w + (BOARD if i == 0 else BOARD / 2)
        b = s0 + (i + 1) * w - (BOARD if i == count - 1 else BOARD / 2)
        for k, (t0, t1) in enumerate(tiers):
            f0 = t0 if k == 0 else t0 - BOARD / 2
            f1 = t1 if k == len(tiers) - 1 else t1 - BOARD / 2
            out.append(("unit", a, b, 0.012, inner, f0, f0 + BOARD))
            if k == len(tiers) - 1:
                out.append(("unit", a, b, 0.012, inner, f1 - BOARD, f1))
                f1 -= BOARD
            bottom = f0 + BOARD
            n = max(1, round((f1 - bottom) / shelf_gap))
            step = (f1 - bottom) / n
            out.append(_light(a, b, 0.02, f1))
            for j in range(1, n):
                zs = bottom + j * step
                out.append(("shelf", a, b, 0.012, inner - 0.02, zs - 0.004, zs + 0.004))
                out.append(_light(a, b, 0.02, zs - 0.004))
            out += glass_door(s0 + i * w + GAP, s0 + (i + 1) * w - GAP, front, t0 + (0.0015 if k else 0.0), t1 - (0.0015 if t1 != z1 else 0.0))
    return out


def corner_unit(a, w, depth, z0, z1, shelf_gap=0.34):
    """A wall unit filling the corner of two walls, with one glass door set at an angle across it. Plan coordinates run
    from the corner: x along one wall to `a`, y along the other to `w`; the units it meets on both are `depth` deep.
    Returns prisms (part, polygon, z0, z1), none overlapping another. The door is hinged on the y side."""
    p, q = (depth, w), (a, depth)
    run = math.hypot(a - depth, w - depth)
    d = ((q[0] - p[0]) / run, (q[1] - p[1]) / run)
    n = (-d[1], d[0])  # out into the room
    face = p[0] * n[0] + p[1] * n[1]

    def y_at(x, back):  # on the line `back` behind the door's face
        return (face - back - n[0] * x) / n[1]

    def x_at(y, back):
        return (face - back - n[1] * y) / n[0]

    def rect(x0, x1, y0, y1):
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

    def inside(gap, back):  # the space between the sides, `gap` clear of the boards, `back` behind the door's face
        x1, y1 = a - BOARD - gap, w - BOARD - gap
        lo = 0.012 + gap
        return [(lo, lo), (x1, lo), (x1, y_at(x1, back)), (x_at(y1, back), y1), (lo, y1)]

    def leaf(s0, s1, o0, o1):  # along the door from its hinge, and in from its face
        return [(p[0] + d[0] * s - n[0] * o, p[1] + d[1] * s - n[1] * o) for s, o in ((s0, o0), (s1, o0), (s1, o1), (s0, o1))]

    back = DOOR_T + 0.002
    out = [("unit", rect(0.0, a, 0.0, 0.012), z0, z1), ("unit", rect(0.0, 0.012, 0.012, w), z0, z1),
           ("unit", rect(a - BOARD, a, 0.012, y_at(a, back)), z0, z1), ("unit", rect(0.012, x_at(w, back), w - BOARD, w), z0, z1),
           ("unit", inside(0.0, back), z0, z0 + BOARD), ("unit", inside(0.0, back), z1 - BOARD, z1)]
    bottom, top = z0 + BOARD, z1 - BOARD
    count = max(1, round((top - bottom) / shelf_gap))
    for j in range(1, count + 1):
        z = bottom + (top - bottom) * j / count
        if j < count:
            out.append(("shelf", inside(0.0, back + 0.02), z - 0.004, z + 0.004))
        under = z - 0.004 if j < count else top
        for line in (rect(0.05, a - BOARD - 0.02, 0.02, 0.02 + STRIP_W), rect(0.02, 0.02 + STRIP_W, 0.05, w - BOARD - 0.02)):
            out.append(("cabled", line, under - STRIP_T, under - 0.0005))
    s0, s1, mid = GAP, run - GAP, DOOR_T / 2
    out += [("gframe", leaf(s0, s0 + FRAME, 0.0, DOOR_T), z0, z1), ("gframe", leaf(s1 - FRAME, s1, 0.0, DOOR_T), z0, z1),
            ("gframe", leaf(s0 + FRAME, s1 - FRAME, 0.0, DOOR_T), z0, z0 + FRAME),
            ("gframe", leaf(s0 + FRAME, s1 - FRAME, 0.0, DOOR_T), z1 - FRAME, z1),
            ("pane", leaf(s0 + FRAME, s1 - FRAME, mid - PANE / 2, mid + PANE / 2), z0 + FRAME, z1 - FRAME)]
    return out


def wardrobe(length, front, z0, z1, blocked, runs, door_top=2.45, foot=0.09):
    """A lacquered wardrobe 0..length, its face at `front`, z0..z1. `runs` are fitout.door_runs() and `blocked`
    fitout.blocked_along(). Every door is bronze glass in a metal frame over a lit inside, with shelves or a hanging
    rail, so the glass runs the whole width; a stretch another cupboard stands against is hidden by it, and only a slim
    metal post shows in that corner. Lacquered loft doors run over them, and a light line under the whole length.

    Returns (boxes, rails): rails are (s0, s1, o, z) for the hanging rails, round bars."""
    base = z0 + foot
    top = min(z0 + door_top, z1)
    inner = front - DOOR_T - 0.002
    out, rails = [], []
    out.append(("dark", 0.0, length, 0.0, front - 0.06, z0, base - 0.016))
    out.append(("lacquer", 0.0, length, 0.0, front - 0.004, base - 0.016, base - 0.002))  # the board the light hangs from
    out.append(("cabled", 0.01, length - 0.01, front - 0.045, front - 0.033, base - 0.021, base - 0.0165))
    if z1 - top > 0.05:
        out.append(("dark", 0.004, length - 0.004, 0.0, inner, top, z1))
    glazed = []
    for r0, r1, sides in runs:
        step = (r1 - r0) / len(sides)
        for i, side in enumerate(sides):
            a, b = r0 + i * step + GAP, r0 + (i + 1) * step - GAP
            if z1 - top > 0.05:
                out.append(("lacquer", a, b, front - DOOR_T, front, top + 0.0015, z1 - 0.003))
            out += glass_door(a, b, front, base, top - 0.0015, frame=0.016, frame_part="inlay")
            c = b - 0.008 if side == "hi" else a + 0.008
            out.append(("inlay", c - 0.006, c + 0.006, front, front + 0.018, z0 + 0.95, z0 + 1.25))
            glazed.append((r0 + i * step, r0 + (i + 1) * step, len(glazed)))
    covered = sorted((a, b) for a, b, _ in glazed)
    t = 0.0
    for a, b in covered + [(length, length)]:  # everything that is not behind glass is one dark carcass
        if a - t > 0.001:
            out.append(("dark", t + 0.002, a - 0.002, 0.0, inner, base, top - 0.002))
        t = max(t, b)
    # where there is no door: behind the cupboard at a corner, and the slim post beside it
    t = 0.0
    for r0, r1, _ in list(runs) + [(length, length, [])]:
        if r0 - t > 0.002:
            out.append(("inlay", t, r0 - GAP, front - DOOR_T, front, base, z1 - 0.003))
        t = r1
    for a, b, k in glazed:
        i0, i1 = a + BOARD / 2, b - BOARD / 2
        zt = top - 0.004
        out.append(("lining", i0, i1, 0.0, 0.012, base, zt))
        for c in (a, b):
            left = c == a
            out.append(("lining", c if left else c - BOARD / 2, c + BOARD / 2 if left else c, 0.0, inner, base, zt))
        out.append(("lining", i0, i1, 0.012, inner, base, base + BOARD))
        out.append(("lining", i0, i1, 0.012, inner, zt - BOARD, zt))
        out.append(_light(i0, i1, inner - 0.05, zt - BOARD))
        shelf = z0 + 2.08
        if k % 2 == 0:  # hanging space over two inner drawers
            levels = [shelf, z0 + 0.62]
            out.append(("lacquer", i0 + 0.003, i1 - 0.003, 0.012, inner - 0.04, base + BOARD, z0 + 0.35))
            out.append(("lacquer", i0 + 0.003, i1 - 0.003, 0.012, inner - 0.04, z0 + 0.356, z0 + 0.62))
            rails.append((i0, i1, inner * 0.5, shelf - 0.09))
        else:
            levels = [shelf, z0 + 1.72, z0 + 1.36, z0 + 1.0, z0 + 0.64]
        for zs in levels:
            out.append(("lining", i0, i1, 0.012, inner - 0.03, zs, zs + 0.018))
            if zs > z0 + 0.63 or k % 2:
                out.append(_light(i0, i1, inner - 0.055, zs))
    return out, rails
