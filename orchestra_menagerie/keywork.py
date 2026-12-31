"""Key order and linkage data for the full-key woodwinds."""
from ._data import read

KEYWORK = read("keywork.json")
# The seven keys of the standard model, in joint order.
MAIN = ("L1", "L2", "L3", "R1", "R2", "R3", "LT")


def key_names(name):
    """Names of the mechanical touches, ordered by key joint."""
    return MAIN + tuple(key["name"] for key in KEYWORK[name]["keys"])
