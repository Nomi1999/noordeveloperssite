"""Plan arithmetic for the interior fit-out, with no Blender, so it is tested with plain Python.

Coordinates are plan (x, y) in the units of the data passed in (metres in the builder, feet in the export); only
the tolerances assume metres.
"""

import math


def bbox(poly):
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    return min(xs), min(ys), max(xs), max(ys)


def notched_voids(voids, holes, tol=1e-3):
    """The double-height voids that are not among a slab's holes: a void that reaches the slab's outline is cut out
    of the outline as a notch, so it never appears as a hole (the 2 Kanal lounge)."""
    boxes = [bbox(h) for h in holes]
    return [v for v in voids if v.get("kind") == "double-height"
            and not any(all(abs(a - b) < tol for a, b in zip(bbox(v["outline"]), hb)) for hb in boxes)]


def gaps(length, covered, least=0.1):
    """The parts of 0..length that no interval in `covered` reaches."""
    out, t = [], 0.0
    for s0, s1 in sorted(covered):
        if s0 - t > least:
            out.append((t, s0))
        t = max(t, s1)
    if length - t > least:
        out.append((t, length))
    return out


def openings_behind(openings, origin, u, length, reach):
    """Windows and doors in the wall behind a counter running `length` from `origin` along unit `u`, as
    (s0, s1, bottom, top): those parallel to it whose wall line lies within half their thickness plus `reach`."""
    out = []
    for op in openings:
        (ax, ay), (bx, by) = op["from"], op["to"]
        dx, dy = bx - ax, by - ay
        dl = math.hypot(dx, dy)
        if dl < 1e-6 or abs(dx * u[1] - dy * u[0]) / dl > 1e-3:
            continue
        if abs((ax - origin[0]) * u[1] - (ay - origin[1]) * u[0]) > op["thickness"] / 2 + reach:
            continue
        o0, o1 = sorted(((ax - origin[0]) * u[0] + (ay - origin[1]) * u[1], (bx - origin[0]) * u[0] + (by - origin[1]) * u[1]))
        if o1 > 0 and o0 < length:
            out.append((o0, o1, op["bottom"], op["top"]))
    return out


def facing(fx):
    """Which way a wall-backed fixture faces, as fixtures() in interior.py lays it out from its `back`: the unit normal
    from its back wall into the room, and a point on its back edge."""
    x, y, w, d, back = fx["x"], fx["y"], fx["w"], fx["d"], fx["back"]
    if back == "left":
        return (1.0, 0.0), (x, y)
    if back == "right":
        return (-1.0, 0.0), (x + w, y)
    if back == "front":
        return (0.0, 1.0), (x, y)
    return (0.0, -1.0), (x, y + d)


def counter_line(fx):
    """A counter fixture's back edge as (origin, u, length, depth), as fixtures() lays it out (before the 18 mm
    offset off the wall): `u` runs along the wall, the fixture's depth is away from it."""
    x, y, w, d, back = fx["x"], fx["y"], fx["w"], fx["d"], fx["back"]
    if back == "left":
        return (x, y), (0.0, 1.0), d, w
    if back == "right":
        return (x + w, y), (0.0, 1.0), d, w
    if back == "front":
        return (x, y), (1.0, 0.0), w, d
    return (x, y + d), (1.0, 0.0), w, d


def spans_along(origin, u, length, rects, margin=0.0):
    """Where plan rectangles (x, y, w, d) lie along a counter running `length` from `origin` in direction `u`:
    (s0 - margin, s1 + margin) for each one whose centre is over the counter's run."""
    out = []
    for x, y, w, d in rects:
        cx, cy = x + w / 2, y + d / 2
        s = (cx - origin[0]) * u[0] + (cy - origin[1]) * u[1]
        if not 0 < s < length:
            continue
        ends = [(px - origin[0]) * u[0] + (py - origin[1]) * u[1] for px in (x, x + w) for py in (y, y + d)]
        out.append((min(ends) - margin, max(ends) + margin))
    return out


def _edge(ring, i):
    p, q = ring[i], ring[(i + 1) % len(ring)]
    dx, dy = q[0] - p[0], q[1] - p[1]
    n = math.hypot(dx, dy) or 1.0
    u = (dx / n, dy / n)
    return p, u, (-u[1], u[0])  # n: into the hole, for a counter-clockwise ring


def flight_foot(stairs, ring):
    """(edge index, s0, s1): where a stair on the level above starts at the edge of a hole in its floor, the foot of
    its first flight, which must stay open (a stair to the roof rising from the stairwell's edge)."""
    for st in stairs:
        steps = st.get("steps") or []
        if len(steps) < 2:
            continue
        a, b = steps[0], steps[1]
        rx, ry = b["x"] - a["x"], b["y"] - a["y"]
        rn = math.hypot(rx, ry)
        if rn < 1e-6:
            continue
        rx, ry = rx / rn, ry / rn
        cx, cy = a["x"] + a["w"] / 2, a["y"] + a["d"] / 2
        for i in range(len(ring)):
            p, u, n = _edge(ring, i)
            # the flight must rise away from this edge into the hole, and its first step stand at the edge
            if n[0] * rx + n[1] * ry < 0.99:
                continue
            if abs((cx - p[0]) * u[1] - (cy - p[1]) * u[0]) > max(a["w"], a["d"]) * 1.5:
                continue
            ends = [(px - p[0]) * u[0] + (py - p[1]) * u[1] for px in (a["x"], a["x"] + a["w"]) for py in (a["y"], a["y"] + a["d"])]
            return i, min(ends) - 0.05, max(ends) + 0.05
    return None


def flight_gaps(steps, widest=0.15, eps=1e-3):
    """Fillers (x0, y0, x1, y1, top) for the narrow gaps between the two flights of a dog-leg built solid: a slot
    less than `widest` across between steps of different flights, up to the lower of the two."""
    out = []
    for i, A in enumerate(steps):
        for B in steps[i + 1:]:
            for ax, size in (("x", "w"), ("y", "d")):
                ox, osize = ("y", "d") if ax == "x" else ("x", "w")
                a1, b1 = A[ax] + A[size], B[ax] + B[size]
                if eps < B[ax] - a1 < widest:
                    g0, g1 = a1, B[ax]
                elif eps < A[ax] - b1 < widest:
                    g0, g1 = b1, A[ax]
                else:
                    continue
                o0, o1 = max(A[ox], B[ox]), min(A[ox] + A[osize], B[ox] + B[osize])
                if o1 - o0 < eps:
                    continue
                top = min(A["top"], B["top"])
                out.append((g0, o0, g1, o1, top) if ax == "x" else (o0, g0, o1, g1, top))
    return out


def within(rect, st, eps=1e-3):
    """Whether a step (x, y, w, d) lies inside its stair's footprint."""
    return (rect["x"] >= st["x"] - eps and rect["y"] >= st["y"] - eps and rect["x"] + rect["w"] <= st["x"] + st["w"] + eps
            and rect["y"] + rect["d"] <= st["y"] + st["d"] + eps)


def dogleg_rail(steps, floor_z, inset=0.035, lift=0.025, beyond=0.0):
    """The line of a glass rail round the open side of a dog-leg stair: up the first flight, across the landing and up the
    second flight to the floor above. `steps` are the exported steps (first flight, landing, second flight), `floor_z`
    the finished floor the stair arrives at, `inset` how far in from the treads' open edges the rail stands, `lift` the
    finished tread above a step's top, and `beyond` how far the last, level stretch runs on past the stairwell's edge to
    meet the balustrade there.

    Returns [(x, y, z)]: the points the rail turns at, z on the line of the treads' nosings. The two flights' lines are
    carried on into the landing to where they meet, so the rail turns there at one height, with no step in it."""
    if len(steps) < 5:
        raise ValueError("dogleg_rail: a stair with two flights and a landing is needed")
    land = max(range(len(steps)), key=lambda i: steps[i]["w"] * steps[i]["d"])
    first, landing, second = steps[:land], steps[land], steps[land + 1:]
    if len(first) < 2 or len(second) < 2:
        raise ValueError("dogleg_rail: the landing must lie between two flights")
    ax, size, ox, osize = ("x", "w", "y", "d") if abs(first[1]["x"] - first[0]["x"]) > abs(first[1]["y"] - first[0]["y"]) else ("y", "d", "x", "w")
    up = 1 if first[1][ax] > first[0][ax] else -1
    if (second[1][ax] - second[0][ax]) * up >= 0:
        raise ValueError("dogleg_rail: the second flight must run back beside the first")
    near = lambda st, d: st[ax] if d > 0 else st[ax] + st[size]  # noqa: E731  the edge a walker going in direction d meets first
    # the open sides: the first flight's towards the second, and the other way round
    to = 1 if second[0][ox] > first[0][ox] else -1
    l1 = (first[0][ox] + first[0][osize] if to > 0 else first[0][ox]) - to * inset
    l2 = (second[0][ox] if to > 0 else second[0][ox] + second[0][osize]) + to * inset
    a0, z0 = near(first[0], up), first[0]["top"] + lift
    aL, zL = near(landing, up), landing["top"] + lift
    b0, w0 = near(second[0], -up), second[0]["top"] + lift
    b1 = second[-1][ax] + (0 if up > 0 else second[-1][size])
    rise1, rise2 = (zL - z0) / abs(aL - a0), (floor_z - w0) / abs(b1 - b0)
    # the first line rises into the landing from (aL, zL), the second falls into it from (b0, w0)
    d = (w0 - zL + rise2 * (b0 - aL) * up) / (rise1 + rise2)
    if not 0 <= d <= landing[size]:
        raise ValueError("dogleg_rail: the flights' lines do not meet over the landing")
    zc, c = zL + rise1 * d, aL + up * d
    line = [(a0, l1, z0), (c, l1, zc), (c, l2, zc), (b1, l2, floor_z)]
    if beyond:
        line.append((b1 - up * beyond, l2, floor_z))
    return [(a, o, z) if ax == "x" else (o, a, z) for a, o, z in line]


# ---- Shaker fronts (style "fronts": "shaker", off by default): a frame of stiles and rails round a recessed panel
FRONT_FRAME = 0.065  # stile and rail width, m
BAR_STANDOFF, BAR_T, BAR_W = 0.022, 0.012, 0.012  # a bar handle: its standoff, its own depth and width, m


def front_boxes(s0, s1, z0, z1, shaker=True, handle=None, frame=FRONT_FRAME):
    """One door or drawer front spanning s0..s1 along its run and z0..z1, as (layer, s0, s1, z0, z1) boxes. Layers:
    "frame" (the full-depth stiles and rails, or the whole slab when not Shaker or too small for a frame), "panel" (the
    recessed centre, inside the frame, so no two boxes overlap), "bar" and "post" (a bar handle on two standoffs).

    `handle` is a dict: {"kind": "v", "side": "lo" or "hi", "zc": z centre, "length"} for a vertical bar on the stile at
    that end of the run, or {"kind": "h", "length"} for a horizontal bar centred on the top rail (bar_boxes)."""
    out = []
    w, h = s1 - s0, z1 - z0
    f = min(frame, 0.2 * min(w, h))
    if shaker and f >= 0.03:
        out += [("frame", s0, s0 + f, z0, z1), ("frame", s1 - f, s1, z0, z1),
                ("frame", s0 + f, s1 - f, z0, z0 + f), ("frame", s0 + f, s1 - f, z1 - f, z1),
                ("panel", s0 + f, s1 - f, z0 + f, z1 - f)]
    else:
        f = 0.04
        out.append(("frame", s0, s1, z0, z1))
    if handle:
        out += bar_boxes(s0, s1, z0, z1, f, handle)
    return out


def bar_boxes(s0, s1, z0, z1, f, handle):
    """A bar handle on a front: vertical on the stile at its `side`, centred at `zc` (clamped inside the front), or
    horizontal along the top rail, at most half the front's width."""
    length = handle["length"]
    if handle["kind"] == "v":
        sc = s0 + f / 2 if handle["side"] == "lo" else s1 - f / 2
        length = min(length, (z1 - z0) - 0.06)
        zc = min(max(handle["zc"], z0 + 0.03 + length / 2), z1 - 0.03 - length / 2)
        a0, a1, b0, b1 = sc - BAR_W / 2, sc + BAR_W / 2, zc - length / 2, zc + length / 2
        posts = [(a0, a1, b0 + 0.012, b0 + 0.012 + BAR_W), (a0, a1, b1 - 0.012 - BAR_W, b1 - 0.012)]
    else:
        length = min(length, (s1 - s0) * 0.5)
        mid = (s0 + s1) / 2
        zc = z1 - f / 2
        a0, a1, b0, b1 = mid - length / 2, mid + length / 2, zc - BAR_W / 2, zc + BAR_W / 2
        posts = [(a0 + 0.012, a0 + 0.012 + BAR_W, b0, b1), (a1 - 0.012 - BAR_W, a1 - 0.012, b0, b1)]
    return [("bar", a0, a1, b0, b1)] + [("post", *p) for p in posts]



def blocked_along(origin, u, n, length, front, rects, reach=0.15):
    """Where other fixtures (x, y, w, d) stand in front of a run's face at `front` (out along n from `origin`): the
    (s0, s1) stretches along it, within 0..length, that a door could not swing open from. A cupboard meeting another at a
    corner has the other's end against its face there."""
    out = []
    for x, y, w, d in rects:
        corners = [(px - origin[0], py - origin[1]) for px in (x, x + w) for py in (y, y + d)]
        ss = [cx * u[0] + cy * u[1] for cx, cy in corners]
        oo = [cx * n[0] + cy * n[1] for cx, cy in corners]
        if min(oo) >= front + reach or max(oo) <= front - 0.01:
            continue
        s0, s1 = max(min(ss), 0.0), min(max(ss), length)
        if s1 - s0 > 0.01:
            out.append((s0, s1))
    return sorted(out)


def door_runs(length, blocked, filler=0.05, door=0.5):
    """The runs of doors along a cupboard 0..length, leaving out the `blocked` stretches and a filler beside each, as
    (r0, r1, sides): one handle side ("lo" or "hi" end of each door) per door. Doors hang in pairs whose handles meet;
    an odd door hangs at a blocked end (a corner), hinged there with its handle away from it, else at the run's far end."""
    cover = [(max(b0 - filler, 0.0), min(b1 + filler, length)) for b0, b1 in blocked]
    runs = gaps(length, cover, least=0.25)
    out = []
    for r0, r1 in runs:
        count = max(1, round((r1 - r0) / door))
        pairs = ["hi", "lo"] * (count // 2)
        if count % 2 == 0:
            sides = pairs
        elif any(abs(r0 - c1) < 1e-6 for _, c1 in cover):  # a corner before the run: the odd door goes there
            sides = ["hi"] + pairs
        else:
            sides = pairs + ["lo"]
        out.append((r0, r1, sides))
    return out


def split_runs(length, spans):
    """0..length cut where `spans` (s0, s1) begin and end, as (c0, c1, inside a span)."""
    cuts = sorted({0.0, length, *(min(max(c, 0.0), length) for sp in spans for c in sp)})
    out = []
    for c0, c1 in zip(cuts, cuts[1:]):
        if c1 - c0 > 1e-6:
            mid = (c0 + c1) / 2
            out.append((c0, c1, any(s0 <= mid <= s1 for s0, s1 in spans)))
    return out


def top_pieces(length, depth, holes):
    """A counter top 0..length by 0..depth as rectangles (s0, s1, o0, o1) that leave the openings `holes` (s0, s1, o0,
    o1) open: full depth between openings, and a strip behind and in front of each."""
    out = []
    for c0, c1, inside in split_runs(length, [(h[0], h[1]) for h in holes]):
        if not inside:
            out.append((c0, c1, 0.0, depth))
            continue
        mid = (c0 + c1) / 2
        h = next(h for h in holes if h[0] <= mid <= h[1])
        out += [(c0, c1, 0.0, h[2]), (c0, c1, h[3], depth)]
    return [p for p in out if p[1] - p[0] > 1e-6 and p[3] - p[2] > 1e-6]


def _arc(cx, cy, r, a0, a1, steps):
    return [(cx + r * math.cos(a0 + (a1 - a0) * k / steps), cy + r * math.sin(a0 + (a1 - a0) * k / steps))
            for k in range(steps + 1)]


def rounded_rect(x0, x1, y0, y1, r_top, r_bottom, steps=10):
    """A rectangle with rounded corners, counter-clockwise: radius r_top at the y1 corners and r_bottom at the y0 ones
    (on a wall, x along it and y up it)."""
    rt = min(r_top, (x1 - x0) / 2, (y1 - y0) / 2)
    rb = min(r_bottom, (x1 - x0) / 2, (y1 - y0) / 2)
    pts = []
    pts += _arc(x1 - rb, y0 + rb, rb, -math.pi / 2, 0, steps) if rb > 0 else [(x1, y0)]
    pts += _arc(x1 - rt, y1 - rt, rt, 0, math.pi / 2, steps) if rt > 0 else [(x1, y1)]
    pts += _arc(x0 + rt, y1 - rt, rt, math.pi / 2, math.pi, steps) if rt > 0 else [(x0, y1)]
    pts += _arc(x0 + rb, y0 + rb, rb, math.pi, 1.5 * math.pi, steps) if rb > 0 else [(x0, y0)]
    return pts


def front_rounded(s0, s1, o0, o1, r, steps=12):
    """A cabinet's plan (s along the wall, o out from it), its two front corners rounded to radius r: square at the
    wall, round where it stands into the room. Counter-clockwise from the back corner at s0."""
    pts = [(s0, o0), (s1, o0)] + _arc(s1 - r, o1 - r, r, 0, math.pi / 2, steps)
    left = _arc(s0 + r, o1 - r, r, math.pi / 2, math.pi, steps)
    return pts + (left[1:] if abs(left[0][0] - pts[-1][0]) < 1e-9 else left)


def circle(cx, cy, r, steps=64):
    return [(cx + r * math.cos(2 * math.pi * k / steps), cy + r * math.sin(2 * math.pi * k / steps)) for k in range(steps)]


def egg(cx, cy, half_w, half_h, steps=64):
    """An egg (pebble) outline, widest below its middle and narrowing to the top."""
    pts = []
    for k in range(steps):
        t = 2 * math.pi * k / steps
        pts.append((cx + half_w * math.cos(t) * (1 - 0.16 * math.sin(t)), cy + half_h * math.sin(t)))
    return pts


def along_outline(poly, step, skip_back=False):
    """Points every `step` along a closed outline (flutes round a front); skip_back leaves out its first edge (the
    side against the wall)."""
    edges = list(zip(poly, poly[1:] + poly[:1]))
    if skip_back:
        edges = edges[1:]
    out, carry = [], step / 2
    for (x0, y0), (x1, y1) in edges:
        seg = math.hypot(x1 - x0, y1 - y0)
        d = carry
        while d <= seg:
            out.append((x0 + (x1 - x0) * d / seg, y0 + (y1 - y0) * d / seg))
            d += step
        carry = d - seg
    return out


def clear_of(pt, boxes, gap=0.35):
    """`pt` moved straight out of any box (x, y, w, d) it stands in or within `gap` of, the shortest way."""
    x, y = pt
    for bx, by, w, d in boxes:
        x0, x1, y0, y1 = bx - gap, bx + w + gap, by - gap, by + d + gap
        if x0 < x < x1 and y0 < y < y1:
            _, x, y = min((x - x0, x0, y), (x1 - x, x1, y), (y - y0, x, y0), (y1 - y, x, y1))
    return x, y
