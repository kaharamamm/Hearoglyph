"""Writes manifest.json: every file the app downloads, pinned by revision, size and SHA-256."""
import hashlib, json, urllib.request
from concurrent.futures import ThreadPoolExecutor
def get(u): return urllib.request.urlopen(u, timeout=60).read()
MODELS = {"small": "Systran/faster-whisper-small", "large-v3-turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo", "large-v3": "Systran/faster-whisper-large-v3"}
WHEELS = {"nvidia-cublas-cu12": "12.9.2.10"}
def model(x):
    name, repo = x
    info = json.loads(get(f"https://huggingface.co/api/models/{repo}?blobs=true"))
    out = []
    for s in info["siblings"]:
        f = s["rfilename"]
        if f.startswith(".") or f == "README.md": continue
        url = f"https://huggingface.co/{repo}/resolve/{info['sha']}/{f}"
        sha = s["lfs"]["sha256"] if s.get("lfs") else hashlib.sha256(get(url)).hexdigest()
        out.append({"path": f"models/{name}/{f}", "url": url, "size": s["size"], "sha256": sha})
    return name, out, (info.get("cardData") or {}).get("license")
def wheel(x):
    name, v = x
    u = next(f for f in json.loads(get(f"https://pypi.org/pypi/{name}/{v}/json"))["urls"] if "win_amd64" in f["filename"])
    return {"path": f"cuda/{u['filename']}", "url": u["url"], "size": u["size"], "sha256": u["digests"]["sha256"]}
with ThreadPoolExecutor(5) as t:
    m = list(t.map(model, MODELS.items())); w = list(t.map(wheel, WHEELS.items()))
old = json.load(open("hearoglyph/manifest.json"))          # "voice" and "tool", the assistant's, are pinned by hand
json.dump({**{n: o for n, o, _ in m}, "cuda": w, **{k: old[k] for k in ("voice", "tool")}}, open("hearoglyph/manifest.json", "w"), indent=1)
print([(n, l, round(sum(f["size"] for f in o) / 1e6)) for n, o, l in m], [(f["path"], round(f["size"] / 1e6)) for f in w])
