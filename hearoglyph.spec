# PyInstaller: .venv/Scripts/pyinstaller.exe --noconfirm hearoglyph.spec
from PyInstaller.utils.hooks import collect_data_files
v = open("hearoglyph/version.txt").read().strip()
n = tuple(int(x) for x in v.split(".")) + (0,)
open("build_version.txt", "w").write(f"""VSVersionInfo(ffi=FixedFileInfo(filevers={n}, prodvers={n}), kids=[StringFileInfo([StringTable('040904B0', [
StringStruct('CompanyName', 'MCVC Games'), StringStruct('FileDescription', 'Hearoglyph'), StringStruct('FileVersion', '{v}'),
StringStruct('LegalCopyright', 'Copyright (c) 2026 Ahmet Kadir Zengin, MCVC Games'), StringStruct('ProductName', 'Hearoglyph'),
StringStruct('ProductVersion', '{v}')])]), VarFileInfo([VarStruct('Translation', [1033, 1200])])])""")
a = Analysis(["run.pyw"], pathex=["."],
    datas=[("hearoglyph/version.txt", "hearoglyph"), ("hearoglyph/manifest.json", "hearoglyph"), 
           *[(f"hearoglyph/assistant/voice/{f}", "hearoglyph/assistant/voice") for f in ("helper.py", "fast.py", "packages.txt")], ("LICENSE", "."), ("NOTICE", "."),
           ("THIRD-PARTY-NOTICES.txt", "."), ("assets/hearoglyph.ico", "assets"), ("assets/icon-64.png", "assets"), ("assets/mcvc-games.png", "assets")]
          + collect_data_files("faster_whisper"),
    hiddenimports=["faster_whisper"],
    excludes=["av", "huggingface_hub", "hf_xet", "PIL", "soxr", "yaml", "httpx2", "httpcore2", "anyio", "h11", "click", "fsspec", "filelock", "truststore",
              "torch", "transformers", "pandas", "scipy", "matplotlib", "IPython", "setuptools", "pkg_resources", "sympy", "onnx", "unittest", "pydoc", "test"])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, exclude_binaries=True, name="Hearoglyph", icon="assets/hearoglyph.ico", console=False, upx=False, version="build_version.txt")
COLLECT(exe, a.binaries, a.datas, name="Hearoglyph", upx=False)
