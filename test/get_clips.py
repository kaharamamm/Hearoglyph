"""Downloads 40 different sentences per language from FLEURS (google/fleurs, CC BY 4.0) into test/clips."""
import json, tarfile, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
K = Path(__file__).resolve().parent / "clips"; K.mkdir(exist_ok=True)
U = "https://huggingface.co/datasets/google/fleurs/resolve/main/data/"
def indir(x):
    dil, ad = x
    tsv = urllib.request.urlopen(f"{U}{ad}/test.tsv", timeout=30).read().decode("utf8")
    metin = {s[1]: (s[0], s[3]) for s in (l.split("\t") for l in tsv.splitlines())}
    cikan, gorulen = [], set()
    with urllib.request.urlopen(f"{U}{ad}/audio/test.tar.gz", timeout=30) as r, tarfile.open(fileobj=r, mode="r|gz") as t:
        for d in t:
            k = metin.get(Path(d.name).name)
            if not d.isfile() or not k or k[0] in gorulen: continue
            gorulen.add(k[0]); f = f"{dil}_{int(k[0])}.wav"
            (K / f).write_bytes(t.extractfile(d).read()); cikan.append((f, dil, k[1]))
            if len(cikan) >= 40: return cikan
    return cikan
with ThreadPoolExecutor(2) as h:
    liste = sum(h.map(indir, (("tr", "tr_tr"), ("en", "en_us"))), [])
(K / "liste.json").write_text(json.dumps(liste, ensure_ascii=False, indent=0), encoding="utf8")
print(len(liste), liste[0], liste[-1])
