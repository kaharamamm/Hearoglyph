"""Where the program's files and the person's data are."""
import json
import os
import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)
HERE = Path(__file__).resolve().parent
ROOT = Path(sys.executable).resolve().parent if FROZEN else HERE.parent
RES = Path(sys._MEIPASS) if FROZEN else ROOT       # licences, pictures
VERSION = (HERE / "version.txt").read_text().strip()


def _data():
    """Next to the program, so that the models follow the drive the person chose."""
    d = Path(os.environ.get("HEAROGLYPH_DATA") or ROOT / "data")
    try:
        d.mkdir(parents=True, exist_ok=True)
        probe = d / ".write"
        probe.touch()
        probe.unlink()
        return d
    except OSError:
        d = Path(os.environ["LOCALAPPDATA"]) / "Hearoglyph" / "data"
        d.mkdir(parents=True, exist_ok=True)
        return d


DATA = _data()


def load_settings():
    try:
        s = json.loads((DATA / "settings.json").read_text(encoding="utf8"))
        return s if isinstance(s, dict) else {}
    except (OSError, ValueError):
        return {}


def save_settings(s):
    tmp = DATA / "settings.tmp"
    tmp.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf8")
    tmp.replace(DATA / "settings.json")
