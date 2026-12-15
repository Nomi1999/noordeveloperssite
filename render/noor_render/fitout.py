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
