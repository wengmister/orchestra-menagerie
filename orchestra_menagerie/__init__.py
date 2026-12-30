"""Browse and load the instrument catalog. Only compiling a model imports MuJoCo.

    import orchestra_menagerie as om

    om.names()                      # all 28 instruments and four bows
    om.load("trumpet")              # MjModel of the preview scene, zero gravity
    om.load("trumpet", "trumpet")   # MjModel of the bare instrument
    om.get("trumpet").spec()        # editable MjSpec of the bare instrument
"""
from dataclasses import dataclass

from ._data import MODELS as _MODELS, MODELS_DIR as _MODELS_DIR, VERSION as __version__

__all__ = ["Asset", "get", "load", "names"]

_LABELS = {
    "clarinet": "B-flat clarinet",
    "eb_clarinet": "E-flat clarinet",
    "cor_anglais": "English horn",
    "saxophone": "Alto saxophone",
    "piano": "Grand piano",
    "trombone": "Tenor trombone",
}


def names():
    """All instruments and playing tools, in catalog order."""
    return tuple(_MODELS)


@dataclass(frozen=True)
class Asset:
    """One model folder with two entries, the bare instrument and its scene."""

    name: str

    def __post_init__(self):
        if self.name not in _MODELS:
            raise ValueError(f"Unknown model {self.name!r}")

    @property
    def display_name(self):
        return _LABELS.get(self.name, self.name.replace("_", " ").capitalize())

    @property
    def family(self):
        return _MODELS[self.name]["family"]

    @property
    def path(self):
        return _MODELS_DIR / self.name

    def xml(self, entry=None):
        """Path to the bare instrument (default) or to its "scene"."""
        entry = self.name if entry is None else entry
        if entry not in (self.name, "scene"):
            raise ValueError(f"Expected {self.name!r} or 'scene'")
        return self.path / f"{entry}.xml"

    def spec(self, entry=None):
        """Read a fresh, editable MjSpec for composition."""
        import mujoco

        return mujoco.MjSpec.from_file(str(self.xml(entry)))

    def model(self, entry=None):
        """Compile a fresh MjModel."""
        import mujoco

        return mujoco.MjModel.from_xml_path(str(self.xml(entry)))


def get(name):
    """Return the catalog entry for one instrument or tool."""
    return Asset(name)


def load(name, entry="scene"):
    """Compile the preview scene, or the bare instrument with load(name, name)."""
    return get(name).model(entry)
