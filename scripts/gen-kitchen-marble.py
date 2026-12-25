"""Make the 1 Kanal kitchens' counter stone: a warm white marble with long soft grey veins and a faint touch of beige
(client round 5; round 4's was near-black with gold). No photo of the slab exists, so it is drawn from periodic noise.

    python scripts/gen-kitchen-marble.py

The image wraps without a seam both ways and covers 2.4 x 2.4 m (`texSize` in render/shots/1-kanal-interior.json).
"""
import os

import numpy as np
from PIL import Image
from scipy.ndimage import fourier_gaussian, map_coordinates

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "render", "textures", "1-kanal", "kitchen-marble.jpg")
N = 2048
rng = np.random.default_rng(41)


def gaussian_filter(f, sigma, mode="wrap"):
    """A periodic blur; through the Fourier transform, because these grains are hundreds of pixels wide."""
    return np.fft.ifft2(fourier_gaussian(np.fft.fft2(f), sigma)).real


def noise(sigma):
    """Periodic smooth noise, zero mean and unit deviation; `sigma` is its grain in pixels."""
    f = gaussian_filter(rng.standard_normal((N, N)), sigma, mode="wrap")
    return (f - f.mean()) / f.std()


yy, xx = np.mgrid[0:N, 0:N].astype(float)


def warp(f, amount, grain):
    """`f` pushed about by finer noise, so its contours wander as stone fractures do."""
    dx, dy = noise(grain) * amount, noise(grain) * amount
    return map_coordinates(f, [yy + dy, xx + dx], order=1, mode="grid-wrap")


def vein(grain, widths, steps=((90, 60), (30, 16), (9, 4)), level=0.0, lean=1):
    """Lines along the contour of a wandering field at `level`: for each of `widths`, a mask that is 1 on the line and
    falls off over so many pixels, so that a fine vein and the soft shading round it follow the same path."""
    f = gaussian_filter(rng.standard_normal((N, N)), (grain * 0.5, grain * 2.4))
    f = map_coordinates(f, [yy + lean * xx, xx], order=1, mode="grid-wrap")  # drawn out along a diagonal; still periodic
    f = (f - f.mean()) / f.std()
    for g, a in steps:
        f = warp(f, a, g)
    gy, gx = np.gradient(gaussian_filter(f, 1.0))
    dist = np.abs(f - level) / (np.hypot(gx, gy) + 2e-3)  # about the distance to the line, in pixels
    swell = np.clip(0.75 + 0.55 * noise(28) + 0.25 * noise(7), 0.15, 2.0)  # a vein thickens, thins and breaks along its length
    return [np.exp(-(dist / (w * (swell if w < 12 else 1 + 0.3 * swell))) ** 2) * np.clip(0.35 + 0.65 * swell, 0, 1) for w in widths]


def patches(grain, lo, hi):
    """Where veins of a family show: 0 to 1, in soft patches, so lines fade in and out."""
    return np.clip((noise(grain) - lo) / (hi - lo), 0, 1)


base = np.array([232, 229, 224], float)
cloud = 0.6 * noise(170) + 0.3 * noise(60) + 0.1 * noise(14)
img = base[None, None, :] * (1 + 0.014 * cloud)[..., None]

GREY, SLATE, BEIGE = np.array([168, 167, 166.0]), np.array([128, 128, 130.0]), np.array([204, 194, 174.0])
main, halo, wash = vein(200, (3.4, 22.0, 80.0))
second, soft = vein(165, (2.2, 16.0), level=0.35)
fine, = vein(95, (1.3,))
cross, = vein(120, (1.2,), lean=-1)
show, show2 = patches(170, -1.1, 0.5), patches(150, -0.7, 0.8)
for colour, mask in (
    (GREY, 0.3 * wash * show),  # the shading the veins run in, deepest beside them
    (BEIGE, 0.3 * soft * patches(150, 0.1, 1.4)),
    (GREY, 0.42 * halo * show),
    (SLATE, 0.6 * main * show),
    (GREY, 0.6 * second * show2),
    (GREY, 0.4 * fine * patches(110, 0.0, 1.0)),
    (GREY, 0.22 * cross * patches(100, 0.3, 1.2)),
):
    m = np.clip(mask, 0, 1)[..., None]
    img = img * (1 - m) + colour * m

Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(OUT, quality=92)
print(OUT)
