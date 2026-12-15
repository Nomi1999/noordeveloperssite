"""Built-in kitchen appliances as plain geometry, with no Blender, so it is tested with plain Python.

Each function returns (boxes, rounds) in the fitting's own frame, in metres: s along the wall from its left end, o out
from the wall, z up. A box is (material, s0, s1, o0, o1, z0, z1). A round is (material, axis, s, o, z, radius, length): a
cylinder starting at that point and running along +axis ("s", "o" or "z"). Materials are the names `Palette.appliance` in
interior.py makes. They are generic: no maker's name, text or digits, as the walkthrough's content rules ask.
"""

GAP = 0.0015  # half the joint between two fronts


def _burner(s, o, z, r, rounds):
    """A gas burner: a dished ring on the plate, the aluminium head with its crown, and an enamelled cap."""
    rounds += [("steel-dark", "z", s, o, z, r * 1.45, 0.003), ("alu", "z", s, o, z + 0.003, r * 1.02, 0.013),
               ("alu", "z", s, o, z + 0.016, r * 0.88, 0.003), ("iron", "z", s, o, z + 0.019, r * 0.78, 0.007)]


def _grate(s0, s1, o0, o1, z, burners, boxes):
    """A cast-iron pan support over s0..s1, o0..o1: a frame on feet, with four fingers reaching in over each burner."""
    b, foot = 0.009, 0.03  # bar width, and how high the frame stands
    z0, z1 = z + foot, z + foot + 0.011
    boxes += [("iron", s0, s1, o0, o0 + b, z0, z1), ("iron", s0, s1, o1 - b, o1, z0, z1),
              ("iron", s0, s0 + b, o0 + b, o1 - b, z0, z1), ("iron", s1 - b, s1, o0 + b, o1 - b, z0, z1)]
    for fs in (s0, s1 - b):
        for fo in (o0, o1 - b):
            boxes.append(("iron", fs, fs + b, fo, fo + b, z, z0))
    cuts = sorted({o for _, o, _ in burners})
    for a, c in zip(cuts, cuts[1:]):  # a bar between two burners, front to back
        mid = (a + c) / 2
        boxes.append(("iron", s0 + b, s1 - b, mid - b / 2, mid + b / 2, z0, z1))
    edges = [o0] + [(a + c) / 2 for a, c in zip(cuts, cuts[1:])] + [o1]
    h = b / 2
    for s, o, r in burners:
        k = cuts.index(o)
        lo, hi = edges[k] + (b if k == 0 else h), edges[k + 1] - (b if k + 1 == len(edges) - 1 else h)
        reach = r * 0.5
        zt = z1 + 0.003  # the fingers carry the pan, a little proud of the frame
        boxes += [("iron", s0 + b, s - reach, o - h, o + h, z0, zt), ("iron", s + reach, s1 - b, o - h, o + h, z0, zt),
                  ("iron", s - h, s + h, lo, o - reach, z0, zt), ("iron", s - h, s + h, o + reach, hi, z0, zt)]


def hob(length, depth, spec):
    """A gas hob set into a counter `length` by `depth` whose top is at z 0. spec: burners (4 or 5), top ("black-glass"
    or "steel"), knobs ("side", a column at the right, or "front", a row)."""
    boxes, rounds = [], []
    s0, s1, o0, o1 = 0.03, length - 0.03, 0.045, depth - 0.035
    top, plate = 0.008, spec.get("top", "black-glass")
    boxes.append(("steel", s0, s1, o0, o1, 0.0, top - 0.002))  # the rim under the plate
    boxes.append((plate, s0 + 0.002, s1 - 0.002, o0 + 0.002, o1 - 0.002, top - 0.002, top))
    count = spec.get("burners", 4)
    side = spec.get("knobs", "front") == "side"
    g0, g1, h0, h1 = s0 + 0.02, s1 - (0.095 if side else 0.02), o0 + 0.02, o1 - (0.02 if side else 0.075)
    zones = [0.335, 0.33, 0.335] if count == 5 else [0.5, 0.5]
    near, far = h1 - (h1 - h0) * 0.25, h0 + (h1 - h0) * 0.25
    pos = g0
    small = 0.032 if count == 5 else 0.029
    for i, share in enumerate(zones):
        w = (g1 - g0) * share
        a, b = pos + 0.003, pos + w - 0.003
        pos += w
        mid = (a + b) / 2
        if count == 5 and i == 1:
            burners = [(mid, (h0 + h1) / 2, 0.052)]
        else:
            burners = [(mid, far, small + 0.006 * (i == 0)), (mid, near, small - 0.006 * (i == 0))]
        for s, o, r in burners:
            _burner(s, o, top, r, rounds)
        _grate(a, b, h0, h1, top, burners, boxes)
    for k in range(count):
        f = (k + 0.5) / count
        if side:
            s, o = s1 - 0.048, h0 + (h1 - h0) * f
        else:
            s, o = s0 + (s1 - s0) * (0.5 + (f - 0.5) * 0.72), o1 - 0.036
        rounds += [("steel", "z", s, o, top, 0.0195, 0.004), ("steel", "z", s, o, top + 0.004, 0.0155, 0.02)]
        boxes.append(("iron", s - 0.0012, s + 0.0012, o - 0.013, o - 0.002, top + 0.024, top + 0.0245))  # the pointer
    return boxes, rounds


def _cavity(s0, s1, o1, z0, z1, deep, boxes, racks):
    """An open enamelled box behind a glazed door, `deep` back from o1, with wire racks at the given heights (0..1)."""
    t = 0.006
    o0 = o1 - deep
    boxes += [("enamel", s0, s1, o0, o0 + t, z0, z1), ("enamel", s0, s0 + t, o0 + t, o1, z0, z1), ("enamel", s1 - t, s1, o0 + t, o1, z0, z1),
              ("enamel", s0 + t, s1 - t, o0 + t, o1, z0, z0 + t), ("enamel", s0 + t, s1 - t, o0 + t, o1, z1 - t, z1)]
    for f in racks:
        z = z0 + (z1 - z0) * f
        boxes += [("alu", s0 + t, s1 - t, o, o + 0.004, z, z + 0.004) for o in (o0 + 0.03, o1 - 0.03)]
        n = max(6, int((s1 - s0) / 0.035))
        for k in range(1, n):
            s = s0 + (s1 - s0) * k / n
            boxes.append(("alu", s - 0.0012, s + 0.0012, o0 + 0.03, o1 - 0.026, z + 0.004, z + 0.0064))


def _framed_window(mat, s0, s1, w0, w1, z0, z1, v0, v1, o0, o1, boxes):
    """A door s0..s1, z0..z1 in `mat` with a see-through window w0..w1, v0..v1 set in it."""
    boxes += [(mat, s0, w0, o0, o1, z0, z1), (mat, w1, s1, o0, o1, z0, z1), (mat, w0, w1, o0, o1, z0, v0), (mat, w0, w1, o0, o1, v1, z1),
              ("smoked-glass", w0 - 0.002, w1 + 0.002, o1 - 0.009, o1 - 0.004, v0 - 0.002, v1 + 0.002)]


OVEN_H, MICRO_H = 0.595, 0.39  # standard 60 cm column housings


def oven(s0, s1, front, z0):
    """A built-in oven, OVEN_H high: a steel control strip with two knobs and a dark display over a black glass door with
    a window onto the racks, opened by a steel bar."""
    boxes, rounds = [], []
    z1 = z0 + OVEN_H
    s0, s1 = s0 + GAP, s1 - GAP
    strip = z1 - 0.1
    back = front - 0.018
    boxes.append(("steel", s0, s1, back, front, strip + 0.002, z1 - 0.002))
    mid, w = (s0 + s1) / 2, s1 - s0
    boxes.append(("black-glass", mid - 0.09, mid + 0.09, front, front + 0.0015, strip + 0.03, z1 - 0.03))
    for s in (s0 + w * 0.17, s1 - w * 0.17):
        zc = strip + 0.05
        rounds += [("steel-dark", "o", s, front, zc, 0.026, 0.002), ("steel", "o", s, front + 0.002, zc, 0.021, 0.024)]
        boxes.append(("iron", s - 0.0012, s + 0.0012, front + 0.026, front + 0.0265, zc + 0.004, zc + 0.018))
    d0, d1 = z0 + 0.002, strip - 0.002
    v0, v1 = d0 + 0.075, d1 - 0.1
    _framed_window("black-glass", s0, s1, s0 + 0.07, s1 - 0.07, d0, d1, v0, v1, back, front, boxes)
    _cavity(s0 + 0.05, s1 - 0.05, back, v0 - 0.02, v1 + 0.02, 0.36, boxes, (0.3, 0.62))
    boxes.append(("oven-lamp", mid - 0.1, mid + 0.1, back - 0.3, back - 0.27, v1 + 0.0115, v1 + 0.0135))
    hz = d1 - 0.045
    rounds.append(("steel", "s", s0 + 0.045, front + 0.04, hz, 0.0085, w - 0.09))
    for s in (s0 + 0.085, s1 - 0.085):
        rounds.append(("steel", "o", s, front, hz, 0.006, 0.04))
    return boxes, rounds


def microwave(s0, s1, front, z0):
    """A built-in microwave, MICRO_H high: a steel surround, a black door with a window, and a column of controls with one
    knob, a dark display and two rows of keys."""
    boxes, rounds = [], []
    z1 = z0 + MICRO_H
    s0, s1 = s0 + GAP, s1 - GAP
    back = front - 0.018
    f = 0.022
    boxes += [("steel", s0, s1, back, front, z0 + 0.002, z0 + f), ("steel", s0, s1, back, front, z1 - f, z1 - 0.002),
              ("steel", s0, s0 + f, back, front, z0 + f, z1 - f), ("steel", s1 - f, s1, back, front, z0 + f, z1 - f)]
    i0, i1, y0, y1 = s0 + f + 0.002, s1 - f - 0.002, z0 + f + 0.002, z1 - f - 0.002
    split = i0 + (i1 - i0) * 0.76
    _framed_window("black-glass", i0, split - 0.001, i0 + 0.045, split - 0.055, y0, y1, y0 + 0.05, y1 - 0.05, back, front - 0.002, boxes)
    _cavity(i0 + 0.03, split - 0.04, back, y0 + 0.035, y1 - 0.035, 0.28, boxes, ())
    rounds.append(("smoked-glass", "z", (i0 + split) / 2, back - 0.14, y0 + 0.05, 0.11, 0.005))  # the turntable
    boxes.append(("black-glass", split + 0.001, i1, back, front - 0.002, y0, y1))
    c, face = (split + i1) / 2, front - 0.002
    boxes.append(("enamel", split + 0.018, i1 - 0.018, face, face + 0.001, y1 - 0.065, y1 - 0.03))  # the display
    for r in range(3):
        for k in (-1, 0, 1):
            zc = y1 - 0.098 - r * 0.028
            boxes.append(("steel-dark", c + k * 0.027 - 0.008, c + k * 0.027 + 0.008, face, face + 0.0015, zc - 0.005, zc + 0.005))
    rounds += [("steel-dark", "o", c, face, y0 + 0.07, 0.028, 0.002), ("steel", "o", c, face + 0.002, y0 + 0.07, 0.023, 0.018)]
    hs = split - 0.024  # a slim vertical bar on the door's free edge
    rounds.append(("steel", "z", hs, front + 0.03, y0 + 0.05, 0.007, y1 - y0 - 0.1))
    for zc in (y0 + 0.08, y1 - 0.08):
        rounds.append(("steel", "o", hs, front - 0.002, zc, 0.005, 0.032))
    return boxes, rounds


FRIDGE_H = 1.75


def fridge(s0, s1, front, z0=0.0):
    """A flush four-door fridge, FRIDGE_H high: two tall white glass doors over two wide drawers, each drawer opened from a
    copper-coloured grip recessed along its top edge."""
    boxes = []
    s0, s1 = s0 + 0.003, s1 - 0.003
    f, b = front + 0.006, front - 0.034
    z = lambda v: z0 + v  # noqa: E731
    mid = (s0 + s1) / 2
    boxes.append(("enamel", s0, s1, b - 0.02, b, z(0.0), z(FRIDGE_H)))  # the body, seen in the joints
    boxes.append(("enamel", s0 + 0.01, s1 - 0.01, b, f - 0.03, z(0.0), z(0.036)))
    for k0, k1 in ((0.04, 0.425), (0.455, 0.752)):  # the two drawers, and the grip above each
        boxes.append(("white", s0, s1, b, f, z(k0), z(k1)))
        boxes.append(("copper", s0, s1, b, f - 0.012, z(k1 + 0.001), z(k1 + 0.021)))
        boxes.append(("enamel", s0, s1, b, f - 0.024, z(k1 + 0.021), z(k1 + 0.03)))
    for a, c in ((s0, mid - 0.0015), (mid + 0.0015, s1)):
        boxes.append(("white", a, c, b, f, z(0.783), z(FRIDGE_H)))
    return boxes, []
