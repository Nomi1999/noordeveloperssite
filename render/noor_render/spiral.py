"""A steel spiral stair with timber treads (the 1 Kanal's stair to the roof), as plain arithmetic, tested without Blender.

It is built from the export's stair: wedge treads in climbing order about the centre of its outline, and the landing at
its top. Metres; angles in radians, counter-clockwise from +x.
"""

import math

GUARD = 0.95  # handrail over the nosing line, m
POLE = 0.06
BAND_UP, BAND_DOWN = 0.04, 0.24  # the outer steel band, over and under the nosing line


class Spiral:
    def __init__(self, st, tread=0.045, band=0.012):
        self.c = (st["x"] + st["w"] / 2, st["y"] + st["d"] / 2)
        self.r = min(st["w"], st["d"]) / 2
        self.bottom, self.riser, self.tread, self.band = st["bottom"], st["riser"], tread, band
        self.treads = st["treadPolygons"]
        first = self.treads[0]["outline"]
        self.start = math.atan2(first[1][1] - self.c[1], first[1][0] - self.c[0])
        mid = self.treads[0]["outline"][3]
        self.step = (math.atan2(mid[1] - self.c[1], mid[0] - self.c[0]) - self.start) % (2 * math.pi)
        self.count = len(self.treads)
        self.top = self.bottom + (self.count + 1) * self.riser

    def at(self, radius, angle):
        return self.c[0] + radius * math.cos(angle), self.c[1] + radius * math.sin(angle)

    def angle(self, t):
        """The angle `t` treads up from the foot."""
        return self.start + t * self.step

    def line(self, t):
        """The height of the nosing line `t` treads up: each tread's front edge, and the floor above at the last."""
        return self.bottom + (t + 1) * self.riser

    def wedges(self, nosing=0.025, steps=8):
        """Each tread as (plan outline, z0, z1): from the pole to the band, its front edge standing `nosing` past the riser line."""
        out = []
        r0, r1 = POLE - 0.005, self.r - self.band
        for i, t in enumerate(self.treads):
            a0, a1 = self.angle(i) - nosing / (self.r * 0.65), self.angle(i + 1)
            arc = [self.at(r1, a0 + (a1 - a0) * k / steps) for k in range(steps + 1)]
            out.append((arc + [self.at(r0, a1), self.at(r0, a0)], t["top"] - self.tread, t["top"]))
        return out

    def lights(self, inset=0.03, width=0.014, t=0.006):
        """A light line under the front edge of each tread: (start point, unit direction outward, length, z of its top)."""
        out = []
        for i, tr in enumerate(self.treads):
            a = self.angle(i) + inset / (self.r * 0.65)
            out.append((self.at(POLE + 0.05, a), (math.cos(a), math.sin(a)), self.r - self.band - POLE - 0.09, tr["top"] - self.tread, width, t))
        return out

    def samples(self, per_tread=6):
        return [k / per_tread for k in range(self.count * per_tread + 1)]

    def band_quads(self, per_tread=6):
        """The outer band's cross-section at each sample: (angle, z0, z1), flat-footed on the floor at the start."""
        return [(self.angle(t), max(self.bottom, self.line(t) - BAND_DOWN), self.line(t) + BAND_UP) for t in self.samples(per_tread)]

    def balusters(self, spacing=0.11):
        """Upright bars on the band: (x, y, z0, z1)."""
        r = self.r - self.band / 2
        total = self.count * self.step * r
        n = max(1, round(total / spacing))
        out = []
        for k in range(n + 1):
            t = self.count * k / n
            out.append((*self.at(r, self.angle(t)), self.line(t) + BAND_UP - 0.01, self.line(t) + GUARD))
        return out

    def handrail(self, per_tread=6):
        r = self.r - self.band / 2
        return [(*self.at(r, self.angle(t)), self.line(t) + GUARD) for t in self.samples(per_tread)]
