"""The assistant: listens to a call, Claude writes the answer, the person's own cloned voice says it.

Optional: setup.py puts the voice tool in place and shows what is missing (docs/assistant.md). settings.json in data/assistant may name
another place for the voice tool: "python" and "models"."""
import ctypes, json, os, shutil, subprocess, sys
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


def tool_ready():
    """Installed to the end, or named in the settings."""
    from .. import download
    own = not load().get("python"); return all(map(os.path.exists, tool())) and not (own and (not os.path.exists(os.path.join(FILES, "tool", "done.txt")) or download.absent("voice")))


def claude():
    """Claude Code, also when its folder is not on the path."""
    return shutil.which("claude") or next((p for p in [os.path.expanduser(r"~\.local\bin\claude.exe")] if os.path.exists(p)), None)


def possible():
    """The voice needs an NVIDIA card; its driver brings nvidia-smi."""
    return shutil.which("nvidia-smi") is not None


def ready():
    return os.path.exists(VOICE) and tool_ready() and claude() is not None


def start(cmd, env=None, **k):
    """Another program, without the packed app's own folder in the way of its libraries."""
    if not FROZEN: return subprocess.Popen(cmd, env=env, **k)
    dll = ctypes.windll.kernel32.SetDllDirectoryW; dll(None)
    try: return subprocess.Popen(cmd, env={**(env or os.environ), "PYINSTALLER_RESET_ENVIRONMENT": "1"}, **k)
    finally: dll(sys._MEIPASS)
