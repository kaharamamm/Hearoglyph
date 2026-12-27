# Hearoglyph: start here

A Windows app that writes down speech, live and on the person's own computer: what the computer plays, the microphone, or both. The name joins *hear* and *hieroglyph*.

## State (27 December 2026)

- Version 1.0.0 is built and tested. The installer has **not been released**; the README says so.
- Checked on one PC (Windows 11, RTX 4060 Ti): install, first page, all models from local files, Turkish and English speech on the card and on the processor, two voices at once, uninstall. The model download was tested on its own, with an interruption.
- **Not checked:** another PC, a computer without an NVIDIA card (only the processor mode on this one), Windows 10, a real call of long duration, languages other than Turkish and English.
- The installer is not signed, so Windows SmartScreen will warn about it.

## Next

1. The owner's yes for the 1.0.0 release. Then change "Get it" in the README to the download.
2. A test on a second computer, best without an NVIDIA card.

## Rules

- The owner approves releases, the look and new features.
- **Accuracy comes before speed.** The 0.8 s wait before a sentence counts as finished stays (owner's decision).
- Copy stays off until the text has settled. Copying clears the screen.
- Listening is on from the start. The switch is for small talk.
- Sound is never written to disk; text only when the person saves it. Nothing goes online except the model download. The line asking people to tell others stays on the first page.
- Not added on purpose: translation and summaries. They need another large model.
- Every text exists in English and Turkish (`texts.py`).
- No AI tool is credited anywhere in the repository. Whisper is named because the app uses it.
- Every shipped part has its licence in `THIRD-PARTY-NOTICES.txt`. `tools/notices.py` stops when a licence is missing or the build holds a package it does not know.

## Where things are

| Path | What |
|---|---|
| `hearoglyph/engine.py` | Sound capture (`Listener`), resampling, `Engine` (models) and `Track` (finds sentences, one for *them*, one for *me*) |
| `hearoglyph/app.py` | The window: `MainPage`, `HistoryPage`, `SetupPage`, `SettingsPage` with About, and `selftest` |
| `hearoglyph/download.py`, `manifest.json` | The three ways of writing, and the downloads with fixed addresses, sizes and SHA-256 |
| `hearoglyph/keys.py` | Shortcut keys for every program |
| `hearoglyph/texts.py` | Every text, English and Turkish |
| `hearoglyph/paths.py` | Where models and settings are: `data/` beside the program, or `HEAROGLYPH_DATA` |
| `icon/hearoglyph-master.png` | The approved icon; `tools/icon.py` makes the files in `assets/` |
| `docs/media/` | README pictures, made by `tools/media.py` from the running app |

## Run, test, build

```powershell
uv venv --python 3.12
uv pip install -r requirements-dev.txt
.venv\Scripts\python.exe run.pyw                 # the app
.venv\Scripts\python.exe test\window.py          # every page and button, no models needed
powershell -File test\make_speech.ps1            # test speech (Windows' own Turkish and English voices)
.venv\Scripts\python.exe test\live.py best       # real sound, two voices at once; also: fast, light
.venv\Scripts\python.exe test\small_setup.py     # the 486 MB download, interrupted once
.venv\Scripts\python.exe test\get_clips.py       # FLEURS sentences, then: test\compare.py small cpu 10

.venv\Scripts\pyinstaller.exe --noconfirm hearoglyph.spec
.venv\Scripts\python.exe tools\notices.py        # new third-party list: build once more so it is inside
dist\Hearoglyph\Hearoglyph.exe --selftest speech.wav report.txt
ISCC.exe installer.iss                           # Inno Setup 6; the result is in release\
```

`test\live.py` and `tools\media.py` play into the output named "Steam Streaming Speakers" so nothing is heard; change `OUT` / `OUTPUT` for another silent one. `tools\media.py` also needs ffmpeg and three spoken files in `build\media`.

**To finish a change:** run `window.py` and `live.py`, look at the pictures in `test\shots`, update the README, `CHANGELOG.md` and this page, then commit and push. A new version number goes only into `hearoglyph/version.txt` (and `docs/media/badge-version.svg` and the README's text and picture names).

## Traps

- Whisper invents phrases ("Thank you.") from scraps of sound. `invented()` and the shortest speech length in `engine.py` hold them back.
- Windows sends no sound at all while nothing plays. `Track.step` counts that time as silence.
- `av` and `huggingface_hub` are replaced by empty stand-ins in `engine.py`; the app needs neither and they are large.
- Of NVIDIA's files only cuBLAS is needed, not cuDNN.
- `spec` builds take the licence files as they are at that moment.
- Files of a running copy are locked: close the app before building or installing.
