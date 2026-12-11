"""Turn the maintainer's generated toilet model into the mesh the interior builder places (render/models/).

    python scripts/prep-toilet-model.py [--source "3d model assets/white_mesh.glb"]

The source is a raw mesh from an image-to-3D generator: no scale, no material, and faint steps from the generator's voxel
grid, which would show as rings in glossy ceramic. The steps are smoothed away (Taubin smoothing, which keeps the volume),
the mesh is scaled to LENGTH, and it is turned into the builder's frame: x along the wall, centred; y out from the wall,
the flat back at 0; z up, the underside at 0. Saved as quantised vertices (well under 0.01 mm) and triangles.
"""
import argparse
import json
import os
import struct

import numpy as np
from scipy.sparse import coo_matrix, diags

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "render", "models", "1-kanal", "toilet.npz")
LENGTH = 0.54  # m from the wall to the front of the seat, a usual wall-hung pan
ROUNDS = 25


def read_glb(path):
    """The vertices and triangles of a GLB holding one untextured mesh."""
    data = open(path, "rb").read()
    n = struct.unpack("<I", data[12:16])[0]
    doc, blob = json.loads(data[20:20 + n]), data[28 + n:]

    def accessor(i):
        a = doc["accessors"][i]
        view = doc["bufferViews"][a["bufferView"]]
        kind = {5126: "<f4", 5125: "<u4", 5123: "<u2"}[a["componentType"]]
        start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
        return np.frombuffer(blob, kind, a["count"] * {"SCALAR": 1, "VEC3": 3}[a["type"]], start).reshape(-1, 3)

    prim = doc["meshes"][0]["primitives"][0]
    return accessor(prim["attributes"]["POSITION"]).astype(np.float64), accessor(prim["indices"]).astype(np.int64)


def smooth(v, f, rounds, lam=0.5, mu=-0.53):
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    n = len(v)
    adj = coo_matrix((np.ones(len(e) * 2), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(n, n)).tocsr()
    adj.data[:] = 1
    mean = diags(1 / np.asarray(adj.sum(1)).ravel()) @ adj
    for _ in range(rounds):
        for k in (lam, mu):
            v = v + k * (mean @ v - v)
    return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=os.path.join(ROOT, "3d model assets", "white_mesh.glb"))
    args = ap.parse_args()
    raw, f = read_glb(args.source)
    v = smooth(raw, f, ROUNDS)
    scale = LENGTH / np.ptp(v[:, 2])
    moved = np.linalg.norm(v - raw, axis=1) * scale * 1000
    # glTF is y up with the seat's front toward +z; minus x keeps the frame right-handed
    v = np.stack([-v[:, 0], v[:, 2], v[:, 1]], 1) * scale
    v[:, 0] -= (v[:, 0].min() + v[:, 0].max()) / 2
    v[:, 1:] -= v[:, 1:].min(0)
    lo, size = v.min(0), np.ptp(v, axis=0)
    q = np.round((v - lo) / size * 65535).astype(np.uint16)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    np.savez_compressed(OUT, verts=q, lo=lo, size=size, faces=f.astype(np.uint32))
    print(f"{OUT}: {os.path.getsize(OUT) / 1e6:.1f} MB, {len(v)} vertices, {len(f)} triangles")
    print(f"width {size[0]:.3f} x length {size[1]:.3f} x height {size[2]:.3f} m; smoothing moved {np.median(moved):.2f} mm (median), {moved.max():.1f} max")


if __name__ == "__main__":
    main()
