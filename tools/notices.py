"""Writes THIRD-PARTY-NOTICES.txt. Stops when a shipped part has no licence text, or the build holds a package not listed here."""
import re, ssl, subprocess, sys, tkinter, zlib
from importlib import metadata
from pathlib import Path
R = Path(__file__).resolve().parent.parent; L = R / "licences"
def dist(name, *extra):
    d = metadata.distribution(name)
    t = [Path(d.locate_file(f)) for f in d.files if re.search(r"licen[cs]e|notice|copying", f.name, re.I) and f.suffix.lower() in ("", ".txt", ".md", ".rst", ".apache", ".bsd")]
    return d.version, t + [L / e for e in extra]
def pdfium():
    d = metadata.distribution("pypdfium2")
    return d.version, [Path(d.locate_file(f)) for f in d.files if "/licenses/" in f.as_posix() and not re.search("/android/|musl|v8_xfa|CC-BY", f.as_posix())]
# package: (version, texts), note
PARTS = [
    ("faster-whisper", *dist("faster-whisper"), "MIT"), ("CTranslate2", *dist("ctranslate2", "ctranslate2.txt"), "MIT"),
    ("oneDNN (in CTranslate2)", "", [L / "onednn.txt", L / "onednn-third-party.txt"], "Apache-2.0"),
    ("Intel / LLVM OpenMP runtime (in CTranslate2)", "", [L / "openmp.txt"], "Apache-2.0 with LLVM exception"),
    ("tokenizers", *dist("tokenizers", "tokenizers.txt"), "Apache-2.0"), ("ONNX Runtime", *dist("onnxruntime"), "MIT"),
    ("Silero VAD (model, in faster-whisper)", "", [L / "silero-vad.txt"], "MIT"), ("NumPy, with OpenBLAS", *dist("numpy"), "BSD-3-Clause and others"),
    ("PyAudioWPatch", *dist("pyaudiowpatch"), "MIT"), ("PortAudio (in PyAudioWPatch)", "", [L / "portaudio.txt"], "MIT"),
    ("pypdfium2, with PDFium", *pdfium(), "BSD-3-Clause, Apache-2.0 and others"),
    ("tqdm", *dist("tqdm"), "MPL-2.0 and MIT; source: https://github.com/tqdm/tqdm"), ("colorama", *dist("colorama"), "BSD-3-Clause"),
    ("typing_extensions", *dist("typing-extensions"), "PSF-2.0"),
    ("Python", sys.version.split()[0], [Path(sys.base_prefix) / "LICENSE.txt"], "PSF-2.0"), ("Tcl/Tk", str(tkinter.TkVersion), [L / "tcl.txt"], "TCL"),
    ("OpenSSL", ssl.OPENSSL_VERSION.split()[1], [L / "openssl.txt"], "Apache-2.0"), ("libffi", "", [L / "libffi.txt"], "MIT"),
    ("zlib", zlib.ZLIB_VERSION, [L / "zlib.txt"], "Zlib"), ("Expat", "", [L / "expat.txt"], "MIT"),
    ("PyInstaller bootloader", metadata.version("pyinstaller"), [L / "pyinstaller.txt"], "GPL-2.0 with an exception for the programs it packs"),
]
KNOWN = {"pypdfium2", "pypdfium2_raw", "pypdfium2_cfg", "ctranslate2", "faster_whisper", "tokenizers", "onnxruntime", "numpy", "pyaudiowpatch", "tqdm", "colorama", "typing_extensions", "hearoglyph", "run", "_portaudiowpatch"}
exe = R / "dist/Hearoglyph/Hearoglyph.exe"
if exe.exists():
    out = subprocess.run([sys.executable, "-m", "PyInstaller.utils.cliutils.archive_viewer", "-l", "-r", str(exe)], capture_output=True, text=True).stdout
    found = {m for m in re.findall(r"'([A-Za-z_]\w*)'", out) if len(m) > 1}
    new = {m for m in found - KNOWN - set(sys.stdlib_module_names) if not re.match(r"_?pyi|PYZ|pyimod|_sysconfigdata|struct$", m)}
    if new: sys.exit(f"Not listed: {sorted(new)}")
head = ["Hearoglyph ships the open-source parts below. Each keeps its own licence.", ""] + [f"- {n} {v} ({lic})".replace("  ", " ") for n, v, _, lic in PARTS]
head += ["", "Downloaded by the app from their official sources, not shipped with it:", "- Whisper models by OpenAI, converted for CTranslate2 (MIT; text below)",
         "- NVIDIA cuBLAS, for computers with an NVIDIA card (NVIDIA's own licence, kept beside it as License.txt)", "",
         "Downloaded for the optional assistant when the person sets it up, not shipped with it:", "- Chatterbox Multilingual and its model, with the Perth watermark, by Resemble AI (MIT); it brings PyTorch and others under their own licences",
         "- uv by Astral (MIT or Apache-2.0) and Python (PSF-2.0), to install them", "",
         "Installed by the person for the optional assistant:",
         "- Claude Code (Anthropic's terms), VB-CABLE (VB-Audio, donationware)", "",
         "Microsoft's Visual C++ runtime files are shipped under Microsoft's redistribution terms.", ""]
body = []
for n, v, texts, lic in PARTS + [("Whisper models", "", [L / "whisper.txt"], "MIT")]:
    texts = [t for t in texts if t.exists() and t.stat().st_size]
    if not texts: sys.exit(f"No licence text: {n}")
    body.append("=" * 78 + f"\n{n} {v}\n" + "=" * 78 + "\n")
    seen = set()
    for t in texts:
        s = t.read_text(encoding="utf8", errors="replace").strip()
        if s not in seen: seen.add(s); body.append(s + "\n")
(R / "THIRD-PARTY-NOTICES.txt").write_text("\n".join(head + body), encoding="utf8")
print(len(PARTS), "parts,", (R / "THIRD-PARTY-NOTICES.txt").stat().st_size // 1024, "KB")
