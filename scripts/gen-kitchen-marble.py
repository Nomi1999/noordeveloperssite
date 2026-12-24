"""Make the 1 Kanal kitchens' counter stone: a polished near-black marble with fine gold and cream veins, after the
client's reference photo (round 4). No photo of the slab itself exists, so it is drawn from periodic noise.

    python scripts/gen-kitchen-marble.py

The image wraps without a seam both ways and covers 2.4 x 2.4 m (`texSize` in render/shots/1-kanal-interior.json).
"""
import os

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "render", "textures", "1-kanal", "kitchen-marble.jpg")
N = 2048
rng = np.random.default_rng(41)


def noise(sigma):
    """Periodic smooth noise, zero mean and unit deviation; `sigma` is its grain in pixels."""
    f = gaussian_filter(rng.standard_normal((N, N)), sigma, mode="wrap")
    return (f - f.mean()) / f.std()


yy, xx = np.mgrid[0:N, 0:N].astype(float)


def warp(f, amount, grain):
    """`f` pushed about by finer noise, so its contours wander as stone fractures do."""
    dx, dy = noise(grain) * amount, noise(grain) * amount
    return map_coordinates(f, [yy + dy, xx + dx], order=1, mode="grid-wrap")


def vein(grain, width, steps=((90, 60), (30, 16), (9, 4)), level=0.0, lean=1):
    """Lines along the contour of a wandering field at `level`: 1 on the line, falling off over `width` pixels."""
    f = gaussian_filter(rng.standard_normal((N, N)), (grain * 0.55, grain * 2.1), mode="wrap")
    f = map_coordinates(f, [yy, xx + lean * yy], order=1, mode="grid-wrap")  # drawn out along a diagonal; still periodic
    f = (f - f.mean()) / f.std()
    for g, a in steps:
        f = warp(f, a, g)
    gy, gx = np.gradient(gaussian_filter(f, 1.0, mode="wrap"))
    dist = np.abs(f - level) / (np.hypot(gx, gy) + 2e-3)  # about the distance to the line, in pixels
    swell = np.clip(0.75 + 0.55 * noise(28) + 0.25 * noise(7), 0.15, 2.0)  # a vein thickens, thins and breaks along its length
    return np.exp(-(dist / (width * swell)) ** 2) * np.clip(0.35 + 0.65 * swell, 0, 1)


def patches(grain, lo, hi):
    """Where veins of a family show: 0 to 1, in soft patches, so lines fade in and out."""
    return np.clip((noise(grain) - lo) / (hi - lo), 0, 1)


base = np.array([21, 20, 20], float)
cloud = 0.6 * noise(150) + 0.35 * noise(45) + 0.18 * noise(12) + 0.06 * noise(2)
img = base[None, None, :] * (1 + 0.17 * cloud)[..., None]
img += np.array([9, 8, 7]) * np.clip(noise(110), 0, 2)[..., None] * 0.5  # greyer clouds

GOLD, CREAM, RUST = np.array([196, 146, 88.0]), np.array([214, 196, 170.0]), np.array([84, 74, 64.0])
for colour, mask in (
    (RUST, 0.35 * vein(60, 1.8, lean=-1) * patches(120, -0.3, 0.9)),
    (CREAM, 0.32 * vein(42, 1.1) * patches(90, 0.0, 1.0)),
    (RUST, 0.16 * vein(130, 11.0) * patches(140, -0.3, 1.0)),  # soft stains
    (GOLD, 0.7 * vein(105, 1.7) * patches(130, -0.8, 0.5)),
    (GOLD, 0.4 * vein(70, 1.1, lean=-1) * patches(110, -0.1, 0.9)),
    (CREAM, 0.75 * vein(150, 1.6, level=0.3) * patches(150, -0.6, 0.6)),
):
    m = np.clip(mask, 0, 1)[..., None]
    img = img * (1 - m) + colour * m

Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(OUT, quality=92)
print(OUT)
