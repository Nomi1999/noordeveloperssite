"""Renders walkthrough panoramas on Modal GPUs, many views at once, one container per view.

The other render backend beside scripts/colab/panoramas.mjs (which stays): ask the maintainer which one to use.

    modal run scripts/modal/panoramas.py --design 1-kanal [--views hall-mid,lounge | all] [--quality mid]
        [--gpu L40S,L4 | L40S | L4] [--gpus 10] [--backend CUDA] [--ref HEAD] [--out render/out/<design>/panoramas]
        [--suffix -x] [--depth] [--engine eevee] [--extra "--perspective 0 --width 1280"]

What it does, and why:
- The image holds Blender 5.0.1 and the CC0 assets (render/assets.lock.json), built once and cached by Modal. It is
  rebuilt only when the lock file changes.
- The code (render/ without assets/ and out/, and src/designs/walkthroughs) is attached at container start, so a code
  change needs no rebuild. With --ref (set NOOR_REF, see below) it is a git revision instead, for regression baselines.
- Each view is one call of render_view on its own GPU (default L40S: ~3-4x an L4 in Cycles at ~2.4x the price), up to --gpus at a time (the free Starter plan allows 10). An
  image already in --out is skipped, so a stopped or failed run is simply started again. Images are saved as they
  finish, to a .part name first, so a broken transfer never looks like a finished image.
- `modal run` uses an ephemeral app: it stops when this command ends (Ctrl+C included), and idle containers shut
  down within a minute, so nothing is left billing. But killing the local process (rather than Ctrl+C) can leave the
  app retrying containers: after any run, `modal app list` must show no noor-panoramas app that is not "stopped";
  stop one with `modal app stop -y <app id>`.

Progress goes to render/out/<design>/modal.log. Windows: run from the repository root; `modal` is on the PATH (or use
`python -m modal run ...`).
"""

import os
import subprocess
import tarfile
import tempfile
import time
from datetime import datetime
from pathlib import Path

import modal

BLENDER_URL = "https://download.blender.org/release/Blender5.0/blender-5.0.1-linux-x64.tar.xz"
ROOT = Path(__file__).resolve().parents[2] if modal.is_local() else Path("/")  # in the container the script is /root/panoramas.py
WORK = "/work"  # the code, copied here in the container (writable, so render/out can be written)
SRC = "/src"  # the code as attached, read-only
ASSETS = "/opt/noor-assets"  # render/assets lives under here, baked into the image


def _code_root():
    """The tree whose render/ and walkthroughs are sent: the working tree, or a git revision (NOOR_REF=HEAD)."""
    ref = os.environ.get("NOOR_REF")
    if not ref:
        return ROOT
    tmp = Path(tempfile.mkdtemp(prefix="noor-ref-"))
    archive = tmp / "ref.tar"
    subprocess.run(["git", "archive", "--format=tar", "-o", str(archive), ref, "render", "src/designs/walkthroughs"],
                   cwd=ROOT, check=True)
    with tarfile.open(archive) as t:
        t.extractall(tmp / "tree", filter="data")
    return tmp / "tree"


image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("wget", "xz-utils", "libxkbcommon0", "libsm6", "libxi6", "libxrender1", "libxxf86vm1",
                 "libxfixes3", "libgl1", "libegl1", "libglib2.0-0")
    .run_commands(f"mkdir -p /opt/blender && wget -q {BLENDER_URL} -O /tmp/b.tar.xz && "
                  "tar -xf /tmp/b.tar.xz -C /opt/blender --strip-components=1 && rm /tmp/b.tar.xz",
                  "/opt/blender/blender --version | head -1")
    # the assets: fetch_assets.py writes beside itself, so copy it and the lock into a render/ of their own
    .add_local_file(ROOT / "render" / "fetch_assets.py", f"{ASSETS}/render/fetch_assets.py", copy=True)
    .add_local_file(ROOT / "render" / "assets.lock.json", f"{ASSETS}/render/assets.lock.json", copy=True)
    .run_commands(f"cd {ASSETS}/render && python3 fetch_assets.py 2>&1 | tail -3")
)
if modal.is_local():
    _code = _code_root()
    image = (image
             .add_local_dir(_code / "render", f"{SRC}/render", ignore=["assets", "out", "**/__pycache__"])
             .add_local_dir(_code / "src" / "designs" / "walkthroughs", f"{SRC}/src/designs/walkthroughs"))

app = modal.App("noor-panoramas", image=image)


def image_name(name, engine, quality, depth, extra):
    if depth:
        return f"{name}-depth.png"
    if "--perspective" in extra:
        return f"{name}-persp.png"
    return f"{name}-{engine}-{quality}.png"


FALLBACK = ["L40S", "L4"]  # the default: an L40S, or an L4 when Modal has no L40S free


@app.function(gpu=FALLBACK, timeout=2700, max_containers=10, retries=modal.Retries(max_retries=1, initial_delay=5.0))
def render_view(design, view, name, quality="mid", engine="cycles", depth=False, extra="", backend=""):
    """Render one view; returns (name, png bytes or None, seconds, the log's last lines)."""
    import re
    import shutil

    if not os.path.isdir(WORK):
        shutil.copytree(SRC, WORK)
        os.symlink(f"{ASSETS}/render/assets", f"{WORK}/render/assets")
    env = dict(os.environ, NOOR_GPU_BACKEND=backend)
    cmd = (f"timeout 2400 /opt/blender/blender -b --factory-startup --python-exit-code 1 --python render/run.py -- "
           f"panorama --design {design} --viewpoint {view} --engine {engine} --quality {quality} "
           f"{'--method native ' if engine == 'cycles' else ''}--device gpu --name {name} "
           f"{'--depth ' if depth else ''}{extra}")
    t0 = time.time()
    tail, keep = [], []
    p = subprocess.Popen(cmd, shell=True, cwd=WORK, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in p.stdout:
        line = line.rstrip()
        tail = (tail + [line])[-8:]
        if re.search(r"cycles device|wrote|ERROR|Traceback|falls back to default", line):
            keep.append(line)
    p.wait()
    took = time.time() - t0
    out = Path(WORK, "render", "out", design, "depth" if depth else "panoramas", image_name(name, engine, quality, depth, extra))
    if p.returncode or not out.exists():
        return name, None, took, keep + tail
    data = out.read_bytes()
    out.unlink()  # the container may take another view next; keep its disk small
    return name, data, took, keep


@app.local_entrypoint()
def main(design: str, views: str = "all", quality: str = "mid", gpu: str = "L40S,L4", gpus: int = 10,
         backend: str = "", out: str = "", suffix: str = "", depth: bool = False, engine: str = "cycles",
         extra: str = ""):
    import json

    out_dir = ROOT / (out or Path("render", "out", design, "depth" if depth else "panoramas"))
    out_dir.mkdir(parents=True, exist_ok=True)
    log_file = ROOT / "render" / "out" / design / "modal.log"

    def log(m):
        line = f"{datetime.now():%H:%M:%S} {m}"
        print(line, flush=True)
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    tour = json.loads((ROOT / "src" / "designs" / "walkthroughs" / f"{design}.json").read_text(encoding="utf-8"))
    ids = [v["id"] for v in tour["viewpoints"]]
    wanted = ids if views == "all" else views.split(",")
    for v in wanted:
        if v not in ids:
            raise SystemExit(f'no viewpoint "{v}" in {design}')
    todo = [v for v in wanted if not (out_dir / image_name(f"{v}{suffix}", engine, quality, depth, extra)).exists()]
    ref = os.environ.get("NOOR_REF")
    log(f"{design}: {len(wanted) - len(todo)} of {len(wanted)} already rendered; {len(todo)} to go at "
        f"{'depth' if depth else quality} on {gpu} x{gpus}{f' ({backend})' if backend else ''}"
        f"{f', code from git {ref}' if ref else ''}")
    if not todo:
        return

    # "L40S,L4" (the default) takes whichever Modal has free first, so a run is not left queued while one type is
    # short (it queued 17 min for an L40S on 2026-12-10). Modal takes a fallback list only on the function itself,
    # so a list must be the one there; a single type overrides it.
    if "," in gpu and gpu.split(",") != FALLBACK:
        raise SystemExit(f"--gpu {gpu}: the only fallback list is {','.join(FALLBACK)}; give one type otherwise")
    fn = render_view.with_options(**({} if "," in gpu else {"gpu": gpu}), max_containers=gpus)
    started = time.time()
    failed = []
    args = [(design, v, f"{v}{suffix}", quality, engine, depth, extra, backend) for v in todo]
    for result in fn.starmap(args, order_outputs=False, return_exceptions=True):
        if isinstance(result, Exception):
            log(f"ERROR: {result!r}"[:400])
            continue
        name, data, took, lines = result
        if data is None:
            failed.append(name)
            log(f"{name}: NO IMAGE after {took:.0f}s | " + " | ".join(lines)[-600:])
            continue
        final = out_dir / image_name(name, engine, quality, depth, extra)
        part = final.with_name(final.name + ".part")
        part.write_bytes(data)
        part.replace(final)
        log(f"{name}: saved ({len(data) / 1e6:.1f} MB, {took:.0f}s) | " + " | ".join(lines)[-300:])
    done = sum(1 for v in todo if (out_dir / image_name(f"{v}{suffix}", engine, quality, depth, extra)).exists())
    log(f"done: {done} of {len(todo)} in {(time.time() - started) / 60:.1f} min"
        f"{'; failed: ' + ','.join(failed) if failed else ''}")
