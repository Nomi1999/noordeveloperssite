"""Turn the developer's showroom photos of the 1 Kanal tiles into clean slab textures for the walkthrough builder.

    python scripts/prep-tile-textures.py [--sheet path/to/contact-sheet.jpg]

Each photo is cropped to an area clear of labels, size text, stickers and plants (no text may reach a render), its
showroom lighting is flattened (divided by a heavy blur, so the large gradients go and the veining stays), and the
result is saved as an sRGB JPEG under render/textures/1-kanal/. A texture marked `seamless` is cross-faded with a copy of
itself rolled by half, so it wraps without a seam and the builder can repeat it inside a slab.

The stair marble photo is covered by reflections of the photographer and a window, so it is not cropped: a seamless
streaked stone is generated from periodic noise, coloured from the cleaner lower band of the photo.

The physical size each texture covers (`texSize` in the interior config) is noted beside its crop, estimated from the
slab's known width across the photo.
"""
import argparse
import os

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "textures", "1-kanal-house", "floor-tiles")
OUT = os.path.join(ROOT, "render", "textures", "1-kanal")

# name: (photo, crop box x0 y0 x1 y1, output size w h, seamless[, contrast])
# contrast > 1 deepens the veining the phone photo flattened (the white marble's veins read clearly on the real slab)
TILES = {
    # 120 cm across ~495 px: the crop covers about 1.03 x 2.79 m, laid one image per 1.2 x 2.7 m slab
    "marble-white": ("stair lobby-drawing-tvlounge.jpeg", (228, 330, 610, 1150), (512, 1152), False, 2.4),
    # 120 cm across ~595 px: about 1.01 x 2.44 m, one image per 1.2 x 2.7 m slab
    "stone-grey": ("diningroom_and_kitchen.jpeg", (160, 330, 596, 1195), (512, 1152), False),
    # 120 cm across ~920 px: about 0.9 x 0.89 m, repeated inside the slab
    "powder-grey": ("powder_washroom.jpeg", (225, 460, 915, 1140), (768, 768), True),
    # 120 cm across ~915 px: about 0.98 x 0.86 m, repeated inside the slab
    "powder-beige": ("powder_washroom_toilet_backwall.jpeg", (130, 455, 880, 1110), (768, 672), True),
    # 36 in across ~800 px: about 0.71 x 1.02 m, repeated inside the 36 x 72 in slab
    "obrix-grey": ("study.jpeg", (100, 60, 720, 950), (620, 890), True),
    # about 0.68 x 1.05 m (the slab's width is not in the photo; taken as 36 in across the frame)
    "zenquartz": ("1st_floor_lounge.jpeg", (160, 30, 680, 840), (520, 810), True, 1.4),
    # Bath 1 (ground): the whole slab face, 120 cm across ~262 px; about 1.2 x 2.4 m stretched over a 1.2 x 3.0 m slab
    "limestone-pale": ("bathroom1_tile.png", (14, 12, 276, 535), (512, 1280), False),
    # Bath 2 (ground), tile A of the developer's elevations: 120 cm across ~162 px, the face below the drawing's letter;
    # about 1.2 x 2.25 m over a 1.2 x 2.7 m slab
    "slate-grey": ("bath2_tiles.png", (64, 432, 222, 722), (512, 1152), False),
    # Bath 2, tile B: a woven-look slab, uniform, so a clean strip above the sample card is made seamless and repeated;
    # 120 cm across ~172 px: about 1.15 x 0.64 m
    "khaki-weave": ("bath2_tiles.png", (244, 428, 413, 522), (512, 284), True),
    # First-floor bedrooms: the slab lies on its side in the photo (36 x 72 in, ~670 px/m), so the crop is turned upright
    # (TURN); it stops above the maker's name and clear of the sticker: about 0.74 x 1.76 m, repeated inside the slab
    "bedroom-grey": ("1st_floor_bedrooms.jpeg", (50, 75, 1230, 570), (620, 1478), True, 1.7),
}

# Photos taken with the slab on its side: the crop is turned a quarter so the slab's length runs up the texture
TURN = {"bedroom-grey"}

# Patches laid over a photo before it is cropped, (source box, destination top-left[, feather px]), in the photo's pixels: the
# letters the drawing printed over tiles A and B, and A's product label, covered with clean stone from the same tile
PATCHES = {
    # the red "A" (145-165, 462-490) and the product label (62-122, 555-612), each covered with a margin for the feather
    "slate-grey": [((175, 494, 207, 534), (139, 456)), ((150, 532, 218, 618), (58, 532), 4)],
    # the magenta "B" (316-332, 462-490)
    "khaki-weave": [((338, 454, 366, 498), (310, 454))],
}


def load(name):
    return Image.open(os.path.join(SRC, name)).convert("RGB")


def patched(img, patches):
    """The photo with each destination covered by its source box, feathered at the edges so no seam shows."""
    img = img.copy()
    for (x0, y0, x1, y1), (dx, dy), *feather in patches:
        src = img.crop((x0, y0, x1, y1))
        w, h = src.size
        # matched to the colour of the stone just round where it lands, so its edge does not show
        ring = np.asarray(img.crop((dx - 6, dy - 6, dx + w + 6, dy + h + 6)), dtype=np.float64)
        inner = np.zeros(ring.shape[:2], bool)
        inner[6:-6, 6:-6] = True
        arr = np.asarray(src, dtype=np.float64)
        around = ring[~inner]
        around = around[around.mean(-1) > 70]  # not the tile's black edge, nor the label being covered
        arr = arr * (np.median(around, 0) / np.median(arr.reshape(-1, 3), 0))
        src = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
        m = np.ones((h, w))
        f = feather[0] if feather else max(2, min(w, h) // 5)
        ramp = np.minimum(np.arange(w) + 1, np.arange(w)[::-1] + 1)[None, :] / f
        m = np.minimum(m, ramp)
        ramp = np.minimum(np.arange(h) + 1, np.arange(h)[::-1] + 1)[:, None] / f
        m = np.clip(np.minimum(m, ramp), 0, 1)
        img.paste(src, (dx, dy), Image.fromarray((m * 255).astype(np.uint8)))
    return img


def to_lin(a):
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def to_srgb(a):
    a = np.clip(a, 0, 1)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055)


def _light(ch, degree=3):
    """The showroom light across one channel: a smooth 2D polynomial fitted to it (unlike a blur, it follows a
    gradient right up to the crop's edge)."""
    h, w = ch.shape
    ys, xs = np.mgrid[0:h:8, 0:w:8]
    y, x = ys / h * 2 - 1, xs / w * 2 - 1
    terms = [(i, j) for i in range(degree + 1) for j in range(degree + 1 - i)]
    A = np.stack([x.ravel() ** i * y.ravel() ** j for i, j in terms], 1)
    coef, *_ = np.linalg.lstsq(A, ch[::8, ::8].ravel(), rcond=None)
    Y, X = np.mgrid[0:h, 0:w]
    Y, X = Y / h * 2 - 1, X / w * 2 - 1
    return sum(c * X ** i * Y ** j for c, (i, j) in zip(coef, terms))


def flatten(img):
    """Divide out the showroom's light falloff and colour cast, channel by channel in linear light, and restore the
    crop's median colour, so the large gradients go and the veining stays."""
    a = to_lin(np.asarray(img, dtype=np.float64) / 255.0)
    med = np.median(a.reshape(-1, 3), 0)
    out = np.empty_like(a)
    for c in range(3):
        out[..., c] = a[..., c] / np.maximum(_light(a[..., c]), 1e-4) * med[c]
    return out


def seamless(a):
    """Cross-fade with a copy rolled by half, one axis at a time: the rolled copy's seam falls where the original is
    kept, and the original's edges where the rolled copy is used, so the result wraps in both directions."""
    def along(a, axis):
        n = a.shape[axis]
        rolled = np.roll(a, n // 2, axis)
        d = np.abs(np.linspace(-1, 1, n))  # 0 in the middle, 1 at the edges
        wgt = np.clip((1 - d) / 0.5, 0, 1)
        wgt = wgt * wgt * (3 - 2 * wgt)
        shape = [1, 1, 1]
        shape[axis] = n
        wgt = wgt.reshape(shape)
        return a * wgt + rolled * (1 - wgt)
    return along(along(a, 1), 0)


def save(a, name):
    os.makedirs(OUT, exist_ok=True)
    img = Image.fromarray((to_srgb(a) * 255 + 0.5).astype(np.uint8))
    path = os.path.join(OUT, f"{name}.jpg")
    img.save(path, quality=92)
    return path


def periodic_noise(h, w, fy, fx, power, rng):
    """Seamless noise: random phases under an anisotropic power-law spectrum (fy, fx scale the frequencies)."""
    ky = np.fft.fftfreq(h)[:, None] * h / fy
    kx = np.fft.fftfreq(w)[None, :] * w / fx
    k = np.sqrt(kx ** 2 + ky ** 2)
    k[0, 0] = 1
    amp = k ** -power
    amp[0, 0] = 0
    spec = amp * np.exp(2j * np.pi * rng.random((h, w)))
    n = np.real(np.fft.ifft2(spec))
    return (n - n.mean()) / n.std()


def stair_marble():
    """A dark coffee stone with rust-to-gold streaks running along the image's vertical axis. The swatches were read
    off the photo (the darkest fifth of the slab, and its most saturated streaks), since reflections cover most of it."""
    base, rust, gold = (to_lin(np.array(c) / 255.0) for c in ((36, 26, 22), (84, 52, 33), (140, 98, 56)))
    rng = np.random.default_rng(7)
    h, w = 2048, 1024
    # long streaks: low frequency across (x), very low along (y), plus finer fibres and a slow wander
    broad = periodic_noise(h, w, 1.0, 6.0, 1.5, rng)
    fibre = periodic_noise(h, w, 3.0, 140.0, 1.0, rng)
    warp = periodic_noise(h, w, 2.0, 2.0, 2.2, rng)
    t = 0.5 * broad + 0.5 * fibre + 0.35 * warp
    t = (t - t.mean()) / t.std()
    streak = np.clip((t - 0.5) / 1.8, 0, 1) ** 1.3
    glint = np.clip((fibre + 0.3 * broad - 1.9) / 1.0, 0, 1) ** 1.6
    a = base * (1 - streak[..., None]) + rust * streak[..., None]
    a = a * (1 - 0.7 * glint[..., None]) + gold * 0.7 * glint[..., None]
    return a, (base, rust, gold)


def sheet(entries, path):
    """Each photo with its crop outlined, beside the texture made from it."""
    rows = []
    for title, photo, box, tex in entries:
        p = photo.copy()
        if box:
            ImageDraw.Draw(p).rectangle(box, outline=(255, 0, 0), width=6)
        p.thumbnail((360, 480))
        t = tex.copy()
        t.thumbnail((360, 480))
        row = Image.new("RGB", (740, 510), (30, 30, 30))
        row.paste(p, (0, 30))
        row.paste(t, (380, 30))
        ImageDraw.Draw(row).text((6, 6), title, fill=(230, 230, 230))
        rows.append(row)
    cols = 2
    W, H = 740 * cols, 510 * ((len(rows) + cols - 1) // cols)
    out = Image.new("RGB", (W, H), (30, 30, 30))
    for i, r in enumerate(rows):
        out.paste(r, ((i % cols) * 740, (i // cols) * 510))
    out.save(path, quality=88)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", help="also write a contact sheet (photo, crop and texture) to this path")
    args = ap.parse_args()
    entries = []
    for name, (photo, box, size, wrap, *rest) in TILES.items():
        img = patched(load(photo), PATCHES.get(name, []))
        crop = img.crop(box)
        a = flatten(crop.transpose(Image.Transpose.ROTATE_90) if name in TURN else crop)
        if wrap:
            a = seamless(a)
        if rest:
            # stretch the light/dark variation about the mean (in sRGB, where the eye judges it) and keep one hue: the
            # phone's colour blotches would be stretched with it otherwise
            g = to_srgb(a)
            lum = g.mean(-1, keepdims=True)
            mean = g.reshape(-1, 3).mean(0)
            m = mean.mean()
            lum = gaussian_filter(lum[..., 0], 0.6)[..., None]
            a = to_lin(np.clip(mean * (m + (lum - m) * rest[0]) / m, 0, 1))
        a = np.asarray(Image.fromarray((to_srgb(a) * 255 + 0.5).astype(np.uint8)).resize(size, Image.LANCZOS),
                       dtype=np.float64) / 255.0
        path = save(to_lin(a), name)
        print(f"{name}: {path} {size} mean linear {to_lin(a).reshape(-1, 3).mean(0).round(3)}")
        entries.append((name, img, box, Image.open(path)))
    a, cols = stair_marble()
    path = save(a, "stair-marble")
    print(f"stair-marble: {path} colours {[c.round(3).tolist() for c in cols]}")
    entries.append(("stair-marble (generated)", load("stair_marble.jpeg"), (170, 900, 460, 1120), Image.open(path)))
    if args.sheet:
        sheet(entries, args.sheet)
        print("sheet:", args.sheet)


if __name__ == "__main__":
    main()
