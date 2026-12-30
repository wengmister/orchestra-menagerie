"""Locations and contents of the bundled catalog."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
# Installed wheels carry the models inside the package. A checkout keeps
# them at the top of the repository.
MODELS_DIR = next(p for p in (ROOT / "models", ROOT.parent / "models") if p.is_dir())


# Native solvers, compiled from the native folder next to each library.
_SUFFIX = ".dll" if sys.platform == "win32" else ".so"
AUDIO_LIBRARY = ROOT / "audio" / f"_solver{_SUFFIX}"
MECHANICS_LIBRARY = ROOT / "mechanics" / f"_step{_SUFFIX}"


def is_built(library):
    """True if the library is newer than all of its sources."""
    return library.exists() and all(p.stat().st_mtime_ns <= library.stat().st_mtime_ns
                                    for p in (library.parent / "native").iterdir())


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf8"))


_CATALOG = read("catalog.json")
VERSION = _CATALOG["version"]
MODELS = _CATALOG["models"]
