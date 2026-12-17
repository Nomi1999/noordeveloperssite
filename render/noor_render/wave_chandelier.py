"""The layout of a crystal "rain" chandelier whose drops end in a wave (plain Python, no Blender).

A flat rectangular canopy on the ceiling with downlights in its underside. Fine wires hang from it in staggered rows,
each threaded near its foot with small faceted beads and ending in a few larger crystal balls. The balls' lowest points
follow a wave along the canopy's length, its phase shifting across the width so that the drops read as a twisted
ribbon of crystal.

Frame: s along the canopy's length and t across it, both centred on the canopy (m); depth is measured down from the
canopy's underside (m). The builder (interior.Interior._wave_chandelier) turns this into meshes and lights.
"""
import math
import random

BALL = 0.02  # the radius of the ball at the foot of each wire
BALLS = (0.016, 0.013)  # the radii of the balls threaded just above it
BEAD = 0.0085  # the radius of the small faceted beads higher up
BAND = 0.42  # how far the beads reach above a wire's foot, on average


def wave_depth(s, t, length, width, drop, amp, turns=1.0, twist=0.9):
    """How far below the canopy a wire's foot hangs: `drop` at the wave's lowest, `drop - 2 * amp` at its highest."""
    phase = 2 * math.pi * turns * (s / length + 0.5) + twist * (t / width if width else 0.0)
    return drop - amp * (1 + math.sin(phase))


def layout(length, width, drop, amp=0.14, pitch=0.05, rows=5, seed=7):
    """The canopy's wires and lamps.

    Returns {"strands": [{"s", "t", "foot", "crystals": [(depth of centre, radius, kind)]}], "lamps": [(s, t)]}:
    "foot" is the depth of the wire's lowest point, kind is "ball" or "bead". Wires stand `pitch` apart along the
    length in `rows` rows across the width, every other row shifted half a pitch.
    """
    rng = random.Random(seed)
    edge_s, edge_t = 0.03, 0.04
    cols = max(2, round((length - 2 * edge_s) / pitch) + 1)
    step = (length - 2 * edge_s) / (cols - 1)
    strands = []
    for r in range(rows):
        t = -width / 2 + edge_t + (width - 2 * edge_t) * (r / (rows - 1) if rows > 1 else 0.5)
        shift = step / 2 if r % 2 else 0.0
        for c in range(cols - (1 if r % 2 else 0)):
            s = -length / 2 + edge_s + c * step + shift + rng.uniform(-0.006, 0.006)
            foot = wave_depth(s, t, length, width, drop, amp)
            crystals = [(foot - BALL, BALL, "ball")]
            z = foot - 2 * BALL
            for rad in BALLS:
                if rad == BALLS[-1] and rng.random() < 0.45:
                    break
                z -= 0.006 + rad
                crystals.append((z, rad, "ball"))
                z -= rad
            # the beads' band: its top follows the wave too, loosely
            top = foot - BAND - 0.08 * math.sin(2 * math.pi * (s / length + 0.5) + 1.3) + rng.uniform(-0.06, 0.06)
            z -= rng.uniform(0.03, 0.06)
            while z - BEAD > top and z > 0.08:
                crystals.append((z, BEAD, "bead"))
                z -= rng.uniform(0.035, 0.065)
            strands.append({"s": s, "t": t, "foot": foot, "crystals": crystals})
    lamps = [(length * k / 5, (0.17 if k % 2 else -0.17) * width) for k in (-2, -1, 0, 1, 2)]
    return {"strands": strands, "lamps": lamps}
