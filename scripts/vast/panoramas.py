"""Renders walkthrough panoramas on rented vast.ai GPUs: several one-GPU machines at once, sharing one list of views.

The third render backend, beside scripts/colab/panoramas.mjs and scripts/modal/panoramas.py (both stay): ask the
maintainer which one to use.

    python scripts/vast/panoramas.py --design 1-kanal [--views hall-mid,lounge | all] [--quality mid]
        [--gpu RTX_5090,RTX_4090] [--machines 4] [--max-price 0.75] [--backend CUDA] [--ref HEAD]
        [--out render/out/<design>/panoramas] [--suffix -x] [--depth] [--engine eevee] [--extra "--width 1280"]
        [--dry-run] [--keep]
    python scripts/vast/panoramas.py --cleanup     # destroy every instance this script rented (label noor-*)

What it does, and why:
- Searches for on-demand offers of --gpu, in that order of preference (verified, reliability of 98% or more, CUDA 12.8 or
  newer for Blackwell cards, at least 500 Mbps, 8 cores, 32 GB RAM, 40 GB disk; not in China, where blender.org and
  the asset sites are slow or blocked), cheapest first, at most --max-price
  an hour, one offer per physical machine. --dry-run prints the picks and the expected cost and rents nothing.
- Rents --machines of them (never more than there are views), using the vastai/base-image image with direct SSH (or
  vast's SSH proxy when the direct port is silent). A machine that does not start within 10 minutes, or fails its
  setup, is destroyed and swapped for the next offer.
- Speed test before setup: a listing's bandwidth is reported by its host and can be far off (one claimed 1700 Mbps
  and moved ~10). Right after SSH answers, the machine downloads for up to 8 s each from the asset CDN and every
  Blender mirror (the assets and the best mirror must each reach --min-down MB/s, the assets tried twice; setup
  then uses the mirrors fastest first) and receives the
  code bundle from this computer (within --max-upload seconds). A machine that fails is destroyed after a minute
  or two, for about a cent, and the next offer is rented.
- Machines are remembered across runs in render/out/vast-machines.json, by vast's machine_id (fixed per physical
  machine, whatever its offer): a machine found slow (in the speed test, or a setup over 8 minutes) or unreachable is
  left out of searches for 30 days, and so is every machine sharing a network with a slow one (the same host, or
  the same public address); --retry-skipped searches them anyway. Good machines are recorded too, with their
  measured speeds.
- Each machine gets the code bundle (as on Colab: render/ without assets/ and out/, and the walkthrough files; or
  a git revision with --ref) and runs the Colab scripts unchanged: scripts/colab/remote_setup.py (Blender 5.0.1 and the
  CC0 assets) and then scripts/colab/remote_render.py for each view, both under /content.
- The remote commands run detached (nohup) and are polled with short SSH calls, so a dropped connection never
  hangs the driver or kills a render. A view is capped at 4x the longest render so far (at least 15 min).
- Views come from one shared queue, so a fast GPU takes more of them. An image already in --out is skipped, so a
  stopped or failed run is simply started again. Each machine downloads its finished images in the background
  while it renders the next view (a 35 MB image can take as long as a render to arrive), and is destroyed only once
  they are all here. Images arrive under a .part name first.
- Each machine is destroyed as soon as the queue is empty, and every one this run rented is destroyed again at
  the end, on Ctrl+C and on any error (unless --keep). Vast bills a stopped machine for its disk, so nothing is only
  stopped. If the process is killed outright, run --cleanup.

Billing is by the second at the offer's $/hr from when the machine is created, setup included. The log gives each
machine's cost and the account credit before and after. Progress goes to render/out/<design>/vast.log.
Needs the vastai CLI (pip install vastai) with a stored API key (vastai set api-key, run by the maintainer, not in a
chat), ~/.ssh/id_ed25519 registered with vast (vastai create ssh-key), and ssh/scp on the PATH.
"""

import argparse
import json
import queue
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COLAB = ROOT / "scripts" / "colab"
IMAGE = "vastai/base-image:@vastai-automatic-tag"
LABEL = "noor-"  # every instance this script rents is labelled noor-<design>-<time>; --cleanup destroys them
SSH_KEY = Path.home() / ".ssh" / "id_ed25519"
KNOWN_HOSTS = Path(tempfile.gettempdir()) / "noor-vast-known_hosts"  # vast reuses addresses: never the real one
FILTERS = ("num_gpus=1 verified=true rentable=true reliability>0.98 cuda_vers>=12.8 inet_down>=500 "
           "cpu_cores_effective>=8 cpu_ram>=32 disk_space>=40 direct_port_count>=1 geolocation!=CN")
# Blender's libraries; NVIDIA_DRIVER_CAPABILITIES=all (set at launch) makes the host mount libnvoptix for OptiX
PREP = ("apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq wget xz-utils python3 "
        "libxkbcommon0 libsm6 libxi6 libxrender1 libxxf86vm1 libxfixes3 libgl1 libegl1 > /dev/null")
# Blender itself, fetched here so that remote_setup.py finds it in place and skips its own download. On
# 2026-12-15 download.blender.org refused a vast host (wget exit 8, a server error) that it serves from Pakistan, so
# the official mirrors follow it; the pinned sha256 (the official blender-5.0.1.sha256) guards against a bad mirror.
BLENDER_FILE = "blender-5.0.1-linux-x64.tar.xz"
BLENDER_SHA256 = "8019580ee1b7262e505f4196a00237ccf743c88d205b38d34201510676e60b09"
BLENDER_MIRRORS = ("https://download.blender.org", "https://mirrors.ocf.berkeley.edu/blender",
                   "https://mirror.clarkson.edu/blender", "https://ftp.halifax.rwth-aachen.de/blender",
                   "https://ftp.nluug.nl/pub/graphics/blender")


def fetch_blender(mirrors=BLENDER_MIRRORS):
    """The shell commands that install Blender under /content/blender, trying the mirrors in the order given (the
    speed test puts the fastest for that machine first)."""
    return (
    "if [ ! -x /content/blender/blender ]; then ok=; "
    f"for m in {' '.join(mirrors)}; do echo \"blender from $m\"; "
    f"if wget -nv -O /content/b.tar.xz \"$m/release/Blender5.0/{BLENDER_FILE}\" && "
    f"echo \"{BLENDER_SHA256}  /content/b.tar.xz\" | sha256sum -c -; then ok=1; break; fi; done; "
    "[ -n \"$ok\" ] || exit 1; mkdir -p /content/blender && "
    "tar -xf /content/b.tar.xz -C /content/blender --strip-components=1 && rm /content/b.tar.xz; fi")


MACHINES_FILE = ROOT / "render" / "out" / "vast-machines.json"
SKIP_DAYS = 30
SLOW_SETUP = 480  # seconds: a setup slower than this marks the machine slow for later runs (a good one takes ~130)
# The speed test downloads from the places setup itself downloads from: the asset CDN (one real asset, 21 MB) and
# each Blender mirror, for up to 8 s each. The machine's speed is the best of them, so one slow or throttled server
# never condemns a machine (a single-mirror test did, 2026-12-15); the mirrors are then tried fastest first.
SPEED_ASSET = "https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/4k/kloofendal_48d_partly_cloudy_puresky_4k.hdr"
SSH_OPTS = ["-i", str(SSH_KEY), "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no",
            "-o", f"UserKnownHostsFile={KNOWN_HOSTS.as_posix()}", "-o", "ConnectTimeout=20",
            "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=4", "-o", "LogLevel=ERROR"]

_log_lock = threading.Lock()
LOG_FILE = None


def log(msg):
    line = f"{datetime.now():%H:%M:%S} {msg}"
    with _log_lock:
        print(line, flush=True)
        if LOG_FILE:
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(line + "\n")


def run(cmd, timeout=60, cwd=ROOT):
    """Run a command; returns (exit code, output). A timeout is exit 124."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=timeout, cwd=cwd, stdin=subprocess.DEVNULL)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, f"timed out after {timeout}s"


VASTAI = shutil.which("vastai")


def vast(*args, timeout=90):
    """Call the vastai CLI with --raw and parse its JSON; raises RuntimeError on failure."""
    if not VASTAI:
        raise SystemExit("the vastai CLI is not on the PATH: pip install vastai")
    code, out = run([VASTAI, *args, "--raw"], timeout)
    if code:
        raise RuntimeError(f"vastai {' '.join(args[:3])}: exit {code}: {out.strip()[-300:]}")
    start = min([i for i in (out.find("{"), out.find("[")) if i >= 0], default=-1)
    try:
        return json.JSONDecoder().raw_decode(out[start:])[0] if start >= 0 else {"text": out}
    except ValueError:
        return {"text": out}  # some commands (destroy) answer in plain text even with --raw


def credit():
    try:
        return float(vast("show", "user").get("credit") or 0)
    except Exception:
        return None


def image_name(name, engine, quality, depth, extra):
    if depth:
        return f"{name}-depth.png"
    if "--perspective" in extra:
        return f"{name}-persp.png"
    return f"{name}-{engine}-{quality}.png"


def bundle(design, ref):
    """The code the machines render: the working tree, or a git revision (--ref), as a .tgz under render/out."""
    dest = ROOT / "render" / "out" / design / "vast-bundle.tgz"
    dest.parent.mkdir(parents=True, exist_ok=True)
    paths = ["render", "src/designs/walkthroughs"]
    if ref:
        code, out = run(["git", "archive", "--format=tar.gz", "-o", dest.relative_to(ROOT).as_posix(), ref, *paths], 120)
        if code:
            raise SystemExit(f"git archive {ref}: {out}")
    else:
        skip = {"render/assets", "render/out"}

        def keep(info):
            if info.name in skip or any(info.name.startswith(s + "/") for s in skip) or "__pycache__" in info.name:
                return None
            return info

        with tarfile.open(dest, "w:gz") as t:
            for p in paths:
                t.add(ROOT / p, arcname=p, filter=keep)
    log(f"packed {f'git {ref}' if ref else 'the working tree'} ({dest.stat().st_size / 1e6:.1f} MB)")
    return dest


_machines_lock = threading.Lock()


def machines_seen():
    """What earlier runs learnt about each physical machine: {machine_id: {verdict, when, measurements...}}."""
    try:
        return json.loads(MACHINES_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def note_machine(machine_id, verdict, **facts):
    """Record a verdict on a machine: ok, slow, unreachable or setup-failed (only slow and unreachable are skipped)."""
    if machine_id is None:
        return
    with _machines_lock:
        seen = machines_seen()
        seen[str(machine_id)] = {"verdict": verdict, "when": datetime.now().isoformat(timespec="minutes"), **facts}
        MACHINES_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = MACHINES_FILE.with_name(MACHINES_FILE.name + ".part")
        tmp.write_text(json.dumps(seen, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        tmp.replace(MACHINES_FILE)


def recent_bad(e):
    """A record's verdict if it is slow or unreachable and younger than SKIP_DAYS, else None."""
    if not e or e.get("verdict") not in ("slow", "unreachable"):
        return None
    try:
        age = (datetime.now() - datetime.fromisoformat(e["when"])).days
    except (KeyError, ValueError):
        return None
    return e["verdict"] if age <= SKIP_DAYS else None


def skip_reason(offer, seen, bad_hosts, bad_ips):
    """Why an offer is left out: its machine was recently found slow or unreachable, or another machine on the same
    network was found slow: the same host, or the same public address (2026-12-15: machines of two different hosts
    behind 179.255.127.236 were all slow). Else None."""
    verdict = recent_bad(seen.get(str(offer.get("machine_id"))))
    if verdict:
        return f"machine {verdict}"
    if offer.get("host_id") in bad_hosts:
        return "host slow"
    return "network slow" if offer.get("public_ipaddr") in bad_ips else None


def find_offers(gpus, max_price, use_skip=True):
    """On-demand offers for each GPU type in order of preference, cheapest first, one per physical machine, without
    the machines earlier runs found slow or unreachable. Returns (offers, how many were skipped)."""
    picked, machines, skipped = [], set(), 0
    seen = machines_seen() if use_skip else {}
    bad_hosts = {e.get("host_id") for e in seen.values() if e.get("host_id") and recent_bad(e) == "slow"}
    bad_ips = {e.get("ip") for e in seen.values() if e.get("ip") and recent_bad(e) == "slow"}
    for g in gpus:
        offers = vast("search", "offers", f"gpu_name={g} {FILTERS} dph_total<={max_price}", "-o", "dph_total")
        for o in offers:
            if o.get("machine_id") in machines:
                continue
            machines.add(o.get("machine_id"))
            if skip_reason(o, seen, bad_hosts, bad_ips):
                skipped += 1
                continue
            picked.append(o)
    return picked, skipped


class Run:
    """What the machines share: the queue of views, the offers left to rent, and the instances rented."""

    def __init__(self, args, offers, todo, out_dir, tgz):
        self.args, self.out_dir, self.tgz = args, out_dir, tgz
        self.offers = list(offers)
        self.jobs = queue.Queue()
        for v in todo:
            self.jobs.put(v)
        self.tries = {}  # view -> attempts so far
        self.failed = []
        self.rented = {}  # instance id -> Machine, for the final clean-up
        self.lock = threading.Lock()
        self.longest = 0.0
        self.stop = threading.Event()
        self.label = f"{LABEL}{args.design}-{datetime.now():%m%d-%H%M%S}"
        self.searched = time.time()
        self.tried = set()  # machine_ids this run has rented or tried to

    def next_offer(self):
        """The next offer to rent. A list older than 3 minutes is searched again first: offers go fast (on the
        evening of 2026-12-15 the 5090s fell from 56 to 22 in 6 minutes, and five stale ones were refused in a row)."""
        with self.lock:
            if time.time() - self.searched > 180:
                try:
                    fresh, _ = find_offers(self.args.gpu.split(","), self.args.max_price, not self.args.retry_skipped)
                    self.offers = [o for o in fresh if o.get("machine_id") not in self.tried]
                    self.searched = time.time()
                    log(f"searched again: {len(self.offers)} offers not yet tried in this run")
                except Exception as e:
                    log(f"search again failed, using the old list: {str(e)[-150:]}")
            if not self.offers:
                return None
            offer = self.offers.pop(0)
            self.tried.add(offer.get("machine_id"))
            return offer

    def give_back(self, view, why):
        """A view a machine could not finish: queue it once more, then give up on it."""
        with self.lock:
            self.tries[view] = self.tries.get(view, 0) + 1
            again = self.tries[view] < 2 and not self.stop.is_set()
        if again:
            log(f"{view}: {why}; queued again")
            self.jobs.put(view)
        else:
            log(f"{view}: {why}; giving up on it")
            self.failed.append(view)


class Machine(threading.Thread):
    def __init__(self, r, n):
        super().__init__(daemon=True, name=f"m{n}")
        self.r, self.n = r, n
        self.id = self.host = self.port = None
        self.gpu, self.dph, self.created, self.destroyed = "", 0.0, None, None
        self.views, self.spent = 0, 0.0  # spent: the cost of earlier rentals this slot swapped out
        self.machine_id, self.speed = None, {}  # vast's physical machine, and what qualify() measured on it
        self.mirrors = BLENDER_MIRRORS  # fastest first, once qualify() has measured them
        self.downloads = queue.Queue()  # (view, remote path, local path) for the background downloader
        self.where = {}  # host_id, address and place, recorded with every verdict

    # ---- helpers
    def say(self, msg):
        log(f"[m{self.n}{f' {self.gpu}' if self.gpu else ''}] {msg}")

    def ssh(self, cmd, timeout=60):
        return run(["ssh", "-p", str(self.port), *SSH_OPTS, f"root@{self.host}", cmd], timeout)

    def scp(self, src, dst, timeout=300):
        return run(["scp", "-P", str(self.port), *SSH_OPTS, src, dst], timeout)

    def remote(self, path):
        return f"root@{self.host}:{path}"

    def detached(self, cmd, out):
        """Start cmd on the machine in the background, its output and then `__EXIT <code>` going to out."""
        # `;`, not `&&`, before nohup: `a && b && nohup c > f &` backgrounds the whole list in a subshell whose own
        # output is the SSH channel, so the call hangs until c ends (seen 2026-12-15). Only nohup may go to the
        # background, with every stream redirected.
        wrapped = f"cd /content; mkdir -p logs; nohup sh -c {shlex.quote(cmd + '; echo __EXIT $?')} > {out} 2>&1 < /dev/null &"
        return self.ssh(wrapped)

    def wait_for(self, out, limit, what):
        """Poll a detached command's output file until __EXIT; returns (exit code or None if it never ended, output)."""
        start, misses, text = time.time(), 0, ""
        while time.time() - start < limit:
            if self.r.stop.is_set():
                return None, text + "\n(stopped)"
            time.sleep(10)
            code, got = self.ssh(f"tail -c 6000 {out}", 45)
            if code:
                misses += 1
                if misses >= 18:  # about 4 minutes without an answer: the machine is gone
                    return None, f"{what}: no SSH answer for {misses} tries: {got.strip()[-200:]}"
                continue
            misses, text = 0, got
            m = re.search(r"__EXIT (\d+)", text)
            if m:
                return int(m.group(1)), text
        return None, text + f"\n{what}: no end after {limit / 60:.0f} min"

    # ---- lifecycle
    def rent(self):
        while not self.r.stop.is_set():
            offer = self.r.next_offer()
            if offer is None:
                return False
            self.gpu, self.dph = offer["gpu_name"], float(offer["dph_total"])
            self.machine_id, self.speed = offer.get("machine_id"), {}
            self.where = {"host_id": offer.get("host_id"), "ip": offer.get("public_ipaddr"),
                          "where": offer.get("geolocation"), "gpu": offer.get("gpu_name")}
            try:
                res = vast("create", "instance", str(offer["id"]), "--image", IMAGE, "--disk", "40",
                           "--label", self.r.label, "--ssh", "--direct", "--cancel-unavail",
                           "--env=-e NVIDIA_DRIVER_CAPABILITIES=all")
                if not (isinstance(res, dict) and res.get("new_contract")):
                    raise RuntimeError(f"answer: {json.dumps(res)[:200]}")  # e.g. the offer was just taken
                self.id = int(res["new_contract"])
            except Exception as e:
                self.say(f"offer {offer['id']} not rented: {str(e)[-200:]}")
                continue
            self.created, self.destroyed = time.time(), None
            with self.r.lock:
                self.r.rented[self.id] = self
            self.say(f"rented instance {self.id} (offer {offer['id']}, ${self.dph:.3f}/hr, "
                     f"{offer.get('geolocation')})")
            if not self.boot():
                if not self.r.stop.is_set():
                    note_machine(self.machine_id, "unreachable", **self.where)
            elif self.qualify():
                return True
            elif not self.r.stop.is_set():
                note_machine(self.machine_id, "slow", **self.where, **self.speed)
            self.destroy()
        return False

    def qualify(self):
        """The speed test, before any setup is paid for: a download from a Blender mirror, then the code bundle's
        upload from this computer (the real one, so nothing is sent twice). False if either is too slow."""
        a = self.r.args
        urls = [SPEED_ASSET] + [f"{m}/release/Blender5.0/{BLENDER_FILE}" for m in BLENDER_MIRRORS]
        test = "; ".join(f"curl -s -o /dev/null --max-time 8 -r 0-104857599 "
                         f"-w '%{{http_code}} %{{size_download}} %{{time_total}} {u}\\n' {u}" for u in urls)
        code, out = self.ssh(test, 90)
        speeds = {}  # url -> MB/s (an error page counts as 0)
        for st, size, secs, u in re.findall(r"^(\d{3}) (\d+) ([\d.]+) (\S+)$", out, re.M):
            speeds[u] = int(size) / 1e6 / max(float(secs), 0.1) if st in ("200", "206") else 0.0
        if not speeds:
            self.say(f"too slow: no answer to the download test (exit {code}: {out.strip()[-120:]}); trying another machine")
            return False
        # Both kinds of download must be fast: the assets (all from the Poly Haven CDN) and Blender (the best
        # mirror). One 8 s sample can glitch (a machine read 0 MB/s from Poly Haven, then 43 a minute later), so a
        # slow asset reading is taken once more before it counts.
        assets = speeds.get(SPEED_ASSET, 0.0)
        if assets < a.min_down:
            code, again = self.ssh(f"curl -s -o /dev/null --max-time 8 -w '%{{http_code}} %{{size_download}} "
                                   f"%{{time_total}}' {SPEED_ASSET}", 30)
            m = re.search(r"^(\d{3}) (\d+) ([\d.]+)", again.strip())
            if m and m.group(1) == "200":
                assets = max(assets, int(m.group(2)) / 1e6 / max(float(m.group(3)), 0.1))
                speeds[SPEED_ASSET] = assets
        blender = max((v for u, v in speeds.items() if u != SPEED_ASSET), default=0.0)
        down = min(assets, blender)
        self.speed["down_mb_s"] = round(down, 1)
        self.speed["sources_mb_s"] = {re.sub(r"^https://([^/]+).*", r"\1", u): round(v, 1) for u, v in speeds.items()}
        if down < a.min_down:
            self.say(f"too slow: assets {assets:.1f} MB/s, Blender at best {blender:.1f} MB/s (both need "
                     f"{a.min_down}); trying another machine")
            return False
        mirror_speed = {m: speeds.get(f"{m}/release/Blender5.0/{BLENDER_FILE}", 0.0) for m in BLENDER_MIRRORS}
        self.mirrors = sorted(BLENDER_MIRRORS, key=lambda m: -mirror_speed[m])
        self.ssh("mkdir -p /content/logs", 40)
        t0 = time.time()
        code, out = self.scp(self.r.tgz.relative_to(ROOT).as_posix(), self.remote("/content/noor-bundle.tgz"),
                             a.max_upload)
        up = time.time() - t0
        self.speed["upload_s"] = round(up)
        if code:
            self.say(f"too slow: the {self.r.tgz.stat().st_size / 1e6:.1f} MB code upload "
                     f"{'took over' if code == 124 else 'failed within'} {up:.0f}s (limit {a.max_upload}s); "
                     f"trying another machine")
            return False
        self.say(f"speed test passed: assets {assets:.0f} MB/s, Blender {blender:.0f} MB/s ("
                 + ", ".join(f"{h} {v:.0f}" for h, v in self.speed["sources_mb_s"].items())
                 + f"), code uploaded in {up:.0f}s")
        return True

    def boot(self):
        """Wait for the instance to run and answer SSH (up to 10 minutes)."""
        start, status, last = time.time(), "", ""
        while time.time() - start < 600 and not self.r.stop.is_set():
            time.sleep(15)
            try:
                inst = vast("show", "instance", str(self.id))
            except Exception as e:
                self.say(f"status check failed: {str(e)[-150:]}")
                continue
            status = inst.get("actual_status") or ""
            if status in ("exited", "offline") and time.time() - start > 120:
                self.say(f"instance is {status}: {(inst.get('status_msg') or '')[-150:]}")
                return False
            if status != "running":
                continue
            # the direct address first; then vast's SSH proxy, for hosts whose direct port never answered (seen
            # 2026-12-15: "running" for 10 minutes, direct SSH silent)
            routes = []
            code, url = run([VASTAI, "ssh-url", str(self.id)], 60)
            m = re.search(r"ssh://\w+@([\w.\-]+):(\d+)", url)
            if m:
                routes.append((m.group(1), int(m.group(2))))
            if inst.get("ssh_host") and inst.get("ssh_port"):
                routes.append((inst["ssh_host"], int(inst["ssh_port"])))
            for host, port in routes:
                self.host, self.port = host, port
                code, out = self.ssh("echo ok", 40)
                if code == 0 and "ok" in out:
                    self.say(f"up after {time.time() - start:.0f}s at {self.host}:{self.port}")
                    return True
                last = f"{host}:{port}: {out.strip()[-120:]}"
        self.say(f"not reachable after {time.time() - start:.0f}s (status {status or 'unknown'}; last try {last})")
        return False

    def setup(self):
        t0 = time.time()
        for src, dst in (("scripts/colab/remote_setup.py", "/content/remote_setup.py"),  # the bundle came with qualify()
                         ("scripts/colab/remote_render.py", "/content/remote_render.py")):
            for attempt in range(3):  # a host dropped the SSH link mid-upload once (2026-12-15); a retry costs little
                code, out = self.scp(src, self.remote(dst), 300)
                if code == 0:
                    break
                self.say(f"upload of {src} failed ({out.strip()[-150:]}){', retrying' if attempt < 2 else ''}")
            if code:
                return False
        self.detached(f"({PREP}) && ({fetch_blender(self.mirrors)}) && python3 remote_setup.py", "logs/setup.out")
        code, out = self.wait_for("/content/logs/setup.out", 1500, "setup")
        took = time.time() - t0
        if code != 0 or "SETUP OK" not in out:
            self.say(f"setup failed (exit {code}): {out.strip()[-500:]}")
            if not self.r.stop.is_set():
                note_machine(self.machine_id, "slow" if code is None and took >= SLOW_SETUP else "setup-failed",
                             setup_s=round(took), **self.where, **self.speed)
            return False
        gpu = re.findall(r"^(.*?, \d+ MiB)$", out, re.M)
        self.say(f"set up in {took:.0f}s{f' ({gpu[-1]})' if gpu else ''}")
        note_machine(self.machine_id, "ok" if took < SLOW_SETUP else "slow", setup_s=round(took), **self.where,
                     **self.speed)
        return True

    def render(self, view):
        a, r = self.r.args, self.r
        name = f"{view}{a.suffix}"
        final = r.out_dir / image_name(name, a.engine, a.quality, a.depth, a.extra)
        env = {"DESIGN": a.design, "VIEW": view, "QUALITY": a.quality, "NAME": name, "NOOR_GPU_BACKEND": a.backend,
               "ENGINE": a.engine, "EXTRA": a.extra, "DEPTH": "1" if a.depth else "0"}
        job = f"{name}-{'depth' if a.depth else a.quality}"
        envs = " ".join(f"{k}={shlex.quote(v)}" for k, v in env.items())
        t0 = time.time()
        code, out = self.detached(f"env {envs} python3 remote_render.py", f"logs/{job}.out")
        if code == 124:  # the start call timed out, but the job may well be running: watch its output anyway
            self.say(f"{view}: the start command timed out; watching for its output")
        elif code:
            r.give_back(view, f"could not start on m{self.n}: {out.strip()[-200:]}")
            return code != 255  # 255: SSH itself failed, so the machine is probably gone
        cap = min(2700, max(900, 4 * r.longest))
        code, out = self.wait_for(f"/content/logs/{job}.out", cap, view)
        took = time.time() - t0
        result = re.search(r"^RESULT .*$", out, re.M)
        path = re.search(r"^OUTPUT (\S+)", out, re.M)
        device = re.search(r"^.*cycles device.*$", out, re.M | re.I)
        if code != 0 or not path or (result and "NO IMAGE" in result.group(0)):
            if code is None:
                self.ssh("pkill -f blender", 30)
            r.give_back(view, f"no image on m{self.n} after {took:.0f}s: {out.strip()[-400:]}")
            return code is not None or "no SSH answer" not in out
        with r.lock:
            r.longest = max(r.longest, took)
        self.say(f"{view}: rendered in {took:.0f}s, downloading while the next view renders | "
                 f"{result.group(0) if result else ''}{f' | {device.group(0).strip()}' if device else ''}")
        self.downloads.put((view, path.group(1), final))
        return True

    def downloader(self):
        """Fetches finished images in the background, one at a time, so the GPU goes straight on to the next view
        (on 2026-12-15 one 35 MB image took ~1.5 min to reach Pakistan: as long as a render)."""
        while True:
            item = self.downloads.get()
            try:
                if item is None:
                    return
                view, remote_path, final = item
                part = final.with_name(final.name + ".part")
                t0 = time.time()
                for attempt in range(3):
                    if self.r.stop.is_set():
                        break
                    code, msg = self.scp(self.remote(remote_path), part.relative_to(ROOT).as_posix(), 600)
                    if code == 0 and part.exists() and part.stat().st_size > 0:
                        part.replace(final)
                        self.views += 1
                        self.say(f"{view}: saved ({final.stat().st_size / 1e6:.1f} MB, downloaded in "
                                 f"{time.time() - t0:.0f}s)")
                        break
                    self.say(f"{view}: download failed ({msg.strip()[-150:]})"
                             f"{', retrying' if attempt < 2 else ''}")
                else:
                    self.r.give_back(view, f"rendered on m{self.n} but the download failed")
            except Exception as e:
                self.say(f"downloader ERROR: {e!r}"[:300])
            finally:
                self.downloads.task_done()

    def destroy(self):
        if self.id is None or self.destroyed:
            return
        if self.r.args.keep:
            self.say(f"--keep: instance {self.id} left running at ${self.dph:.3f}/hr; destroy it with --cleanup")
            return
        for _ in range(3):
            try:
                vast("destroy", "instance", str(self.id), "-y")
                break
            except Exception as e:
                err = str(e)
                if "no instance" in err.lower() or "not found" in err.lower():
                    break
                self.say(f"destroy failed, retrying: {err[-150:]}")
                time.sleep(5)
        self.destroyed = time.time()
        this = self.dph * (self.destroyed - self.created) / 3600
        self.spent += this
        self.say(f"destroyed instance {self.id} after {(self.destroyed - self.created) / 60:.1f} min, about ${this:.3f}")

    def cost(self):
        """Everything this slot rented: finished rentals, plus the one still running if any."""
        live = self.dph * (time.time() - self.created) / 3600 if self.created and not self.destroyed else 0.0
        return self.spent + live

    def run(self):
        try:
            for _ in range(3):  # a machine that fails setup is swapped for the next offer, at most twice
                if self.r.jobs.empty() or self.r.stop.is_set() or not self.rent():
                    return
                if self.setup():
                    break
                self.destroy()
            else:
                return
            fetcher = threading.Thread(target=self.downloader, daemon=True, name=f"m{self.n}-dl")
            fetcher.start()
            while not self.r.stop.is_set():
                try:
                    view = self.r.jobs.get_nowait()
                except queue.Empty:
                    if self.downloads.unfinished_tasks:  # a failed download puts its view back: wait and look again
                        self.downloads.join()
                        continue
                    break
                if not self.render(view):
                    self.say("machine stopped answering; leaving it")
                    break
            if not self.r.stop.is_set():
                self.downloads.join()  # the images still on their way: the machine must live until they arrive
            self.downloads.put(None)
        except Exception as e:
            self.say(f"ERROR: {e!r}"[:400])
        finally:
            self.destroy()


def cleanup():
    """Destroy every instance whose label starts with noor- (a run killed before it could clean up)."""
    data = vast("show", "instances")
    insts = data.get("instances", []) if isinstance(data, dict) else data
    mine = [i for i in insts if (i.get("label") or "").startswith(LABEL)]
    for i in mine:
        vast("destroy", "instance", str(i["id"]), "-y")
        log(f"destroyed instance {i['id']} ({i.get('label')}, {i.get('gpu_name')}, {i.get('actual_status')})")
    others = len(insts) - len(mine)
    log(f"cleanup: destroyed {len(mine)}; {others} other instance(s) left alone")


def main():
    global LOG_FILE
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--design")
    p.add_argument("--views", default="all")
    p.add_argument("--quality", default="mid")
    p.add_argument("--gpu", default="RTX_5090,RTX_4090", help="vast gpu_name values in order of preference")
    p.add_argument("--machines", type=int, default=4)
    p.add_argument("--max-price", type=float, default=0.75, help="$/hr per machine, all costs included")
    p.add_argument("--backend", default="", help="CUDA forces CUDA (pixel-identical across GPUs, for regressions)")
    p.add_argument("--ref", default="")
    p.add_argument("--out", default="")
    p.add_argument("--suffix", default="")
    p.add_argument("--depth", action="store_true")
    p.add_argument("--engine", default="cycles")
    p.add_argument("--extra", default="")
    p.add_argument("--min-down", type=float, default=5.0,
                   help="speed test: MB/s both the assets and Blender must download at (~1 GB: 5 MB/s is ~3.5 min)")
    p.add_argument("--max-upload", type=int, default=60, help="speed test: seconds the code upload may take")
    p.add_argument("--retry-skipped", action="store_true", help="also rent machines found slow or unreachable before")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--keep", action="store_true", help="leave the machines running (billing!) for a follow-up")
    p.add_argument("--cleanup", action="store_true")
    a = p.parse_args()
    if a.cleanup:
        return cleanup()
    if not a.design:
        p.error("--design is required")
    if not SSH_KEY.exists():
        raise SystemExit(f"no SSH key at {SSH_KEY}")

    out_dir = ROOT / (a.out or Path("render", "out", a.design, "depth" if a.depth else "panoramas"))
    out_dir.mkdir(parents=True, exist_ok=True)
    LOG_FILE = ROOT / "render" / "out" / a.design / "vast.log"
    tour = json.loads((ROOT / "src" / "designs" / "walkthroughs" / f"{a.design}.json").read_text(encoding="utf-8"))
    ids = [v["id"] for v in tour["viewpoints"]]
    wanted = ids if a.views == "all" else a.views.split(",")
    for v in wanted:
        if v not in ids:
            raise SystemExit(f'no viewpoint "{v}" in {a.design}')
    todo = [v for v in wanted
            if not (out_dir / image_name(f"{v}{a.suffix}", a.engine, a.quality, a.depth, a.extra)).exists()]
    log(f"{a.design}: {len(wanted) - len(todo)} of {len(wanted)} already rendered; {len(todo)} to go at "
        f"{'depth' if a.depth else a.quality} on {a.gpu} x{min(a.machines, len(todo))}"
        f"{f' ({a.backend})' if a.backend else ''}{f', code from git {a.ref}' if a.ref else ''}")
    if not todo:
        return

    offers, skipped = find_offers(a.gpu.split(","), a.max_price, not a.retry_skipped)
    n = min(a.machines, len(todo))
    log(f"{len(offers)} offers at most ${a.max_price}/hr"
        f"{f' ({skipped} machines skipped as slow or unreachable before)' if skipped else ''}; the first {n}: " + ", ".join(
        f"{o['gpu_name']} ${o['dph_total']:.3f} ({o.get('geolocation')})" for o in offers[:n]))
    if len(offers) < n:
        log(f"only {len(offers)} offers: renting {len(offers)} machine(s)")
        n = len(offers)
    if not n:
        raise SystemExit("no offers: raise --max-price or add a GPU type to --gpu")
    if a.dry_run:
        return
    before = credit()
    r = Run(a, offers, todo, out_dir, bundle(a.design, a.ref))
    machines = [Machine(r, i + 1) for i in range(n)]
    started = time.time()
    try:
        for m in machines:
            m.start()
            time.sleep(2)  # spaced out, so two never take the same offer at the same moment
        while any(m.is_alive() for m in machines):
            time.sleep(1)
    except KeyboardInterrupt:
        log("interrupted: destroying every machine this run rented")
        r.stop.set()
    finally:
        r.stop.set()
        for m in set(r.rented.values()):
            m.destroy()
        left = [v for v in todo
                if not (out_dir / image_name(f"{v}{a.suffix}", a.engine, a.quality, a.depth, a.extra)).exists()]
        spent = sum(m.cost() for m in set(r.rented.values()))
        after = credit()
        log(f"done: {len(todo) - len(left)} of {len(todo)} in {(time.time() - started) / 60:.1f} min, about "
            f"${spent:.2f} at the offers' rates"
            f"{f'; credit ${before:.2f} -> ${after:.2f}' if before is not None and after is not None else ''}"
            f"{'; not rendered: ' + ','.join(left) if left else ''}")


if __name__ == "__main__":
    sys.exit(main())
