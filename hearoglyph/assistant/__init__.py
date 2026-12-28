"""The assistant: listens to a call, Claude writes the answer, the person's own cloned voice says it.

Optional, and only when the app runs from its source: the section shows once the voice tool, a voice and Claude Code are there
(docs/assistant.md). settings.json in data/assistant may name another place for the voice tool: "python" and "models"."""
import json, os, shutil
from ..paths import DATA, FROZEN

FILES = str(DATA / "assistant")
SETTINGS = os.path.join(FILES, "settings.json")
VOICE = os.path.join(FILES, "voice.wav")


def load():
    try: s = json.load(open(SETTINGS, encoding="utf8")); return s if isinstance(s, dict) else {}
    except (OSError, ValueError): return {}


def keep(**changes):
    os.makedirs(FILES, exist_ok=True)
    new = json.dumps({**load(), **changes}, ensure_ascii=False, indent=1)          # read before the file is opened for writing
    with open(SETTINGS + ".tmp", "w", encoding="utf8") as f: f.write(new)
    os.replace(SETTINGS + ".tmp", SETTINGS)


def tool():
    """The voice tool: its Python and the folder with the model."""
    s = load(); return s.get("python") or os.path.join(FILES, "tool", "venv", "Scripts", "python.exe"), s.get("models") or os.path.join(FILES, "tool", "models")


def available():
    return not FROZEN and os.path.exists(VOICE) and all(map(os.path.exists, tool())) and shutil.which("claude") is not None
