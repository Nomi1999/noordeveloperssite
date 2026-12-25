"""The layout of a chandelier of lit rings over a stair (plain Python, no Blender).

Slim gold rings hang one under another on fine wires from a round plate on the ceiling, each smaller than the one above,
so together they taper to a point down the stairwell. A white glow runs round each ring's outer face and underside,
under a gold top and inner face. The wires draw in toward the plate, so each passes inside every larger ring above its own.

Heights are absolute (m) and plan positions are relative to the chandelier's centre. The builder
(interior.Interior._ring_chandelier) turns this into meshes and lights.
"""
import math

HEIGHT, DEPTH = 0.028, 0.016  # a ring's section: up, and in from its outer face
LIP = 0.004  # the gold above and inside the glow
WIRES = 3  # to each ring


def layout(z_low, top, count=9, diameter=0.85, smallest=0.17, gap=0.235, plate=0.15):
    """Rings from the top down as (foot, outer radius), and wires as (foot point, head point).

    The lowest ring's foot is at `z_low`, the rings are `gap` apart, and the wires end at `top`, the plate's underside,
    within `plate` of the centre."""
    rings = [(z_low + gap * (count - 1 - k), (diameter + (smallest - diameter) * k / (count - 1)) / 2) for k in range(count)]
    wires = []
    for k, (z, r) in enumerate(rings):
        for j in range(WIRES):
            a = 2 * math.pi * (j / WIRES + k * 0.381966)  # turned by the golden angle, so no two rings' wires line up
            low, high = r - DEPTH / 2, plate * (0.9 - 0.7 * k / (count - 1))
            wires.append(((low * math.cos(a), low * math.sin(a), z + HEIGHT), (high * math.cos(a), high * math.sin(a), top)))
    return rings, wires


def headroom(rings, at, steps):
    """The least height between any ring and a step under it. `steps` are the export's: x, y, w, d, top."""
    least = math.inf
    for z, r in rings:
        for s in steps:
            dx = max(s["x"] - at[0], 0.0, at[0] - s["x"] - s["w"])
            dy = max(s["y"] - at[1], 0.0, at[1] - s["y"] - s["d"])
            if math.hypot(dx, dy) < r:
                least = min(least, z - s["top"])
    return least
