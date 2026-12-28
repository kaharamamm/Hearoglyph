"""Gets the speech models (and NVIDIA's cuBLAS) from their official sources, resumable and checked."""
import hashlib
import json
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

from .paths import DATA, HERE

MANIFEST = json.loads((HERE / "manifest.json").read_text())
# tier: (model for the live grey text, model for the final text, needs CUDA)
TIERS = {
    "best": ("large-v3-turbo", "large-v3", True),
    "fast": ("large-v3-turbo", "large-v3-turbo", True),
    "light": ("small", "small", False),
}
CUDA_DLLS = ("cublas64_12.dll", "cublasLt64_12.dll")
CHUNK = 8 << 20


class Cancelled(Exception):
    pass


class NoSpace(Exception):
    pass


def nvidia_memory():
    """Memory of the largest NVIDIA card in GB, 0 when there is none."""
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=10, creationflags=subprocess.CREATE_NO_WINDOW)
        return max(int(x) for x in r.stdout.split()) / 1024
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0


def recommended(gb):
    return "best" if gb >= 5.5 else "fast" if gb >= 3.5 else "light"


def _done(item):
    if item["path"].startswith("cuda/"):
        return all((DATA / "cuda" / d).exists() for d in CUDA_DLLS)
    p = DATA / item["path"]
    return p.exists() and p.stat().st_size == item["size"]


def missing(tier):
    live, final, cuda = TIERS[tier]
    items = [f for m in dict.fromkeys((live, final)) for f in MANIFEST[m]] + (MANIFEST["cuda"] if cuda else [])
    return [f for f in items if not _done(f)]


def absent(group):
    """What the assistant's voice still needs: "voice" the model, "voice+tool" also what its tool is installed from."""
    return [f for k in group.split("+") for f in MANIFEST[k] if not _done(f)]


def size(tier):
    return sum(f["size"] for f in missing(tier))


def fetch(tier, progress, cancel):
    """Downloads what is missing. progress(done_bytes, total_bytes); cancel is a threading.Event."""
    fetch_files(missing(tier), progress, cancel)


def fetch_files(items, progress, cancel, room=0):
    """The same for a list of files; room: bytes needed besides them."""
    total = sum(f["size"] for f in items)
    count = [0]
    lock = threading.Lock()

    def add(n):
        with lock:
            count[0] += n
            progress(count[0], total)

    # cuBLAS is unpacked next to its archive, so it needs its own size again.
    need = total + sum(800 << 20 for f in items if f["path"].startswith("cuda/")) + room + (200 << 20)
    if shutil.disk_usage(DATA).free < need:
        raise NoSpace(need)
    for f in items:
        _file(f, add, cancel)


def _file(item, add, cancel):
    target = DATA / item["path"]
    target.parent.mkdir(parents=True, exist_ok=True)
    part, state = target.with_name(target.name + ".part"), target.with_name(target.name + ".state")
    n = -(-item["size"] // CHUNK)
    try:
        saved = json.loads(state.read_text())
        have = set(saved["have"]) if saved["sha256"] == item["sha256"] and part.exists() else set()
    except (OSError, ValueError, KeyError):
        have = set()
    if not have:
        with open(part, "wb") as f:
            f.truncate(item["size"])
    length = lambda i: min(CHUNK, item["size"] - i * CHUNK)
    add(sum(length(i) for i in have))
    lock, stop = threading.Lock(), threading.Event()

    def chunk(i):
        for attempt in range(6):
            got = 0
            try:
                a = i * CHUNK
                req = urllib.request.Request(item["url"], headers={
                    "Range": f"bytes={a}-{a + length(i) - 1}", "User-Agent": "Hearoglyph"})
                with urllib.request.urlopen(req, timeout=30) as r, open(part, "r+b") as f:
                    if r.status != 206 and n > 1:
                        raise OSError("the server does not send parts")
                    f.seek(a)
                    while got < length(i):
                        if cancel.is_set() or stop.is_set():
                            raise Cancelled
                        b = r.read(min(1 << 17, length(i) - got))
                        if not b:
                            raise OSError("connection closed early")
                        f.write(b)
                        got += len(b)
                        add(len(b))
                with lock:
                    have.add(i)
                    state.write_text(json.dumps({"sha256": item["sha256"], "have": sorted(have)}))
                return
            except Cancelled:
                raise
            except OSError:
                add(-got)
                if attempt == 5:
                    stop.set()
                    raise
                if cancel.wait(min(2 ** attempt, 10)):
                    raise Cancelled

    with ThreadPoolExecutor(6) as pool:
        jobs = [pool.submit(chunk, i) for i in range(n) if i not in have]
        error = None
        for j in jobs:
            try:
                j.result()
            except Cancelled as e:
                error = error or e
            except OSError as e:
                error = e if not isinstance(error, OSError) else error
        if error:
            raise error

    h = hashlib.sha256()
    with open(part, "rb") as f:
        while b := f.read(4 << 20):
            if cancel.is_set():
                raise Cancelled
            h.update(b)
    if h.hexdigest() != item["sha256"]:
        part.unlink()
        state.unlink(missing_ok=True)
        raise OSError("the downloaded file is damaged")
    part.replace(target)
    state.unlink(missing_ok=True)
    if item["path"].startswith("cuda/"):
        with zipfile.ZipFile(target) as z:
            for name in z.namelist():
                base = name.rsplit("/", 1)[-1]
                if base in CUDA_DLLS or base.lower() == "license.txt":
                    tmp = target.parent / (base + ".tmp")
                    with z.open(name) as a, open(tmp, "wb") as b:
                        shutil.copyfileobj(a, b, 4 << 20)
                    tmp.replace(target.parent / base)
        target.unlink()
